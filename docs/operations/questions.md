# Ask a VPS a question

Not everything you send to a VPS is a video. Sometimes you only want to ask its Claude
something: which fonts it has, why the last video took so long, what is in a folder. A
question gets an answer. It is not a video, and the fleet does not count it as one.

```powershell
fleet ask vps1 "Which fonts do you have for the captions?" --wait
```

```
Three families are installed here: Inter, Noto Sans (with Arabic) and DejaVu.
The captions use Inter Bold.
```

Without `--wait` the command comes back at once and prints the question's id:

```
asked vps1 (question 20261222-101500-vps1-k2m9q, first in its queue)
  read the answer with: fleet answer vps1 20261222-101500-vps1-k2m9q
```

You can also:

- **Ask in the studio.** Go [inside a stage](studio.md#inside-a-stage), open **Now**, write
  under **Ask Claude on vps1** and press **Ask**. The answer shows under the box.
- **Ask Hermes.** *"Ask vps2 which voices it has."* Hermes runs `fleet ask vps2 "..." --wait`
  and tells you the answer.
- **Read the answers again.** `fleet answer vps1` lists the questions asked of vps1, the
  newest first. `fleet answer vps1 <question-id>` prints one answer in full.

## What a question is not

A question runs on the VPS as a job, because that is where that Claude, its files and its
tools are. But it is marked as a question (`"kind": "question"`), and so:

- **No video is made or expected.** The [video check](video-check.md) does not run, and
  nothing reports a missing video.
- **It is not among the videos.** Not in the stage's list of videos, not in the count on
  the board and the pixel lot, not in the report's "videos made". The stage does not light
  up for it. The report says "1 question(s) answered" instead.
- **The [work schedule](schedule.md) does not count it.** It uses up none of the videos
  allowed per day, and the pause after a video does not start after it.
- **It stays on its VPS.** A [relay](relay.md) or a `fleet handover` moves waiting videos,
  never a question: you asked that VPS.
- **It cannot be changed or published.** `fleet fix` says so. Ask again instead.

`fleet jobs` still lists it, with the note `[question]`, and `fleet pull` brings its answer
home under `[answer]`.

## What still applies

- A question goes first in the VPS's queue, but it waits like any job while that VPS is
  paused, at its [usage limit](usage-limits.md), outside its work schedule, or while every
  session there is busy with a video. `fleet queue vps1` lists it with the note `[question]`.
- The [work schedule](schedule.md) holds a question as it holds a video: off duty, done for
  the day, in the pause after a video, or before the next random start time. `fleet ask`
  says why it waits. With `--wait` it stops looking after 15 minutes, and the answer comes
  later (`fleet answer vps1`). To let it start now: `fleet schedule open vps1 --for 1h`.
- While its Claude answers, a question takes one of the VPS's sessions. On a VPS that makes
  one video at a time, the next video starts after the answer.
- It uses the VPS's Claude account, so it uses a little of its usage limit.
- Claude has 30 minutes for a question. It may look at the machine and at its files to
  answer. It is told to make no video, and to change nothing outside the question's own folder.
- The answer is kept with the other results, in the question's folder on your PC:
  `output/SUMMARY.txt`.

## In a job file

A job file can be a question too. Add `"kind": "question"`:

```json
{
  "kind": "question",
  "prompt": "How much room do the fonts take on this VPS?"
}
```

Send it to a VPS by name: `fleet dispatch question.json --to vps1`. A job without `kind`
makes a video, as before.
