# Results

Finished jobs come back to your PC with `fleet pull`. Hermes runs it every 30 minutes
and when you ask, so you rarely need to run it yourself.

## Where they go

Into `fleet-results` in your home folder (`%USERPROFILE%\fleet-results` on Windows), one
folder per job:

```
fleet-results/
  index.jsonl                                   one line per pulled job
  .bin/                                         deleted videos, kept 30 days
  vps2/
    20261118-101145-space-facts-a81kd/
      output/                                   the deliverables
        video.mp4
        thumbnail.png
        metadata.json
        SUMMARY.txt                             the session's final message
      logs/
        provider.log                            one line per attempt, and how it ended
        transcript.jsonl                        everything the session did
        claude.stderr                           Claude Code's error output
      result.json                               Claude Code's final result
      status.json                               the worker's record of the job
      job.json                                  the job as it was queued
```

To keep results somewhere else, such as an external disk, set `results_dir` in your
inventory (see [Configuration](../reference/config.md#fleetini)).

A video made through a [relay](relay.md) is filed under the VPS that made it, such as
`fleet-results\vps2\<job-id>\` for a video of vps1's channel that vps2 made.

A job you moved with `fleet handover` after it had started, for example one that waited
for a usage limit, comes home twice: what it made on the first VPS, marked `[MOVED]` in
the pull message and filed under that VPS, and the finished job from the VPS that made
it in the end.

## What each file tells you

**`output/SUMMARY.txt`** is the session's last message: what it made and where, and the
choices it made along the way. `fleet pull` prints its first lines.

**`result.json`** is Claude Code's final result event. The useful fields:

| Field | Meaning |
| --- | --- |
| `is_error` | `true` when the session ended with an error. |
| `subtype` | `success`, or the kind of error, such as `error_max_turns`. |
| `num_turns` | How many turns the session took. |
| `duration_ms` | How long it ran, in milliseconds. |
| `total_cost_usd` | Claude Code's estimate of what the session would cost at API prices. With a subscription you do not pay it, but it shows how heavy the job was. |
| `session_id` | The Claude Code session, for the record. |

**`status.json`** is the worker's record: when the job was claimed, started and
finished, its exit code, the reason it failed, how many attempts it took, and how often
it waited for a usage limit.

**`logs/transcript.jsonl`** holds every step of the session as Claude Code's streaming
JSON, one event per line. Earlier attempts are kept as `transcript.1.jsonl`,
`transcript.2.jsonl` and so on. To read just what Claude said, with
[jq](https://jqlang.org/):

```bash
jq -r 'select(.type == "assistant") | .message.content[]? | select(.type == "text") | .text' logs/transcript.jsonl
```

## The index

`fleet-results/index.jsonl` gets one line of JSON for every job pulled, so Hermes (or a
script of yours) can answer questions like *"what did vps3 make this week?"* without
opening every folder. Each line has the job's `id`, `node`, `state` (`done`, `failed`
or `moved`), `channel`, `title`, `provider`, the `submitted_at`, `started_at` and
`finished_at` times, `duration_s`, `exit_code`, `reason`, `attempts`, `limit_waits`,
`path` (the folder on your PC), `summary` (the first 600 characters of `SUMMARY.txt`)
and `pulled_at`.

## What happens on the VPS

1. When a job finishes, the VPS keeps its whole workspace.
2. `fleet pull` downloads `output/`, `logs/`, `result.json`, `status.json` and `job.json`,
   then marks the job as pulled. `fleet jobs` shows `(pulled)` next to it.
3. Every night (04:30 VPS time, UTC unless you chose another zone, plus up to 30 minutes)
   the VPS deletes the workspaces that were pulled more than 7 days ago.

A job is never deleted before your PC has a copy. A job that is never pulled stays on
the VPS until it is.

If a download breaks, the job is not marked as pulled, and the next pull tries again.
On Linux and macOS, downloads use rsync and continue where they stopped. On Windows,
each job comes as one compressed archive over SSH, which starts over when it breaks.

## Get something that was not downloaded

`fleet pull` brings back only the five parts above. Anything else the session left in
its workspace, such as intermediate renders or downloaded footage, stays on the VPS
until the cleanup. Copy it while it is there; the installer set up SSH so that the
node name is enough:

```
scp vps2:/home/fleet/fleet/work/20261118-101145-space-facts-a81kd/renders/draft.mp4 .
```

To download a job again, remove its pulled mark, then pull:

```
fleet exec vps2 -- rm /home/fleet/fleet/work/20261118-101145-space-facts-a81kd/.pulled
fleet pull vps2
```

## See your videos

```
fleet videos
```

```
vps2: disk 25 GB used of 96 GB, 71 GB free; memory 1.8 GB used of 7.7 GB
  20261202-221500-history-a1b2c  done      68 MB  on the VPS and here                History: Ancient Olympic games
  20261202-191300-history-k9d2e  done      49 MB  on the VPS, NOT PULLED yet         History: The first postal service
  20261126-121300-history-p4q8r  done      42 MB  here only                          History: How the printing press spread
In the bin: 2 video(s), 81 MB (fleet videos bin; each goes for good 30 days after it was deleted)
```

It lists every finished video of each VPS, where it is (on the VPS, here on your PC, or
both) and how big it is, with each VPS's disk and memory. `fleet videos vps2` shows one
VPS. Inside a stage in the studio you see the same, and more: see
[Inside a stage](studio.md#inside-a-stage).

## Delete a video

Delete a video in the studio, inside its stage, or with a command:

```
fleet videos delete vps2 20261202-221500-history-a1b2c --yes
```

```
vps2/20261202-221500-history-a1b2c: deleted from vps2 (68 MB freed there); this computer's copy is in the bin for 30 days: fleet videos restore vps2 20261202-221500-history-a1b2c
```

Without `--yes`, it only says what it would do. A delete is safe:

- The VPS deletes its copy only once your PC has one. When your PC has none, it pulls the
  video first.
- A video that is being made or waits in the queue is not deleted. Cancel it first with
  `fleet cancel`.
- Your PC's copy goes into the bin, `.bin` in your results folder, for 30 days.

To free a VPS's disk and keep the video on your PC, use `free` instead:

```
fleet videos free vps2 20261202-221500-history-a1b2c --yes
```

The bin:

| You type | What it does |
| --- | --- |
| `fleet videos bin` | Lists what is in the bin, and when each one goes for good. |
| `fleet videos restore vps2 20261202-221500-history-a1b2c` | Puts it back in `fleet-results\vps2\`. Only your PC has it now. |
| `fleet videos bin --empty --yes` | Deletes everything in the bin for good. `fleet videos bin vps2 --empty --yes` empties one VPS's. |

## Space on your PC

Videos are large. The fleet deletes nothing on your PC by itself, except the videos you
deleted: 30 days after that, their copies in the bin go for good. Move or delete old job
folders yourself when you no longer need them, or delete them in the studio. The index
keeps their lines, so it remains a record of everything the fleet made.
