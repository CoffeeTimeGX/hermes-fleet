#!/usr/bin/env bash
# End-to-end test of the fleet CLI, the VPS worker and the Claude adapter on one
# machine. Three fake VPSs are folders, SSH is replaced by the CLI's local
# transport and Claude Code by tests/lib/claude-stub. No network, no root, no
# real accounts. Needs: bash, jq, python3, tar, flock, setsid, timeout, pkill.
# `pass` never fails and `fail` always exits, so "A && pass || fail" is safe here.
# shellcheck disable=SC2015
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
T="$(mktemp -d)"
WORKER_PIDS=()
cleanup() {
  set +e   # a worker that is already gone must not stop the cleanup half way
  local p
  for p in "${WORKER_PIDS[@]:-}"; do [[ -n "$p" ]] && kill "$p" 2>/dev/null; done
  pkill -f -- "$T/nodes/" 2>/dev/null
  for _ in 1 2 3 4 5 6 7 8 9 10; do pgrep -f -- "$T/nodes/" >/dev/null || break; sleep 1; done
  pkill -KILL -f -- "$T/nodes/" 2>/dev/null
  wait 2>/dev/null
  rm -rf "$T"
}
trap cleanup EXIT

PASSES=0
pass() { PASSES=$((PASSES + 1)); printf '\033[32mPASS\033[0m %s\n' "$*"; }
fail() { printf '\033[31mFAIL\033[0m %s\n' "$*"; exit 1; }
check() { local what="$1"; shift; if "$@" >/dev/null 2>&1; then pass "$what"; else fail "$what"; fi; }
wait_for() { local n="$1"; shift; for _ in $(seq 1 "$n"); do "$@" >/dev/null 2>&1 && return 0; sleep 1; done; return 1; }
# has PATTERN CMD...: run CMD (whatever its exit code) and grep its stdout and stderr.
# Capturing first avoids pipefail and SIGPIPE surprises from "CMD | grep -q".
has() { local pat="$1" out; shift; out="$("$@" 2>&1 || true)"; grep -q -- "$pat" <<<"$out"; }

# FLEET_SKILLS_ALLOW_ROOT: the VPS skills check answers as it does for the fleet user, also when
# this test runs as root (it only reads here: nothing installs a skill).
export HOME="$T/home" FLEET_IGNORE_ENV_FILES=1 FLEET_STATE_DIR="$T/state" LIMIT_MARGIN_SECONDS=1 FLEET_SKILLS_ALLOW_ROOT=1
mkdir -p "$HOME" "$T/bin" "$T/secrets"/{vps1,vps2,vps3} "$T/jobs"
# As if `fleet skills install` had put the listed lumina-sfx skill on the nodes: the same marker,
# with the tag and commit of vps/skills/skills.json, so the skills check finds it installed.
mkdir -p "$HOME/.claude/skills/lumina-sfx"
jq '.skills[] | select(.name == "lumina-sfx") | {name, repo, tag, commit, installed_at: "2026-01-01T00:00:00Z",
  by: "hermes-fleet vps/skills/install.sh"}' "$REPO/vps/skills/skills.json" >"$HOME/.claude/skills/lumina-sfx/.fleet-skill.json"
[[ "$(jq -r .commit "$HOME/.claude/skills/lumina-sfx/.fleet-skill.json")" =~ ^[0-9a-f]{40}$ ]] || fail "lumina-sfx is not in skills.json"
install -m 755 "$REPO/tests/lib/claude-stub" "$T/bin/claude"
export PATH="$T/bin:$PATH"

cat >"$T/fleet.ini" <<EOF
[defaults]
transport = local
remote_root = $T/nodes/{node}
results_dir = $T/results
secrets_dir = $T/secrets
ssh_key = $T/no-key
[vps1]
host = vps1
[vps2]
host = vps2
[vps3]
host = vps3
EOF
export FLEET_CONFIG="$T/fleet.ini"
F() { python3 "$REPO/home/bin/fleet" --config "$T/fleet.ini" "$@"; }
J() { F jobs --json | jq -e "$@"; }   # J '<jq filter over all jobs>'
S() { F studio --json | jq -e "$@"; }  # S '<jq filter over one look of fleet studio>'
state_of() { F jobs --json | jq -r --arg id "$1" '.[] | select(.id == $id) | .state'; }
start_worker() {
  local n="$1"; shift
  env FLEET_ROOT="$T/nodes/$n" FLEET_NODE="$n" POLL_SECONDS=1 "$@" "$T/nodes/$n/app/worker/fleet-worker" loop &
  WORKER_PIDS+=("$!")
}

