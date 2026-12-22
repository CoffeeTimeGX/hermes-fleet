# Handoff for a future Claude session

This page is for the next Claude session that works on this repository, or on the
owner's fleet. It says what exists, what must not break, how to test, and what comes
next. Read [`AGENTS.md`](https://github.com/CoffeeTimeGX/hermes-fleet/blob/main/AGENTS.md)
in the repository root too: it holds the same rules in short.

## What this is

The owner makes videos for several channels with five Hostinger VPSs, `vps1` to `vps5`,
each in its own Hostinger account and each signed in to its own Claude account (a
subscription token from `claude setup-token`). Each VPS runs headless Claude Code
sessions that make videos about its own subject: any text the owner likes, changed whenever
they like (`subject` in `fleet.ini`, `fleet subject`). The owner may run fewer than five.

One Hermes Agent (Nous Research) on the owner's Windows PC directs the fleet, from its
own Hermes profile named `director` (`hermes -p director`). It runs on a model from a
provider the owner picks with `hermes -p director model`, not on Claude. It talks to the
owner in its terminal and on Telegram, and reaches the VPSs only through the `fleet`
command, over SSH on Tailscale. There is no Hermes on the VPSs, and the VPSs cannot
reach the PC or each other.

## State

| Done | Not done yet |
| --- | --- |
| The `fleet` CLI, the VPS worker, the Claude provider, the bootstrap and lockdown scripts, the Windows and Linux/macOS installers, Hermes' `SOUL.md` and two skills | Running the installer on the owner's PC |
| Tests: unit, local end to end, and a fake Hostinger VPS over real SSH | Tailscale set-up and provisioning the five real VPSs |
| This documentation site, with runbooks | The channel templates: `CLAUDE.md` files and Claude Code skills per channel in `vps/templates/`. The owner keeps this for a later step. |
| The studio (`fleet studio`): a page on the owner's PC that shows every VPS at work, from above | Optional: the Hostinger API MCP servers for Hermes |
| The video check, the daily report, the week plan, publishing to YouTube, TikTok and Instagram, the work schedule of each VPS, and the owner's ideas list (`fleet ideas`) | The owner's own apps on Google Cloud, TikTok for Developers and Meta, and TikTok's app review ([Publishing](operations/publishing.md)) |
| The trend looker (`fleet trends`), the zeppelin over the lot: on the PC beside Hermes, it looks at what rises on YouTube in each channel's niche; Hermes pitches a video and "go 3" queues it first on the channel's VPS; "shift 3" also turns the rest of today's planned videos to the trend, each on its own VPS and at its own time | The owner's YouTube Data API key (`fleet trends key`, [Trend looker](operations/trends.md)) |
| The lab (`fleet lab`, the lab building on the lot, `lab.html`): skills, subagents, standing orders, MCP servers, tool and VPS-skill switches and harness settings per channel, written into each job at dispatch (`lab_stamp`); Hermes proposes, the owner approves; Hermes' own skills and routines; and the hologram, a third line to Hermes (live over ACP, with voice, or basic with `hermes chat`): each answer's steps open on what Hermes ran and got, messages wait their turn while it works (`HermesLink.queue`), and the conversation can come to Telegram through a bot of its own (`LabTelegram`) | The owner's own lab parts, and ACP support in the owner's Hermes if `hermes -p director acp --check` says it is missing |
| The relay (`fleet relay`, the lab's relay switchboard): a VPS's work moves to one or more other VPSs from its next video on, through the PC, with the channel's lab and the keys its MCP servers name, until the owner ends it; Hermes proposes, the owner approves | |
| The insides of the stages (`stage.html`, `fleet videos`): every video a VPS made, where it is and how big, the VPS's memory, swap, disk and load, and pull, free, delete and a 30-day bin on the PC; every stage has the same room, in its own colour and number | |
| The inside of the zeppelin (`zeppelin.html`): the trend looker's gondola, with what rises in each channel's niche, what works on the channels' own videos (its ticker, from the box office), the looks and the quota, and Hermes' pitches to answer go, shift or drop, the same as saying it to Hermes | |
| The box office (`fleet boxoffice`, `boxoffice.html`), the cinema across the boulevard from the lot: on the PC beside Hermes, every 3 hours it reads each channel's own videos on YouTube (public data, the trend looker's key), TikTok (Display API, `video.list`) and Instagram (insights) through the official APIs, works out what works (each video against a typical one of its channel and platform), and feeds Hermes' pitches, the week plan and the zeppelin; its safe takes keys and sign-ins and never shows them back | The owner's YouTube handles, TikTok's Display API in the owner's TikTok app, and Instagram tokens with `instagram_business_manage_insights` ([Box office](operations/box-office.md)) |
| The niche scout (`fleet niches`, `biplane.html`), the banner biplane over the town: on the PC beside Hermes, each morning it scores a list of niches on YouTube beyond the fleet's own channels, by demand, room for small channels and spread (public data, the trend looker's key, up to `niche_searches` searches a day); Hermes tells the owner when a niche comes into the top three or rises fast, and may add nearby niches, never changing the owner's; TikTok and Instagram show no one else's numbers to it, so the biplane links TikTok's Creative Center | The owner's own niches, or the starter set (`fleet niches starter`, [Niche scout](operations/niches.md)) |
| | The other ideas on the owner's list (`fleet ideas`). The starter list is `STARTER_IDEAS` in `home/bin/fleet`. |

