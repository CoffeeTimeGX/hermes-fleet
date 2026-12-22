#!/usr/bin/env bash
# Claude provider adapter: runs ONE headless Claude Code session for a job.
#
# fleet-worker calls it as:  run.sh <job.json> <workspace-dir>
# Contract shared by every provider adapter (see vps/providers/README.md):
#   - work inside <workspace-dir>; deliverables go to <workspace-dir>/output/
#   - write <workspace-dir>/result.json and output/SUMMARY.txt
#   - exit 0 on success, non-zero on failure
#   - exit 78 when there are no credentials
#   - exit 75 when the account hit a usage limit: write logs/limit.json
#     ({"provider", "kind", "resets_at", "message"}); the worker puts the job
#     back in the queue and starts nothing until resets_at
#
# When a job comes back after a usage limit, or after the VPS restarted in the
# middle of it, this adapter resumes the same Claude session (claude --resume),
# so the work done before is kept.
set -euo pipefail

JOB="$1"
WD="$2"
ENV_FILE="${FLEET_PROVIDER_ENV:-$HOME/.config/fleet/providers/claude.env}"

if [[ -f "$ENV_FILE" ]]; then
  set -a
  # shellcheck disable=SC1090
  . "$ENV_FILE"
  set +a
fi
# A channel relayed here from another VPS (`fleet relay` on the home machine) brings the keys
# its MCP servers name, in its own folder: NAME=<base64> lines. They are for its jobs only, and
# they never hold the Claude credentials: this VPS works on its own Claude account.
if [[ -n "${FLEET_RELAY_ENV:-}" && -f "$FLEET_RELAY_ENV" ]]; then
  while IFS= read -r _line || [[ -n "$_line" ]]; do
    if [[ "${_line%$'\r'}" =~ ^([A-Za-z_][A-Za-z0-9_]{0,99})=([A-Za-z0-9+/]*={0,2})$ ]]; then
      _name="${BASH_REMATCH[1]}" _value="${BASH_REMATCH[2]}"
      [[ "$_name" =~ ^(CLAUDE_|ANTHROPIC_|FLEET_) ]] && continue
      [[ "$_name" =~ ^(PATH|HOME|USER|LOGNAME|SHELL|PWD|TMPDIR|IFS|ENV|BASH_ENV|LD_PRELOAD|LD_LIBRARY_PATH|NODE_OPTIONS|PYTHONPATH|PYTHONHOME)$ ]] && continue
      export "$_name=$(printf '%s' "$_value" | base64 -d 2>/dev/null)"
    fi
  done <"$FLEET_RELAY_ENV"
  unset _line _name _value
fi
export PATH="$HOME/.local/bin:$PATH"
# Ride out short rate limits and capacity errors (429, 529) instead of failing.
# A usage limit that resets later than the cap ends the session at once; the
# worker then holds the queue until the limit resets and resumes the session.
# Usage limits have a cap of their own (Claude Code 2.1.301): without it, the
# session sleeps until the reset, and the job runs into its time limit.
export CLAUDE_CODE_RETRY_WATCHDOG="${CLAUDE_CODE_RETRY_WATCHDOG:-1}"
export CLAUDE_CODE_RETRY_WATCHDOG_MAX_WAIT_MS="${CLAUDE_CODE_RETRY_WATCHDOG_MAX_WAIT_MS:-900000}"
export CLAUDE_CODE_RETRY_WATCHDOG_MAX_USAGE_LIMIT_WAIT_MS="${CLAUDE_CODE_RETRY_WATCHDOG_MAX_USAGE_LIMIT_WAIT_MS:-900000}"
# A render takes its time. Left alone, Claude Code stops a command that runs in the
# background after 10 minutes, or after 2 hours when Claude asked for longer, and waits
# 10 minutes at most for a subagent that still works after the last answer. Here a
# command has 30 minutes, or as long as the whole job may take when Claude asks for it,
# and a subagent an hour. claude.env can set other values.
minutes="${FLEET_TIMEOUT_MINUTES:-}"
[[ "$minutes" =~ ^[1-9][0-9]{0,3}$ ]] || minutes=180
[[ "${BASH_DEFAULT_TIMEOUT_MS:-}" =~ ^[1-9][0-9]{0,8}$ ]] || BASH_DEFAULT_TIMEOUT_MS=1800000
export BASH_DEFAULT_TIMEOUT_MS
export BASH_MAX_TIMEOUT_MS="${BASH_MAX_TIMEOUT_MS:-$(( minutes > 120 ? minutes * 60000 : 7200000 ))}"
export CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS="${CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS:-3600000}"
# A power cut can damage ~/.claude.json: take its newest good backup instead of failing every job.
export CLAUDE_CODE_RESTORE_CONFIG_FROM_BACKUP="${CLAUDE_CODE_RESTORE_CONFIG_FROM_BACKUP:-1}"