echo "== inventory, code and credentials"
check "list shows the inventory" bash -c "python3 '$REPO/home/bin/fleet' --config '$T/fleet.ini' list | grep -q vps3"
[[ "$(F sync | grep -c 'synced worker 1.20.0')" == 3 ]] && pass "sync installs the worker on all 3 nodes" || fail "sync"
for n in vps1 vps2 vps3; do printf 'ANTHROPIC_API_KEY=sk-test\n# CLAUDE_CODE_OAUTH_TOKEN=\n' >"$T/secrets/$n/claude.env"; done
chmod 600 "$T"/secrets/*/claude.env
chmod 644 "$T/secrets/vps1/claude.env"
if F secrets push claude vps1 >/dev/null 2>&1; then fail "pushed a world-readable secrets file"; fi
pass "secrets push refuses a world-readable secrets file"
chmod 600 "$T/secrets/vps1/claude.env"
[[ "$(F secrets push claude all | grep -c 'pushed ANTHROPIC_API_KEY')" == 3 ]] && pass "secrets push (only filled-in values)" || fail "secrets push"
[[ "$(stat -c %a "$HOME/.config/fleet/providers/claude.env")" == 600 ]] && pass "pushed credentials are private (600)" || fail "permissions"
check "push time is recorded for the token-age check" test -s "$HOME/.config/fleet/providers/.claude.pushed"

echo "== workers"
start_worker vps1 MAX_PARALLEL=2
start_worker vps2
start_worker vps3 MIN_FREE_GB=999999
check "workers write heartbeats" wait_for 10 test -s "$T/nodes/vps3/.heartbeat"
# Look without a pause while the loop writes a few: an empty one reads as a stopped worker.
empty=0 end=$((SECONDS + 4))
while (( SECONDS < end )); do [[ -s "$T/nodes/vps3/.heartbeat" ]] || empty=$((empty + 1)); done
check "a heartbeat is never empty, not even while it is written" test "$empty" == 0
F status >"$T/status.txt"
check "status shows claude ok" grep -Eq '^vps1 +unknown .*claude:ok' "$T/status.txt"
check "status --json flags vps3 as low on disk" bash -c \
  "python3 '$REPO/home/bin/fleet' --config '$T/fleet.ini' status --json | jq -e '.[] | select(.node==\"vps3\") | .low_disk'"
check "health reports the low disk" bash -c "python3 '$REPO/home/bin/fleet' --config '$T/fleet.ini' health | grep -q 'vps3: low disk'"

echo "== dispatch"
id1="$(F dispatch --prompt "episode one" --channel "Space Facts" --to vps1 --json | jq -r '.[0].id')"
[[ "$id1" =~ ^[0-9]{8}-[0-9]{6}-space-facts-[a-z0-9]{5}$ ]] && pass "job ids are readable ($id1)" || fail "job id $id1"
out="$(F dispatch --prompt "episode two" --channel History)"
[[ "$out" =~ on\ vps[12]\  ]] && pass "auto dispatch avoids the low-disk node" || fail "auto dispatch: $out"
id2="$(awk '{print $2}' <<<"$out")"
fail_id="$(F dispatch --prompt "please FAIL" --channel History --to vps2 --json | jq -r '.[0].id')"
slow_id="$(F dispatch --prompt "long SLEEP" --channel Slow --to vps1 --json | jq -r '.[0].id')"
mkdir -p "$T/nodes/vps2/app/templates/demo"
echo "channel style rules" >"$T/nodes/vps2/app/templates/demo/CLAUDE.md"
cat >"$T/jobs/files.json" <<'EOF'
{"channel": "Demo", "title": "files test", "template": "demo", "prompt": "LIST the workspace",
 "effort": "high", "max_turns": 42, "max_budget_usd": 2.5,
 "files": [{"path": "brief/notes.md", "content": "hello"},
           {"path": "img/pixel.bin", "content": "aGk=", "encoding": "base64"}]}
EOF
files_id="$(F dispatch "$T/jobs/files.json" --to vps2 --json | jq -r '.[0].id')"
before="$(find "$T/nodes" -path '*/jobs/*' -name '*.json' | wc -l)"
F dispatch --prompt "x" --channel y --dry-run | jq -e -s '.[0].node and .[0].id' >/dev/null && pass "dry run prints the job" || fail "dry run"
[[ "$(find "$T/nodes" -path '*/jobs/*' -name '*.json' | wc -l)" == "$before" ]] && pass "dry run queues nothing" || fail "dry run queued"
echo '{"prompt": "x", "files": [{"path": "../evil", "content": "x"}]}' >"$T/jobs/bad1.json"
has "unsafe" F dispatch "$T/jobs/bad1.json" && pass "dispatch refuses unsafe file paths" || fail "unsafe path accepted"
echo '{"prompt": "x", "effort": "turbo"}' >"$T/jobs/bad2.json"
has '"effort" must be one of' F dispatch "$T/jobs/bad2.json" && pass "dispatch validates effort" || fail "effort"
echo "{\"id\": \"$id1\", \"prompt\": \"again\"}" >"$T/jobs/dup.json"
if F dispatch "$T/jobs/dup.json" --to vps1 >/dev/null 2>&1; then fail "duplicate id accepted"; fi
pass "duplicate job ids are refused"
cat >"$T/nodes/vps1/jobs/inbox/sneaky.json" <<'EOF'
{"prompt": "x", "files": [{"path": "../../outside.txt", "content": "pwned"}]}
EOF

echo "== results"
wait_for 60 J --arg a "$id1" --arg b "$id2" --arg c "$fail_id" --arg d "$files_id" \
  '[.[] | select((.id == $a or .id == $b or .id == $c or .id == $d or .id == "sneaky") and (.state == "done" or .state == "failed"))] | length == 5' \
  || { F jobs; fail "jobs did not finish"; }
pass "5 jobs finished"
check "a failing session is filed as failed" J --arg id "$fail_id" '.[] | select(.id == $id) | .state == "failed" and (.reason | test("exited 1"))'
check "a job with an unsafe path is rejected on the VPS too" J '.[] | select(.id == "sneaky") | .state == "failed" and (.reason | test("bad job"))'
check "nothing was written outside the workspace" test ! -e "$T/nodes/vps1/outside.txt"
out="$(F pull)"
grep -q "Pulled 5 finished job(s)" <<<"$out" && pass "pull downloads all finished jobs" || { echo "$out"; fail "pull"; }
grep -q "\[FAILED\] vps2/$fail_id" <<<"$out" && pass "pull reports failures" || fail "pull failure line"
check "outputs land in results_dir" test -s "$T/results/vps1/$id1/output/video.txt"
check "the session summary is saved" grep -q "Rendered 1 video for: episode one" "$T/results/vps1/$id1/output/SUMMARY.txt"
check "result.json comes from the stream (non-JSON lines skipped)" jq -e '.num_turns == 3' "$T/results/vps1/$id1/result.json"
check "template files reach the workspace" grep -qx './CLAUDE.md' "$T/results/vps2/$files_id/output/files.txt"
check "job files reach the workspace" grep -qx './brief/notes.md' "$T/results/vps2/$files_id/output/files.txt"
check "base64 job files are decoded" bash -c "[[ \$(cat '$T/nodes/vps2/work/$files_id/img/pixel.bin') == hi ]]"
args="$T/results/vps2/$files_id/logs/stub-args.txt"
check "job options reach Claude Code (effort, max turns, budget, mode)" bash -c \
  "grep -qx high '$args' && grep -qx 42 '$args' && grep -qx 2.5 '$args' && grep -qx bypassPermissions '$args'"
check "the session is told which skills its VPS has" grep -q "skills on this VPS, for every job: lumina-sfx (sound effects" "$args"
check "the job temp folder is cleaned up" test ! -e "$T/nodes/vps2/work/$files_id/.tmp"
check "pull writes an index" bash -c "[[ \$(wc -l <'$T/results/index.jsonl') -ge 5 ]]"
[[ -z "$(F pull --quiet)" ]] && pass "a second pull is silent" || fail "second pull not silent"
check "jobs are marked as pulled" J --arg id "$id1" '.[] | select(.id == $id) | .pulled'
check "logs shows the provider log" bash -c "python3 '$REPO/home/bin/fleet' --config '$T/fleet.ini' logs vps1 '$id1' | grep -q 'claude: finished'"

echo "== the lab"
mkdir -p "$T/channels"
echo '{"channel": "Lab Demo"}' >"$T/channels/lab-demo.json"
printf -- '---\nname: hook-writer\ndescription: Writes the first 3 seconds\n---\n\nOpen with a question.\n' >"$T/hook.md"
has "added the skill hook-writer for Lab Demo" F lab add skill hook-writer --file "$T/hook.md" --channel "Lab Demo" \
  && pass "lab add takes a whole SKILL.md, for one channel" || fail "lab add"
has "tool WebSearch: on except for Lab Demo" F lab off tool WebSearch --channel "lab demo" \
  && pass "lab off switches a tool off for one channel" || fail "lab off tool"
has "VPS skill lumina-sfx: on except for Lab Demo" F lab off vps-skill lumina-sfx --channel "Lab Demo" \
  && pass "lab off switches a VPS skill off for one channel" || fail "lab off vps-skill"
has "harness for Lab Demo: budget .2.50 a video, 42 turns" F lab set --channel "Lab Demo" budget=2.5 turns=42 \
  && pass "lab set changes one channel's harness" || fail "lab set"
has "proposal 1 waits for the owner" F lab propose off tool WebFetch --channel "Lab Demo" --why "the brief has the facts" \
  && [[ "$(F lab kit "Lab Demo")" != *"no WebFetch"* ]] && pass "a proposal changes nothing before the owner answers" \
  || fail "lab propose"
has "approved proposal 1" F lab approve 1 && has "no WebFetch" F lab kit "Lab Demo" \
  && pass "the owner approves it, and the next jobs get it" || fail "lab approve"
lab_id="$(F dispatch --prompt "LIST what the lab gave" --channel "Lab Demo" --to vps2 --json | jq -r '.[0].id')"
other_id="$(F dispatch --prompt "LIST another channel" --channel "Other" --to vps2 --json | jq -r '.[0].id')"
wait_for 30 J --arg a "$lab_id" --arg b "$other_id" '[.[] | select((.id == $a or .id == $b) and .state == "done")] | length == 2' \
  || { F jobs; fail "the lab's jobs did not finish"; }
LW="$T/nodes/vps2/work/$lab_id"
check "the lab's skill reaches the job's workspace" grep -q "Open with a question" "$LW/.claude/skills/hook-writer/SKILL.md"
check "switched-off tools and VPS skills go into the job's settings" jq -e \
  '.permissions.deny == ["WebFetch", "WebSearch"] and .skillOverrides["lumina-sfx"] == "off"' "$LW/.claude/settings.local.json"
check "the lab's harness reaches Claude Code" bash -c "grep -qx 42 '$LW/logs/stub-args.txt' && grep -qx 2.5 '$LW/logs/stub-args.txt'"
check "a VPS skill switched off is not named to the session" bash -c "! grep -q lumina-sfx '$LW/logs/stub-args.txt'"
check "the job keeps a note of what the lab gave" jq -e '.lab.gave | index("tool-off:WebSearch") != null' \
  "$T/nodes/vps2/jobs/done/$lab_id.json"
OW="$T/nodes/vps2/work/$other_id"
check "every channel's jobs get the glasses standing order" grep -q "goggles or a dive mask" "$OW/.claude/rules/lab-glasses.md"
check "and the session is told to follow the standing orders" grep -q "the owner's standing orders for every video" "$OW/logs/stub-args.txt"
[[ "$(cd "$OW/.claude" && find . -type f)" == ./rules/lab-glasses.md ]] \
  && pass "another channel's job gets nothing else from the lab" || fail "the lab gave more: $(find "$OW/.claude" -type f)"

echo "== cancel and retry"
wait_for 20 J --arg id "$slow_id" '.[] | select(.id == $id) | .state == "running"' || fail "slow job never started"
wait_for 10 S --arg id "$slow_id" '.nodes[] | select(.name == "vps1") | .activity[$id].detail == "Render the test video"' \
  && pass "fleet studio shows what a running session does" || fail "studio activity"
S '[.nodes[] | select(.reachable)] | length == 3 and all(.[]; .status.queue and (.jobs | type == "array"))' >/dev/null \
  && pass "fleet studio looks at every VPS" || fail "studio snapshot"
has "SIGTERM" F cancel vps1 "$slow_id" && pass "cancel signals a running job" || fail "cancel"
wait_for 20 J --arg id "$slow_id" '.[] | select(.id == $id) | .state == "failed" and .reason == "cancelled"' \
  && pass "a cancelled job is filed as cancelled" || fail "cancel not recorded"
has "queued $fail_id-r1 on vps2" F retry vps2 "$fail_id" && pass "retry queues a copy" || fail "retry"
wait_for 20 J --arg id "$fail_id-r1" '.[] | select(.id == $id) | .state == "failed"' || fail "retry did not run"
has "queued $fail_id-r2 on vps1" F retry vps2 "$fail_id-r1" --to vps1 && pass "retrying a retry counts up, --to moves it" || fail "retry 2"

echo "== pause and resume"
has "paused" F pause vps2 --reason "maintenance" && pass "pause" || fail "pause"
pid_job="$(F dispatch --prompt "after pause" --channel History --to vps2 --json 2>"$T/warn.txt" | jq -r '.[0].id')"
check "dispatching to a paused node warns" grep -q "vps2: paused" "$T/warn.txt"
sleep 3
[[ "$(state_of "$pid_job")" == "inbox" ]] && pass "a paused node starts nothing" || fail "paused node ran a job"
check "health reports the pause" bash -c "python3 '$REPO/home/bin/fleet' --config '$T/fleet.ini' health | grep -q 'vps2: paused'"
has " on vps1 " F dispatch --prompt "auto while paused" --channel x && pass "auto dispatch avoids the paused node" || fail "auto vs paused"
has "resumed" F resume vps2 && pass "resume" || fail "resume"
wait_for 20 J --arg id "$pid_job" '.[] | select(.id == $id) | .state == "done"' && pass "queued work starts after resume" || fail "after resume"

echo "== usage limits (subscription accounts)"
lim_id="$(F dispatch --prompt "LIMIT30 long job" --channel Limits --to vps2 --json | jq -r '.[0].id')"
check "a usage limit puts the node on hold" wait_for 20 test -s "$T/nodes/vps2/.limit"
check "the job goes back in the queue" J --arg id "$lim_id" \
  '.[] | select(.id == $id) | .state == "inbox" and .limit_waits == 1 and (.reason | test("usage limit"))'
check "status --json shows the hold and its reset time" bash -c \
  "python3 '$REPO/home/bin/fleet' --config '$T/fleet.ini' status --json | jq -e '.[] | select(.node==\"vps2\") | .limit.kind == \"five_hour\" and .limit.until > now'"
has "LIMIT until" F status && pass "status shows the hold" || fail "status hold"
has " on vps1 " F dispatch --prompt "auto while limited" --channel x && pass "auto dispatch avoids a node at its usage limit" || fail "auto vs limit"
if has "usage limit" F health; then fail "a 5-hour limit was reported as a health problem"; fi
pass "a routine 5-hour limit is not a health problem"
now_s="$(date +%s)"
jq -n --argjson s "$now_s" --argjson u "$((now_s + 5 * 86400))" \
  '{provider:"claude", kind:"seven_day", message:"You have hit your weekly limit", since:$s, until:$u, until_iso:"x", job:"x"}' \
  >"$T/nodes/vps1/.limit"
has "vps1: claude usage limit reached (You have hit your weekly limit)" F health \
  && pass "health reports a weekly limit" || fail "weekly limit in health"
out="$(F dispatch --prompt "everyone is limited" --channel x 2>&1)"
grep -q " on vps2 " <<<"$out" && grep -q "at its usage limit" <<<"$out" \
  && pass "with every account limited, dispatch queues where the limit ends first" || fail "all limited: $out"
has "usage-limit hold ended early" F resume vps1,vps2 && pass "resume ends a usage-limit hold early" || fail "resume limit"
wait_for 30 J --arg id "$lim_id" '.[] | select(.id == $id) | .state == "done"' \
  && pass "the job resumes its Claude session and finishes" || fail "limited job did not finish"
check "the session was resumed, not restarted" grep -qx -- --resume "$T/nodes/vps2/work/$lim_id/logs/stub-args.txt"
check "the first attempt's transcript is kept" test -s "$T/nodes/vps2/work/$lim_id/logs/transcript.1.jsonl"
check "a usage limit does not use up a retry" J --arg id "$lim_id" '.[] | select(.id == $id) | .attempts == 1 and .limit_waits == 1'
lim2="$(F dispatch --prompt "LIMIT2 short job" --channel Limits --to vps2 --json | jq -r '.[0].id')"
wait_for 30 J --arg id "$lim2" '.[] | select(.id == $id) | .state == "done" and .limit_waits == 1' \
  && pass "the hold ends by itself when the limit resets" || fail "limit expiry"
check "no hold is left behind" test ! -e "$T/nodes/vps2/.limit"
check "a limit that is far away ends the session at once, instead of a sleep until the job times out" \
  grep -qx "CLAUDE_CODE_RETRY_WATCHDOG_MAX_USAGE_LIMIT_WAIT_MS=900000" "$T/nodes/vps2/work/$lim2/logs/stub-env.txt"
touch "$HOME/.claude/other-sign-in"
lim3="$(F dispatch --prompt "LIMIT2 new key" --channel Limits --to vps2 --json | jq -r '.[0].id')"
wait_for 30 J --arg id "$lim3" '.[] | select(.id == $id) | .state == "done" and .limit_waits == 1' \
  && ! grep -qx -- --resume "$T/nodes/vps2/work/$lim3/logs/stub-args.txt" \
  && grep -q "an earlier attempt\|started before" "$T/nodes/vps2/work/$lim3/logs/stub-args.txt" \
  && pass "after a change of credentials, the job starts again in the same folder" || fail "resume with another sign-in"
rm -f "$HOME/.claude/other-sign-in"

echo "== one channel per VPS, and handover"
cat >"$T/fleet-ch.ini" <<EOF
[defaults]
transport = local
remote_root = $T/nodes/{node}
results_dir = $T/results
secrets_dir = $T/secrets
ssh_key = $T/no-key
[vps1]
host = vps1
channels = Space Facts
[vps2]
host = vps2
channels = History, all
[vps3]
host = vps3
channels =
EOF
FC() { python3 "$REPO/home/bin/fleet" --config "$T/fleet-ch.ini" "$@"; }
W1="$T/nodes/vps1" W2="$T/nodes/vps2"
has " on vps1 " FC dispatch --prompt "own channel" --channel "space facts" \
  && pass "a channel's job goes to its own VPS (names match loosely)" || fail "channel dispatch"
has " on vps2 " FC dispatch --prompt "shared" --channel Cooking \
  && pass "a channel without a VPS of its own goes to one with channels = all" || fail "channels = all"
F pause vps1 >/dev/null
sf_id="$(FC dispatch --prompt "waits for its VPS" --channel "Space Facts" --json 2>"$T/warn.txt" | jq -r '.[0].id')"
check "a channel's job is queued on its own VPS even when it is paused" grep -q "vps1: paused" "$T/warn.txt"
[[ "$(state_of "$sf_id")" == "inbox" ]] && pass "and nothing moves it to another VPS" || fail "the job moved by itself"
mkdir -p "$W1/work/half1/output"
echo "half a video" >"$W1/work/half1/output/part.txt"
echo '{"id": "half1", "state": "waiting", "attempts": 0, "limit_waits": 1}' >"$W1/work/half1/status.json"
echo '{"prompt": "half done", "channel": "Space Facts"}' >"$W1/jobs/inbox/half1.json"
out="$(FC handover vps1 vps2 --dry-run)"
grep -q "would move $sf_id" <<<"$out" && grep -q "would move half1" <<<"$out" && [[ -f "$W1/jobs/inbox/half1.json" ]] \
  && pass "handover --dry-run lists the queued jobs and moves nothing" || fail "dry run: $out"
out="$(FC handover vps1 vps2 2>&1)"
grep -q "moved $sf_id (channel Space Facts) from vps1 to vps2" <<<"$out" && pass "handover moves the queued jobs" || fail "handover: $out"
grep -q "it had started on vps1, so it starts over on vps2" <<<"$out" && pass "handover says when a job starts over" || fail "$out"
grep -q "note: only these jobs moved" <<<"$out" && pass "handover says the channel keeps its VPS" || fail "$out"
wait_for 30 J --arg id "$sf_id" '.[] | select(.id == $id) | .node == "vps2" and .state == "done"' \
  && pass "a handed-over job runs on the new VPS" || fail "handed-over job"
check "nothing of it is left on the old VPS" bash -c "! ls '$W1'/jobs/*/'$sf_id'.json"
check "the job says where it came from" jq -e '.handed_over_from == "vps1" and .node == "vps2"' "$W2/jobs/done/$sf_id.json"
check "a job that had started is filed as moved on the old VPS" \
  J '.[] | select(.id == "half1" and .node == "vps1") | .state == "moved" and (.reason | test("handed over to vps2"))'
