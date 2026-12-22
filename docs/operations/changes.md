# Change a video

A finished video is nearly right, but the captions are too small, or a sentence is wrong. Ask
for the change in your own words. The VPS changes only that, in a copy of the video's project,
so it takes less time and less of your usage limit than making the video again.

```powershell
fleet fix vps1 20261124-090012-space-facts-k2m9q "Make the captions bigger"
```

```
queued 20261124-090012-space-facts-k2m9q-f1 on vps1, first in its queue
  it changes "The secrets of Saturn's rings" (20261124-090012-space-facts-k2m9q): Make the captions bigger
  the video it starts from stays as it is
```

You can also:

- **Ask in the studio.** Go [inside a stage](studio.md#inside-a-stage), find the video, press
  **Ask for a change**, write what should change, and press **Send**.
- **Ask Hermes:** *"Make the captions bigger in the Saturn video."*

The change is a video of its own, with `-f1` at the end of its id (then `-f2`, and so on). It
comes home with the next `fleet pull`, like any other. The first video stays where it is.

## What to write

Say what you want to see or hear, in any language. One request can hold several changes.

| You write | What happens |
| --- | --- |
| `"Make the captions bigger and yellow"` | Only the captions change. |
| `"Cut the first five seconds"` | The video starts later. The rest stays. |
| `"At 0:32 it says 1932, it was 1923"` | The sentence, its voice and its caption are put right. |
| nothing | It fixes what the [video check](video-check.md) found. |

The session keeps the script, the voice, the music and the pictures of the first video, unless
the change needs new ones.

For a whole new idea, a new video is better: send a new job.

## Finish a video that failed

A job ran out of time, or its session stopped halfway. `fleet fix` carries on from what it had
made, instead of starting again:

```powershell
fleet fix vps3 20261124-020011-cooking-a9k2m
```

Add words to say how: `"Render at 1080p, 4K takes too long"`. In the studio, the button on a
failed video is **Finish it**. A job that never started has nothing to finish: use
`fleet retry` for that one.

## Change it again

Ask for the next change on the newest version, the one that ends in `-f1`. The new one then has
both changes. The [daily report](scheduled-checks.md#the-daily-report), the studio and
`fleet jobs` show which video a change belongs to.

While a change waits or runs, `fleet fix` does not take a second one on the same video. Wait,
then ask on the new version. Or cancel the first one and ask for both at once. With `--anyway`
they are made side by side, as two versions.

## What it needs

- **The video must still be on its VPS.** Your PC gets the finished files, not the project they
  were made from. The VPS keeps the project for 7 days after the pull, then deletes it. After
  that, the video can only be made again as a new job.
- **It stays on that VPS.** A change never moves to another VPS with a handover or a relay.
- **It waits like any job**: for the VPS's [schedule](schedule.md) and its
  [usage limit](usage-limits.md). It goes first in the queue.

A video whose change waits or runs cannot be deleted from its VPS. Cancel the change first:
`fleet cancel vps1 <the change's id>`.

## See what it would do

```powershell
fleet fix vps1 <job-id> "Make the captions bigger" --dry-run
```

It prints the new job and what the session would be told, and queues nothing.