if [[ -z "${ANTHROPIC_API_KEY:-}" && -z "${CLAUDE_CODE_OAUTH_TOKEN:-}" ]]; then
  echo "claude: no credentials in $ENV_FILE (on the home machine: fleet secrets push claude ${FLEET_NODE:-<node>})" >&2
  exit 78
fi
command -v claude >/dev/null 2>&1 \
  || { echo "claude: Claude Code is not installed (fleet provider install claude ${FLEET_NODE:-<node>})" >&2; exit 127; }

cd "$WD"
mkdir -p output logs

field() { jq -r --arg k "$1" '.[$k] // empty | if type == "array" then join(",") else tostring end' "$JOB"; }

prompt="$(jq -r '.prompt // empty' "$JOB")"
[[ -n "$prompt" ]] || { echo "claude: the job has no prompt" >&2; exit 65; }
channel="$(field channel)"
subject="$(field subject)"
language="$(field language)"
max_turns="$(field max_turns)"
max_turns="${max_turns:-${CLAUDE_MAX_TURNS:-}}"
model="$(field model)"
effort="$(field effort)"
budget="$(field max_budget_usd)"
allowed="$(field allowed_tools)"
mode="$(field permission_mode)"
mode="${mode:-${CLAUDE_PERMISSION_MODE:-bypassPermissions}}"

