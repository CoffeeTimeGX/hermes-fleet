# Instructions for coding agents

Hermes Fleet: a Hermes Agent on the owner's home PC directs five Hostinger VPSs that run
headless Claude Code sessions to make videos, one channel per VPS. The PC side is `home/`
(the `fleet` CLI, installers, Hermes' `SOUL.md` and skills); the VPS side is `vps/`
(bootstrap, lockdown, the `fleet-worker` job runner, provider adapters). Read
`docs/handoff.md` for the full picture before a larger change.

## Commands

```bash
ruff check home/bin/fleet tests/test_fleet.py tests/lib/hermes-stub.py vps/worker/fleet-check vps/worker/fleet-schedule
shellcheck home/install.sh vps/*.sh vps/worker/fleet-worker vps/providers/*/*.sh vps/skills/*.sh tests/*.sh tests/container/* tests/lib/claude-stub
python3 -m unittest discover -s tests -v      # must pass on Python 3.9 and on Windows too
bash tests/e2e-local.sh                       # local end to end, no network
bash tests/skills-local.sh                    # the VPS skills installer, no network
bash tests/vps-container.sh                   # fake Hostinger VPS in Docker over real SSH (slow)
tests\windows-setup.ps1                       # CI only: the installer and the guide's commands on Windows
mkdocs build --strict                         # after pip install -r requirements-docs.txt
```

Run the unit tests, the e2e test and shellcheck/ruff for any code change, and
`mkdocs build --strict` for any docs change. Run the container test when the bootstrap,
lockdown, worker, provider scripts or the CLI's SSH paths change.

## Rules

- Never commit secrets, real addresses or personal details (names, emails, locations,
  timezones). Examples use `203.0.113.x` and empty values.
- `home/bin/fleet` stays one standard-library Python file that runs on Python 3.9+ on
  Windows, Linux and macOS. Windows is the owner's platform: test quoting and paths
  with it in mind.
- Claude Code runs as the unprivileged `fleet` user, never as root.
- Running jobs must survive `fleet sync`, `fleet restart` and bootstrap re-runs.
- Nothing unpulled is ever deleted on a VPS. A delete (`fleet videos`, a stage's inside)
  pulls first when the PC has no copy, and keeps the PC's copy in `results_dir/.bin` for
  30 days.
- A change to a video (`fleet fix`) is a new job in a copy of the video's project, on the VPS
  that made it: it never touches the first video, and never moves to another VPS. Only the owner
  asks for one, in a stage or through Hermes.
- A question for a VPS's Claude (`fleet ask`, `"kind": "question"`) is a job but never a video: no
  video check, no place among the videos or in their counts, nothing for the schedule to count,
  and no relay or handover moves it. Anything that counts or lists videos leaves questions out;
  what lists jobs (`fleet jobs`, `fleet queue`) marks them `[question]`.
- Provider adapters follow `vps/providers/README.md`: exit 0, 75 (usage limit, with
  `logs/limit.json`), 78 (no credentials), anything else is a failure.
- Hermes runs on a model the owner picks with `hermes -p director model`, never on Claude:
  `fleet init` does not set Hermes' model. Every Hermes command the fleet runs targets the
  `director` profile (`hermes -p director`).
- Each VPS makes videos about its own subject, any text the owner likes, changed whenever they
  like (`subject` in `fleet.ini`, `fleet subject`), and in any language (`language`): never tie
  code or docs to certain subjects.
  Its channel (`channels`, or else the VPS's own name) keys what is kept, so a new subject
  loses nothing. The owner may have fewer than five VPSs: one never set up is no problem.
- The `glasses` standing order (`HOUSE_RULES`) goes with every job: the people and animals in
  every video wear glasses. Only the owner changes it, in the lab.
- Each VPS makes the videos of its own channels. Work moves to
  another VPS only when the owner asks: `fleet handover`, `--to`, `fleet retry --to` or
  `fleet relay` (Hermes only proposes one; the owner approves). `fleet trends shift` is
  the owner's answer too: today's planned videos keep their VPS and time and take the
  trend's topic. Nothing moves work automatically.
- A relay always goes through the PC: the VPSs never talk to each other. Only queued jobs
  that never started move (`fresh_only`); relayed jobs work in `relay/<slug>/` on the new
  VPS, apart from its own work, and get their channel's MCP keys there through
  `FLEET_RELAY_ENV`. A relay never moves `CLAUDE_*`, `ANTHROPIC_*` or `FLEET_*` values.
- The skills every VPS has are listed in `vps/skills/skills.json`, each pinned to a tag and
  its full commit; Node.js is pinned with its checksums. `fleet skills install` installs
  them for the `fleet` user only, never as root, and never replaces a skill folder the
  fleet did not install.
- The lab (`fleet lab`, `home/studio/lab.html`) changes only what the next jobs get:
  `lab_stamp` writes it into each job at dispatch, and nothing in it connects to a VPS
  except its relay switchboard, when the owner starts or ends a relay.
  Hermes proposes lab changes with `fleet lab propose`; only the owner approves. No key
  sits in the lab: MCP env values and headers name a `${VARIABLE}` of the VPS's `claude.env`.
  The board and the pixel lot only read; the lab, the stages' insides (`stage.html`), the
  zeppelin's (`zeppelin.html`: the owner's go, shift or drop), the box office
  (`boxoffice.html`: a look now, and its safe) and the biplane (`biplane.html`: a look
  now, the niche scout's list, and a niche as a VPS's subject) post only from their own pages, with the lab's key.
- The lab's conversation with Hermes can come to Telegram (`LabTelegram`), through a bot of its
  own, never the director's: the studio reads it by long polling and hears only the one private
  chat that sent the lab's code. Its token stays in `secrets_dir/lab` and never goes back to a
  page, to Hermes or into an error message.
- The box office (`fleet boxoffice`) runs on the PC, never on a VPS, and reads only the
  channels' own numbers through each platform's official API. It never posts. Its safe
  keeps keys and sign-ins in `secrets_dir/publish`, shared with publishing, and never sends
  one back: not to a page, not to Hermes, not to a VPS. Its YouTube calls stay within
  `BOX_YT_DAY_MAX` quota units a day, counted before each call.
- The niche scout (`fleet niches`) runs on the PC, never on a VPS, and reads only public
  YouTube numbers through the official API, with the trend looker's key. It never posts.
  Its searches stay within `niche_searches` a day, counted before each call: Google's 100
  searches a day are shared with the trend looker. Hermes only adds niches (`--by hermes`,
  12 at most) and never changes the owner's; nothing from the scout queues a video.
- Allow everything mode (`fleet allow everything`) is the owner's standing yes: Hermes'
  `approvals.mode` goes to `off`, plan topics are approved as they are added, and Hermes'
  proposals are made at once. Only the owner turns it on (`ALLOW_GUARD` keeps Hermes from
  running the command), and `fleet allow off` puts back only what it changed. It never
  covers what cannot be undone: deleting a video, wiping or rebuilding a VPS (`ALLOW_ASK`,
  `ALLOW_DENY`), posting, a proposal that removes something or changes a standing order.
  A new approval path must check `allow_on` and keep those out.
- A VPS makes 3 videos at the same time at most (`sessions`, `fleet sessions`), in the order of
  its queue, which Hermes may give with `fleet queue`. Only the owner changes `sessions`. A
  change stops no running job.
- One Claude account per VPS, used openly. Do not add anything that hides the link
  between accounts or switches accounts to get around usage limits.
- Bump `VERSION` in `home/bin/fleet` and `WORKER_VERSION` in `vps/worker/fleet-worker`
  together, and a skill's `version` when the skill changes.

## Docs style

Plain language for a non-specialist: short sentences, the result first, commands exactly
as typed, Windows first. No em-dashes. Facts about Claude Code, Hermes, Hostinger and
Tailscale change: check the official docs before you rely on one.