wait_for 30 J '.[] | select(.id == "half1" and .node == "vps2") | .state == "done"' \
  && pass "and it starts over on the new one" || fail "half1 on vps2"
out="$(F pull)"
grep -q "\[MOVED\] vps1/half1" <<<"$out" && [[ -s "$T/results/vps1/half1/output/part.txt" ]] \
  && pass "pull brings home what a job made before it moved" || fail "pull after handover: $out"
bh="$(F dispatch --prompt "broken handover" --channel "Space Facts" --to vps1 --json 2>/dev/null | jq -r '.[0].id')"
env FLEET_ROOT="$W1" FLEET_NODE=vps1 "$W1/app/worker/fleet-worker" release "$bh" vps2 >"$T/bh.json"
check "a handover that stopped halfway shows in fleet jobs" \
  J --arg id "$bh" '.[] | select(.id == $id) | .state == "outgoing" and .reason == "being handed over to vps2"'
touch -d '-11 minutes' "$W1/jobs/outgoing/$bh.json"
has "1 job(s) stopped halfway through a handover" F health && pass "health reports it" || fail "stuck handover in health"
has "halfway through a handover to vps2" FC handover vps1 vps3 "$bh" \
  && pass "meanwhile it cannot be handed to a third VPS" || fail "third VPS"
