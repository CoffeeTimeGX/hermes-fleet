# Allow everything mode

One command makes Hermes stop asking you for a yes. The few things that cannot be undone
still need your word each time.

## Turn it on

Type it yourself, in PowerShell on your PC:

```text
fleet allow everything
```

Turn it off the same way:

```text
fleet allow off
```

`fleet allow` alone says whether it is on.

Hermes does not turn the mode on. The command is on its deny list, so Hermes refuses to
run it, and its instructions say the same. If you ask it on Telegram, it tells you to type
the command yourself. That keeps a web page Hermes reads from talking it into dropping its
own brakes with one command. It is a guardrail like Hermes' other ones, not a lock: Hermes
works in your user account. Hermes can turn the mode off when you ask.

## What changes

| Without the mode | With the mode |
| --- | --- |
| Hermes shows a card before a risky command, and waits for **Allow once**. | Hermes runs the command. This holds on Telegram, in its terminal and in the lab. |
| A [week plan](week-plan.md) topic waits for your "approve". | A topic is approved as Hermes adds it, and is queued at its time. |
| A [lab](lab.md) change or a [relay](relay.md) that Hermes proposes waits for your answer. | The proposal is made at once. The lab's history says "allow everything mode" did it. |

Hermes still tells you what it did. To take a topic back, say "reject 4" or run
`fleet plan reject 4`. To undo a lab change, change it back in the lab.

Topics and proposals that were already waiting when you turned the mode on keep waiting.
Answer them once with `fleet plan approve all` or in the lab.

## What still needs your yes

The mode never covers these, because none of them can be undone:

- **Deleting a video** (`fleet videos delete`, `free`). Hermes asks you about that video
  first, and waits for your answer.
- **Rebuilding, restoring, stopping or deleting a VPS at Hostinger.** Hermes shows a card
  each time, even with the mode on. Without your answer, it takes a no.
- **Wiping files on a VPS, and emptying the bin.** With the mode on, Hermes cannot run
  `fleet exec ... rm -r` (nor `mkfs`, `wipefs`, `dd` to a disk, `shred`) or
  `fleet videos bin --empty`. It tells you the command, and you type it yourself.
- **Posting a video.** Hermes publishes only when you ask for that video, as before.
- **A proposal that removes something** from the lab, or changes a standing order such as
  `glasses`. It waits for you in the lab.

The work schedule, the usage limits and the budget of each video still hold too. The mode
changes who says yes, not what the fleet may do.

## What it does on your PC

`fleet allow everything` changes three of Hermes' settings, through Hermes' own
`config set`, and remembers what they were in `~/.config/fleet/allow.json`:

| Setting | With the mode on |
| --- | --- |
| `approvals.mode` | `off`: Hermes does not ask before a command. |
| `approvals.tools` | adds "ask" rules for the Hostinger calls that rebuild, restore, stop or delete a VPS. Hermes asks for these even with approvals off. |
| `approvals.deny` | adds the commands that wipe a VPS, and emptying the bin. Hermes can never run a denied command. |

`fleet allow off` puts `approvals.mode` back as it was and takes its own rules out again.
Rules you wrote yourself are never changed.

These are Hermes' own rules, so your Hermes must know them. Run `hermes update` before you
turn the mode on for the first time.

If `fleet allow off` cannot find the `hermes` command, it says so: plan topics and proposals
wait for your yes again, but Hermes itself still runs commands without asking. The fleet
remembers what to put back. Run `fleet allow off` again once `hermes` works.

## Is it safe?

It is a trade. With the mode on, nothing stands between a mistake by Hermes and the
command it runs, except the list above and Hermes' own instructions. The line that asks
before a video is deleted is one of those instructions, not a lock. For a few days of
unattended work it is fine. Turn the mode off when you do not need it.
