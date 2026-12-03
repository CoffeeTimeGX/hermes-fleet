# The relay

The relay moves a VPS's work to other VPSs, from its next video on. Use it when a VPS is
at its weekly usage limit, needs a repair, or is gone for a while. A video that has
started always finishes where it started: only the videos still waiting in a queue move,
and the new ones go straight to the new VPS.

Everything goes through your PC. A VPS never talks to another VPS: your PC takes a
queued video from one and gives it to the other, the same way `fleet handover` does.

```
fleet relay vps1 to vps2 --why "vps1 is at its weekly limit until Friday"
```

```
Space Facts is relayed: its new videos go to vps2 instead of vps1.
  BRAVE_API_KEY went to ~/fleet/relay/space-facts/ on vps2, for Space Facts's jobs only
  moved 20261203-091500-space-facts-k2x9a (channel Space Facts) from vps1 to vps2
  stays on vps1: 20261203-080000-space-facts-p0d3c (it is being made there now, so it finishes there)
It lasts until you end it: fleet relay end vps1
```

A relay lasts until you end it. Nothing starts or ends one by itself.

## What goes with the work

A relayed channel works on its new VPS just as it did on its own:

- **The lab.** Its skills, subagents, standing orders, tool switches, MCP servers and
  harness go into every job when it is sent, wherever it goes. See [The lab](lab.md).
- **The VPS skills**, such as `lumina-sfx`, are on every VPS (`fleet skills install`).
  The relay checks that the new VPS has the ones the channel uses.