jq -c '. + {node: "vps2", handed_over_from: "vps1", handed_over_at: .handover.at} | del(.handover)' "$T/bh.json" \
  >"$W2/jobs/inbox/$bh.json"
has "moved $bh" FC handover vps1 vps2 "$bh" && pass "running the same handover again finishes it" || fail "finish handover"
[[ "$(find "$T/nodes" -path '*/jobs/*' -name "$bh.json" | wc -l)" == 1 ]] && pass "without a second copy" || fail "two copies"
F pause vps2 >/dev/null
dup="$(F dispatch --prompt "name clash" --channel History --to vps2 --json 2>/dev/null | jq -r '.[0].id')"
mkdir -p "$W1/work/$dup" && echo '{"prompt": "an older job with the same id"}' >"$W1/jobs/done/$dup.json"
has "as $dup-h1" FC handover vps2 vps1 "$dup" && pass "a job whose id is taken on the new VPS gets a new one" || fail "rename"
check "the renamed job waits there" J --arg id "$dup-h1" '.[] | select(.id == $id) | .node == "vps1" and .state == "inbox"'
F resume vps1,vps2 >/dev/null
wait_for 30 J --arg id "$dup-h1" '.[] | select(.id == $id) | .state == "done"' && pass "and runs once resumed" || fail "renamed job"

echo "== relay: a VPS's work goes on elsewhere from its next video, always through this computer"
# shellcheck disable=SC2016  # ${BRAVE_API_KEY} is the lab's own placeholder, filled in on the VPS
FC lab add mcp brave --command npx "--args=-y @brave/brave-search-mcp-server" --env 'BRAVE_API_KEY=${BRAVE_API_KEY}' \
  --channel "Space Facts" >/dev/null || fail "lab add mcp"
printf 'ANTHROPIC_API_KEY=sk-test\nBRAVE_API_KEY=bk-from-vps1\n' >"$T/secrets/vps1/claude.env"
F pause vps1 >/dev/null
r1="$(FC dispatch --prompt "KEYS relayed one" --channel "Space Facts" --json 2>/dev/null | jq -r '.[0].id')" || fail "dispatch r1"
out="$(FC relay vps1 to vps2 --dry-run 2>&1)" || fail "relay --dry-run found a problem: $out"
grep -q "moves: $r1 .*from vps1 to vps2" <<<"$out" && [[ -f "$W1/jobs/inbox/$r1.json" && ! -e "$W2/relay/space-facts" ]] \
  && pass "relay --dry-run says what would move, and changes nothing" || fail "relay dry run: $out"
out="$(FC relay vps1 to vps2 --why "vps1 is paused for maintenance" 2>&1)" || fail "relay did not start: $out"
grep -q "Space Facts is relayed: its new videos go to vps2 instead of vps1" <<<"$out" \
  && grep -q "moved $r1 (channel Space Facts) from vps1 to vps2" <<<"$out" \
  && pass "relay moves the videos that had not started, through this computer" || fail "relay: $out"
check "the key the channel's MCP server names went to the relay's own folder, private" bash -c \
  "[[ \$(stat -c %a '$W2/relay/space-facts/keys.env') == 600 ]] && grep -q '^BRAVE_API_KEY=' '$W2/relay/space-facts/keys.env' \
   && ! grep -q BRAVE '$HOME/.config/fleet/providers/claude.env'"
own="$(FC dispatch --prompt "KEYS own History" --channel History --json 2>/dev/null | jq -r '.[0].id')" || fail "dispatch own"
out="$(FC dispatch --prompt "KEYS relayed two" --channel "space facts" 2>&1)" || fail "relay dispatch: $out"
grep -q " on vps2 .*relayed from vps1" <<<"$out" && pass "the channel's new videos go to the relay's VPS" || fail "relay dispatch: $out"
r2="$(awk '/^queued/{print $2}' <<<"$out")"
wait_for 30 J --arg a "$r1" --arg b "$r2" --arg c "$own" \
  '[.[] | select((.id == $a or .id == $b or .id == $c) and .node == "vps2" and .state == "done")] | length == 3' \
  || { F jobs; fail "the relayed videos did not finish on vps2"; }
