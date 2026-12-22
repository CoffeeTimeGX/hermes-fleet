# Subjects

Each VPS makes videos about any subject you like. You write the subject in your own words,
in any language, one for each VPS, and you change it whenever you like. There is no list to
choose from.

## Set a subject

```powershell
fleet subject vps1 "Deep sea creatures"
```

```
vps1 makes videos about: Deep sea creatures
Its channel goes by the VPS's name, vps1, so its plans, numbers and sign-ins stay together when the subject changes. To name it: fleet subject vps1 --channel "My channel"
```

You can also:

- **Type it in the studio.** Run `fleet studio`, go inside a stage, type in the **Subject**
  box at the top, and press **Save**. The language goes in the box beside it.
- **Ask Hermes:** *"vps1 makes videos about old cars from now on."*
- **Take a niche the scout found.** In the [biplane](studio.md#inside-the-biplane), press **Make
  videos about it** on the niche, then the VPS.

`fleet subject` alone lists the subject of every VPS. `fleet subject vps1 --clear` forgets
the one of vps1: its videos are then about what each job says.

A subject has at most 200 characters. It is a line in your inventory, `subject =`, so you can
also write it there with Notepad.

An `&` in a command needs at least two words around it: `"R&B songs"`, not `"R&B"`. PowerShell
drops the quotes around a single word, and Windows then takes the `&` as the start of another
command. In the studio's **Subject** box, you can type anything.

## Choose the language

By default a video is in the language its job asks for, mostly the language you write in. To give
a VPS a language of its own:

```powershell
fleet subject vps1 --language French
```

```
vps1's videos are in French: what is said, the words on screen, the title and the description
It counts from the next video sent there. A video already in its queue stays as it is: fleet jobs vps1 --state inbox shows them
```

Write any language, as you would say it: `French`, `"Moroccan Arabic"`, `"simple English"`. You
can keep writing your jobs in your own language. `--language any` goes back to what each job asks
for.

With it:

- Hermes writes the titles of that VPS's [week plan](week-plan.md) and pitches in that language.
- The [trend looker](trends.md) prefers videos in it, unless you gave it another one with
  `fleet trends watch`.
- [Publishing](publishing.md) tells YouTube the video's language, which helps it show the video
  to the right people and write the right subtitles.

One video in another language: say so in its job, for example *"in English this time"*.

## What follows the subject

| Part | What it does with it |
| --- | --- |
| Each new video | The session on the VPS knows the subject. The job says what the video is, and what the job leaves open stays within the subject. |
| The [week plan](week-plan.md) | Hermes picks next week's topics within it. |
| The [trend looker](trends.md) | It searches YouTube for it. Words you gave with `fleet trends watch` belong to the subject you had then: they rest while you have another one, and come back with it. |
| The [niche scout](niches.md) and the [box office](box-office.md) | They say what each channel is about next to its numbers. |
| The studio | The board, the pixel lot and each room show it. |

## Change it

Give the new one the same way:

```powershell
fleet subject vps1 "Old cars"
```

It counts from the next video sent to that VPS, and nothing is deleted:

- Your finished videos stay where they are.
- A video already in the queue stays as it is. `fleet jobs vps1 --state inbox` shows them, and
  `fleet cancel vps1 <job-id>` drops one.
- Topics already in the week plan stay too. The command says which ones are from before, and how
  to drop them: `fleet plan reject 3-5`.

## The subject and the channel

The **subject** is what the videos are about. The **channel** is the account they go to: its
YouTube, TikTok and Instagram sign-ins, its week plan, its numbers and what the lab gives it
stay under the channel's name.

You only have to give the subject. The channel then goes by the VPS's name, such as `vps1`, so
everything stays together however often the subject changes. In a job or a command, the
channel's name is then `vps1` too:

```powershell
fleet dispatch --channel vps1 --prompt "Make a 60-second short about the giant squid."
```

To give the channel a name of its own:

```powershell
fleet subject vps1 --channel "Coffee Time"
```

Do it before you sign the channel in to YouTube, TikTok or Instagram. What was saved under the
old name stays under it, and the command says what that is.

A channel that several VPSs make, or a VPS that makes several channels, can have a subject in the
channel's own file, `channels/<channel>.json`: `"subject": "Deep sea creatures"`. That one
comes first. `"language": "French"` works the same way. See [each channel's days and time](week-plan.md#each-channels-days-and-time).