# Very long prompts go through a file: a single command-line argument is
# limited to 128 KB on Linux.
if (( ${#prompt} > 100000 )); then
  printf '%s\n' "$prompt" >JOB_PROMPT.md
  prompt="Your complete instructions are in ./JOB_PROMPT.md. Read that file first, then carry out the job exactly as it describes."
fi

# session_of <transcript>: the id of the session it is from.
session_of() {
  jq -rR 'fromjson? | select(type == "object" and .type == "system" and .subtype == "init") | .session_id // empty' \
    "$1" 2>/dev/null | tail -n1 || true
}

# Go on with the session of an attempt that was stopped, if Claude Code still has it: at a usage
# limit (.resume-session), or in the middle of its work, when the VPS restarted or the process
# died (.claude-running is only there while Claude Code runs).
resume_sid="" sid="" why=""
if [[ -s .resume-session ]]; then
  sid="$(head -c 100 .resume-session)"
  why="the Claude usage limit was reached, and it has now reset"
elif [[ -e .claude-running && -s logs/transcript.jsonl ]]; then
  sid="$(session_of logs/transcript.jsonl)"
  why="this server restarted, or the session's process was lost, in the middle of the work"
fi
sid="$(tr -cd 'A-Za-z0-9_-' <<<"$sid")"
if [[ -n "$sid" && -n "$(find "$HOME/.claude/projects" -name "$sid.jsonl" -print -quit 2>/dev/null)" ]]; then
  resume_sid="$sid"
elif [[ -n "$why" ]]; then
  echo "claude: the interrupted session ${sid:-?} is gone; starting the job again from the beginning"
fi
rm -f .resume-session .claude-running logs/limit.json

# Keep the logs of earlier attempts (a retry, or a session that goes on).
keep_logs() {
  local n=1
  [[ -s logs/transcript.jsonl || -s logs/claude.stderr ]] || return 0
  while [[ -e "logs/transcript.$n.jsonl" ]]; do n=$((n + 1)); done
  touch logs/transcript.jsonl
  mv -f logs/transcript.jsonl "logs/transcript.$n.jsonl"
  if [[ -f logs/claude.stderr ]]; then mv -f logs/claude.stderr "logs/claude.$n.stderr"; fi
}
keep_logs

system_note="You are a Claude session running unattended on fleet node ${FLEET_NODE:-unknown} \
for the channel '${channel:-unspecified}'. Job id: ${FLEET_JOB_ID:-unknown}. Work inside $WD. \
Save every final deliverable (videos, thumbnails, scripts, metadata) in ./output/. Nobody can \
answer questions during the run, so make reasonable decisions and note them. End with a short \
plain-text summary of what you produced and where; it is saved as ./output/SUMMARY.txt, so do \
not create a file with that name yourself. You have $minutes minutes in all, so plan the work to have \
the finished files in ./output/ well before that. A shell command is stopped after \
$(( BASH_DEFAULT_TIMEOUT_MS / 60000 )) minutes unless you give it a longer timeout: give a long render one, and wait \
until it is done before you end."
# A question (`fleet ask` on the home machine) is not a video to make: Claude answers it, and its
# last message, kept as output/SUMMARY.txt, is the answer the owner reads.
kind="$(field kind)"
if [[ "$kind" == "question" ]]; then
  system_note="You are a Claude session running unattended on fleet node ${FLEET_NODE:-unknown}, \
which makes the videos of the channel '${channel:-unspecified}'. Job id: ${FLEET_JOB_ID:-unknown}. This job is a \
question from the owner, not a video to make: answer it, and make no video, thumbnail or other deliverable unless \
the question asks for one in so many words. You may look at this machine and at its files to answer; change \
nothing outside $WD, and leave the other jobs' folders as they are. Nobody can answer questions during the run. \
Your last message is the answer the owner reads: plain text, the answer first, short unless the question needs \
more. It is saved as ./output/SUMMARY.txt, so do not create a file with that name yourself. You have $minutes \
minutes in all."
fi
if [[ -n "$subject" && "$kind" != "question" ]]; then
  system_note+=" The owner chose what this channel's videos are about: $subject. The job says what this video \
is; whatever it leaves open, choose within that subject."
fi
if [[ -n "$language" && "$kind" != "question" ]]; then
  system_note+=" This channel's videos are in this language: $language. That goes for what is said, the words on \
screen and on the thumbnail, the title, the description and the tags, even when the job itself is written in another \
language, unless it asks for another one in so many words."
fi
# The lab's standing orders for this channel (.claude/rules/lab-<name>.md, which Claude Code loads by itself).
if [[ "$kind" != "question" ]] && compgen -G ".claude/rules/lab-*.md" >/dev/null; then
  system_note+=" The files .claude/rules/lab-*.md are the owner's standing orders for every video: follow each one \
from the first plan on, and check the finished video and thumbnail against each one before you end."
fi

# skill_off <name>: the job's settings turn this skill off. The lab on the home
# machine does that with skillOverrides in .claude/settings.local.json, which
# Claude Code reads before .claude/settings.json.
skill_off() {
  local f v
  for f in .claude/settings.local.json .claude/settings.json; do
    [[ -f "$f" ]] || continue
    v="$(jq -r --arg n "$1" '(.skillOverrides? // {}) | if type == "object" then .[$n] // empty else empty end' \
           "$f" 2>/dev/null || true)"
    if [[ -n "$v" ]]; then
      [[ "$v" == "off" ]] && return 0
      return 1
    fi
  done
  return 1
}

# Name the fleet's skills that this VPS has (vps/skills/skills.json, `fleet skills install`),
# leaving out the ones this job turns off.
SKILLS_LIST="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/skills/skills.json"
skills=""
if [[ -f "$SKILLS_LIST" ]]; then
  while IFS=$'\t' read -r sname sabout; do
    if [[ -f "$HOME/.claude/skills/$sname/.fleet-skill.json" ]] && ! skill_off "$sname"; then
      skills+="${skills:+; }$sname (${sabout:-see its SKILL.md})"
    fi
  done < <(jq -r '.skills[]? | [.name, (.about // "")] | @tsv' "$SKILLS_LIST" 2>/dev/null || true)
fi
if [[ -n "$skills" ]]; then
  system_note+=" Claude Code skills on this VPS, for every job: $skills. Use them when the job needs what they do, and \
write their files inside $WD."
fi

# A new session for a job that had already started finds what the earlier attempt left.
if compgen -G "logs/transcript.*.jsonl" >/dev/null; then started=1; else started=0; fi
again=$'\n\n'"This job was started before and stopped part way. What that attempt made is still in this folder, \
and some of it may be in ./output/: look at it first, keep what is good, and go on from there."

args=(--output-format stream-json --verbose
      --append-system-prompt "$system_note"
      --permission-mode "$mode")
[[ -n "$max_turns" ]] && args+=(--max-turns "$max_turns")
[[ -n "$model" ]] && args+=(--model "$model")
[[ -n "$effort" ]] && args+=(--effort "$effort")
[[ -n "$budget" ]] && args+=(--max-budget-usd "$budget")
[[ -n "$allowed" ]] && args+=(--allowedTools "$allowed")

auth="subscription token"
[[ -n "${ANTHROPIC_API_KEY:-}" ]] && auth="API key"
echo "claude: $(claude --version 2>/dev/null | head -n1) | $auth | mode $mode${model:+ | model $model}${effort:+ | effort $effort}${max_turns:+ | max turns $max_turns}${budget:+ | budget \$$budget}${resume_sid:+ | resuming session $resume_sid}"

code=0
# run_claude <prompt> [--resume <session>]: one Claude Code run; its exit code goes in $code.
run_claude() {
  code=0
  : >.claude-running
  claude -p "$@" "${args[@]}" </dev/null >logs/transcript.jsonl 2>logs/claude.stderr || code=$?
  (( code > 128 )) || rm -f .claude-running   # above 128, a signal killed it: a restart, for example
}

# Claude Code stops before it goes on with a session when it cannot load it, or when it was made
# with another sign-in than this VPS has now (its credentials changed meanwhile). Nothing ran then.
resume_refused() {
  (( code != 0 )) || return 1
  if jq -eR 'fromjson? | select(type == "object" and .type == "assistant")' logs/transcript.jsonl >/dev/null 2>&1; then
    return 1
  fi
  grep -qE "This session was started with|No conversation found|Failed to resume|no longer on disk" \
    logs/claude.stderr logs/transcript.jsonl 2>/dev/null
}

if [[ -n "$resume_sid" ]]; then
  run_claude "Your session stopped because $why. \
Continue the same job from where you stopped: check ./output/ and the work you already did, finish \
what is missing, and end with the summary as before." --resume "$resume_sid"
  if resume_refused; then
    echo "claude: Claude Code did not go on with session $resume_sid ($(grep -hoE -m1 "This session was started with[^.]*|No conversation found[^.]*|Failed to resume[^.]*|[^.]*no longer on disk" logs/claude.stderr logs/transcript.jsonl | head -n1 | cut -c1-200)); starting the job again from the beginning"
    keep_logs
    run_claude "$prompt$again"
  fi
elif (( started )); then
  run_claude "$prompt$again"
else
  run_claude "$prompt"
fi

# Remember the session, so a usage limit can resume it later.
sid="$(session_of logs/transcript.jsonl)"
[[ -n "$sid" ]] && printf '%s\n' "$sid" >.claude-session

# The last stream-json event of type "result" carries the outcome, cost and summary.
jq -cR 'fromjson? | select(type == "object" and .type == "result")' logs/transcript.jsonl 2>/dev/null \
  | tail -n1 >result.json.tmp || true
if [[ -s result.json.tmp ]]; then
  mv -f result.json.tmp result.json
else
  rm -f result.json.tmp
  jq -n --argjson c "$code" \
    '{type:"result", is_error:true, result:"Claude Code produced no result event; see logs/claude.stderr", exit_code:$c}' >result.json
fi
# The summary is Claude's last answer. When work it left in the background ended after an answer,
# Claude answered again, often in one line like "the render is done": then the longest answer
# comes first, and the others after it.
jq -cR 'fromjson? | select(type == "object" and .type == "result")' logs/transcript.jsonl 2>/dev/null \
  | jq -rs --slurpfile last result.json '
      if (length < 2) or ($last[0].is_error == true) then ($last[0].result // "")
      else map(.result // "" | tostring | gsub("^\\s+|\\s+$"; "")) | map(select(. != ""))
        | reduce .[] as $x ([]; if any(.[]; . == $x) then . else . + [$x] end)
        | (max_by(length) // "") as $best | [$best] + (. - [$best]) | join("\n\n")
      end' >output/SUMMARY.txt 2>/dev/null \
  || jq -r '.result // ""' result.json >output/SUMMARY.txt

# Did the account hit a usage limit? Claude Code reports it as a rejected
# rate_limit_event (with the reset time), an assistant message with
# error "rate_limit", and a result with api_error "usage_limit_reached".
# Older versions printed "Claude AI usage limit reached|<epoch>", and some
# versions only write the message into the session transcript.
failed=0
if [[ "$code" -ne 0 || "$(jq -r '.is_error // false' result.json)" == "true" ]]; then failed=1; fi
if [[ $failed -eq 1 ]]; then
  limit="$(jq -nR '
    reduce (inputs | fromjson? | select(type == "object")) as $e
      ({limited: false, resets_at: null, kind: null, message: null};
       if $e.type == "rate_limit_event" then
         ($e.rate_limit_info // {}) as $i
         | if $i.status == "rejected" and (($i.isUsingOverage // false) | not)
           then .limited = true | .resets_at = ($i.resetsAt // .resets_at) | .kind = ($i.rateLimitType // .kind)
           else . end
       elif $e.type == "system" and $e.subtype == "api_retry" and ($e.usage_limit | type) == "object" then
         .resets_at = ($e.usage_limit.resets_at // .resets_at) | .kind = ($e.usage_limit.rate_limit_type // .kind)
       elif $e.type == "result" and ($e.api_error // "") == "usage_limit_reached" then
         .limited = true | .message = ($e.result // .message)
       elif $e.type == "assistant" and ($e.error // "") == "rate_limit" then
         .limited = true
       else . end)' logs/transcript.jsonl 2>/dev/null || echo '{}')"
  text="$(jq -r '.result // ""' result.json; tail -n 20 logs/claude.stderr 2>/dev/null || true)"
  if [[ -n "$sid" ]]; then
    session_file="$(find "$HOME/.claude/projects" -name "$sid.jsonl" -print -quit 2>/dev/null || true)"
    if [[ -n "$session_file" ]]; then
      text+=$'\n'"$(tail -n 30 "$session_file" | jq -rR 'fromjson? | select(type == "object" and .isApiErrorMessage == true)
                     | .message.content[]? | .text? // empty' 2>/dev/null || true)"
    fi
  fi
  if [[ "$(jq -r '.limited // false' <<<"$limit")" != "true" ]] \
     && grep -qiE "you.{1,3}ve hit your [a-z0-9 -]*limit|usage limit reached" <<<"$text"; then
    limit="$(jq -c '.limited = true' <<<"$limit")"
  fi
  if [[ "$(jq -r '.limited // false' <<<"$limit")" == "true" ]]; then
    if [[ -z "$(jq -r '.resets_at // empty' <<<"$limit")" ]]; then
      old_epoch="$(grep -oiE 'usage limit reached[|][0-9]{9,13}' <<<"$text" | head -n1 | cut -d'|' -f2 || true)"
      [[ -n "$old_epoch" ]] && limit="$(jq -c --argjson r "$old_epoch" '.resets_at = $r' <<<"$limit")"
    fi
    msg="$(jq -r '.message // empty' <<<"$limit")"
    [[ -n "$msg" ]] || msg="$(grep -oiE "you.{1,3}ve hit your [a-z0-9 -]*limit[^\"]*|[a-z ]*usage limit reached" <<<"$text" | head -n1 || true)"
    jq -n --argjson l "$limit" --arg m "${msg:-Claude usage limit reached}" \
      '{provider: "claude", kind: ($l.kind // "unknown"),
        resets_at: (($l.resets_at // null) | if type == "number" and . > 100000000000 then (. / 1000 | floor) else . end),
        message: $m}' >logs/limit.json
    [[ -n "$sid" ]] && printf '%s\n' "$sid" >.resume-session
    echo "claude: usage limit reached ($(jq -r '.message' logs/limit.json)); the job goes back in the queue" >&2
    exit 75
  fi
fi

if [[ "$code" -ne 0 ]]; then
  echo "claude: Claude Code exited with code $code" >&2
  tail -n 20 logs/claude.stderr >&2 || true
  exit "$code"
fi
if [[ "$(jq -r '.is_error // false' result.json)" == "true" ]]; then
  echo "claude: the session ended with an error: $(jq -r '.subtype // .result // "unknown"' result.json | head -c 300)" >&2
  exit 1
fi
echo "claude: finished in $(jq -r '((.duration_ms // 0) / 1000) | floor' result.json)s," \
     "$(jq -r '.num_turns // "?"' result.json) turns, about \$$(jq -r '.total_cost_usd // 0 | . * 100 | round / 100' result.json) of usage"