pass "the relayed videos are made on vps2"
check "a relayed video works in the relay's own folder" bash -c "[[ -L '$W2/work/$r1' && -d '$W2/relay/space-facts/$r1/output' ]]"
check "with the key it brought, on vps2's own Claude account" bash -c \
  "grep -qx 'BRAVE_API_KEY=bk-from-vps1' '$W2/work/$r1/output/keys.txt' && grep -qx 'ANTHROPIC_API_KEY=sk-test' '$W2/work/$r1/output/keys.txt'"
check "vps2's own videos do not get the relay's key" bash -c "[[ ! -L '$W2/work/$own' ]] && grep -qx 'BRAVE_API_KEY=unset' '$W2/work/$own/output/keys.txt'"
check "the job says where its work came from" J --arg id "$r2" '.[] | select(.id == $id) | .relay == "space-facts" and .relay_from == "vps1"'
has "Space Facts: vps1 -> vps2" FC relay && pass "fleet relay shows the relay" || fail "relay show"
F pause vps2 >/dev/null
r3="$(FC dispatch --prompt "goes back home" --channel "Space Facts" --json 2>/dev/null | jq -r '.[0].id')" || fail "dispatch r3"
F resume vps1 >/dev/null
out="$(FC relay end vps1 2>&1)" || fail "relay end: $out"
grep -q "Space Facts: its new videos go to vps1 again" <<<"$out" && grep -q "moved $r3 (channel Space Facts) from vps2 to vps1" <<<"$out" \
  && pass "relay end sends the channel home, with the videos it had not started" || fail "relay end: $out"
check "the relay's keys are gone from vps2" test ! -e "$W2/relay/space-facts/keys.env"
wait_for 30 J --arg id "$r3" '.[] | select(.id == $id) | .node == "vps1" and .state == "done"' \
  && pass "and they are made on vps1 again, in its own folder" || fail "r3 on vps1"
check "not in a relay folder" bash -c "[[ -d '$W1/work/$r3' && ! -L '$W1/work/$r3' ]]"
has " on vps1 " FC dispatch --prompt "home again" --channel "Space Facts" && pass "new videos go to the channel's own VPS again" \
  || fail "home again"
F resume vps2 >/dev/null
FC lab remove mcp brave >/dev/null

echo "== subjects: any text for each VPS, changed any day"
sed '/^\[vps1\]/,$d' "$T/fleet-ch.ini" >"$T/fleet-su.ini"
printf '[vps1]\nhost = vps1\n[vps2]\nhost = vps2\n' >>"$T/fleet-su.ini"
FS() { python3 "$REPO/home/bin/fleet" --config "$T/fleet-su.ini" "$@"; }
has "^vps2 makes videos about: Deep sea creatures$" FS subject vps2 "Deep sea creatures" \
  && grep -qx "subject = Deep sea creatures" "$T/fleet-su.ini" \
  && pass "fleet subject writes what a VPS makes videos about into the inventory" || fail "subject"
s1="$(FS dispatch --prompt "about the giant squid" --channel vps2 --json | jq -r '.[0].id')"
has "^vps2 makes videos about: old cars, from the 1950s$" FS subject vps2 "old cars, from the 1950s" --language "Moroccan Arabic" \
  && pass "and changes it any day" || fail "new subject"
s2="$(FS dispatch --prompt "about the first tail fins" --to vps2 --json | jq -r '.[0].id')"
wait_for 30 J --arg a "$s1" --arg b "$s2" '[.[] | select((.id == $a or .id == $b) and .state == "done")] | length == 2' \
  || { F jobs; fail "the subjects' jobs did not finish"; }
check "the session knows what its VPS makes videos about" \
  grep -q "this channel's videos are about: Deep sea creatures\\. " "$W2/work/$s1/logs/stub-args.txt"
check "a new subject counts from the next video" \
  grep -q "this channel's videos are about: old cars, from the 1950s\\. " "$W2/work/$s2/logs/stub-args.txt"
check "and the language its videos are in" \
  grep -q "This channel's videos are in this language: Moroccan Arabic\\. " "$W2/work/$s2/logs/stub-args.txt"
check "the channel keeps the VPS's name, whatever the subject" J --arg a "$s1" --arg b "$s2" \
  '[.[] | select((.id == $a or .id == $b) and .channel == "vps2")] | length == 2'

echo "== videos: where each one is, its VPS's disk and memory, and deletes that never lose one"
F pull vps2 >/dev/null
out="$(F videos vps2 2>&1)"
grep -q "^vps2: disk .* used of .*; memory .* used of" <<<"$out" && grep -q "$r1 .*on the VPS and here" <<<"$out" \
  && pass "fleet videos shows a VPS's disk, memory and videos" || fail "fleet videos: $out"
env FLEET_ROOT="$W2" FLEET_NODE=vps2 "$W2/app/worker/fleet-worker" space --json \
  | jq -e --arg id "$r1" '.folders.relay_kb > 0 and .mem.total_kb > 0 and any(.jobs[]; .id == $id and .relay == "space-facts")' >/dev/null \
  && pass "the worker reports its disk, memory and folders, relayed work apart" || fail "space"
d1="$(F dispatch --prompt "to be deleted" --channel History --to vps2 --json | jq -r '.[0].id')"
wait_for 30 J --arg id "$d1" '.[] | select(.id == $id) | .state == "done"' || fail "d1 did not finish"
has "Add --yes to do it" F videos delete vps2 "$d1" && [[ -d "$W2/work/$d1" ]] \
  && pass "videos delete without --yes deletes nothing" || fail "delete without --yes"
out="$(F videos delete vps2 "$d1" --yes 2>&1)"
grep -q "pulled $d1 from vps2 first; deleted from vps2" <<<"$out" && [[ ! -e "$W2/work/$d1" && -d "$T/results/.bin/vps2/$d1/output" ]] \
  && pass "a video not pulled yet comes here first, then leaves its VPS, into this computer's bin" || fail "delete: $out"
has "deleted from vps2" F videos delete vps2 "$r1" --yes \
  && [[ ! -e "$W2/work/$r1" && ! -L "$W2/work/$r1" && ! -e "$W2/relay/space-facts/$r1" ]] \
  && pass "a relayed video's folder goes with it" || fail "relayed delete"
has "this computer keeps it in" F videos free vps2 "$own" --yes && [[ ! -e "$W2/work/$own" && -d "$T/results/vps2/$own/output" ]] \
  && pass "videos free deletes it from the VPS only" || fail "free"
long="$(F dispatch --prompt "long SLEEP" --channel History --to vps2 --json | jq -r '.[0].id')"
wait_for 20 J --arg id "$long" '.[] | select(.id == $id) | .state == "running"' || fail "the long job did not start"
has "is not finished on vps2" F videos delete vps2 "$long" --yes && [[ -d "$W2/work/$long" ]] \
  && pass "a video being made is never deleted" || fail "running delete"
F cancel vps2 "$long" >/dev/null
wait_for 20 J --arg id "$long" '.[] | select(.id == $id) | .state == "failed"' || fail "the long job was not cancelled"
has "vps2/$d1 is back in" F videos restore vps2 "$d1" && [[ -d "$T/results/vps2/$d1/output" ]] \
  && pass "videos restore brings one back from the bin" || fail "restore"
has "vps2/$r1" F videos bin && pass "videos bin lists what waits there" || fail "bin"
has "Deleted 1 video(s) from the bin for good" F videos bin --empty --yes && [[ ! -e "$T/results/.bin/vps2/$r1" ]] \
  && pass "videos bin --empty --yes empties it" || fail "empty the bin"

