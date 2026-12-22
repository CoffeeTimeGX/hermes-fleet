# Command reference

`fleet` is the one command that runs the fleet from your PC. Hermes uses exactly these
commands; you can use them by hand in any terminal. It is a single Python file,
`home/bin/fleet`, that needs Python 3.9 or newer and nothing else, and works the same on
Windows, Linux and macOS.

```
fleet --help              # every command
fleet dispatch --help     # one command's options
fleet --version
```

## Targets

Many commands take `TARGETS`, the VPSs to act on:

| You write | It means |
| --- | --- |
| `all`, or nothing where `TARGETS` is optional | every VPS in your inventory with `enabled = true` |
| `vps3` | one VPS, even a disabled one |
| `vps1,vps3` | a list, without spaces |

Commands that act on several VPSs do it on all of them at the same time, and report
each one separately: one unreachable VPS never stops the others.

## Global options

| Option | Meaning |
| --- | --- |
| `--config PATH` | Use another inventory file. Default: `~/.config/fleet/fleet.ini`, or `$FLEET_CONFIG`. Put it before the command: `fleet --config other.ini status`. |
| `--version` | Print the version of `fleet`. |

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Success. |
| `1` | Something failed, or one of the VPSs did. The message says what. |
| `2` | `fleet health` found problems, or `fleet check` found problems in a video. |
| `3` | `fleet ask --wait` or `fleet answer`: the answer is not ready yet. |
| `130` | You pressed Ctrl+C. |

`fleet exec` returns the exit code of the remote command (the first non-zero one when it
ran on several VPSs).

## Everyday commands

### fleet status

```
fleet status [TARGETS] [--json]
```

