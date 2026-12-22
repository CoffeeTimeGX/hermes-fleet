# The lab

The lab is where you decide what the fleet's Claude sessions work with. It holds the
skills, subagents, standing orders, tools, MCP servers and harness settings that every
job gets, for every channel or only for some. At its hologram you talk with Hermes, the
director, by typing or by voice, and you watch it work step by step.

![The lab: the room on the left, the console on the right, and Hermes asking before it queues a video](../assets/lab.png)

The lab is a building on the studio's [pixel lot](studio.md#the-pixel-lot), and a page of
its own. A change in the lab goes into the next jobs of its channels. It changes nothing
on the VPSs, and jobs already queued keep what they had.

The lab also holds the relay switchboard, where you move a VPS's work to other VPSs from
its next video on, with everything the lab gives its channels. That is the one part of
the lab that acts on the VPSs, and only when you start or end a relay. See
[The relay](relay.md).

## Go in

In a terminal on your PC (PowerShell on Windows):

```
fleet studio
```

```
Fleet studio: http://127.0.0.1:8740/  (pixel lot: http://127.0.0.1:8740/pixel.html, the lab: http://127.0.0.1:8740/lab.html)
It looks at the VPSs every 20 seconds. Only five places change anything, and only
from this computer: the lab (what the next jobs get), the inside of a stage, where you
say what its videos are about, ask for a change to one, and can delete one (its VPS lets
it go once this computer has it, and this computer keeps its copy in a bin for 30 days),
the zeppelin, where you answer Hermes' pitches, the box office, whose safe keeps the keys
and sign-ins it reads your videos' numbers with, and the biplane, where you keep the niche
scout's list and can give a niche to a VPS.
Press Ctrl+C to stop it.
```

Then go in one of these ways:

- On the board, click **The lab**, under **Pixel lot**.
- On the pixel lot, the lab is the building with the glass dome after the last stage.
  Click Mira, the lab chief, at its door, or pick her on the call sheet. Then click
  **Enter the lab**. A double click on the building goes straight in.
- Open `http://127.0.0.1:8740/lab.html`.