echo "== recovery after a crash or reboot"
W1="$T/nodes/vps1"
for j in lost1 lost2; do
  mkdir -p "$W1/work/$j"
  echo "{\"prompt\": \"recovered $j\", \"max_retries\": 1}" >"$W1/jobs/running/$j.json"
  echo 999999 >"$W1/work/$j/pid"
  touch -d '-10 minutes' "$W1/jobs/running/$j.json"
done
echo '{"id":"lost1","state":"running","attempts":1}' >"$W1/work/lost1/status.json"
echo '{"id":"lost2","state":"running","attempts":2}' >"$W1/work/lost2/status.json"
FLEET_ROOT="$W1" FLEET_NODE=vps1 "$W1/app/worker/fleet-worker" recover
wait_for 20 J '.[] | select(.id == "lost1") | .state == "done" and .attempts == 2' && pass "a lost job is requeued and finishes" || fail "lost1"
check "a lost job without retries left is failed" J '.[] | select(.id == "lost2") | .state == "failed" and (.reason | test("no retries left"))'
stop="$(F dispatch --prompt "SLEEP while the VPS restarts" --channel x --to vps1 --json | jq -r '.[0].id')"
wait_for 20 grep -q '"tool_use"' "$W1/work/$stop/logs/transcript.jsonl" || fail "the job to restart did not start"
pkill -TERM -s "$(cat "$W1/work/$stop/pid")"   # what every process gets when the VPS shuts down
wait_for 20 test ! -e "$W1/work/$stop/pid" || fail "the job did not stop"
check "a job that a restart stops is not filed as cancelled" test -s "$W1/jobs/running/$stop.json"
touch -d '-10 minutes' "$W1/jobs/running/$stop.json"
FLEET_ROOT="$W1" FLEET_NODE=vps1 "$W1/app/worker/fleet-worker" recover
wait_for 30 J --arg id "$stop" '.[] | select(.id == $id) | .state == "done" and .attempts == 1' \
  && pass "it goes on after the restart, and keeps its retry" || { F jobs vps1; fail "restart"; }
check "with the same Claude session" grep -qx -- --resume "$W1/work/$stop/logs/stub-args.txt"
twice="$(F dispatch --prompt "TWICE" --channel x --to vps1 --json | jq -r '.[0].id')"
wait_for 20 J --arg id "$twice" '.[] | select(.id == $id) | .state == "done"' || fail "the job that answers twice"
[[ "$(head -n 1 "$W1/work/$twice/output/SUMMARY.txt")" == "Rendered 1 video for: TWICE" ]] \
  && grep -qx "The render is done." "$W1/work/$twice/output/SUMMARY.txt" \
  && pass "the summary keeps Claude's full answer when it answers again after a background render" || fail "summary of two answers"

echo "== a question is not a video"
starts_before="$(wc -l <"$W1/.starts")"; end_before="$(cat "$W1/.last-end")"
qid="$(F ask vps1 "which fonts do you have" --json | jq -r '.id')"
wait_for 20 J --arg id "$qid" '.[] | select(.id == $id) | .state == "done"' || { F jobs vps1; fail "the question was not answered"; }
check "a question is listed as a question, and gets no video check" J --arg id "$qid" '.[] | select(.id == $id) | .kind == "question" and .check == null'
check "its session is told to answer, not to make a video" grep -q "question from the owner, not a video" "$W1/work/$qid/logs/stub-args.txt"
[[ "$(wc -l <"$W1/.starts")" == "$starts_before" && "$(cat "$W1/.last-end")" == "$end_before" ]] \
  && pass "the schedule does not count it as a video" || fail "the schedule counted the question"
check "the studio leaves it out of the videos and lists it as a question" S --arg id "$qid" \
  '.nodes[] | select(.name == "vps1") | ([.jobs[] | select(.id == $id)] | length == 0) and ([.questions[] | select(.id == $id)] | length == 1)'
out="$(F answer vps1 "$qid")"
[[ "$out" == "Rendered 1 video for: which fonts do you have" ]] && pass "fleet answer brings the answer home and prints it" || fail "answer: $out"
check "the answer is with the results" test -s "$T/results/vps1/$qid/output/SUMMARY.txt"
has "answered\] $qid" F answer vps1 && pass "fleet answer lists the questions of a VPS" || fail "answer list"
has "is a question, not a video" F fix vps1 "$qid" "make it longer" && pass "a question cannot be changed like a video" || fail "fix of a question"
out="$(F ask vps1 --wait "and which voices")"
[[ "$out" == "Rendered 1 video for: and which voices" ]] && pass "fleet ask --wait prints the answer" || fail "ask --wait: $out"

echo "== video check"
if command -v ffmpeg >/dev/null 2>&1; then
  good="$(F dispatch --prompt "VIDEO about Saturn" --channel "Space Facts" --to vps1 --json | jq -r '.[0].id')"
  bad="$(F dispatch --prompt "VIDEOBAD about Mars" --channel "Space Facts" --to vps1 --json | jq -r '.[0].id')"
  wait_for 60 J --arg a "$good" --arg b "$bad" '[.[] | select((.id == $a or .id == $b) and .state == "done")] | length == 2' \
    || { F jobs; fail "video jobs did not finish"; }
  check "a good video passes the check" J --arg id "$good" '.[] | select(.id == $id) | .check.ok == true'
  check "a black, silent video without a thumbnail fails it" J --arg id "$bad" '.[] | select(.id == $id)
    | .check.ok == false and any(.check.problems[]; test("silent")) and any(.check.problems[]; test("black"))
    and any(.check.problems[]; test("thumbnail"))'
  check "the verdict is kept with the job" jq -e '.ok == true and .facts.width == 360' "$T/nodes/vps1/work/$good/logs/check.json"
  out="$(F pull vps1)"
  grep -q "CHECK: .*silent" < <(grep -A3 "vps1/$bad" <<<"$out") && grep -q "video ok" < <(grep -A3 "vps1/$good" <<<"$out") \
    && pass "pull says what the check found" || { echo "$out"; fail "pull check lines"; }
  has "the video looks right" F check vps1 "$good" && pass "fleet check looks again" || fail "fleet check"
  if F check vps1 "$bad" >/dev/null 2>&1; then fail "fleet check exits 0 for a bad video"; fi
  pass "fleet check exits non-zero for a video with problems"
  out="$(F report)"
  grep -q "^Videos with problems:" <<<"$out" && grep -q "Fix it: fleet fix vps1 $bad" <<<"$out" \
    && grep -q "^vps1 (any channel): .* made" <<<"$out" \
    && pass "the daily report lists the videos with problems" || { echo "$out"; fail "report"; }
  F report --json | jq -e --arg id "$good" '.nodes[] | select(.node == "vps1") | .made_ok >= 1' >/dev/null \
    && pass "report --json counts the good videos" || fail "report --json"
else
  echo "SKIP the video check: ffmpeg is not installed"
fi

echo "== a change to a finished video (fleet fix)"
VW="$T/nodes/vps1/work"
cat >"$T/jobs/first.json" <<'EOF'
{"channel": "Space Facts", "title": "First cut", "prompt": "the first brief", "template": "style", "checks": false,
 "files": [{"path": "topic.md", "content": "the topic"}]}