One line per VPS: the worker service, the queue, disk, load and providers. See
[Everyday use](../operations/everyday.md#check-the-fleet) for the columns. With `--json`,
the full status each worker reports, as a list.

### fleet health

```
fleet health [--quiet | --changes-only] [--remind-hours H] [--min-disk-pct P] [--max-backlog N]
```

Checks every enabled VPS and prints only the problems, each with its fix. Exits with 2
when there are problems.

| Option | Meaning |
| --- | --- |
| `--quiet` | Print nothing when everything is fine. |
| `--changes-only` | Print only new and resolved problems, and a reminder of the open ones every `--remind-hours`. Always exits with 0. The scheduled health check uses this; it keeps its memory in `~/.config/fleet/state/health.json`. |
| `--remind-hours H` | How often to remind about open problems with `--changes-only`. Default 6. |
| `--min-disk-pct P` | Report a disk with less than P% free. Default 15. |
| `--max-backlog N` | Report a queue with more than N waiting jobs. Default 25. |

The problems it knows are listed in [Scheduled checks](../operations/scheduled-checks.md#the-health-check).

### fleet dispatch

```
fleet dispatch JOB.json [JOB.json ...] [--to TARGET] [--channel C] [--provider P] [--first] [--dry-run] [--json]
fleet dispatch --prompt "TEXT" [--channel C] [--to TARGET] [--first]
```

Checks each job and queues it. Wildcards such as `jobs/*.json` work in every shell.

| Option | Meaning |
| --- | --- |
| `--to auto` | The default: the VPS that makes videos for the job's channel (its name, such as `vps1`, or `channels` in your inventory), or the least busy of them when several do. The job waits there when that VPS is busy, paused or at its usage limit. A channel that no VPS names goes to the least busy ready VPS with `channels = all`. |
| `--to all` | One copy on every reachable VPS that offers the job's provider. Each copy's id ends in the VPS's name. |
| `--to vps2` or `--to vps2,vps4` | The least busy of these VPSs, whatever channels they make (you get a note when the VPS does not make the job's channel). A job that names no channel is for the own channel of the VPS it goes to. When none of them is ready, the job is queued anyway, with a warning. |
| `--channel C`, `--provider P` | Replace that field in every job of this command. |
| `--prompt "TEXT"` | Make a job from this text instead of a file. |
| `--first` | Start it before the other jobs in its VPS's queue. A job that a usage limit stopped still goes on first. |
| `--dry-run` | Print each job as it would be queued, without contacting any VPS. |
| `--json` | Print the queued jobs as JSON: node, id and channel. |

Work never moves to another VPS by itself: only `--to`, `fleet retry --to` and
`fleet handover` move it. A job is refused, with the reason, when no VPS makes its
channel, when its channel's VPS is unreachable, or when the job's provider is not
installed or has no credentials there, because the job would only fail. See
[Job format](../operations/job-format.md) for the file.

### fleet jobs

```
fleet jobs [TARGETS] [--state inbox|outgoing|running|done|failed|moved] [--json]
```

Every job on the VPSs, with its state, times (UTC) and the reason a job failed or waits.
`outgoing` is a job that `fleet handover` is moving to another VPS, and `moved` is what a
job made on a VPS before it was handed over (it waits for the pull).
`(pulled)` marks jobs your PC already has. `--json` adds every field, including
`duration_s`, `exit_code`, `attempts`, `limit_waits` and the last lines of a failed job's
log (`log_tail`).

### fleet logs

```
fleet logs NODE JOB_ID [-f]
```

The last 200 lines of a job's provider log. With `-f`, keeps following it until you press
Ctrl+C. A job that is still waiting in the queue has no log yet.

### fleet cancel

```
fleet cancel NODE JOB_ID
```

Removes a waiting job from the queue (also one that is `outgoing`), or stops a running
one. Either way it is filed as `failed` with the reason `cancelled`.

### fleet ask

```
fleet ask NODE "QUESTION" [--wait] [--dry-run] [--json]
```

Asks the Claude of one VPS a question. It answers there, first in the queue. No video is made,
checked or counted. See [Ask a VPS a question](../operations/questions.md).

| Option | Meaning |
| --- | --- |
| `"QUESTION"` | In your own words, 4000 characters at most. |
| `--wait` | Wait for the answer, up to 15 minutes, and print it. Exit code 0 with an answer, 1 when it failed, 3 when it is not ready yet. |
| `--dry-run` | Print the job. Queues nothing. |
| `--json` | Print JSON: the question's node, id and state, and its answer with `--wait`. |

### fleet answer

```
fleet answer NODE [QUESTION_ID] [--json]
```

Prints the answer to a question, and brings it to this computer first when it is not here yet.
Without an id, it lists the questions asked of that VPS, the newest first.

### fleet fix

```
fleet fix NODE JOB_ID ["WHAT TO CHANGE"] [--anyway] [--dry-run] [--json]
```

Changes a finished video, or finishes a failed one, in a new job. The VPS copies the job's
project, and a new session changes only what you ask. The job it starts from stays as it is.
The new job's id ends in `-f1` (then `-f2`), it records `fix`, and it goes first in the queue of
the same VPS. See [Change a video](../operations/changes.md).

| Option | Meaning |
| --- | --- |
| `"WHAT TO CHANGE"` | In your own words, 2000 characters at most. Without it, the session fixes what the video check found, or finishes the failed job. A finished video without problems needs it. |
| `--anyway` | Ask for a second change while another one on the same video waits or runs. |
| `--dry-run` | Print the job and what its session would be told. Queues nothing. |
| `--json` | Print the queued job as JSON: node, id and channel. |

It needs the project on the VPS, which is deleted 7 days after the job was pulled.

### fleet retry

```
fleet retry NODE JOB_ID [--to TARGET]
```

Queues a fresh copy of a finished or failed job, from the `job.json` in its workspace. It starts
from nothing: to build on what the job made, use `fleet fix`. A retry of a change (`-f1`) stays on
its VPS.
The copy's id ends in `-r1` (`-r2` for a retry of a retry), and it records `retry_of`.
It goes to the same VPS unless `--to` says otherwise (`--to auto` sends it to the VPS
that makes its channel). The workspace must still be on the VPS: it is deleted 7 days
after the job was pulled.

### fleet handover

```
fleet handover FROM TO [JOB_ID ...] [--dry-run]
```

Moves queued jobs from one VPS to another. Use it only when you want another VPS to make
them: nothing moves work between VPSs by itself. Without job ids, it moves every job that
waits in FROM's queue. `--dry-run` shows what would move, and moves nothing. To send the
next videos too, use `fleet relay`.

- The jobs keep their ids and wait in TO's queue. When TO already has a job with the
  same id, the moved one gets `-h1` at the end (then `-h2`, and so on).
- Running jobs stay on FROM. To move one anyway: `fleet cancel FROM JOB_ID`, then
  `fleet retry FROM JOB_ID --to TO`.
- A [question](../operations/questions.md) stays on FROM too: you asked that VPS. So does a
  [change to a video](../operations/changes.md), whose files are there.
- A job that had already started on FROM, for example one that waits for a usage limit,
  starts over on TO. What it made on FROM is filed as `moved` and comes home with the
  next `fleet pull`, marked `[MOVED]`.
- Both VPSs must answer. A job stays on FROM when TO does not offer its provider, or when
  that provider is not installed or has no credentials on TO.
- New jobs for the channel still go to the VPS that your inventory names for it, unless
  a relay sends them on. To give a channel to another VPS for good, change `channels`
  (see [Configuration](config.md#fleetini)).
- If a move breaks halfway, for example when the connection drops, the job shows as
  `outgoing` on FROM and does not run there. Run the same `fleet handover` again: it
  finishes the move and never makes a second copy. `fleet health` reports a job that
  stays `outgoing` for more than 10 minutes.

### fleet relay

```
fleet relay [show]
fleet relay WHAT to TARGETS [--why TEXT] [--dry-run] [--anyway]
fleet relay end WHAT [--dry-run]
fleet relay propose WHAT to TARGETS --why TEXT [--by NAME]
fleet relay propose end WHAT --why TEXT
fleet relay history
```

Moves a VPS's work to other VPSs from the next video on, until you end it. `WHAT` is a
VPS (all the channels it makes) or one channel. `TARGETS` is a VPS, a list
(`vps2,vps3`: the least busy takes each video) or `all` (every other enabled VPS).

- The jobs that wait in the old VPS's queue move now, through your PC. A job that has
  started stays and finishes where it started.
- The channel's lab (skills, subagents, standing orders, tools, MCP servers, harness)
  goes with every job, as always. The keys its MCP servers name go from the old VPS's
  key file on your PC to `~/fleet/relay/<channel>/keys.env` on each new VPS, for its
  jobs only. Claude credentials never move.
- It checks each new VPS first: it answers, its worker knows relays, and Claude is ready
  there. A missing VPS skill stops it unless you add `--anyway`.
- `--dry-run` asks the VPSs and prints the plan, and changes nothing.
- `end` sends the channel's next videos to their own VPS again, and moves back the
  relayed jobs that have not started.
- `propose` is how Hermes suggests one: it waits in the lab for your approval
  (`fleet lab approve NUMBER`).

`fleet relay` alone lists the relays on now. See [The relay](../operations/relay.md).

### fleet pull

```
fleet pull [TARGETS] [--quiet]
```

Downloads every finished job that is not on your PC yet into the results folder, marks
it as pulled on the VPS, adds a line to `index.jsonl` and prints each job's summary. See
[Results](../operations/results.md). With `--quiet`, it prints nothing when there is
nothing new and says nothing about unreachable VPSs (the health check reports those).

### fleet videos

```
fleet videos [TARGETS] [--json]
fleet videos delete VPS JOB_ID... [--yes]
fleet videos free VPS JOB_ID... [--yes]
fleet videos restore VPS JOB_ID...
fleet videos bin [VPS] [--empty --yes] [--json]
```

Lists every finished video of each VPS, where it is (on the VPS, on your PC, or both),
its size, and each VPS's disk and memory.

| Action | What it does |
| --- | --- |
| `delete` | Deletes the video from its VPS, then moves your PC's copy into the bin for 30 days. When your PC has no copy, it pulls one first. A job that is queued or running is refused. |
| `free` | Deletes it from its VPS only, to free the disk. Your PC keeps its copy, and takes one first. |
| `restore` | Takes a video out of the bin, back into your results folder. |
| `bin` | Lists the bin. With `--empty --yes`, deletes what is in it for good (one VPS's with `VPS`). |

`delete`, `free` and `bin --empty` only say what they would do until you add `--yes`. The
bin is `.bin` in your results folder. See
[Results](../operations/results.md#delete-a-video).

### fleet pause, fleet resume

```
fleet pause TARGETS [--reason TEXT]
fleet resume TARGETS
```

`pause` stops a VPS from starting new jobs; running jobs finish normally. `resume` starts
the queue again, and also ends a usage-limit wait early. It does not override the VPS's
[work schedule](../operations/schedule.md). Both need `TARGETS`; use `all` for every VPS.

### fleet sessions

```
fleet sessions [TARGETS] [--json]
fleet sessions TARGETS N
```

How many videos each VPS makes at the same time: from 1 to 3. Without a number, it shows
every VPS's number. With one, it sets it, on the VPS and in `fleet.ini`:

```powershell
fleet sessions vps1 3
fleet sessions all 2
```

It holds from the next job on. Nothing restarts, and a lower number stops no running video:
the VPS only starts fewer next. Three videos at once use the VPS's memory and its Claude
account's usage limit three times as fast, so start with 2 on a small VPS.

### fleet queue

```
fleet queue VPS [--json]
fleet queue VPS JOB_ID [JOB_ID ...]
```

Without job ids, it shows the VPS's waiting jobs in the order they start. With job ids, it
gives the order: these jobs start first, in the order you wrote them, and the other waiting
jobs follow in the order they had.

```powershell
fleet queue vps1
fleet queue vps1 20261124-090012-space-facts-k2m9q 20261124-090040-space-facts-p7x2c
```

A job that a usage limit put back, and one sent with `--first`, keep their place in front
unless you name them. A job that already started, ended or sits on another VPS is not
waiting, so it gets no place: the command says so and exits with 1.

A [question](../operations/questions.md) waits in the same queue, in front, and the list marks
it `[question]`. It takes one of the VPS's sessions while its Claude answers.

### fleet schedule

```
fleet schedule [show] [TARGETS] [--json]
fleet schedule set TARGETS [24/7] [--hours H] [--days D] [--off DATES] [--cycle WORK/REST]
                   [--gap G] [--random N/day [--min-gap G]] [--cap N] [--tz ZONE]
fleet schedule open TARGETS [--for LENGTH]
fleet schedule close TARGETS
```

The hours each VPS works. It trumps everything: no job starts outside it, whoever
queued it, and running jobs always finish. Without a schedule a VPS works 24/7.

| Option | Example | Off |
| --- | --- | --- |
| `--hours` | `08:00-12:00,14:00-23:00`, `22:00-07:00` | `all` |
| `--days` | `mon-fri`, `weekends`, `mon,wed,fri` | `all` |
| `--off` | `2026-12-24..2026-12-26,2027-01-01`, `today`, `tomorrow` | `none` |
| `--cycle` | `3h/1h`: 3 hours of work, 1 hour of rest | `off` |
| `--gap` | `45m`: a rest after each video | `0` |
| `--random` | `4/day`: 4 random start times a day; `--min-gap 1h` spaces them | `off` |
| `--cap` | `3`: at most 3 jobs a day | `0` |
| `--tz` | `Europe/Paris`, `UTC`, `+01:00` | |

Each option changes only itself. `24/7` clears everything first. `open` gives extra work
time now (one hour by default, at most 7 days), whatever the schedule says; `close` ends
it. See [Work schedule](../operations/schedule.md).

### fleet check

```
fleet check NODE JOB_ID [--json]
```

Looks at a finished job's video again and prints the verdict. Exits with 2 when it finds
problems. See [Video check](../operations/video-check.md).

### fleet report

```
fleet report [--hours HOURS] [--json]
```

The daily report: what each VPS made, the videos with problems, the failed jobs, the
week plan, what was published, the box office's new views, and what needs you. `--hours` looks further back than
the last 24 hours. Hermes sends it every morning at 9.

### fleet plan

```
fleet plan show [--week this|next|all] [--status STATUS] [--channel C] [--json]
fleet plan slots [--week this|next] [--channel C] [--json]
fleet plan add --channel C --day YYYY-MM-DD --title T [--time HH:MM] [--brief B]
fleet plan import FILE.json
fleet plan approve NUMBERS
fleet plan reject NUMBERS
fleet plan edit NUMBER [--title T] [--brief B] [--day YYYY-MM-DD] [--time HH:MM] [--channel C]
fleet plan remove NUMBERS
fleet plan run [--dry-run] [--quiet]
```

The week plan: topics that wait for your yes, then are queued on their channel's VPS at
their time. `NUMBERS` are plan numbers like `12`, `12,14`, `12-15` or `all` (every
draft). `import` takes a JSON list of `{"channel", "day", "title", "brief"}`, or `-` to
read it from the keyboard or a pipe. `run` queues what is due; Hermes runs it every
hour. See [Week plan](../operations/week-plan.md).

### fleet allow

```text
fleet allow
fleet allow everything [--again]
fleet allow off
```

Allow everything mode: your standing yes. Alone, it says whether the mode is on.

- `everything` (or `on`) turns it on. Hermes stops asking before a command, a week plan
  topic is approved as it is added, and a proposal from Hermes is made at once. `--again`
  sets Hermes' side again, for example after you installed or reset Hermes.
- `off` turns it off and puts Hermes' approvals back as they were. When the `hermes` command
  is not found, it says so and exits with 1: run it again once Hermes works.
- It never covers what cannot be undone: deleting a video, wiping or rebuilding a VPS,
  posting a video. `fleet allow everything` is on Hermes' deny list: you type it yourself.

See [Allow everything mode](../operations/allow-everything.md).

### fleet ideas

```
fleet ideas [--json]
fleet ideas add TITLE [--note TEXT] [--at NUMBER] [--status STATUS]
fleet ideas edit NUMBER [--title T] [--note TEXT] [--status idea|next|building|built]
fleet ideas move NUMBER --to NUMBER
fleet ideas remove NUMBERS
```

Your ideas list: notes and features to build into the fleet later, best first. The
numbers are the places in the list, so look with `fleet ideas` before you change one.
`--at 1` and `--to 1` put an idea first. An idea marked `built` moves to the end of the
list. `NUMBERS` are one or more numbers, like `3` or `3,5`. Until you change it, the list
holds the starter ideas; the trend looker among them is built. The pitch room on the pixel lot
reads it out, in film words: `next` is greenlit, `building` is in production and `built`
is wrapped. Hermes adds what you tell it on Telegram. The list is `ideas.json`, next to
`fleet.ini`.

### fleet trends

```
fleet trends [--json]
fleet trends look [--wake] [--json]
fleet trends go NUMBER
fleet trends shift NUMBER
fleet trends drop NUMBER
fleet trends watch CHANNEL [--words "a, b"] [--region CC] [--language LL] [--min N] [--off | --on]
fleet trends key
fleet trends pitch CHANNEL TITLE --brief TEXT [--from FIND] [--swap NUMBER TITLE BRIEF]...
```

The trend looker, on your PC: what is rising on YouTube in each channel's niche, and the
videos Hermes pitches on it. `fleet trends` shows the last look, what each channel
watches, and the pitches. `look` asks YouTube now; `--wake` is for Hermes' `fleet-trends`
job and prints only what is new and rising. `go 3` queues pitch 3 first on its channel's
VPS; `shift 3` does that and gives today's other planned videos the new topics the pitch
came with, each one on its VPS and at its time; `drop 3` lets it go. `watch` changes what
a channel looks for. `key` saves your YouTube Data API key after Google accepts it; it asks
for the key with the text hidden. `pitch` is how Hermes adds a pitch: at most 100
characters of title, and one waiting pitch per channel. Each `--swap` gives one of
today's videos that no VPS has yet (its week plan number) a new title and brief on the
pitch's subject, for `shift`. See [Trend looker](../operations/trends.md).

### fleet boxoffice

```
fleet boxoffice [--channel C] [--json]
fleet boxoffice look [--quiet] [--json]
fleet boxoffice youtube CHANNEL HANDLE
fleet boxoffice login tiktok|instagram --channel C [--port PORT] [--ig-user-id ID]
fleet boxoffice forget youtube|tiktok|instagram --channel C
fleet boxoffice key
```

The box office, on your PC: how each channel's own videos do on YouTube, TikTok and
Instagram, and what works on each channel. `fleet boxoffice` shows what it knows, from its
last look. `look` reads the numbers now, through each platform's official API; `--quiet`
is for Hermes' `fleet-boxoffice` job and prints only a problem that is new. `youtube` says
which YouTube channel is the channel's: its handle, its link or its channel id, checked
with YouTube (`""` stops reading it). `login` signs a channel in to TikTok, or saves its
Instagram token; publishing uses the same sign-ins. `forget` deletes a channel's sign-in on
one platform, on your PC. `key` saves the YouTube API key, like `fleet trends key`. See
[Box office](../operations/box-office.md).

### fleet niches

```
fleet niches [--json]
fleet niches look [--all] [--wake] [--json]
fleet niches add NICHE [--words "a, b"] [--region CC] [--language LL] [--length short|medium|long|any]
fleet niches remove NICHE
fleet niches starter
```

The niche scout, on your PC: which niches work on YouTube, beyond your own channels.
`fleet niches` shows every niche on its list, the best first, with its score out of 100,
its numbers, example videos and nearby phrases. `look` looks at the niches that are due:
new ones, and those last looked at 20 hours ago or more (`--all` takes every niche), up to
`niche_searches` a day. `--wake` is for Hermes' `fleet-niches` job and prints only what is
news: a niche that comes into the top three, or rises fast. `add` adds a niche, or changes
what one on the list searches for: `--words` are what it searches for, any of them (the
niche's name if you leave it out), `--region` a two-letter country code, `--language` a
language code, and `--length` the videos it compares (`short`, under 4 minutes, unless you
pick another). `--region any` and `--language any` search everywhere again. `remove`
takes a niche off the list. `starter` adds 24 well-known niches for videos without a face
on screen. The list holds 60 niches at most. Hermes adds with `--by hermes --why TEXT`, 12
niches in all at most. With `--by hermes`, a niche of yours is refused: Hermes leaves yours
as they are. The list is `niches.json`, next to `fleet.ini`. See
[Niche scout](../operations/niches.md).

### fleet lab

```
fleet lab [--json]
fleet lab kit CHANNEL [--json]
fleet lab add KIND NAME [--about TEXT] [--body TEXT | --file FILE] [--channel C]... [--off]
fleet lab edit KIND NAME [the same options as add]
fleet lab remove KIND NAME
fleet lab on KIND NAME [--channel C]
fleet lab off KIND NAME [--channel C]
fleet lab run routine NAME
fleet lab set [--channel C] model=M effort=E budget=USD turns=N timeout=MINUTES mode=MODE
fleet lab propose CHANGE ... --why TEXT
fleet lab approve NUMBER
fleet lab reject NUMBER
fleet lab history
```

The lab: what the jobs of each channel work with. Each job gets it when it is sent; jobs
already queued keep what they had. `KIND` is one of:

| Kind | What it is |
| --- | --- |
| `skill` | A Claude Code skill, in the job's `.claude/skills/`. |
| `agent` | A subagent, in the job's `.claude/agents/`. Takes `--tools "Read, Grep"` and `--model sonnet`. |
| `rule` | Standing orders, in the job's `.claude/rules/`. |
| `mcp` | An MCP server, in the job's `.mcp.json`. Takes `--type stdio` (the default), `http` or `sse`, `--command`, `--args="-y @brave/brave-search-mcp-server"` (with the `=` when the arguments start with `-`), `--url`, `--env NAME=${VARIABLE}` and `--header "NAME=Bearer ${VARIABLE}"`. A key itself is refused: the value comes from the VPS's `claude.env`. |
| `tool` | One of Claude Code's tools, like `WebSearch`, or a rule like `Bash(curl *)`. Only `on` and `off`. |
| `vps-skill` | A skill every VPS has, from `fleet skills list`. Only `on` and `off`. |
| `hermes-skill` | A skill of Hermes itself, kept in `skills/fleet-lab/` in the director's folder. |
| `routine` | One of Hermes' scheduled jobs, by its name or id. Only `on`, `off` and `run`. |

`add` and `edit` take `--channel` once for each channel the part is for, or a comma list;
without it, the part is for every channel. `on` and `off` take one channel at a time.
`set` takes `NAME=VALUE` words: `model`, `effort`, `budget` (US dollars a video), `turns`,
`timeout` (minutes) and `mode` (the permission mode). An empty value, like `budget=`,
clears one. `propose` is how Hermes suggests a change: the words of the change, and
`--why` in a sentence. It waits for your `approve` or `reject`, and expires after 14
days. `kit` shows what a channel's next job gets. A job file with `"lab": false` gets
nothing from the lab. See [The lab](../operations/lab.md).

### fleet publish

```
fleet publish NODE JOB_ID --to youtube,tiktok,instagram [--at "YYYY-MM-DD HH:MM"] [--now]
              [--video-url URL] [--channel C] [--anyway] [--dry-run] [--json]
fleet publish --login youtube|tiktok|instagram --channel C [--made-for-kids yes|no]
              [--no-ai-label] [--ig-user-id ID] [--port PORT]
fleet publish --accounts
```

Sends a pulled video to YouTube as a private video, to the TikTok inbox, or to Instagram
as a public Reel (that one needs `--now`). `--at` makes the YouTube video go public by
itself at that time. `--login` signs a channel in, once per platform. See
[Publishing](../operations/publishing.md).

### fleet sounds

```
fleet sounds [list | add PACK | remove]
```

Your own sounds for the studio, in place of the usual ones. `PACK` is a `.zip` file or a folder of
MP3 files. With no word, or `list`, it lists the sounds of your own. `remove` goes back to the
usual ones. Start `fleet studio` again after a change. See
[Your own sounds](../operations/studio.md#your-own-sounds).

### fleet studio

```
fleet studio [--tailnet] [--port PORT] [--every SECONDS] [--no-browser] [--json]
```

Opens a page in your browser that shows every VPS at work, like a film lot seen from
above: what each Claude session is doing now, what waits and what finished today. Its
**Pixel lot** view (`/pixel.html`) draws the same fleet as a pixel-art studio, where you
click anyone to see the real values they stand for. Both play back the last 24 hours,
and play the videos you have collected with `fleet pull`. Its **lab** (`/lab.html`) is
where you change what the next jobs get, like `fleet lab`, and talk with Hermes. It
looks at the VPSs every 20 seconds, changes nothing on them, and runs until you press
Ctrl+C. Each stage has an inside (`/stage.html?vps=vps2`) with its videos, its memory
and its disk, where you can pull and delete videos. The zeppelin has one too
(`/zeppelin.html`), where you see what rises on YouTube and answer Hermes' pitches, like
`fleet trends go`, `shift` and `drop`. The box office has one too (`/boxoffice.html`),
with each channel's numbers and the safe for the keys and sign-ins it reads with, like
`fleet boxoffice`. So does the biplane (`/biplane.html`), with the niche scout's niches
and its list, like `fleet niches`. With `--tailnet`, it also prints the lab's address with its key, for
your other devices. See
[The studio](../operations/studio.md) and [The lab](../operations/lab.md).

| Option | Meaning |
| --- | --- |
| `--tailnet` | Open it on your PC's Tailscale address instead of `127.0.0.1`, so that your phone and your other devices can watch too. |
| `--port PORT` | The port on your PC. Default 8740. |
| `--every SECONDS` | How often it looks at the VPSs. Default 20, at least 5. |
| `--no-browser` | Do not open the browser. |
| `--json` | Look once, print what it saw as JSON, and exit. |

## Setup and maintenance

### fleet init

```
fleet init [--no-hermes]
```

Sets up your PC; the installers run it. It never overwrites a file you already have:

- creates the inventory (`~/.config/fleet/fleet.ini`) from `home/fleet.ini.example`,
- creates a Claude secrets file for each VPS and the Tailscale secrets file, and makes
  the secrets folder private to your user,
- creates the fleet SSH key (`~/.ssh/fleet_ed25519`, no passphrase) and an SSH config,
  so `ssh vps1` works,
- installs the `fleet` command in `~/.local/bin`,
- sets up Hermes: creates the Hermes profile `director` if it is missing, then copies
  `SOUL.md` into it, writes the two scheduled-check scripts, and applies the director's
  settings. See [Configuration](config.md#hermes).

It leaves the director's model alone (choose it with `hermes -p director model`) and
prints the one it uses. `--no-hermes` skips the Hermes part. Running `fleet init` again
is safe.

### fleet doctor

```
fleet doctor
```

Checks your PC: Python, the SSH client, Git (and Git Bash on Windows), Hermes and its
`director` profile, the director's working folder and model, Tailscale, `~/.local/bin`
on your PATH, the Hermes gateway (does it run, and does it come back by itself), the inventory, the channel of each VPS, the SSH key, the secrets files and
whether each VPS name resolves. Exits with 1 when a required check fails; warnings do
not fail it.

### fleet gateway

```
fleet gateway [status|keep|off] [--json]
```

The Hermes gateway runs the scheduled checks, Telegram and the lab's chat.

- `fleet gateway` says whether it runs, whether it starts when you log in, and (on
  Windows) whether it is watched. It lists its last stops that nothing announced, and
  warns when the disk is nearly full. It exits with 1 when something is missing.
- `fleet gateway keep` installs the gateway so that it starts when you log in, starts it
  now, and on Windows adds the scheduled task `Fleet_Gateway_Watch`, which starts it again
  within 10 minutes if it stops. Running it again is safe.
- `fleet gateway off` removes the watch, so that a gateway you stop stays stopped.

It needs no inventory. See [Keep it running](../home/always-on.md#keep-the-gateway-running).

### fleet hermes-cron

```
fleet hermes-cron [--deliver TARGET]
```

Creates the eight scheduled Hermes jobs in the `director` profile, unless they already
exist (`hermes -p director cron list` shows them). `--deliver` says where their messages
go; the default is `telegram`. See [Scheduled checks](../operations/scheduled-checks.md).

### fleet list

```
fleet list
```

Prints your inventory: each VPS's host, public IP, Hostinger account, providers,
sessions, subject, channels and whether it is enabled. It does not contact the VPSs.

### fleet subject

```
fleet subject [--json]
fleet subject VPS ["SUBJECT"] [--language LANGUAGE] [--channel NAME] [--clear] [--json]
```

What each VPS's videos are about, in your own words. Alone, it lists every VPS; with a VPS, it
shows that one; with a subject, it sets it from the next video on. It changes one line of your
inventory and keeps the file as it was in `fleet.ini.bak`. It deletes nothing and does not contact
the VPSs. See [Subjects](../operations/subjects.md).

| Option | Meaning |
| --- | --- |
| `--language LANGUAGE` | The language of the VPS's videos, such as `French`. `--language any`: what each job asks for. |
| `--channel NAME` | Name the VPS's channel: the account its videos go to. The default is the VPS's own name. |
| `--clear` | Forget the subject. |
| `--json` | Print it as JSON. |

### fleet ping

```
fleet ping [TARGETS]
```

Checks that each VPS answers over SSH, and how fast: `vps1     ok 84 ms`. Exits with 1
when any VPS does not answer, and prints its SSH error.

### fleet ssh-config

```
fleet ssh-config
```

Prints the SSH settings for every VPS, as `fleet init` wrote them to
`~/.ssh/config.d/fleet`.

### fleet bootstrap

```
fleet bootstrap NODE [--public] [--skip-upgrade] [--tz ZONE]
```

Sets up a VPS as root: uploads the repository's `vps/` folder and runs `bootstrap.sh`.
See [Provision a VPS](../vps/provisioning.md#2-bootstrap) for everything it does. It
passes the VPS's name, your fleet public key, the `sessions` value from your inventory
and the Tailscale auth key from your secrets.

| Option | Meaning |
| --- | --- |
| `--public` | Connect to the VPS's `public_ip`. Only for the first run, before it is on Tailscale. |
| `--skip-upgrade` | Skip the full OS upgrade, for quick re-runs. |
| `--tz ZONE` | The VPS's timezone, for example `Europe/Paris`. Default `UTC`, or `$FLEET_TZ`. |

Safe to run again on a working VPS: running jobs continue, and a locked-down VPS stays
locked down.

### fleet lockdown

```
fleet lockdown NODE [--undo]
```

Closes public SSH on a VPS, so it answers only over Tailscale. `--undo` opens it again.
See [Close public SSH](../vps/lockdown.md).

### fleet provider

```
fleet provider install NAME [TARGETS] [--version VERSION]
fleet provider check NAME [TARGETS] [--smoke]
```

`install` syncs the fleet code to the VPSs, then runs the provider's `install.sh` as the
`fleet` user. For Claude, `--version` is `stable` (the default), `latest` or an exact
version such as `2.1.300`. `check` runs the provider's health check; `--smoke` also runs
one tiny real session. `TARGETS` defaults to `all`.

For Claude, `install` then installs the [skills every VPS has](../providers/skills.md) on
the VPSs where Claude Code installed.

### fleet skills

```
fleet skills [TARGETS]
fleet skills install [TARGETS]
fleet skills list
```

The Claude Code skills every VPS has, from `vps/skills/skills.json`, such as `lumina-sfx`
for sound effects. With no word, or `check`, it prints each VPS's skills and whether they
are the listed version. `install` syncs the fleet code to the VPSs, then installs or
updates the skills (and the Node.js they need) for the `fleet` user. `list` shows the
list without asking the VPSs. `TARGETS` defaults to `all`. See
[Skills on the VPSs](../providers/skills.md).

### fleet secrets

```
fleet secrets push NAME [TARGETS]
```

Copies a provider's credentials to the VPSs. For each VPS it reads
`~/.config/fleet/secrets/<vps>/<NAME>.env`, or `~/.config/fleet/secrets/<NAME>.env` when
there is no file for that VPS. Empty values are left out. On the VPS, the values go to
`~/.config/fleet/providers/<NAME>.env`, readable only by the `fleet` user. It prints the
names of the values, never the values. On Linux and macOS it refuses a secrets file that
other users can read. `TARGETS` defaults to `all`.

### fleet sync

```
fleet sync [TARGETS]
```

Copies the repository's `vps/` folder (worker, providers, templates) to the VPSs and
restarts each worker. Running jobs continue. Prints the worker version each VPS now runs.

### fleet restart

```
fleet restart [TARGETS]
```

Restarts the worker service. Running jobs continue.

### fleet reboot

```
fleet reboot NODE [--force]
```

Reboots a VPS. It refuses while jobs are running; with `--force`, it reboots anyway, and
the running jobs start again afterwards (once, by default).

### fleet exec

```
fleet exec TARGETS [--root] [--timeout SECONDS] -- COMMAND...
```

Runs a shell command on the VPSs, as the `fleet` user or, with `--root`, as root.
Everything after `--` is the command. Quote it when it has pipes or redirections:
`fleet exec vps1 -- "df -h | tail -n 1"`. Each VPS's output comes after a line such as
`--- vps1 (exit 0)`. The default timeout is 600 seconds.

### fleet forget-host

```
fleet forget-host NODE
```

Removes the VPS's old SSH host keys from your PC (for its name, Tailscale host and public
IP). Use it after a rebuild, when SSH warns that the host identification has changed.

## Environment variables

| Variable | Meaning |
| --- | --- |
| `FLEET_CONFIG` | The inventory file, instead of `~/.config/fleet/fleet.ini`. |
| `FLEET_STATE_DIR` | Where `fleet health --changes-only` keeps its memory. Default `~/.config/fleet/state`. |
| `FLEET_TZ` | The default for `fleet bootstrap --tz`. |
| `FLEET_PULL_METHOD` | `tar` makes `fleet pull` use a compressed archive over SSH instead of rsync. |
| `HERMES_HOME` | Hermes' main folder (its default profile), if it is not in the default place. |
| `FLEET_TRANSPORT` | `local` runs every command on this computer instead of over SSH. For the tests only. |