![Mira's card on the pixel lot: a proposal from Hermes waits, and the Enter the lab button](../assets/studio-pixel-lab.png)

When Hermes proposes a change, the lamp over the lab's door blinks amber, and Mira holds
up how many proposals wait.

### The airlock

Going in, the lot dives into the lab's door. Two blast doors slam shut, a scan checks
you and says ACCESS GRANTED, and the doors open on a dark lab that powers up.
**Exit to the lot** does it the other way: the doors seal, and the lot opens again around
the lab.

The lab opens in the same page, over the lot or the board. Nothing reloads, so the lot
stays in full screen, with the doors and the lab in it. The lot rests while you are in the
lab, and its sounds pause.

- Any key or click skips it.
- The browser's **Back** button closes the lab and takes you back to where you were.
- **Board** in the lab takes you to the board, and **Pixel lot** to the lot.
- If your device is set to reduce motion, it is a short fade.
- You hear it only when the lot's sound is on: **Sound on**, on the pixel lot or in the
  lab. The sounds are made in the page, or come from [your own sound pack](studio.md#your-own-sounds).
- A link you open in a new tab goes straight in, without the airlock.
- Where a page cannot hold the lab, the lab opens as a page of its own after the doors
  shut. Full screen ends then.

### Who is there

Hermes, in the hologram, looks at your pointer. The lab assistant comes in behind you and walks to
the station you open. Drones fly out from their bay, look something over and come back, and a cat
rides the cleaning robot. If your device is set to reduce motion, they all stay still.

### Full screen

Click **Full screen** at the top right of the room, or press F. The lab fills the screen,
and the console is under it: scroll down to reach it. When you click a station, the page
scrolls down to its tab on its own. To leave, click **Exit full screen**, or press F or
Esc.

Full screen is the same as the lot's. Go in from the lot in full screen, and the lab opens
in full screen. Leave full screen in the lab, and the lot is out of it too when you go
back.

### Sound

With the sound on, you hear the lab: its air, the fans of the server rack and the bubbling
of the channel pods. The hologram hums, louder while Hermes works or listens to you.

| You hear | It means |
| --- | --- |
| A short beep | Hermes listens: you pressed **Talk**. |
| A ping | Hermes answered. |
| Two beeps | Hermes asks you something, or a new proposal came in. |
| The log printer | A change was saved. |
| A switch clicking off | A change could not be saved, or Hermes ran into an error. |

**Sound on** and **Sound off** are the same switch as the lot's: turn it on in either
place. The sounds are recordings made with Lumina SFX, like the lot's, in
`home/studio/sounds/`, and [your own](studio.md#your-own-sounds) can take their place. Browsers play sound only after you click, tap or press a key, so a
lab opened on its own page stays quiet until you do.

## The stations

Everything in the lab has its place in the room. Point at a station to see its name, and
click it to open it in the console on the right. The tabs at the top of the console open
the same things.

| Station | Tab | What is there |
| --- | --- | --- |
| Hermes, the hologram in the middle | **Hermes** | Your conversation with Hermes. See [Talk with Hermes](#talk-with-hermes). |
| The skill shelves | **Skills** | The lab's skills, the skills every VPS has, and Hermes' own skills. |
| The drone bay | **Subagents** | Helpers that a job's session can hand work to. |
| The orders board | **Orders** | Standing orders: rules that every job of their channels follows. |
| The tool wall | **Tools & MCP** | Claude Code's tools, to switch on and off. |
| The server rack | **Tools & MCP** | MCP servers: tools from outside, such as a web search. |
| The harness rig | **Harness** | How each job runs: model, effort, budget and more. |
| The channel pods | **Harness** | What each channel's next job gets, and what its jobs used in the last 7 days. |
| The relay switchboard, in front of the server rack | **Relay** | Move a VPS's work to other VPSs, from its next video on. Each VPS has a jack in its stage's colour, and a cord runs through your PC for each relay that is on. See [The relay](relay.md). |
| The routine clock | **Routines** | What Hermes does on its own, on a schedule. |
| The approvals desk | **Proposals** | The changes Hermes proposes, for your yes or no. |
| The log printer | **Log** | What changed, when, and who changed it. |
| The airlock | | Back to the lot. |

The hologram shows what Hermes does: two sparks circle it while Hermes works, it turns
green while it listens to you, and it turns amber with a blinking **!** when Hermes asks you
something.

## What you can put in the lab

Each part has a name of lowercase letters, digits and dashes, like `hook-writer`. Add one
with the button of its tab, such as **Add a skill**. **Edit**, **Remove** and
**Ask Hermes** are on each part.

**Skills.** A skill is a set of instructions that Claude uses when a task fits it. Give
it a description in a sentence: Claude reads the description to decide when to use the
skill. Then write its instructions, or paste a whole `SKILL.md`.

**Subagents.** A subagent is a helper that the job's session hands a part of the work to,
such as a fact checker. It has its own instructions, the tools it may use (like
`Read, WebSearch`) and its model: `sonnet`, `opus`, `haiku`, `inherit` or a model id.
Give it only the tools it needs.

**Standing orders.** Rules that every job of their channels follows, like a house style:
*"Warm and curious, never clickbait. Say where a fact comes from."* Claude Code reads them
at the start of each job, and checks the finished video against them.

One standing order is there from the start, `glasses`, for every channel: the people and animals in
every video wear sunglasses, or goggles or a dive mask when the scene is under water. It goes with
every job, like the ones you add. Edit it, switch it off for a channel, or remove it, like any
other: once removed, it does not come back.

**Tools.** Claude Code's own tools: `Bash`, `Read`, `Edit`, `Write`, `WebSearch`,
`WebFetch`, `Agent`, `Skill`, `Monitor`, `Workflow` and `NotebookEdit`. Every tool is on
until you switch it off. You can also switch off a narrower rule, like `Bash(curl *)`, or
one tool of an MCP server, like `mcp__brave-search__brave_web_search`.

**MCP servers.** An MCP server gives the jobs tools from outside. It is either a program
that the job starts on the VPS (type `stdio`, with a command such as `npx`), or an
address (type `http` or `sse`). The Node.js that `fleet skills install` puts on each VPS
includes `npx`.

A key never goes into the lab. Write `${NAME}` instead, and put the value in the VPS's
Claude credential file on your PC. For example, for the Brave Search server on `vps2`:

1. In the lab, add the MCP server `brave-search`: command `npx`, arguments
   `-y @brave/brave-search-mcp-server`, environment `BRAVE_API_KEY=${BRAVE_API_KEY}`.
2. In `~/.config/fleet/secrets/vps2/claude.env` on your PC, add a line
   `BRAVE_API_KEY=` followed by your key.
3. Send the file to the VPS:

    ```
    fleet secrets push claude vps2
    ```

**VPS skills.** The skills every VPS has, such as Lumina SFX for sound effects (see
[VPS skills](../providers/skills.md)). They stay installed. The lab can switch one off for
some channels, so that their jobs do not use it.

**The harness.** How each job runs:

| Setting | What it sets |
| --- | --- |
| Model | The Claude model, such as `opus` or `sonnet`. |
| Effort | How hard the model thinks: `low`, `medium`, `high`, `xhigh`, `max` or `ultracode`. |
| Budget | The most a video may use, in US dollars, as Claude Code counts it. |
| Turns | The most turns a session may take. |
| Timeout | The most minutes a job may run. |
| Mode | The permission mode: `bypassPermissions`, `dontAsk` or `acceptEdits`. |

The settings for every channel come first, and a channel's own settings win over them.
Both win over each job file's own values. Leave a box empty to let the job decide. See
[Job format](job-format.md#fields) for what each one means.

### For every channel, or only some

Each part is on for every channel, on for some, on for all but some, or off. Under each
part, the **Channels** chips show where it is on. Click a chip to switch the part on or
off for that channel. **Turn off**, **Turn on** and **On everywhere** change it for every
channel at once.

**The channel pods**, in the **Harness** tab, show what each channel's next job gets, and
how many videos its jobs made in the last 7 days, with about how many dollars of usage
Claude Code counted. With a subscription, the dollars show the size of the work, not a
bill.

## What a job gets

When a job is sent, your PC writes the lab's parts for its channel into the job. That
happens with `fleet dispatch`, with the [week plan](week-plan.md), with
`fleet trends go` and with `fleet retry`. Nothing is installed on the VPS: each part goes
into the job's own workspace.

| In the lab | In the job's workspace on the VPS |
| --- | --- |
| A skill | `.claude/skills/NAME/SKILL.md` |
| A subagent | `.claude/agents/NAME.md` |
| Standing orders | `.claude/rules/lab-NAME.md` |
| MCP servers | `.mcp.json`, together with the job's own servers |
| Tools and VPS skills switched off, and the MCP servers allowed | `.claude/settings.local.json`, together with the job's own settings |
| The harness | The job's `model`, `effort`, `max_budget_usd`, `max_turns`, `timeout_minutes` and `permission_mode` |

- Jobs already queued keep what they had. `fleet handover` moves a job as it is.
- `fleet retry` sends the job again with the lab as it is now.
- To keep the lab out of a job, put `"lab": false` in its job file.
- The job file on the VPS lists what the lab gave it, under `lab`.

To see what a channel's next job gets, look at its pod, or run:

```
fleet lab kit History
```

```
A History job gets from the lab:
  .claude/skills/hook-writer/SKILL.md
  .claude/agents/fact-checker.md
  .claude/agents/thumbnail-critic.md
  .claude/rules/lab-brand-voice.md
  .claude/rules/lab-sources.md
  MCP server brave-search
  no NotebookEdit
  budget $5.00 a video, effort high
```

A tool switched off becomes a deny rule in the job's `.claude/settings.local.json`. Claude
Code applies deny rules in every permission mode, `bypassPermissions` included, so the
job's session does not get that tool. It is a setting in the job's own folder, though:
see [Security](../reference/security.md#the-lab) for what that means.

## Hermes proposes, you approve

Hermes may suggest a change to the lab, with a reason in a sentence. The proposal waits on
the approvals desk, in the **Proposals** tab, and the lamp over the lab's door on the
pixel lot blinks amber.

- **Approve** makes the change. **Reject** drops it.
- You can answer in the terminal too, with `fleet lab approve 3` or `fleet lab reject 3`,
  or tell Hermes *"lab approve 3"*.
- A proposal nobody answers expires after 14 days.

Hermes never changes the lab by itself. It changes it only when you ask for that change
in so many words, like *"turn off WebSearch for Cooking"*. Hermes proposes a relay the
same way, and it starts only when you approve it (see
[Hermes proposes, you decide](relay.md#hermes-proposes-you-decide)).

## Hermes' skills and routines

**Hermes' skills** are in the **Skills** tab, under the lab's skills and the VPS skills:
what Hermes itself knows. The lab can add, change and switch the Hermes skills it made. It
keeps them in a folder of their own, `skills/fleet-lab/` in the director's Hermes folder.
To switch one of Hermes' other skills, ask Hermes at the hologram, or run
`hermes -p director skills config`. Hermes reads the list of its skills when a
conversation starts: press **New conversation** at the hologram so that it sees a new one
at once.

**Routines** are Hermes' scheduled jobs, such as the scheduled checks. **Pause** stops
one, **Turn on** starts it again, and **Run now** runs it at once. To make a new routine,
ask Hermes at the hologram.

## Talk with Hermes

The hologram is a third way to talk with Hermes, beside its terminal and Telegram. You can
have its conversation [on your phone](#on-your-phone-with-telegram) too. Click
Hermes in the middle of the lab, or the **Hermes** tab. Type in the box and press Enter
(Shift+Enter makes a new line), or click **Talk** and speak.

Hermes is the same director as on Telegram, with the same model, skills and rules. It
works in the repository folder, as in its terminal. With each message, the lab tells
Hermes that you write from the lab, so that it keeps its answers short and plain.

**Ask Hermes** on a part takes you to the hologram with that part in mind: the line
*About the skill hook-writer* under the box goes with your message. Click **×** on it to
leave it out.

**Live mode** is the usual one. You see Hermes' answer as it writes it, and what it does
for the answer. **Stop** ends an answer early.
**New conversation** starts afresh; otherwise the conversation goes on where it was, even
after the studio restarts.

**Open what Hermes did.** While Hermes works, its steps show one under the other, with its
thinking in grey italics. When the answer comes, they fold into one line, like
*Worked for 12 s · 3 steps*.

- Click that line to open the steps again.
- Click a step, like `fleet lab kit History`, to see what Hermes ran or asked for, and
  what came back. A change to a file shows the old lines in red and the new ones in green.
- Tick **Keep Hermes' steps open** under the box to leave every answer's steps open.

![An answer's steps, open: what Hermes ran, what came back, and a change to a file](../assets/lab-steps.png)

**Ask the next thing while Hermes works.** You do not have to wait for the answer. While
Hermes works, **Send** becomes **Queue**: your message waits under the conversation, and
Hermes gets it when it has finished. Up to 10 messages wait, in the order you wrote them.
Click **×** on one to take it back. **Stop** ends only the answer Hermes is on: the next
message then takes its turn.

**When Hermes asks.** Before a risky command or a change to a file, Hermes asks you in a
card: what it wants to do, and the command. **Allow once** lets it go ahead, **Deny**
stops it. The card stays open as long as Hermes waits for an answer (its
`approvals.timeout` setting, 5 minutes unless you changed it). Then Hermes takes silence
as a no. The lab offers no "always allow": to allow a command for good, use Hermes' own
settings.

**Basic mode.** Live mode needs Hermes' support for ACP, the Agent Client Protocol. When
it is missing, the lab says so under Hermes' name and uses basic mode: each answer comes
whole, after Hermes has finished. In basic mode Hermes cannot ask you, so a risky command
does not run. Hermes says what it wanted to run instead.

To check for ACP support, in PowerShell:

```
hermes -p director acp --check
```

It prints `OK` when the support is there. Hermes' Windows installer includes it. If it is
missing, add it as [Hermes' ACP guide](https://hermesagent.com/docs/user-guide/features/acp)
says. On Linux and macOS:

```
cd ~/.hermes/hermes-agent && python -c "import pm; pm.sync_venv(['acp'], explicit=True)"
```

Then stop the studio with Ctrl+C and start it again.

### On your phone, with Telegram

You can follow the lab's conversation from your phone, and write to Hermes from there.
It is the same conversation: what you say in the lab shows in Telegram, and what you
write in Telegram shows in the lab.

It needs a Telegram bot of its own. Telegram lets only one program read a bot's messages,
and the director's bot is read by Hermes' gateway (see [Telegram](../home/telegram.md)).
So make a second bot for the lab:

1. In Telegram, open **@BotFather** and send `/newbot`. Choose a name, like *Fleet Lab*,
   and a username that ends in `bot`. BotFather answers with a token like
   `7123456789:AAF...`.
2. In the lab, at the hologram, click **Connect Telegram** under the box. Paste the token
   and click **Connect**.
3. The lab shows a link like `https://t.me/your_lab_bot?start=...`. Open it on your phone
   and press **Start**. The link works for 15 minutes.

The lab then says *This conversation is also in your chat with @your_lab_bot*.

On Telegram you get:

- What you say in the lab, and Hermes' answers.
- Hermes' steps, in one message that folds: tap it to open the steps, each with the start
  of what came back. Send `/steps off` to leave the steps out, or untick
  **Show Hermes' steps there too** in the lab.
- Hermes' questions before a risky command, with **Allow once** and **Deny** buttons. An
  answer in the lab closes the buttons on Telegram, and the other way round.

| You send | It does |
| --- | --- |
| Any text | Goes to Hermes. While Hermes works, it waits for its turn. |
| `/stop` | Stops the answer Hermes is on. |
| `/new` | Starts a new conversation. |
| `/status` | Says whether Hermes is working, and how many questions wait for you. |
| `/steps off`, `/steps on` | Hides or shows Hermes' steps on Telegram. |

Good to know:

- It works while `fleet studio` runs on your PC. A message you send while the studio is
  off does not reach Hermes: the bot says so when the studio is back, and you send it
  again.
- Only the chat that opened the lab's link is heard. Anyone else who finds the bot gets no
  answer. Do not add the bot to a group.
- The token stays on your PC, in `secrets/lab/telegram.json` next to your other secrets.
  The lab never shows it again.
- **Disconnect** in the lab ends it and removes the token from your PC. To make the token
  useless too, send `/revoke` to @BotFather.

### Voice

Click **Talk**, speak, and the message goes when you stop talking. Click it again to stop
listening. Tick **Read Hermes' answers aloud** to hear the answers. Voice works in browsers
that can turn speech into words, such as Chrome and Edge. Where the browser cannot, the lab
shows no **Talk** button.

Your browser turns your voice into words, not the lab:

- When the browser can do that on your PC, it does, and your voice stays on your PC. The
  line under the box then says *Voice: turned into words on this device*. Some browsers
  first need a voice pack for your language: the lab offers **Get the voice pack** the
  first time.
- Otherwise the browser may send your voice to an online speech service. The lab says so
  before the first time, and you can choose **I will type**.

Hermes' answers are read aloud only by a voice on your device, never by an online voice.
If your device has no voice for your language, the lab says so and stays quiet. What you
type goes only to your PC.

## From another device

With `fleet studio --tailnet`, your phone and your other devices on your tailnet can open
the lab too. They can look, but to change the lab or talk with Hermes they need the lab's
key. The studio prints an address with the key in it:

```
To use the lab, the stages' insides, the zeppelin, the box office and the biplane on another
of your devices, open http://my-pc.tailnet-name.ts.net:8740/lab.html#key=...
and go on from there. Keep that address to yourself: it lets the device change the lab
and the subjects, change and delete videos, answer pitches, fill the box office's safe,
change the niche scout's list and talk to Hermes (it works until the studio stops).
```

Open that address on the device. The lab keeps the key for that browser tab only, and
takes it out of the address bar. The insides of the stages, the zeppelin, the box office
and the biplane use the same key, when you go to them from the lab in that tab. Each time the studio starts, it makes a new key. Your
PC itself needs no key.

## The `fleet lab` command

Everything in the lab works from the terminal too. Hermes uses the same command.

| Command | What it does |
| --- | --- |
| `fleet lab` | Shows the lab, and the proposals that wait. |
| `fleet lab kit History` | What a History job gets. |
| `fleet lab add skill hook-writer --file hook.md` | Adds a skill from a file. `--about`, `--body`, `--channel` and `--off` work too. |
| `fleet lab edit skill hook-writer --body "..."` | Changes a part. |
| `fleet lab remove skill hook-writer` | Removes a part. |
| `fleet lab off tool WebSearch --channel Cooking` | Switches a tool off for one channel. Without `--channel`, for every channel. |
| `fleet lab on tool WebSearch` | Switches it on everywhere again. |
| `fleet lab set budget=5 effort=high` | Sets the harness for every channel. `--channel History` sets one channel's. `budget=` clears a setting. |
| `fleet lab approve 3`, `fleet lab reject 3` | Answers a proposal. A relay that Hermes proposed starts when you approve it. |
| `fleet lab history` | The last changes, and who made them. |

All the options are in the [command reference](../reference/cli.md#fleet-lab).

## Where it is kept

The lab is one file, `lab/lab.json`, next to `fleet.ini` (`~/.config/fleet/` on your PC).
It keeps the last 300 changes. The relays on now and their log are in `lab/relay.json`. Back it up with the rest of that folder. The conversation
at the hologram is in `lab/hermes.json` (the conversation's id) and in Hermes' own
session history. The Telegram bot of the lab's conversation is in `secrets/lab/telegram.json`.

## If something looks wrong

| You see | Do this |
| --- | --- |
| *This is an example lab with made-up parts* | The page was opened as a plain file. Run `fleet studio` and open the lab from there. |
| *Talking needs the lab's key on this device* | Open the address with `#key=` that `fleet studio --tailnet` printed. After a restart of the studio, use the new address. |
| *Hermes is not installed on this computer* | Install Hermes, then run `fleet init`. See [Getting started](../getting-started.md). |
| *Basic line: each answer comes whole* | Hermes has no ACP support. See [Basic mode](#talk-with-hermes). |
| *Closed: Hermes stopped waiting and took it as a no* | You did not answer in time. Ask Hermes again. |
| *Another program reads this bot's messages* | The lab's bot is used somewhere else too, such as by Hermes' gateway or a second studio. Make a bot only for the lab. See [On your phone, with Telegram](#on-your-phone-with-telegram). |
| *that is the director's own bot* | You pasted the token of the bot that Hermes' gateway reads. Make a second bot with @BotFather for the lab. |
| *Telegram says the bot may not write to you* | Open the chat with the lab's bot on your phone and press **Start**. |
| Nothing arrives on Telegram | `fleet studio` must run on your PC. Look under the box at the hologram: the lab says there what went wrong. |
| There is no **Talk** button | This browser cannot turn speech into words. Use Chrome or Edge, or type. |
| *Voice: the browser may not use the microphone* | Allow the microphone in the browser's address bar. |
| *I can't read the lab's file* (Mira on the lot), or `fleet dispatch` says `lab.json cannot be read` | The file is damaged. Restore it from a backup, or move it away to start an empty lab. No job is sent until the lab can be read, so that its switches always hold. |
| A change does not show in a job | Jobs already queued keep what they had. Send the job again with `fleet retry`, or wait for the next one. |
| An MCP server in a job says its key is missing or wrong | The VPS's `claude.env` has no value for the `${NAME}` the server uses. Add it on your PC, then run `fleet secrets push claude vps2` (with that VPS's name). |