EOF
mkdir -p "$T/nodes/vps1/app/templates/style"
echo "as the template had it" >"$T/nodes/vps1/app/templates/style/style.txt"
cut="$(F dispatch "$T/jobs/first.json" --to vps1 --json | jq -r '.[0].id')"
[[ -n "$cut" ]] || fail "the first cut was not queued"
wait_for 30 J --arg id "$cut" '.[] | select(.id == $id) | .state == "done"' || fail "the first cut did not finish"
# what its session left: a script that names its own folder, a changed template file, a link
printf 'cd %s\nrender %s/output/video.txt %s-other/x\n' "$VW/$cut" "$VW/$cut" "$VW/$cut" >"$VW/$cut/render.sh"
echo "changed by the session" >"$VW/$cut/style.txt"
ln -s "$VW/$cut/output/video.txt" "$VW/$cut/newest"
files_of() { (cd "$1" && find . -type f ! -name .pulled -exec sha256sum {} + | sort -k 2); }
was="$(files_of "$VW/$cut")"
has "say what to change, for example: fleet fix vps1 $cut" F fix vps1 "$cut" \
  && pass "a change needs words when the check found nothing" || fail "fix without words"
has "there is no job $cut here" F fix vps2 "$cut" "bigger" && pass "a video is changed only on the VPS that made it" \
  || fail "fix on another VPS"
F pause vps1 >/dev/null
out="$(F fix vps1 "$cut" make the captions bigger)"
grep -q "^queued $cut-f1 on vps1, first in its queue (vps1: paused" <<<"$out" \
  && grep -q 'it changes "First cut" .*: make the captions bigger' <<<"$out" \
  && pass "fleet fix queues a change, first in the queue" || { echo "$out"; fail "fleet fix"; }
has "$cut-f1 is changing this video already" F fix vps1 "$cut" "and slower" && pass "a second change waits for the first" \
  || fail "two changes at once"
has "it changes a video whose files are there" F handover vps1 vps2 "$cut-f1" && [[ "$(state_of "$cut-f1")" == inbox ]] \
  && pass "a change is never handed over" || fail "a change was handed over"
F pull vps1 --quiet >/dev/null
has "a change to it is queued or being made" F videos delete vps1 "$cut" --yes && [[ -d "$VW/$cut" ]] \
  && pass "the first video's files stay while a change to it waits" || fail "delete under a change"
F resume vps1 >/dev/null
wait_for 30 J --arg id "$cut-f1" '.[] | select(.id == $id) | .state == "done"' || { F jobs vps1; fail "the change did not finish"; }
CW="$VW/$cut-f1"
now="$(files_of "$VW/$cut")"
[[ "$now" == "$was" ]] && pass "the first video and its files stay as they were" \
  || { diff <(echo "$was") <(echo "$now"); fail "the first video changed"; }
check "the change starts from the first session's files" grep -qx "changed by the session" "$CW/style.txt"
[[ "$(cat "$CW/render.sh")" == "cd $CW"$'\n'"render $CW/output/video.txt $VW/$cut-other/x" \
   && "$(readlink "$CW/newest")" == "$CW/output/video.txt" ]] \
  && pass "its scripts and links name the copy, not the first folder" || { cat "$CW/render.sh"; fail "paths in the copy"; }
[[ "$(cat "$CW/before/brief.md")" == "the first brief" && -s "$CW/before/transcript.jsonl" && -s "$CW/before/SUMMARY.txt" ]] \
  && pass "it has the first brief, and how the video was made" || fail "before/"
grep -q "make the captions bigger" "$CW/logs/stub-args.txt" && ! grep -q "the first brief" "$CW/logs/stub-args.txt" \
  && ! grep -qx -- --resume "$CW/logs/stub-args.txt" && pass "a new session is asked for the change, not for the whole video" \
  || fail "what the session is asked"
has "change: make the captions bigger" F jobs vps1 && has "a change to $cut: make the captions bigger" F pull vps1 \
  && pass "fleet jobs and fleet pull say what changed" || fail "changes in the lists"
has "queued $cut-f2 on vps1" F fix vps1 "$cut-f1" "SAME please" \
  && wait_for 30 J --arg id "$cut-f2" '.[] | select(.id == $id) | .state == "done"' || fail "a change to a change"
grep -q -- "- make the captions bigger" "$VW/$cut-f2/logs/stub-args.txt" && [[ "$(cat "$VW/$cut-f2/before/brief.md")" == "the first brief" ]] \
  && pass "the next change keeps the one before" || fail "the change before"
flop="$(F dispatch --prompt "a FAIL now" --channel "Space Facts" --to vps1 --json | jq -r '.[0].id')"
wait_for 30 J --arg id "$flop" '.[] | select(.id == $id) | .state == "failed"' || fail "the failing job"
has "it finishes $flop" F fix vps1 "$flop" && wait_for 30 J --arg id "$flop-f1" '.[] | select(.id == $id) | .state == "done"' \
  && grep -q "finishes a video that an earlier session did not finish: provider exited 1" "$VW/$flop-f1/logs/stub-args.txt" \
  && pass "without words, it finishes a job that failed" || fail "finish a failed job"
same="$(F dispatch --prompt "one more video" --channel "Space Facts" --to vps1 --json | jq -r '.[0].id')"
wait_for 30 J --arg id "$same" '.[] | select(.id == $id) | .state == "done"' || fail "one more video"
F fix vps1 "$same" "SAME please" >/dev/null
wait_for 30 J --arg id "$same-f1" '.[] | select(.id == $id) | .state == "done" and any(.check.problems[]; test("nothing in output/ changed"))' \
  && pass "the check says so when a change changed nothing" || { F jobs vps1; fail "an empty change"; }
mv "$VW/$cut-f2" "$T/gone"
has "no longer here" F fix vps1 "$cut-f2" "bigger" && pass "and it says when the files are gone from the VPS" || fail "fix without files"
mv "$T/gone" "$VW/$cut-f2"

echo "== schedule (it trumps everything)"
later="$(date -u -d '+2 hours' +%H:00)-$(date -u -d '+3 hours' +%H:00)"
has "off duty until" F schedule set vps1 --hours "$later" --tz UTC && pass "a schedule outside now puts the VPS off duty" \
  || fail "schedule set"
sched_id="$(FC dispatch --prompt "after hours" --channel "Space Facts" --json 2>"$T/warn.txt" | jq -r '.[0].id')"
check "dispatch says the job waits for the schedule" grep -q "held by its schedule (off duty until" "$T/warn.txt"
sleep 3
[[ "$(state_of "$sched_id")" == "inbox" ]] && pass "nothing starts outside the schedule" || fail "a job started off duty"
has "its schedule still decides" F resume vps1 && [[ "$(state_of "$sched_id")" == "inbox" ]] \
  && pass "fleet resume does not override the schedule" || fail "resume vs schedule"
has "vps1 .*OFF DUTY until" F status vps1 && pass "fleet status shows the VPS off duty" || fail "status off duty"
S '.nodes[] | select(.name == "vps1") | .status.schedule.open == false' >/dev/null \
  && pass "the studio sees the schedule" || fail "studio schedule"
check "the worker log says why it waits" grep -q "not starting new jobs: off duty until" "$W1/logs/worker.log"
rm -f "$W1/.last-end"
has "extra work time until" F schedule open vps1 --for 30m && pass "schedule open gives extra time" || fail "schedule open"
end=$((SECONDS + 20))
while [[ ! -e "$W1/jobs/done/$sched_id.json" ]] && (( SECONDS < end )); do :; done
check "when a job is out of the way, the pause after it already counts" test -s "$W1/.last-end"
wait_for 20 J --arg id "$sched_id" '.[] | select(.id == $id) | .state == "done"' \
  && pass "the waiting job starts in the extra time" || fail "extra time"