- **The keys of its MCP servers.** The lab's MCP servers name their keys, like
  `${BRAVE_API_KEY}`. The relay takes those keys from the old VPS's key file on your PC
  (`secrets\vps1\claude.env`) and puts them in the relay's own folder on the new VPS.
  See [Keys](#keys).
- **Its Claude account does not.** Each VPS keeps working on its own Claude account. A
  relay never moves `CLAUDE_*` or `ANTHROPIC_*` values, or the fleet's own settings.

The new VPS's own work is never touched. The relayed channel works in a folder of its
own there, `~/fleet/relay/<channel>/`, apart from the VPS's own jobs in `~/fleet/work/`.
Its keys are for its own jobs only.

## Start one in the lab

In the lab, click the relay switchboard, or open the **Relay** tab. Each VPS has a jack
in its stage's colour, and your PC sits in the middle: a relay that is on draws a cord
from the VPS it takes work from, through your PC, to each VPS it gives it to.

1. Under **Start a relay**, pick **Whose work moves**: all the work of a VPS, or one
   channel. Or click **Relay its work…** on a VPS's card.
2. Under **Where it goes**, pick one VPS, several, or **All the others**. With several,
   the least busy one takes each video.
3. Write **Why**, if you like. It is kept with the relay.
4. Click **Look first**. Your PC asks the VPSs what waits in their queues and whether the
   new VPS is ready. It shows the plan in words: what moves, what stays and why, which
   keys go, and what to fix first. Nothing has changed yet.
5. Click **Start the relay**.

**Relays on now** lists each relay with **End it**, which also looks first, then
**End the relay**. The **Relay log** says who started or ended what, and when.

## Start one with a command

In a terminal on your PC (PowerShell on Windows). Look first with `--dry-run`:

```
fleet relay vps1 to vps2 --dry-run
```

Then start it:

```
fleet relay vps1 to vps2 --why "vps1 is at its weekly limit until Friday"
```

| You type | What moves |
| --- | --- |
| `fleet relay vps1 to vps2` | Every channel vps1 makes, its own and any relayed to it, goes to vps2. |
| `fleet relay vps1 to vps2,vps3` | The same, shared: the least busy of vps2 and vps3 takes each video. |
| `fleet relay vps1 to all` | The same, to every other enabled VPS. |
| `fleet relay "Space Facts" to vps2` | Only that channel. |
| `fleet relay vps2 to vps3` | When vps2 makes a relayed channel, it goes on to vps3, with vps2's own channels. |
| `fleet relay vps1 to vps3` | When vps1's work is relayed already, vps3 takes some of it too. |

`fleet relay` alone lists the relays on now, and `fleet relay history` what happened.

## What it checks first

The relay starts only when each new VPS:

- answers your PC,
- has a worker that knows relays (if not, run `fleet sync vps2` first),
- offers Claude, and Claude is ready there (not broken: a usage limit is fine, the videos
  wait there until it ends).

It also checks each VPS skill the channel uses. When one is missing on the new VPS, it
says `FIX FIRST: vps2 lacks the VPS skill lumina-sfx ... fleet skills install vps2`.
Install it, or start the relay anyway with `--anyway` (in the lab, **Start it anyway**).

Notes tell you what does not stop it: the new VPS's schedule, a usage limit there, a key
that the old VPS's key file does not hold either, or a VPS that does not answer. A VPS
that does not answer keeps its queued videos for now: run the same `fleet relay` again
later, and it moves them.

## Keys

The keys a relay takes are the ones the channel's MCP servers name in the lab. They come
from the key file of the VPS the channel leaves, on your PC (`fleet secrets`). They go to
`~/fleet/relay/<channel>/keys.env` on each new VPS, readable by the `fleet` user only.
`fleet relay` and the lab show their names, never their values.

They stay in step by themselves:

- After you change a key in the old VPS's key file, run `fleet secrets push claude vps1`
  as usual. It also gives the relay's VPSs the new one.
- After you add or remove an MCP server for a relayed channel in the lab, its next
  `fleet dispatch` gives the relay's VPSs the keys it names now.
- When the relay ends, the keys go from the new VPS once its last relayed video there is
  done.

When the new VPS has a key of the same name in its own key file, the relayed channel's
jobs use the old VPS's, and the new VPS's own jobs keep its own. The relay says so.

## Where the videos go

While a relay is on:

- `fleet dispatch`, the week plan and the trend pitches send the channel's videos to the
  relay's VPSs. A planned video that a trend shift kept on the old VPS goes there too.
- `fleet pull` brings them home as usual, to the folder of the VPS that made them, such
  as `fleet-results\vps2\<job-id>\`.
- In the studio, the inside of each stage shows what is relayed to it and from it. See
  [Inside a stage](studio.md#inside-a-stage).
- When every VPS of a relay is off (`enabled = false` in `fleet.ini`), the channel's new
  videos are refused with a note, not sent back by themselves. Turn one back on, or end
  the relay.

## End it

```
fleet relay end vps1
```

```
Space Facts: its new videos go to vps1 again
  moved 20261204-101500-space-facts-r7m2q (channel Space Facts) from vps2 to vps1
```

Name the VPS the work came from, or the channel: `fleet relay end "Space Facts"`. Add
`--dry-run` to see what it would do first.

The videos the relay brought that have not started go back to their own VPS. A video
being made on the relay's VPS finishes there. A video that did not come with the relay,
such as one you sent to that VPS by name before the relay began, stays where it is.

## Hermes proposes, you decide

Hermes never starts or ends a relay. When a VPS is stuck, for example at its weekly usage
limit, Hermes tells you and can propose one:

```
fleet relay propose vps1 to vps2 --why "vps1 is at its weekly limit until Friday"
```

The proposal waits in the lab, under **Proposals**, and nothing moves. When you approve
it in the lab, or with `fleet lab approve 4`, your PC starts the relay. To end one,
Hermes proposes `fleet relay propose end vps1 --why "..."` the same way.

## On the VPS

| Path | What it is |
| --- | --- |
| `~/fleet/relay/<channel>/<job-id>/` | A relayed job's workspace. |
| `~/fleet/work/<job-id>` | A link to it, so logs, `fleet pull` and the studio find it where they always do. |
| `~/fleet/relay/<channel>/keys.env` | The keys of the channel's MCP servers, for its jobs only. |

Deleting a relayed video deletes its folder in the relay too. See
[Worker reference](../reference/worker.md).

## If something looks wrong

| You see | Do this |
| --- | --- |
| `cannot keep a relayed channel in a folder of its own yet: run fleet sync vps2 first` | Run `fleet sync vps2`, then the relay again. |
| `vps2 does not answer` | Your PC cannot reach vps2: [VPS unreachable](../runbooks/vps-unreachable.md). |
| `on vps2, claude is not ok (no credentials)` | vps2 cannot make videos now. Fix its Claude first: [Claude Code on the VPSs](../providers/claude.md). |
| `... is made on vps2 already, so there is nothing to relay` | That channel already goes there. |
| `vps1 does not answer, so its queued videos stay there for now` | The relay is on: new videos go to the new VPS. Run the same `fleet relay` again later to move the ones left. |
| `the relay did not start` with `FIX FIRST` lines | Fix them, or add `--anyway`. |
| `channel 'Space Facts' is relayed to vps2, which is not enabled` | Turn vps2 back on in `fleet.ini`, or `fleet relay end "Space Facts"`. |
| A relayed video's MCP server finds no key | Add the key to the old VPS's key file on your PC, then `fleet secrets push claude vps1`. |
| `the relay is busy` | A dispatch or another relay runs now. Try again in a minute. |