When you help with the set-up, follow [Getting started](getting-started.md) in order. The
owner can give you their PC through Remote Control; the VPSs are reached only through
`fleet` from that PC.

## Repository map

| Path | What it is |
| --- | --- |
| `home/bin/fleet` | The CLI. One Python file, standard library only, Python 3.9+, Windows, Linux and macOS. |
| `home/studio/studio.html` | The studio board, a page fragment. `fleet studio` serves it in a full page from the PC with live data. Opened as a plain file, it shows an example lot. It has a strip of the last 24 hours that replays the board, and a screening room for the collected videos. |
| `home/studio/pixel.html` | The pixel lot: the same fleet drawn on a canvas in isometric pixel art, every character on the lot tied to a real value, in a town that is only scenery. The light follows the viewer's clock minute by minute, the season follows the date and the weather is made up from the date and the hour (scenery too). The picture zooms in sharp steps and drags. Full screen is the whole page (`document.documentElement`), so it still scrolls on to the call sheet, and it keeps the screen on. Sound, off until turned on, plays Lumina SFX recordings from `home/studio/sounds/` through Web Audio (`sounds/CREDITS.md` says how to make them again), and the page makes simpler sounds itself where they cannot load. A screen on the lawn shows the collected videos, the pitch room before stage 1 reads out the owner's ideas list, the zeppelin over the lot is the trend looker, the cinema across the boulevard is the box office (its marquee and its queue follow the views of the day), the biplane circling the town is the niche scout (its banner carries the best niches), and Replay plays back the last 24 hours. One file with no build step, served as `/pixel.html`. |
| `home/studio/lab.html` | The lab: a pixel-art room whose stations open the console's tabs (skills, subagents, orders, tools and MCP, harness, routines, proposals, log), and the hologram, where the owner talks with Hermes through `/api/hermes/*`. It reads `/api/lab` and sends changes to it as JSON with the `X-Fleet-Lab` key. In full screen the room fills the screen and the console is under it. With sound on, it plays its own Lumina SFX recordings (`sounds/lab-*.mp3`). Opened as a plain file, it shows an example lab whose changes stay on the page. |
| `home/studio/stage.html` | The inside of a stage: the same pixel-art room for every VPS, only its colour (`FS.stageHue`) and its number differ. Its parts open the console's tabs: Videos (watch, ask for a change, pull, free, delete), Now, Machine (memory, swap, disk, load, what takes the disk) and Bin. It reads `/api/stage?vps=` and posts `subject` (with `language`), `fix`, `pull`, `free`, `delete`, `restore`, `purge`, `empty-bin` and `look` to it, with the lab's key, as JSON from its own origin. A delete is two presses. Opened as a plain file, it shows example stages whose changes stay on the page. |
| `home/studio/zeppelin.html` | The inside of the zeppelin: a pixel-art gondola whose parts open the console's tabs: Pitches (Go, "Go and shift the day", Drop, each two presses), Rising (each channel's finds), What works (the box office's lines for each channel, from `analysis` in `/api/zeppelin`, brought by the ticker) and Looker (the schedule, the quota, the last looks). It reads `/api/zeppelin` and posts `go`, `shift` and `drop` to it, with the lab's key, as JSON from its own origin; the server runs `trends_go`, `trends_shift` or `trends_drop` and returns what they printed. Opened as a plain file, it shows an example whose answers stay on the page. |
| `home/studio/boxoffice.html` | The inside of the box office: a pixel-art cinema lobby whose parts open the console's tabs: Now showing (each channel's numbers and a chart of the new views), What works, The safe (boxes that only write: the YouTube key, the TikTok app, each channel's YouTube handle, TikTok sign-in and Instagram token, and Forget) and Counts (count now, the schedule, the quota, the last counts). It reads `/api/boxoffice`, which says only whether each key or sign-in is set, and posts `look`, `youtube-key`, `youtube-channel`, `tiktok-app`, `tiktok-sign-in` (only from the PC itself: TikTok sends the browser back to `127.0.0.1:8741`), `instagram-token` and `forget` to it, with the lab's key, as JSON from its own origin. Opened as a plain file, it shows an example whose safe takes nothing. |
| `home/studio/biplane.html` | The inside of the biplane: a pixel-art cockpit whose parts open the console's tabs: Niches (each niche with its score, numbers, parts, example videos and nearby phrases, Make videos about it, Change and Remove, the add form and the starter set), Nearby (the nearby phrases to add, and Hermes' niches), Elsewhere (TikTok and Instagram) and Scout (the key, the schedule, Look now, the searches, the last looks). The view outside follows the viewer's clock. It reads `/api/niches` and posts `look`, `add`, `remove`, `starter` and `subject` (a niche for a VPS) to it, with the lab's key, as JSON from its own origin. Opened as a plain file, it shows an example whose changes stay on the page. |
| `home/studio/airlock.js` | The ways in and out, each with its own look (`look.style`): the lab's airlock (a dive into the door, blast doors, a scan), a stage's film iris and clapperboard in its colour with its number, VPS and channels (`stageLook`), the zeppelin's clouds, porthole and altimeter (`zeppelinLook`), the box office's red curtains and torn ticket (`boxofficeLook`), and the biplane's clouds, flying goggles and altimeter (`biplaneLook`, the zeppelin's sky with `frame: "goggles"`). The big line under each is drawn in the lot's own pixel letters. A fade with reduced motion, skipped by any key or click. Its sounds are made in the page. The lab opens in a frame named `fleet-lab` over the page you are on, under the shut doors, so nothing reloads and the lot's full screen stays (the whole page is in full screen; another full screen element would take the doors and the frame). The two pages talk with messages: `here` and `ready` from the lab, `opening` and `opened` to it, `full` both ways (the lab's button asks, the page around goes in or out of full screen and says so), `leave` from it. Back closes it (`history.pushState`). Where no frame opens (a `frame-src` rule, or a frame that stays silent), the lab opens as `lab.html#enter`. The studio lets only its own pages frame it (`X-Frame-Options: SAMEORIGIN`, `frame-ancestors 'self'`). |
| `~/.config/fleet/sounds/` (on the PC, not in the repository) | The owner's sound pack, put there by `fleet sounds add`. `studio_files` serves it before `home/studio/sounds/` and names it in `window.FLEET_SOUNDS`; `airlock.js` (`soundFile`, `WAYS`) and each room's `OWN` map say where each name plays. |
| `home/studio/cast.js` | The people and animals of the lot and of every room (`FleetCast`): figures with joints, drawn from the front and from behind, with a walk cycle and the things they can do; `walker`, who goes round a room or to where you click; and `paths`, the way round the furniture. Plain drawing on a canvas, no pictures. `tests/test_fleet.py` checks its list of acts. |
| `home/studio/studio-data.js` | What both views share: the example lot, the polling of `/api/studio`, the meaning of each state, the replay (`at()` rebuilds a past moment from the job times, `setNow()` moves the shared clock), the 24-hour strip and the video player. `fleet studio` serves it with `FLEET_STUDIO_LIVE` set, and serves collected videos under `/media/<vps>/<job>/<file>` from each job's `output` folder in `results_dir`. |
| `home/install.ps1`, `home/install.sh` | The PC installers: Git (Windows), Python, Tailscale, Hermes, then `fleet init`. |
| `home/hermes/SOUL.md`, `home/hermes/skills/fleet/*/SKILL.md` | Hermes' personality and its `fleet-ops` and `fleet-provision` skills. |
| `home/fleet.ini.example`, `home/secrets.example/`, `home/hermes/env.example` | Templates with empty values. The real files live outside the repository. |
| `home/tailscale-policy.example.hujson` | The tailnet access policy: owner's devices to `tag:fleet:22`, VPSs to nothing. |
| `vps/bootstrap.sh`, `vps/lockdown.sh` | Root scripts for a fresh Ubuntu 24.04 VPS, and for closing public SSH. |
| `vps/worker/fleet-worker` | The job runner (bash), a systemd service under the `fleet` user. |
| `vps/worker/fleet-check` | The video check after each job (Python, standard library, uses `ffprobe` and `ffmpeg`). It never fails a job. |
| `vps/worker/fleet-schedule` | The work schedule (Python, standard library): reads `schedule.json` on the VPS and tells the worker when it may start a job. |
| `vps/providers/claude/` | The Claude adapter: `install.sh`, `run.sh`, `check.sh`. The contract is in `vps/providers/README.md`. |
| `vps/skills/` | The Claude Code skills every VPS has: `skills.json` (each pinned to a tag and its commit, plus the Node.js they need, with checksums) and `install.sh`, which installs them for the `fleet` user (`fleet skills install`). The first is `lumina-sfx`, for sound effects. |
| `vps/templates/` | Job templates (none yet). |
| `vps/systemd/`, `vps/logrotate/` | Units and log rotation the bootstrap installs. |
| `jobs/examples/` | Example jobs. |
| `tests/` | `test_fleet.py` (unit), `e2e-local.sh`, `skills-local.sh`, `vps-container.sh` and their helpers. `tests/lib/hermes-stub.py` stands in for Hermes (profiles, `config get`, `cron`, `chat` and ACP over stdio) in the lab's tests. |
| `docs/`, `mkdocs.yml` | This site (MkDocs Material, published to GitHub Pages by `.github/workflows/pages.yml`). |

## Rules that must hold

- **No secrets, addresses or personal details in the repository.** Not the owner's name,
  email, location or timezone either. Examples use `203.0.113.x` and empty values.
- **The CLI stays standard-library Python 3.9 and cross-platform.** Windows matters most:
  the owner's PC runs Windows, and Hermes runs commands there through Git Bash. Remote
  commands travel base64-encoded (`wrap_remote`), so quoting never depends on the local
  shell.
- **Claude runs as `fleet`, never root.** Claude Code refuses unattended mode as root,
  and the `fleet` user's only `sudo` right is its own service.
- **Three videos at once on a VPS, at most.** `sessions` goes from 1 to 3 (`SESSIONS_MAX`,
  the worker's `MAX_SESSIONS`). `fleet sessions` sets it live through the worker's
  `.sessions` file and in `fleet.ini`; a bootstrap removes the file so the inventory decides
  again. The queue's order is the inbox files' dates: `fleet queue VPS ID...` dates the named
  jobs from `ORDER_MTIME` on, behind a usage limit's job and a `--first` one.
- **Running jobs survive worker restarts.** Jobs run in their own sessions (`setsid`) and
  the unit has `KillMode=process`. `fleet sync`, `fleet restart` and a bootstrap re-run
  must never kill a job.
- **Nothing unpulled is ever deleted** on a VPS. `gc` only deletes pulled workspaces, and
  `fleet-worker delete` refuses a job that is not finished (exit 3) or not pulled (exit 4).
  `fleet videos delete` and the stages pull a video first when the PC has no copy, and
  keep the PC's copy in `results_dir/.bin` for 30 days (`BIN_DAYS`).
- **The provider contract:** exit 0 success, 75 usage limit (with `logs/limit.json`),
  78 no credentials, anything else failure. The worker knows nothing else about Claude.
- **Hermes does not run on Claude.** The owner picks its provider and model with
  `hermes -p director model`. `fleet init` never sets them, and the docs never point
  Hermes at a Claude model.
- **Hermes works from its `director` profile.** `fleet init` creates it and every Hermes
  command the fleet runs has `-p director`, so the fleet's settings, Telegram bot and
  scheduled jobs stay apart from the owner's default Hermes. The one gateway (started
  from the default profile, `hermes gateway install`) serves it.
- **Any subject for any VPS.** The subject is free text and may change any time: never tie the
  code or the docs to certain subjects. The channel is the account and the key of everything kept
  (plan, sign-ins, numbers, trends, lab, relay); without a name in `channels` it goes by the VPS's
  name, so a new subject loses nothing. `channel_subject` is the one place that says what a channel
  is about, and `route_jobs` writes it into each job. `language` works the same way
  (`channel_language`); `language_code` turns the owner's words into the code YouTube wants. A
  change to a video (`fix`) keeps what its video was made with.
- **The glasses rule goes with every job.** `HOUSE_RULES` in `home/bin/fleet` is the lab's first
  standing order: every person and animal in every video wears glasses. The owner asked for it on
  every video; only they change it, in the lab.
- **One channel per VPS, and work never moves by itself.** `fleet dispatch` sends a job
  only to the VPS that makes its channel, and the job waits there when that
  VPS is busy, paused or at its limit. Work moves to another VPS only when the owner
  asks: `fleet handover`, `--to`, `fleet retry --to` or a relay (`fleet relay`). Hermes
  offers a handover and proposes a relay (`fleet relay propose`), and never does one on
  its own. A trend pitch's `shift` is the owner's answer too: each of today's planned
  videos keeps its VPS and its time, and only its topic and channel change.
- **A question is a job, but not a video.** `fleet ask` queues a job with `"kind": "question"`
  (`JOB_KINDS`). The worker skips the video check for it and keeps it out of `.starts` and
  `.last-end`, so the schedule does not count it. The adapter gives it other instructions: answer,
  make no video. `videos_only` takes questions out of what the studio counts and shows, and
  `node_questions` lists them for the stage, where the owner asks (`op: "ask"`) and reads. A
  question stays on the VPS it was asked of: a relay (`sort_out`) and a handover (`cmd_handover`)
  leave it there. It waits in the VPS's queue and takes one of its sessions, so `fleet queue`
  lists it, marked `[question]`.
- **A change to a video is a job of its own, in a copy.** `fleet fix` never touches the video it
  starts from, so a change that goes wrong loses nothing. The worker's `copy_project` copies the
  workspace on the VPS that made the video, because the PC only has the finished files
  (`PULL_PARTS`). So a change never moves (`cmd_handover` and `sort_out` leave it where it is,
  `release` refuses it), and `gc` and `delete` keep a video whose change waits or runs. A new
  session does it, not the old one resumed: that one may be a week old, from another sign-in or
  cut off by a limit. It gets the first brief, summary and transcript in `before/`.
- **A relay goes through the PC, from the next video on.** The VPSs never talk to each
  other: the PC moves a queued job with `hand_over(..., fresh_only=True)`, so a job that
  has started always finishes where it started. Relayed jobs work in
  `relay/<slug>/<id>/` on the new VPS (`work/<id>` links there), apart from its own work.
  The keys their channel's MCP servers name go from the old VPS's `claude.env` on the PC
  to `relay/<slug>/keys.env`, read through `FLEET_RELAY_ENV` for those jobs only. A relay
  never moves `CLAUDE_*`, `ANTHROPIC_*` or `FLEET_*` values. Relays live in
  `lab/relay.json`; dispatch and relays hold `relay_locked` so they never cross.
- **One Claude account per VPS, used openly.** Never add anything that hides the link
  between the accounts or rotates accounts to get around limits. See
  [Claude accounts](providers/claude-accounts.md).
- **The studio only reads, except the lab, the stages' insides, the zeppelin's, the box office and the biplane.**
  `fleet studio` listens on `127.0.0.1`, or on the PC's Tailscale address with
  `--tailnet`, and answers only requests addressed to those names. The board and the lot
  change nothing; actions go through `fleet` commands and the director. The lab, the
  inside of a stage, the inside of the zeppelin, the box office and the biplane are the
  exceptions:
  their pages post changes as JSON, from their own origin, with the lab's key that only
  the PC gets (other devices use the `#key=` address). The zeppelin's answers are the
  owner's own, the same as "go 3", "shift 3" or "drop 3" to Hermes. The box office's safe
  keeps keys and sign-ins in `secrets_dir/publish` and never sends one back, to a page,
  Hermes or a VPS. The biplane changes only the niche scout's list, and a VPS's subject when the owner
  gives it a niche, both on the PC. On the pixel lot, only the lot stands for the fleet: the town around it, its
  traffic and its passers-by stand for nothing.
- **The lab changes only what the next jobs get.** Nothing in it connects to a VPS but
  the relay switchboard, when the owner starts or ends a relay: `lab_stamp` writes its
  parts into each job when it is sent, jobs already queued keep what
  they had, `fleet retry` gives the lab as it is then, and `"lab": false` keeps it out. A
  lab file that cannot be read stops `fleet dispatch`, so a switch always holds. Keys never
  sit in the lab: MCP env values and headers must name a `${VARIABLE}` of the VPS's
  `claude.env`.
- **In the lab, Hermes proposes and the owner approves.** Hermes changes the lab only with
  `fleet lab propose`, unless the owner asks for that change in so many words. At the
  hologram, Hermes' questions offer only allow once and deny.
- **The scheduled checks stay quiet when all is well.** `fleet health --changes-only` and
  `fleet pull --quiet` print nothing then; Hermes delivers only what they print.
- **Hermes asks before anything irreversible**: lockdown, rebuilds, reboots with jobs,
  deleting results, rotating credentials.
- **The schedule trumps everything, on the VPS.** No job starts outside a VPS's work
  schedule, whoever queued it; `fleet resume` does not override it, only
  `fleet schedule open` does. Running jobs always finish. A `schedule.json` that cannot
  be read starts nothing. Off duty never moves work to another VPS. Random start times
  only spread the work through the day.
- **Only the owner approves.** Week plan topics stay drafts until the owner says yes;
  Hermes never approves one, never changes a schedule and never posts to Instagram
  (public at once) unless the owner asks. YouTube uploads are private and TikTok uploads
  wait in the owner's inbox.
- **Allow everything mode is the owner's standing yes, and theirs alone.**
  `fleet allow everything` sets Hermes' `approvals.mode` to `off` and writes `allow.json`
  beside `fleet.ini`. While `allow_on` says so, `plan_add_items` approves a topic as it is
  added, and `fleet lab propose` and `fleet relay propose` are made at once; `allow_covers`
  keeps out a proposal that removes something or touches a standing order. What cannot be
  undone stays out: `ALLOW_ASK` has Hermes ask for the Hostinger calls that rebuild, restore,
  stop or delete a VPS, `ALLOW_DENY` refuses a command that wipes one or empties the bin, and
  deleting a video or posting one is still the owner's word each time. `ALLOW_GUARD`, which `fleet init` sets, blocks
  the command for Hermes. It matches the command as typed, and Hermes runs as the owner's
  user: a guardrail, not a lock. `fleet allow off` puts back only what the mode changed.
- **Publishing uses the platforms' official APIs only**, with the owner's own apps and
  accounts. The sign-ins stay in `secrets/publish/` on the PC and never reach a VPS.
- **The niche scout only reads, on the PC.** `fleet niches` reads public YouTube numbers
  through the official API with the trend looker's key, and never posts. It keeps to
  `niche_searches` searches a day, counted before each call, because Google's 100 searches
  a day are shared with the trend looker. Hermes may add nearby niches
  (`--by hermes`, 12 at most) and never changes the owner's: `niche_set` refuses them.
  Nothing from the scout starts a channel, plans a video or queues one.

## How to test

```bash
ruff check home/bin/fleet tests/test_fleet.py tests/lib/hermes-stub.py vps/worker/fleet-check vps/worker/fleet-schedule
shellcheck home/install.sh vps/*.sh vps/worker/fleet-worker vps/providers/*/*.sh vps/skills/*.sh tests/*.sh tests/container/* tests/lib/claude-stub
python3 -m unittest discover -s tests -v       # unit tests, seconds
bash tests/e2e-local.sh                        # three fake VPSs in folders, about a minute
bash tests/skills-local.sh                     # the skills installer, no network, seconds
bash tests/vps-container.sh                    # a fake Hostinger VPS in Docker over real SSH, a few minutes
pip install -r requirements-docs.txt && mkdocs build --strict
```

The unit tests must also pass on Python 3.9 (`python:3.9-slim` in Docker works). CI runs
all of it, and the unit tests on Windows too.

The container test replaces only what a container cannot have: systemd, ufw, Tailscale,
the hostname tools and the Claude installer (`tests/container/`). Everything else is the
real bootstrap, apt included. When it fails, it prints the worker log of the fake VPS.

## Conventions

- **Docs** are plain language for a non-specialist owner: short sentences, the result
  first, no em-dashes, no jargon without an explanation. Commands are shown exactly as
  they are typed. Every page should be correct for Windows first.
- **Versions:** `VERSION` in `home/bin/fleet` and `WORKER_VERSION` in
  `vps/worker/fleet-worker` move together. Bump both when either changes.
- **Hermes skills** carry a `version` in their front matter; bump it when they change.
- **Facts about outside products** (Claude Code flags, Hermes commands, hPanel menus,
  Tailscale settings) change often. Check the official docs before relying on one, and
  update the docs when they moved.

## Facts checked in November 2026

These were checked against the official sources while building the fleet. Check again
before relying on them.

| Fact | Source |
| --- | --- |
| `claude setup-token` makes a one-year token for scripts; it needs a subscription | [Claude Code CLI reference](https://code.claude.com/docs/en/cli-reference) |
| `ANTHROPIC_API_KEY` wins over `CLAUDE_CODE_OAUTH_TOKEN` when both are set | Claude Code authentication docs |
| `--effort` takes `low`, `medium`, `high`, `xhigh`, `max` or `ultracode` (v2.1.203+) | [CLI reference](https://code.claude.com/docs/en/cli-reference) |
| `--bare` skips the token of `claude setup-token`, skills, rules and MCP servers, and the docs say it "will become the default for `-p` in a future release" (checked December 2026). When that release comes, `run.sh` needs the flag that turns it off, or every job fails | [Headless](https://code.claude.com/docs/en/headless.md) |
| A usage limit has a wait cap of its own, `CLAUDE_CODE_RETRY_WATCHDOG_MAX_USAGE_LIMIT_WAIT_MS` (v2.1.301+), without a default; a background command of a `-p` run gets 10 minutes, 2 hours at most, unless `BASH_DEFAULT_TIMEOUT_MS` and `BASH_MAX_TIMEOUT_MS` say otherwise; `--resume` refuses a session that another sign-in started (v2.1.341+) | [Environment variables](https://code.claude.com/docs/en/env-vars), Claude Code's changelog |
| Personal skills live in `~/.claude/skills/<name>/SKILL.md` and serve every project of that user; `claude -p` loads them unless `--bare`; a skill added while a session runs is picked up without a restart | [Skills](https://code.claude.com/docs/en/skills.md), [Headless](https://code.claude.com/docs/en/headless.md) |
| `--permission-mode dontAsk` with `--allowedTools` is an exact allowlist; `-p` runs deny what needs approval | [Permission modes](https://code.claude.com/docs/en/permission-modes) |
| Subscription sign-in is for ordinary use of Claude Code; products should use API keys | [Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance) |
| Hermes cron: `create`, `edit`, `list`, `pause`, `resume`, `run`, `remove`; `--no-agent --script` files live in `$HERMES_HOME/scripts/`; empty output means no message | [Hermes cron docs](https://hermesagent.com/docs/user-guide/features/cron) |
| `hermes update`, `hermes --version`, `hermes uninstall`, `hermes gateway install/start/restart/status` | [Hermes CLI reference](https://hermesagent.com/docs/reference/cli-commands) |
| Hermes gateway: started without a service by a chat, TUI, cron or ACP client, it exits after `gateway.unmanaged_idle_exit_seconds` (600) with nothing to do; the desktop app's `gateway ensure` starts one that stays but that nothing restarts; `hermes gateway install` on Windows makes a logon scheduled task `Hermes_Gateway` (or, without administrator rights, a Startup-folder item), on Linux a systemd unit with `Restart=always`, on macOS a launchd job; `hermes gateway service-status --json` (since December 2026; `enabled` came a little later, so `gateway_at_login` says it cannot tell without it) and `hermes gateway ensure --no-replace` answer in JSON; a copy of `subcommands/gateway.py` from November 2026 has an `ensure` without `--no-replace`, which answers exit code 2 (invalid invocation): `gateway_start` then falls back to `hermes gateway start`; the gateway writes `gateway_state.json` (`gateway_state`, `updated_at`) and `logs/gateway-exit-diag.log` in Hermes' home | Hermes' source: [run_idle_exit.py](https://github.com/NousResearch/hermes-agent/blob/main/gateway/run_idle_exit.py), [gateway_windows.py](https://github.com/NousResearch/hermes-agent/blob/main/hermes_cli/gateway_windows.py), [subcommands/gateway.py](https://github.com/NousResearch/hermes-agent/blob/main/hermes_cli/subcommands/gateway.py) |
| hPanel: **Web console** and **Reboot** on the VPS Overview page; **OS & Panel > Operating System** to reinstall | [Hostinger VPS dashboard](https://www.hostinger.com/support/5726606-how-to-use-vps-dashboard-in-hostinger/), [Change the OS](https://www.hostinger.com/support/4965922-how-to-change-the-operating-system-of-your-vps-at-hostinger/) |
| Tailscale: `tailscale set --auto-update` | [Update Tailscale](https://tailscale.com/docs/features/client/update) |
| `hermes model` picks Hermes' provider and model (`model.provider`, `model.default`); Nous Portal, OpenRouter, OpenAI, Gemini and many more are supported; agent use needs at least 64K tokens of context | [Hermes providers](https://hermesagent.com/docs/integrations/providers) |
| Hermes profiles are separate Hermes homes (`~/.hermes/profiles/<name>/`) with their own config, `.env`, `SOUL.md`, memory, skills and cron jobs; `hermes -p <name>` runs one; `hermes profile create/list/show/delete`; by default one gateway, installed from the default profile, serves every profile; a bot token works in one profile only (a second one is parked as `duplicate_credential`); clones never copy bot tokens or cron jobs | [Hermes profiles](https://hermesagent.com/docs/user-guide/profiles), [Many gateways](https://hermesagent.com/docs/user-guide/multi-profile-gateways) |
| Claude Code Projects (claude.ai/code and the Claude apps) are in public beta on Pro and Max, and are not used from the terminal or `claude -p` | [Claude Code projects](https://code.claude.com/docs/en/claude-projects.md) |
| YouTube: uploads from unverified API projects are not restricted to private; 100 upload calls a day; a Google app in Testing loses its sign-ins after 7 days | [videos.insert](https://developers.google.com/youtube/v3/docs/videos/insert), [Manage App Audience](https://support.google.com/cloud/answer/15549945) |
| TikTok: the app must be approved for `video.upload`; at most 5 pending inbox shares in 24 hours; the user finishes the post in the app; desktop sign-in uses a hex SHA-256 code challenge and a `127.0.0.1` redirect with a port; app review takes days to two weeks and wants a demo video | [Login Kit for Desktop](https://developers.tiktok.com/docs/en/login-kit-desktop), [Create an app](https://developers.tiktok.com/docs/en/getting-started-create-an-app) |
| Instagram: Reels through `media` (REELS) then `media_publish`; the video must be on a public server; 100 API posts per 24 hours; dashboard tokens last 60 days; the account must be professional | [Content publishing](https://developers.facebook.com/docs/instagram-platform/content-publishing/), [Instagram API with Instagram Login](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-instagram-login/get-started) |
| Tailscale Funnel serves on ports 443, 8443 and 10000; the macOS App Store and standalone apps cannot share files | [Tailscale Funnel](https://tailscale.com/kb/1223/funnel) |

## Facts checked in December 2026, for the niche scout

| Fact | Source |
| --- | --- |
| YouTube Data API: `search.list` and `videos.insert` each have their own quota, 100 calls a day by default; every other method shares 10,000 units a day; `videos.list` and `channels.list` cost 1 unit; quota resets at midnight Pacific time | [Quota costs](https://developers.google.com/youtube/v3/determine_quota_cost) |
| TikTok's Research API is only for research on a not-for-profit or non-commercial basis; the Display API's video list returns only the public videos of the user who signed in | [Research API](https://developers.tiktok.com/products/research-api/), [List Videos](https://developers.tiktok.com/docs/en/tiktok-api-v2-video-list) |
| Instagram hashtag search needs Facebook Login and the Instagram Public Content Access feature, 30 unique hashtags in 7 days; a hashtag's top media give likes and comments, not views | [IG Hashtag Search](https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-hashtag-search), [Top Media](https://developers.facebook.com/docs/instagram-api/reference/hashtag/top-media/) |

## Facts checked in December 2026, for the lab

| Fact | Source |
| --- | --- |
| `.claude/settings.local.json` sits above `.claude/settings.json`; list settings such as `permissions.deny` merge across files; `deny` and `ask` rules apply without the workspace trust step | [Settings](https://code.claude.com/docs/en/settings) |
| Deny rules hold in every permission mode, `bypassPermissions` included; a bare tool name in `deny` removes the tool | [Permissions](https://code.claude.com/docs/en/permissions) |
| `skillOverrides` hides a skill without editing its SKILL.md; `enabledMcpjsonServers` approves servers from a project's `.mcp.json`; both may be set in any settings file | [Settings reference](https://code.claude.com/docs/en/settings-reference), [Skills](https://code.claude.com/docs/en/skills) |
| `.mcp.json` expands `${VAR}` and `${VAR:-default}` in its commands, arguments, environment, URLs and headers | [MCP](https://code.claude.com/docs/en/mcp) |
| Hermes ACP: `hermes acp`; install the `acp` extra; `hermes acp --check`; approvals are allow once, allow for session, allow always and deny; an unanswered request is denied after `approvals.timeout` (default 300 s); the session's `cwd` is where its file and terminal tools work | [Hermes ACP](https://hermesagent.com/docs/user-guide/features/acp) |
| Hermes' `all` extra includes `acp` (hermes-agent 0.19.0), and its Windows installer installs `all` | The package metadata, [Hermes on Windows](https://hermesagent.com/docs/user-guide/windows-native) |
| `HERMES_EXEC_ASK=1` makes a non-interactive `hermes chat` hold a dangerous command for approval instead of running it | Hermes source, `tools/approval.py` |
| Hermes approvals: `approvals.mode` is `smart` (the default), `manual` or `off`; `approvals.deny` is a list of fnmatch globs, matched whatever the case against a terminal command, and it blocks the command even with approvals off or `--yolo`; `approvals.tools` gives a tool, by name or glob such as `mcp__gmail__*send*`, the rule `allow`, `ask` or `deny`, and an `ask` rule asks even with approvals off; a change to these holds at once, with no restart | [Hermes security](https://hermesagent.com/docs/user-guide/security) |
| `SpeechRecognition.processLocally` = `true` requires recognition on the device; it needs a one-time language pack; otherwise the browser decides, and some send the audio to an online service | [MDN processLocally](https://developer.mozilla.org/docs/Web/API/SpeechRecognition/processLocally), [MDN Using the Web Speech API](https://developer.mozilla.org/docs/Web/API/Web_Speech_API/Using_the_Web_Speech_API), [Edge on-device speech](https://learn.microsoft.com/en-us/microsoft-edge/web-platform/speech-recognition-api) |
| The Brave Search MCP server is `@brave/brave-search-mcp-server` on npm, stdio by default, with `BRAVE_API_KEY` | [brave/brave-search-mcp-server](https://github.com/brave/brave-search-mcp-server) |

## Working with the owner

- The owner skims replies between other work: lead with the result, keep it short, and
  ask only what you cannot decide.
- Never ask for a secret in chat. Secrets go into files on the PC (see
  [Configuration](reference/config.md#secrets)) that the owner fills in.
- Before anything that cannot be undone on a server, say what you will run and wait for
  a yes.