has "off duty until" F schedule close vps1 && pass "schedule close ends the extra time" || fail "schedule close"
has "pause after a video until" F schedule set vps1 24/7 --gap 2h && pass "a pause after each video" || fail "gap"
gap_id="$(FC dispatch --prompt "after the pause" --channel "Space Facts" --json 2>/dev/null | jq -r '.[0].id')"
sleep 3
[[ "$(state_of "$gap_id")" == "inbox" ]] && pass "the next job waits for the pause to end" || fail "gap ignored"
has "works 24/7" F schedule set vps1 24/7 && check "24/7 removes the schedule" test ! -e "$W1/schedule.json"
wait_for 20 J --arg id "$gap_id" '.[] | select(.id == $id) | .state == "done"' && pass "24/7 starts it" || fail "24/7"
echo '{not json' >"$W1/schedule.json"
has "vps1: its schedule could not be read" F health && pass "an unreadable schedule is a health problem" || fail "bad schedule"
bad_id="$(FC dispatch --prompt "bad schedule" --channel "Space Facts" --json 2>/dev/null | jq -r '.[0].id')"
sleep 3
[[ "$(state_of "$bad_id")" == "inbox" ]] && pass "and starts nothing" || fail "an unreadable schedule started a job"
F schedule set vps1 24/7 >/dev/null
wait_for 20 J --arg id "$bad_id" '.[] | select(.id == $id) | .state == "done"' && pass "setting it again mends it" || fail "mend"

echo "== three videos at the same time, in the order Hermes gives"
W2="$T/nodes/vps2"
in_dir() { find "$W2/jobs/$1" -maxdepth 1 -name '*.json' | wc -l; }
three_run() { [[ "$(in_dir running)" == 3 ]]; }
none_left() { [[ "$(in_dir running)$(in_dir inbox)" == 00 ]]; }
F pause vps2 >/dev/null
q=()
for t in one two three four; do
  q+=("$(F dispatch --prompt "queue $t SLEEP" --channel History --to vps2 --json 2>/dev/null | jq -r '.[0].id')")
  sleep 1.1   # a second apart, so the order they were sent in is the order they wait in
done
[[ "$(F queue vps2 --json | jq -r '[.order[].id] | join(" ")')" == "${q[*]}" ]] \
  && pass "fleet queue shows the waiting jobs, the oldest first" || fail "queue show"
has "1. ${q[3]}  History" F queue vps2 "${q[3]}" "${q[1]}" \
  && [[ "$(F queue vps2 --json | jq -r '[.order[].id] | join(" ")')" == "${q[3]} ${q[1]} ${q[0]} ${q[2]}" ]] \
  && pass "fleet queue orders them: the named ones first, the others after" || fail "queue order"
F queue vps2 "${q[2]}" >/dev/null
[[ "$(F queue vps2 --json | jq -r '[.order[].id] | join(" ")')" == "${q[2]} ${q[3]} ${q[1]} ${q[0]}" ]] \
  && pass "a new order keeps the earlier one behind it" || fail "queue order twice"
if F queue vps2 "$id1" >/dev/null 2>"$T/err.txt"; then fail "ordered a job that is not waiting"; fi
check "it says when a job is not waiting there" grep -q "$id1 is not waiting there" "$T/err.txt"
ask_id="$(F ask vps2 "which voices do you have" --json 2>/dev/null | jq -r '.id')"
[[ "$(F queue vps2 --json | jq -r '.order[0] | "\(.id) \(.kind)"')" == "$ask_id question" ]] \
  && has "1. $ask_id  \[question\] " F queue vps2 \
  && pass "a waiting question goes before the ordered videos, and the queue says it is a question" || fail "a question in the queue"
out="$(F handover vps2 vps1 --dry-run 2>&1 || true)"
grep -q "$ask_id stays on vps2: it is a question for that VPS" <<<"$out" && ! grep -q "would move $ask_id" <<<"$out" \
  && grep -q "would move ${q[0]} " <<<"$out" \
  && pass "a handover moves the waiting videos and leaves a question on the VPS it was asked of" || fail "handover of a question: $out"
F cancel vps2 "$ask_id" >/dev/null
if F sessions vps2 4 >/dev/null 2>"$T/err.txt"; then fail "more than 3 videos at the same time"; fi
check "a VPS makes 3 videos at the same time at most" grep -q "from 1 to 3 videos at the same time" "$T/err.txt"
has "vps2: makes up to 3 videos at the same time now" F sessions vps2 3 && [[ "$(grep -A2 '^\[vps2\]' "$T/fleet.ini" | grep -cx "sessions = 3")" == 1 ]] \
  && pass "fleet sessions sets it on the VPS and in fleet.ini" || fail "sessions set"
F status --json | jq -e '.[] | select(.node == "vps2") | .max_parallel == 3' >/dev/null \
  && pass "the worker takes it without a restart" || fail "sessions live"
F resume vps2 >/dev/null
wait_for 30 three_run || fail "three jobs never ran together"
sleep 3
[[ "$(in_dir running)" == 3 && "$(in_dir inbox)" == 1 && -e "$W2/jobs/inbox/${q[0]}.json" ]] \
  && pass "three run together, the fourth waits, and they started in the given order" || fail "three at a time"
F sessions vps2 1 >/dev/null
[[ "$(in_dir running)" == 3 ]] && pass "a lower number stops no running job" || fail "sessions down"
for i in 0 1 2 3; do F cancel vps2 "${q[$i]}" >/dev/null 2>&1 || true; done
wait_for 20 none_left || fail "the queue test's jobs did not end"

echo "== health"
F health --changes-only >"$T/h1.txt"
check "changes-only reports new problems" grep -q "^NEW .*vps3: low disk" "$T/h1.txt"
again="$(F health --changes-only)"
[[ -z "$again" ]] && pass "changes-only stays quiet when nothing changed" || fail "changes-only repeated itself: $again"
kill "${WORKER_PIDS[2]}"; wait "${WORKER_PIDS[2]}" 2>/dev/null || true
echo 1 >"$T/nodes/vps3/.heartbeat"
check "a dead worker loop is reported" bash -c "python3 '$REPO/home/bin/fleet' --config '$T/fleet.ini' health | grep -q 'vps3: the worker loop is not running'"
start_worker vps3
wait_for 10 bash -c "[[ \$(( \$(date +%s) - \$(cat '$T/nodes/vps3/.heartbeat') )) -lt 5 ]]"
F health --changes-only >"$T/h2.txt"
check "changes-only reports resolved problems" grep -q "^OK .*vps3: low disk" "$T/h2.txt"
printf 'CLAUDE_CODE_OAUTH_TOKEN=tok\n' >"$HOME/.config/fleet/providers/claude.env"
echo $(( $(date +%s) - 340 * 86400 )) >"$HOME/.config/fleet/providers/.claude.pushed"
check "health warns before a subscription token expires" bash -c \
  "python3 '$REPO/home/bin/fleet' --config '$T/fleet.ini' health | grep -q 'expires after a year'"
rm -f "$HOME/.config/fleet/providers/claude.env"
check "health reports missing credentials" bash -c \
  "python3 '$REPO/home/bin/fleet' --config '$T/fleet.ini' health | grep -q 'claude not ok (no credentials)\|claude not ok: no credentials'"
if F dispatch --prompt "nowhere to go" --channel x >/dev/null 2>"$T/err.txt"; then fail "dispatched without a healthy node"; fi
check "auto dispatch refuses when no VPS is ready" grep -q "no VPS can take a claude job" "$T/err.txt"

echo "== exec and cleanup"
[[ "$(F exec all -- echo hello | grep -c '^hello$')" == 3 ]] && pass "exec runs on every node" || fail "exec"
touch -d '-3 days' "$T/nodes/vps1/work/$id1/.pulled"
has "removed 1" F exec vps1 -- "$W1/app/worker/fleet-worker" gc --days 1 && pass "gc removes old pulled workspaces" || fail "gc"
check "gc keeps unpulled workspaces" test -d "$T/nodes/vps1/work/$slow_id"
check "fleet-worker help works" bash -c "'$W1/app/worker/fleet-worker' help | grep -q 'Commands:'"

echo "all $PASSES end-to-end checks passed"
