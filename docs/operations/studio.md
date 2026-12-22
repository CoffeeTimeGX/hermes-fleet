# The studio

The studio is a page in your browser that shows the whole fleet at a glance, like a film
lot seen from above. Your PC is the director's office at the top, the private road is
Tailscale, and every VPS is a sound stage with its [subject](subjects.md) on the roof. You see
which VPSs are making a video, what each Claude session is doing right now, what waits,
and what finished today.

It has two views of the same fleet, a lab, an inside for each stage, a zeppelin, a box
office and a biplane, with links at the top of each page:

- **Board**: the fleet as signs, slates and tables, for the facts at a glance.
- **Pixel lot**: the fleet drawn as a pixel-art film lot, where everyone at work stands
  for something real. Click anyone to see the real values behind them.
- **The lab**: a building on the lot, where you control the skills, subagents, tools and
  harness that every job gets, and talk with Hermes at its hologram. See
  [The lab](lab.md).
- **Inside a stage**: the room where one VPS makes its videos. You say what they are about,
  you see every video it made, its memory and its disk, and you can ask for a change to a video
  or delete it. See
  [Inside a stage](#inside-a-stage).
- **The zeppelin**: the trend looker's gondola, over the lot. You see what rises on
  YouTube in each channel's niche and what works on your own channels, and you answer
  Hermes' pitches. See [Inside the zeppelin](#inside-the-zeppelin).
- **The box office**: the cinema next to the lot. You see how each channel's own videos do
  on YouTube, TikTok and Instagram, and you fill its safe with the keys and sign-ins it
  reads with. See [Inside the box office](#inside-the-box-office).
- **The biplane**: the niche scout's cockpit, over the town. You see which niches work on
  YouTube beyond your own channels, with their numbers and example videos, and you keep
  its list of niches or give one to a VPS. See [Inside the biplane](#inside-the-biplane).

Both views have a screening room, where you watch the videos you have collected, and
can play back the last 24 hours.

![The studio board with an example fleet](../assets/studio.png)

The board and the lot only watch: nothing on them changes the fleet. To act, ask the
director, use the `fleet` commands, go into the lab, go inside a stage, board the
zeppelin, go to the box office, or board the biplane. The lab changes what the next jobs
get. Inside a stage you give that VPS its subject, and you can ask for a change to its videos,
pull them and delete them.
Inside the zeppelin you answer Hermes' pitches. In the box office you fill its safe, and count now. In the biplane
you keep the niche scout's list, look now, and give a niche to a VPS. All five work only from
your PC, or with the lab's key.

## Open it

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

Your browser opens the board. Leave the terminal window open: the studio runs as long as
it does, and the page updates by itself. To stop it, press Ctrl+C in that window, or
close it. The VPSs keep working either way.

The director does not open the studio for you, because it keeps running until you stop
it. Ask the director for a status instead when you are away from your PC, or open the
studio on your phone as described below.

## The board

**The buildings** at the top right open the other views: **Pixel lot**, **The lab**, **The
zeppelin**, **The box office**, **The biplane**, and a **Stage** button for each VPS. Each one
opens over the board, so no page loads: **Board** in that view brings you back to the
board where you left it.

**Full screen**, under the buildings, or F, fills the screen with the board. It stays on
when you open another view from the board and when you come back. Esc or **Exit full
screen** leaves it.

**The office** at the top counts the stages by lamp, the jobs that wait, the jobs that
finished today and the jobs that wait to be collected. It also says when the studio last
looked at the VPSs.

**Each stage** is one VPS:

- The **roof** carries the stage number and what the VPS makes videos about: its
  [subject](subjects.md), or its channel when it has none. **Go inside** on it takes you into
  the stage: see [Inside a stage](#inside-a-stage).
- A **slate** for each running job: its title (or id), its channel, the take (the
  attempt, with the usage-limit waits it went through) and how long it has been rolling.
  Under **Now** is the session's latest step, such as *Running: Render the video* or a
  line of what it just wrote, and how long ago that was. The `fleet logs` command
  under it follows that job in a terminal; **Copy** puts it on your clipboard.
- **Waiting at the door**: the jobs queued on this VPS.
- The **lamp** over the door, and the **meters**: jobs done and failed today, finished
  jobs not collected yet, sessions in use, free disk, and whether Claude is ready.

| Lamp | Sign | It means |
| --- | --- | --- |
| Red | **Rolling** | A Claude session is making a video. |
| Green | **Standing by** | Ready. The next job for its channel starts at once. |
| Amber | **On hold** | Its Claude account reached a usage limit. The queue continues by itself after the reset, at the time shown. See [Usage limits](usage-limits.md). |
| Blue ring | **Off duty** | Outside its [work schedule](schedule.md). The stage says when it starts again. Running jobs finish first. |
| Off | **Dark** | The VPS is paused. `fleet resume` starts it again. |
| Off | **No contact** | Your PC cannot reach the VPS. See [VPS unreachable](../runbooks/vps-unreachable.md). |
| Off | **Not set up** | There is no VPS here yet. It needs nothing until you [set one up](../vps/provisioning.md). |
| Yellow and black tape | **Needs a look** | Something needs a fix: the worker stopped, Claude is not ready, or the disk is low. The stage says what. Ask the director, or run `fleet health`. |

**The call board** at the bottom lists every job on the lot: what runs now, what waits,
and what finished in the last 24 hours, with the reason a job waits or failed and
whether a finished job was collected. Times are in the local time of the device you
watch on.

**The last 24 hours**, under the office, has a row for each VPS with its takes of the
last day. The key under it says which colour is which. Click or drag along the strip to
see the board as it stood at that moment: a banner at the top says when, and **Back to
live** returns to now. **Play** runs the day from 24 hours ago, an hour every four
seconds.

**The screening room**, under the stages, shows the videos you have collected with
`fleet pull`, newest first, each with a frame from the video. Click one to watch it in
the page. Esc or **Close** stops it.

## The pixel lot

Click **Pixel lot** at the top of the board. You see the same fleet as a still from a
video game: a film lot in pixel art, seen from above at an angle. People walk, the van
drives its rounds and the lamps blink, all following what the VPSs do.

The lot sits in a small town: mountains and a downtown skyline far off, hills with the
HERMES FLEET sign, blocks of offices, flats and warehouses behind the walls, a boulevard
along the front, and shops, houses and a diner beyond it. The town stands for nothing.
Its cars and passers-by follow the time of day, with more of them at rush hour. Only the
lot and the people on it stand for your fleet.

![The pixel lot with an example fleet](../assets/studio-pixel.png)

Everyone on the lot stands for something real:

- Point at someone to see who they are.
- Click or tap them to open their card: what they stand for, what they say, the real
  values behind them, and the `fleet` command that goes with them. **Copy** puts the
  command on your clipboard.
- The **<** and **>** buttons on the card step through everyone on the lot. Esc closes
  the card.
- The **call sheet** under the picture lists everyone, stage by stage. Pick a name there
  to find that person in the picture. It works with the keyboard and a screen reader too.

![A card on the pixel lot: the director of photography of stage 1 stands for a running job, with its take, its latest step and the fleet logs command](../assets/studio-pixel-card.png){ width="480" }

**Board** at the top takes you back.

### What you see happen

The people on the lot walk, work and talk, each at their own job. When something happens on a
VPS, you see it over its stage for a few seconds:

| You see | It means |
| --- | --- |
| A production assistant walks up the lane and joins the line | A job came into the queue. |
| The crew comes out of the stage door, and a slate claps | A job starts. |
| Confetti by the door | A video is done. |
| A red **CUT!** | A job failed. |
| A coffee break | The stage stops for its usage limit. |
| A building site with a crane | A VPS that is not set up yet. |

The rest is scenery: palms and flags in the wind, the fountain, birds, passing clouds, cats, and
extras in costume who stroll to the red carpet.

### Who is who

Around the lot:

| Who | Where | Stands for | On the card |
| --- | --- | --- | --- |
| Hermes, the director | On the porch of the bungalow | Your PC, where Hermes directs the fleet and the studio runs. | The fleet totals, `fleet status` |
| Iris, the lookout | On the water tower | The studio's regular look at the VPSs: one short SSH round each time. | When she last looked, who answered, `fleet ping` |
| Sam, the gate guard | At the front gate | The private road to the VPSs: your Tailscale network. | Which VPSs your PC cannot reach |
| Rio, the courier | At the pickup bay, or driving the van | Finished videos that wait to be collected on your PC. The van stops at each stage that has some. | How many wait on each VPS, `fleet pull` |
| The marquee | By the red carpet | The newest video finished in the last 24 hours. | Its title, its VPS, and the counts for today |
| The screen | On the lawn, by the marquee | The videos you have collected with `fleet pull`. It shows the newest of each channel in turn. | The video on the screen, its channel and VPS, and **Watch** |
| Nova, the head of development | At the easel by the pitch room, before stage 1 | Your ideas list: notes and features to build into the fleet later, best first. | Every idea in order, the one being pitched marked, `fleet ideas` |
| The trend looker, a zeppelin | Over the lot | The trend looker on your PC: what is rising on YouTube in each channel's niche, and the videos Hermes pitches on it. | The last look, each channel's top find, the pitches, the day's quota, `fleet trends` |
| The box office, a cinema | Across the boulevard, next to the lot | The box office on your PC: how your channels' own videos do on YouTube, TikTok and Instagram. Its marquee shows today's new views and the week's most watched video, and its queue grows with today's views. | The last count, what is set up, the videos counted, today's new views, the week's top video, `fleet boxoffice`, and **Enter the box office** |
| The niche scout, a banner biplane | Circling over the town, lower than the zeppelin | The niche scout on your PC: which niches work on YouTube beyond your own channels. Its banner shows the best niches, one after another. | The last look, the niches on its list, today's searches, the three best niches, `fleet niches`, and **Board the biplane** |
| Mira, the lab chief | At the door of the lab, the building with the glass dome after the last stage | The lab on your PC: what every job works with, and Hermes' proposals to change it. The lamp over the door blinks amber while a proposal waits. | What the lab holds, the proposals that wait, `fleet lab`, and **Enter the lab** |

On each stage:

| Who | Stands for | On the card |
| --- | --- | --- |
| The sound stage, with its number on the front | One VPS and its channels. Its lamp works like the lamp on the board. Double-click it to go inside. | Its lamp, sessions, disk, load and memory, `fleet status vps1`, and **Enter stage 1** |
| The air handler on the roof | How hard the VPS works. The busier it is, the more steam. | Load, memory and disk |
| The stage manager, with a headset | The worker on the VPS that starts each job. | The worker, its heartbeat and the queue, `fleet status vps1` |
| The crew on set | A running job, one person each. Their trade follows the session's latest step (see the next table). | The job, its take, its latest step, `fleet logs vps1 <job-id> -f` |
| Claude, the star | Claude Code on the VPS, signed in with that VPS's own account. On set while a job rolls, in the chair when ready, in the trailer (sign on the door) during a usage limit, a pause or off duty. | Version, how it signed in, whether it is ready, the usage limit |
| Production assistants in line outside | The jobs in the queue, one each. After five, a bubble shows how many more. | The job, its place in line, why it waits, `fleet jobs vps1 --state inbox` |
| A cart driver | A job you asked to move to another VPS. The cart drives it over. | From where to where, `fleet jobs vps1 --state outgoing` |
| The gaffer and the grip, asleep, and the reset clock | A usage limit. The clock shows when it resets. | The limit, since when, and when it resets |
| The night janitor | A paused VPS. | Why it was paused, `fleet resume vps1` |
| The night watchman, on a chair by the door, and the back-at sign | A VPS outside its work schedule. The sign shows when the stage opens again. | Why it is off duty, until when, `fleet schedule show vps1` |
| The electrician, in a hard hat | Something that needs a fix: the worker, Claude not ready, low disk, a reboot for updates, or a stuck handover. | The problem, and `fleet health` or `fleet reboot vps1` |
| The search party, with a flashlight | A VPS your PC cannot reach. | The error, `fleet ping vps1` |
| Film cans in front of the stage | Finished videos on the VPS that are not on your PC yet. | How many, `fleet pull vps1` |
| The dailies board | The videos the VPS finished or failed in the last 24 hours. | The titles, and why a job failed |

The crew's trade shows what the session does right now:

| Crew member | The session's latest step |
| --- | --- |
| Camera operator | It has not taken its first step yet. |
| Director of photography | It said something. The card quotes it. |
| Editor | It runs a command that renders or encodes, such as `ffmpeg`. |
| Technician | It runs another command. |
| Screenwriter | It writes or edits a file. |
| Script supervisor | It reads or searches files. |
| Researcher | It searches the web or reads a web page. |
| Assistant director | It updates its plan. |
| Second unit | It hands a part of the work to a helper. |

### The pitch room

The yellow building with a light bulb on its roof, just before stage 1, holds your ideas
list. Click it, and Nova pitches the list from the top, one idea at a time: the card
types each one, the easel marks its line, and the bulb flashes. A note is pinned on the
side of the building for each idea.

The whole list is in the card. Scroll it to see every idea, and click one to hear it now:
Nova goes on from there. With the keyboard, press Tab to reach the list, then the up
and down arrows.

Nova says where an idea stands in film words: *greenlit* is the next one to build
(`--status next`), *in production* is being built (`building`) and *wrapped* is built
(`built`).

![Nova's card in the pitch room: the first idea pitched, and the whole list below it](../assets/studio-pixel-ideas.png){ width="480" }

To add an idea, tell Hermes on Telegram, for example *"Idea: a weekly summary on Sunday
evenings"*, or run `fleet ideas add`. Until you change the list, it holds the starter
ideas. The first of them, the trend looker, is wrapped: it is the zeppelin over the lot.
See [`fleet ideas`](../reference/cli.md#fleet-ideas).

### The lab

The building with the glass dome, after the last stage, is the lab. Click Mira at its
door, then **Enter the lab**, or double-click the building: you go in through an airlock.
The lab opens over the lot, so full screen stays. Inside you control what every job works
with, and talk with Hermes at the hologram. See [The lab](lab.md).

### The trend looker

The zeppelin that drifts over the lot is the [trend looker](trends.md). It runs on your
PC, beside Hermes, and three times a day looks at what is rising on YouTube in each
channel's niche.

- The board on its side draws a green line that climbs when something rises fast. It
  stays dark until the trend looker has a YouTube key, and shows a red **!** when the
  last look had a problem.
- While a pitch waits for your answer, a banner trails behind it: **PITCH 3**. Say *go 3*
  to Hermes, or press **Go** inside the zeppelin, and the video is next on its channel's
  VPS.
- When the pitch can [shift the day](trends.md#shift-the-day), the banner also asks
  **SHIFT 3?**, and flyers flutter down from the gondola onto the roofs of the stages whose
  videos of today would turn to the trend. Each of those stages' cards says what would
  change there. Say *shift 3* to Hermes to do it.
- After dark its lights blink, and a searchlight sweeps the lot.

Click it to open its card: the last look, each channel's top find and how fast it
rises, the pitches and what became of them, and the YouTube quota used today. Then click
**Board the zeppelin**, or double-click the zeppelin, to go inside: see
[Inside the zeppelin](#inside-the-zeppelin).

![The trend looker's card: a pitch that can shift the day, and what each of today's other videos would become](../assets/studio-pixel-trends.png){ width="480" }

### The box office

The cinema across the boulevard, next to the lot, is the [box office](box-office.md). It
runs on your PC, beside Hermes, and every 3 hours counts how your channels' own videos do
on YouTube, TikTok and Instagram. It is the biggest building in town and fills a whole
block: a lobby with a tower over its doors, the hall of the screen behind it, and a plaza
in front with a red carpet.

- Its marquee shows today's new views and the week's most watched video. Until a channel
  is set up, it says **OPENING SOON**.
- The longer the queue at its ticket booth, the more new views came in today.
- After dark, its windows, its marquee, its bulbs and the lamps on its plaza glow.

Click it to open its card: the last count, how much is set up, the videos counted, today's
new views, the week's top video, and any problem. Then click **Enter the box office**, or
double-click the box office, to go in: see [Inside the box office](#inside-the-box-office).

![The box office's card on the pixel lot: the cinema across the boulevard, with its marquee and its queue, and what it counted](../assets/studio-pixel-boxoffice.png)

### The niche scout

The yellow biplane that circles the town, lower than the zeppelin, is the
[niche scout](niches.md). It runs on your PC, beside Hermes, and each morning scores a
list of niches on YouTube, beyond your own channels.

- Its banner shows the three best niches, one after another, each with its score out of
  100, like **1. DEEP SEA CREATURES 88**. A green arrow up marks a niche that rises fast.
- Until the scout can tell, the banner says what it waits for: **NEEDS A YOUTUBE KEY**,
  **ADD NICHES TO SCOUT** or **FIRST LOOK SOON**. **NO NICHE TO JUDGE YET** means its looks
  found no videos for any niche on its list. **SEE THE NICHE SCOUT** means its list cannot
  be read: its card says why.
- After dark, a red light blinks on its wingtip and a white one shines on its tail.

Click it to open its card: the last look, the niches on its list, today's YouTube
searches, the three best niches, and any problem. Then click **Board the biplane**, or
double-click the biplane, to go up: see [Inside the biplane](#inside-the-biplane).

![The niche scout's card on the pixel lot: the biplane over the town with its banner, and the best niches](../assets/studio-pixel-biplane.png)

### All day and all night

The light on the lot follows the clock of the device you watch on, minute by minute. The
sun and the moon cross the sky, and the moon shows its real phase. At dusk the windows,
street lamps and signs come on one by one. Late at night most windows go dark again, and
at dawn the lamps go out. In the evening, searchlights sweep the sky.

![The pixel lot at dawn, midday, sunset and night](../assets/studio-pixel-day.png)

The clock at the top left of the picture shows the time on the lot. The controls are at
the top right, or under the picture on a phone:

| Control | What it does |
| --- | --- |
| **Auto** | The light follows your device's clock. This is how the lot starts. |
| The slider | Holds the lot at the time of day you pick. A phone does not show it. |
| **Day in 1 min** | Runs a whole day in one minute, and keeps going. Click it again to stop. |

Your browser remembers **Auto** or the time you picked.

If your device is set to reduce motion, nobody walks and nothing blinks. The light still
follows the clock, and the picture still follows the fleet.

### Seasons and weather

The lot follows the season of your device's date: blossom and flowers in spring, green
trees in summer, orange leaves in autumn and bare trees in winter. From 1 December to
6 January, lights hang on the lot and a tree stands on the lawn.

The weather is made up from the date and the hour, so every screen shows the same sky.
Most days are fair. Some are grey or wet, some mornings start in fog, and a winter day can
bring snow that stays all day. Like the town, the weather stands for nothing.

![The pixel lot in rain, fog, snow with the holiday lights, and on a summer night](../assets/studio-pixel-weather.png)

To look at another season or another weather, pick it under **Season** and **Weather** at
the top right of the picture. **Auto** goes back to your device's date. Your browser
remembers what you picked.

### Sound

The lot is quiet until you click **Sound off** at the top right of the picture. It then
says **Sound on**, and you hear the town: a streetcar on the far side of the street, as
busy as the roads, sparrows and robins by day, crickets on warm nights, the rain and the
wind. You also hear the fleet, from the side of the lot where it happens:

| You hear | It means |
| --- | --- |
| The clap of the slate | A job started rolling. |
| A chime | A video is done. |
| An error buzz | A job failed. |
| A machine powering down | A VPS reached its usage limit. |
| A bright chime | The zeppelin brought a new pitch. |

Your browser remembers the choice. Browsers play sound only after you click, tap or press
a key on the page, so a lot left with sound on stays quiet until you do. The sound stops
while the tab is hidden.

The sounds are recordings made with [Lumina SFX](../providers/skills.md#lumina-sfx), the
same sound library the VPSs use, in `home/studio/sounds/` (about 400 KB, loaded when you
turn sound on). The lab has sounds of its own: see [Sound in the lab](lab.md#sound). A lot
opened as a plain file cannot load them, so it makes simpler sounds of its own in the page
instead.

### Your own sounds

You can give the studio a sound pack of your own. Its sounds then play instead of the usual
ones: on the lot, in every room, and on every way in and out. A pack is a `.zip` file, or a
folder, of MP3 files:

```
fleet sounds add ~/Downloads/studio-sounds.zip
```

`~` is your home folder, on Windows too. Then stop `fleet studio` with Ctrl+C and start it again.

- `fleet sounds` lists the sounds of your own.
- `fleet sounds remove` takes them out, and the usual sounds are back.

A pack can hold any part of the sounds: whatever it lacks keeps its usual sound. The name of
a file says where it plays:

| File names | They play |
| --- | --- |
| The names in `home/studio/sounds/`, such as `lot-done.mp3` or `lab-air.mp3` | In place of that sound, wherever the studio plays it. |
| `stage-air` | The air inside a stage. |
| `zep-engine`, `zep-go`, `zep-shift`, `zep-drop` | In the zeppelin: its engines, and a pitch you approve, shift or drop. |
| `box-lobby`, `box-look`, `box-save`, `box-forget` | In the box office: the lobby, a new count, the safe taking a key, and a sign-in forgotten. |
| `bip-engine`, `bip-look`, `bip-add`, `bip-remove` | In the biplane: its engine, a look, and a niche added or removed. |
| `way-` names, such as `way-slam` or `way-prop` | On the ways in and out. The list is `WAYS` in `home/studio/airlock.js`. |

The pack stays on your PC, in the `sounds` folder beside your `fleet.ini`. It never goes to a
VPS or into the repository. Check the licence of the sounds before you share a pack: many
sound libraries, ElevenLabs among them, let you use a sound in your own work but not pass the
files on.

### The screening room

The screen on the lawn shows the newest video of each channel in turn, nine seconds each,
with a frame from the video. After dark it glows. Click the screen, then **Watch**, to
play the video over the page. Esc or **Close** stops it.

Until `fleet pull` has collected a video, the screen shows colour bars. The example lot
shows title cards instead, and has no videos to play.

### Replay the last 24 hours

Click **Replay** at the top right of the picture, or press R. The lot turns sepia and
plays back the last 24 hours, an hour every four seconds, in the light and the weather of
each moment. The sounds play as they would have live.

A strip at the bottom shows each VPS's takes. Click or drag along it to hold the lot at a
moment, or use the arrow keys on it: an hour with Shift. **Pause** stops the playback,
**Back to live** returns to now, and **Replay** or R again closes the strip.

The replay is rebuilt from the times on the jobs: when each started, finished, failed or
waited for a usage limit. It does not show each step a session took.

### Full screen

Click **Full screen** at the top right of the picture, or press F. The lot fills the
screen, and the rest of the page is still under it: scroll down with the mouse wheel to
the tally and the call sheet, as outside full screen. After three seconds without the
mouse, the controls on the right fade; move the mouse to bring them back. To leave, click
**Exit full screen**, or press F or Esc. **Board**, at the top right of the picture, takes
you back to the board, in full screen too.

When you opened the lot from the board, full screen fills the screen with the board and
the lot in it: going back to the board keeps it on.

The lab opens in full screen too when you go in from here, and it works the same way: the
lab fills the screen, and its console is under it. See
[Full screen in the lab](lab.md#full-screen).

While the lot fills the screen, your PC's screen stays on, so you can leave the lot open
on a spare screen day and night. Browsers allow that only on your PC's own address
(`127.0.0.1`). On a phone opened with `--tailnet`, set the phone's screen to stay on
yourself. Turn the phone sideways for a bigger lot.

### Zoom in

To look closer, click **+** at the top right of the picture, or hold Ctrl and turn the
mouse wheel over the picture, in full screen too. A touchpad pinch works too. On a phone,
pinch the picture with two fingers. The pixels stay
sharp at every step, up to six times the whole view.

Zoomed in, drag the picture to look around. **−** zooms out, and **See all** shows the
whole picture again. The keys + and - zoom too, and 0 shows the whole picture. When you
pick a name on the call sheet, the picture moves to show that person.

## Inside a stage

Each stage has an inside: the room where its VPS makes the videos. Go in to say what its
videos are about, to see every video that VPS made, watch it, ask for a change, pull it or
delete it, and to see what the VPS is doing, how full its memory and its disk are, and what
takes the disk.

![Inside stage 2: the room on the left, and its videos on the right](../assets/stage.png)

To go in:

- On the pixel lot, click a stage, then **Enter stage 2** on its card. Or double-click
  the stage.
- On the board, click **Stage 2** beside the other buildings at the top, or **Go inside**
  on the stage's roof.
- Or open the stage's address yourself: `http://127.0.0.1:8740/stage.html?vps=vps2`.

You go in as on a film set. The picture closes in a circle on the stage, and its
clapperboard comes up in the stage's colour: the stage's number, its VPS and its subject,
in big letters. It claps (**Action!**), and the circle opens on the room. To leave, click
**Exit** at the top right of the room, or the stage door in the room. The board comes up again
with **Cut!**, then **That's a wrap**, and you are back where you came from, on the lot or
on the board. Any key or click skips it.

![The way into stage 2: an assistant holds its clapperboard, before it claps](../assets/way-in-stage.png){ width="560" }

Every stage has the same room, with everything in the same place. Only its colour and
its number differ, so what you learn in one works in all of them. Point at a part of the
room to see what it stands for, and click it to open its tab on the right:

| In the room | It stands for | It opens |
| --- | --- | --- |
| The vault, the shelves of film cans | Every video the VPS made, on the VPS and on your PC. | **Videos** |
| The screen | The newest video. Click it to watch it. | **Videos** |
| The big number on the back wall | The VPS and its channels. | **Now** |
| The ON AIR sign | What the VPS does now, like the lamp on the board: **ON AIR** while it makes a video, **READY**, **HOLD** at a usage limit, **OFF** outside its schedule, **DARK** when paused, **CHECK** when something needs a look. | **Now** |
| The set, the camera and the lights | The video being made. The lights are on while it rolls. | **Now** |
| The editing desk | The running job's latest step. | **Now** |
| The relay light, over the machine room | A [relay](relay.md) to or from this VPS. | **Now** |
| The machine room | The VPS's processor, and how hard it works. | **Machine** |
| The two dials, DISK and MEM | How full its disk and its memory are. | **Machine** |
| The bin, by the desk | The videos you deleted, kept on your PC for 30 days. | **Bin** |
| The stage door | The way out. Its red light flashes while a video is made. | |

While a video is made, the lights are on, a presenter in sunglasses works on the set, and the
camera rides along its track. At the desk, someone does what Claude does right now, such as
writing, searching or cutting the video, with the name of the tool over them. When you pull, free
or delete a video, its reel flies to where it goes. Ask for a change, and it flies to the editing
desk.

### The Subject box

At the top, over the tabs, the **Subject** box says what this VPS makes videos about, and the box
beside it in which language. Type any subject you like, in your own words, a language if you want
one, and press **Save**. It counts from the next video, and nothing is deleted: see
[Subjects](subjects.md). The studio looks at your inventory again by itself, so a subject you set
with `fleet subject` shows here within a minute too.

### Videos

**Videos** lists every video the VPS made, newest first. Each one says where it is:

- **On vps2**, with its size there: the VPS still has it.
- **Here**, with its size: your PC has it, in your results folder.
- **Not pulled yet**: only the VPS has it. **Pull** brings it to your PC now, and **Pull
  them now** at the top brings all of them, as `fleet pull vps2` does.
- **Relayed from vps1**: the VPS made it for another VPS's channel, through a relay.

A line under it links a video and its [changes](changes.md): **A new version**, with what you
asked for, or **It has a newer version** on the one it started from.

The buttons at the top show only some of them: **Not pulled yet**, **On the VPS**,
**Only here** (your PC has it, the VPS no longer does) and **Failed**.

Each video has these buttons:

| Button | What it does |
| --- | --- |
| **Watch** | Plays it over the page. It plays once your PC has it. |
| **Ask for a change** | Opens a box under the video. Write what should change, such as *"Make the captions bigger"*, and press **Send** (or Ctrl and Enter). The VPS changes a copy, first in its queue, and this video stays as it is. On a failed video the button is **Finish it**. Only while the VPS still has the video: see [Change a video](changes.md). |
| **Pull** | Brings it to your PC now. |
| **Free vps2** | Deletes it from the VPS only, to free its disk. Your PC keeps its copy, and takes one first if it has none. |
| **Delete** | Deletes it from the VPS, and moves your PC's copy into the bin for 30 days. |

A button that deletes asks first: it turns into **Sure? Delete**. Press it again within
four seconds to do it. A note at the foot of the list says what happened.

A video is never lost by mistake:

- Nothing leaves a VPS before your PC has it. When your PC has no copy, it pulls one
  first, then the VPS deletes its own.
- A video that is still being made, or waits in the queue, cannot be deleted. Cancel it
  first with `fleet cancel vps2 <job-id>`.
- A deleted video stays in the bin on your PC for 30 days. **Restore** in the **Bin** tab
  brings it back.

### Now

**Now** shows what the VPS does: its lamp, the video on the set with its latest step, the
queue, the channels it makes, the relays to or from it, its work schedule and its usage
limit.

Under **Ask Claude on vps1** you can ask that VPS's Claude a question: write it and press
**Ask** (or Ctrl+Enter). The answer shows under the box when it is ready, with your earlier
questions. A question is not a video: the stage does not light up for it, and it is not in
the list or the count of videos. See [Ask a VPS a question](questions.md).

### Machine

![Inside stage 1, on the Machine tab: memory, swap, disk and processor, and what takes its disk](../assets/stage-machine.png)

**Machine** shows the VPS's memory, swap, disk and processor, each as a bar that turns
amber at 75% and red at 90%. Under them:

- **What takes its disk**: the videos and their work, relayed work, logs, the fleet's
  tools (Claude Code, Node.js and the skills), and the system.
- **On this computer**: how much room the VPS's videos and its bin take on your PC, and
  how much your PC's drive has free.
- **The machine**: how long the VPS has been up, its worker and Claude Code versions, and
  whether a system update waits for a restart.

Memory and load come with each look of the studio. The disk is looked at when you go in,
and again each minute while you stay. **Look again** asks the VPS now.

### Bin

**Bin** lists the stage's deleted videos. Your PC keeps each one for 30 days after you
deleted it, then deletes it for good.

- **Restore** puts it back with the stage's other videos on your PC. The VPS no longer
  has it.
- **Delete for good** deletes your PC's copy now.
- **Empty the bin** deletes all of the stage's videos in the bin for good.

The bin is the `.bin` folder in your results folder. See
[Results](results.md#delete-a-video).

### In the stage

**Full screen**, or F, fills the screen with the room, as on the lot: scroll down for the
tabs. **Sound off** turns on the stage's sounds: the room's air, the machine room's fans
(louder the harder the VPS works), a film reel while a video is made, and a drawer that
shuts when a video goes in the bin. It is the same switch as on the lot.

From another device, the stage shows but does not change anything until the device has
the lab's key. Open the lab's address with `#key=` that `fleet studio --tailnet` printed,
then go to the stage from there. See [Watch from your phone](#watch-from-your-phone).

To see a stage without a fleet, open `home/studio/stage.html` from the repository in your
browser, and pick a stage. It shows an example stage with made-up videos, and changes
stay on the page.

## Inside the zeppelin

The zeppelin over the lot is the [trend looker](trends.md). Its gondola is where you see
what rises on YouTube in each channel's niche, and where you answer the videos Hermes
pitches on it, without a message to Hermes. Its ticker brings the
[box office](box-office.md)'s numbers: what works on your own channels.

![Inside the zeppelin: the gondola on the left, a pitch that waits for your answer on the right](../assets/zeppelin.png)

To go in:

- On the pixel lot, click the zeppelin, then **Board the zeppelin** on its card. Or
  double-click the zeppelin.
- On the board, click **The zeppelin**, beside **Pixel lot**, **The lab**, **The box
  office** and **The biplane**.
- Or open its address yourself: `http://127.0.0.1:8740/zeppelin.html`.

You board through the clouds: the lot sinks under them, a brass porthole comes up with the
zeppelin's name plate, the altimeter climbs, a bell rings (**All aboard!**), and the
porthole opens on the gondola. Coming out, it goes the other way down to the lot
(**Landed**). Any key or click skips it.

![Boarding the zeppelin: the navigator salutes in the porthole, over the name plate, with the altimeter at 1200 feet](../assets/way-in-zeppelin.png){ width="560" }

Point at a part of the gondola to see what it stands for, and click it to open its tab:

| In the gondola | It stands for | It opens |
| --- | --- | --- |
| The pitch table, under the lamp | The pitches that wait for your answer. A marker hangs over it while one waits. | **Pitches** |
| The flyer chute | A pitch that can shift the day: flyers flutter in it while one waits. | **Pitches** |
| The glass in the floor | The lot far below, where the pitches become videos. | **Pitches** |
| The trend board | A line for each channel's niche, bright while its top find rises. | **Rising** |
| The windows | The niches the looker watches. The sky follows your clock. | **Rising** |
| The ticker, under its glass dome | The box office's numbers: what works on your own channels. Its lamp is green with numbers, amber with none yet, and red when the box office cannot be read. | **What works** |
| The spyglass | The last look, and when it was. | **Looker** |
| The quota gauge | How much of today's YouTube quota the looker spent. | **Looker** |
| The clock | The time, and the hour of the next look. | **Looker** |
| The radio | The YouTube key: its lamp is green with a key, red without. | **Looker** |
| The hatch | The way out. | |

A navigator, a lookout, a helmsman and a dog are aboard, and the navigator walks to the part you
click. Hills, birds and clouds go by in the windows. When you say **Go**, the pitch flies down to
the lot as a paper plane. When you shift the day, flyers rain on it.

### Pitches

Each pitch waits for your answer: its title, its channel and the VPS that makes it, what
the video would show, and the video that rises. When the pitch can
[shift the day](trends.md#shift-the-day), the card lists today's other videos and what
each one would become.

- **Go** makes the video next on its channel's VPS, first in its queue. It is the same as
  saying *go 3* to Hermes.
- **Go and shift the day** does that too, and turns today's other planned videos to the
  same subject, each one on its own VPS and at its own time. It is the same as *shift 3*.
- **Drop** lets the pitch go, like *drop 3*.

Each answer takes two presses: the button asks **Sure?** first, and forgets after four
seconds. The answers you gave stay under **Answered**, with what became of them. A pitch
nobody answers fades after 48 hours.

### Rising

What the looker found in each channel's niche, the fastest first: each video's title, who
made it, its views and its views an hour. A link opens the video on YouTube. Each channel
says what the looker searches for, where and in which language, and from how many views
an hour a video counts as rising. Change that with
[`fleet trends watch`](trends.md#what-it-looks-for).

### What works

How each channel's own videos do, from the [box office](box-office.md#what-works): a
typical video on each platform, the best this week, the words in titles that do better or
worse, and whether the channel is up or down. Hermes reads these same lines before it
pitches. A pitch that waits shows them too, under **Pitches**: what does better on its
channel, and how the videos from trend pitches did there. Every number, and the safe, are
in the box office.

![The zeppelin's What works tab: for Space Facts, a typical video on each platform, the best this week, and the words in titles that do better or worse](../assets/zeppelin-works.png)

### Looker

When Hermes sends the looker (at 08:00, 13:00 and 18:00 on your PC's clock), how much of
today's YouTube quota it spent, the last looks and what each one found, and the rules it
keeps. It also says whether the looker has its YouTube key.

**Full screen**, or F, fills the screen with the gondola: scroll down for the tabs.
**Sound off** turns on its sounds: the wind outside, the engines, and a chime when a pitch
comes in. It is the same switch as on the lot.

From another device, the zeppelin shows but takes no answer until the device has the
lab's key, as with the stages. Open the lab's `#key=` address that
`fleet studio --tailnet` printed, then go to the zeppelin from there.

To see the zeppelin without a fleet, open `home/studio/zeppelin.html` from the repository
in your browser. It shows an example with made-up trends and pitches, and answers stay on
the page.

## Inside the box office

The cinema across the boulevard is the [box office](box-office.md). Its lobby is where you
see how each channel's own videos do on YouTube, TikTok and Instagram, and what works on
each channel, and where you fill the safe with the keys and sign-ins it reads with.

![Inside the box office: the lobby on the left, the channels' numbers on the right](../assets/boxoffice.png)

To go in:

- On the pixel lot, click the box office, then **Enter the box office** on its card. Or
  double-click the box office.
- On the board, click **The box office**, beside **Pixel lot**, **The lab**, **The
  zeppelin** and **The biplane**.
- Or open its address yourself: `http://127.0.0.1:8740/boxoffice.html`.

You go in as at the pictures: the lot dives toward the box office's doors, and red
curtains close (**Tickets, please**). A ticket comes down, its stub is torn off, and the
till rings. Then the curtains part on the lobby (**Enjoy the show!**). Coming out, the
curtains close on **The end**, then part on the lot (**Thanks for coming**). Any key or
click skips it.

![The way into the box office: the red curtains, and a ticket that says ADMIT ONE, with an usher's glove on its stub](../assets/way-in-boxoffice.png){ width="560" }

Point at a part of the lobby to see what it stands for, and click it to open its tab:

| In the lobby | It stands for | It opens |
| --- | --- | --- |
| The now showing board | The week's most watched videos. Its bulbs chase round it. | **Now showing** |
| The chart, on the back wall | The new views of each day, by platform. | **Now showing** |
| The posters | Your channels, and their numbers. | **Now showing** |
| The queue, between the ropes | Today's new views: the more views, the longer the queue. | **Now showing** |
| The doors under SCREEN | What works on each channel. | **What works** |
| The popcorn machine | The hits: the videos that did 1.5x better than usual. It pops for each one. | **What works** |
| The safe, in the wall | The keys and sign-ins the box office reads with. | **The safe** |
| The ticket booth | The counts, and when the last one was. | **Counts** |
| The till, on the booth | Count now. | **Counts** |
| The clock | When the next count is. | **Counts** |
| The quota dial | How much of today's YouTube quota the box office spent. | **Counts** |
| The exit | The way out. | |

Guests come in off the street, buy their ticket, take popcorn and go in to the film, and the usher
walks to the part you click. The letters of the now showing board turn over when a new count comes
in. The safe swings open when you click it, with a key inside for each platform that is set up.

### Now showing

The week in numbers: the videos counted, the views this week, the new views today and the
last count. Then the week's most watched video, a chart of the new views of each of the
last 14 days by platform, and a card for each channel. The card says what each platform
holds for the channel (its account, its videos, a typical video's views, this week's
videos and views, its followers) and lists its newest videos. Each video says how it did
against a typical one, like **2.1x**, or **new** while it is under two days old.

### What works

For each channel, what the box office found: a typical video on each platform, the best
this week, the words in titles that do better or worse, the length that does best, how
the videos from trend pitches did, and whether the channel is up or down. Then its hits
and its misses, each with a link to the video. See [What works](box-office.md#what-works).

### The safe

What is set up for each channel on each platform, and boxes to put in more. A box is for
writing only: what you type is checked with its platform, saved on your PC, and never
shown again. See [The safe](box-office.md#the-safe).

- **Put it in the safe** saves what you typed in the box beside it.
- **Sign in with TikTok** opens TikTok's sign-in in your browser. It works only on your PC.
- **Forget** takes a channel's sign-in out. It asks **Sure? Forget it** first: press it
  again within four seconds to do it.

When something needs a fix, or nothing is set up yet, the box office opens on this tab.
A problem shows in red under its channel.

### Counts

**Count now** reads every channel that is set up, as `fleet boxoffice look` does. Under
it: when Hermes sends the box office (every 3 hours), today's YouTube quota, and the last
counts, with what each one read and found.

**Full screen**, or F, fills the screen with the lobby: scroll down for the tabs. **Sound
off** turns on its sounds: the town outside, the hall's air, a chime and flying tickets
when a new count comes in, a printer when the safe takes something, and a drawer when it
forgets a sign-in. It is the same switch as on the lot.

From another device, the box office shows its numbers, but its safe stays shut until the
device has the lab's key, as with the stages. Open the lab's `#key=` address that
`fleet studio --tailnet` printed, then go to the box office from there. TikTok's sign-in
still works only on your PC.

To see the box office without a fleet, open `home/studio/boxoffice.html` from the
repository in your browser. It shows an example with made-up numbers, and its safe takes
nothing.

## Inside the biplane

The biplane over the town is the [niche scout](niches.md). Its cockpit is where you see
which niches work on YouTube beyond your own channels, each with its score, its numbers
and example videos, and where you keep the scout's list of niches.

![Inside the biplane: the cockpit on the left, the best niches on the right](../assets/biplane.png)

To go in:

- On the pixel lot, click the biplane, then **Board the biplane** on its card. Or
  double-click the biplane.
- On the board, click **The biplane**, beside **Pixel lot**, **The lab**, **The zeppelin**
  and **The box office**.
- Or open its address yourself: `http://127.0.0.1:8740/biplane.html`.

You go up through the clouds: the lot sinks under them, a pair of flying goggles comes
down with the scout's name plate, the altimeter climbs and the propeller catches
(**Contact!**). Then the lenses open on the cockpit (**Up and away**). Coming out, the
goggles close (**Coming in to land**) and the altimeter winds down to the lot
(**Landed**). Any key or click skips it.

![The way into the biplane: two gloved hands pull the flying goggles down, and the propeller starts](../assets/way-in-biplane.png){ width="560" }

Point at a part of the cockpit to see what it stands for, and click it to open its tab:

| In the cockpit | It stands for | It opens |
| --- | --- | --- |
| The niche board, in the middle of the panel | The five best niches, with their scores. A niche that rises fast blinks. | **Niches** |
| The binoculars | The nearby niches to try. | **Nearby** |
| The compass | TikTok and Instagram: where else to look. | **Elsewhere** |
| The fuel gauge | The YouTube searches left today. | **Scout** |
| The clock | The time, and the hour of the next look. | **Scout** |
| The radio | The YouTube key: its lamp is green with a key, red without. | **Scout** |
| The logbook | The last looks. | **Scout** |
| The throttle | Look now. | **Scout** |
| The parachute, under the EXIT sign | The way out. | |

The biplane flies round the town in a figure of eight, over fields, woods, a lake and roads. It
banks in its turns, goes through clouds, and passes the zeppelin and hot air balloons. The view
follows your clock: the sky turns orange at dusk and dark at night, when the town below lights up.
Your gloved hand reaches for the part you click. While the scout looks, the throttle goes forward
and the propeller spins faster.

### Niches

Every niche on the scout's list, the best first. Each one shows:

- its rank, its name and its score out of 100, and **rising** when its views a day went up
  50% or more since its last look. **thin** means fewer than 10 videos in two weeks, too
  few to judge well. **by Hermes** means Hermes added it, with its reason;
- what it searches for, and when it was looked at;
- the views a day of a typical top video, how many of its top videos come from small
  channels, how many channels share them, and the change since its last look;
- its score in three bars, **Demand**, **Room** and **Spread** (see
  [How it scores a niche](niches.md#how-it-scores-a-niche)), and a line of its views a day
  over the days;
- example videos, each with a link that opens it on YouTube, and the phrases its top
  videos also talk about.

**Make videos about it** gives the niche to one of your VPSs: press it, then the VPS. The list
shows what each one makes now. Its next videos are about the niche, as with
[`fleet subject`](subjects.md), and the card says which VPS makes videos about it.

**Change** puts a niche in the form under the list, to change what it searches for: its
numbers then start afresh at the next look. **Remove** takes it off the list. It asks
**Sure? Remove it** first: press it again within four seconds to do it.

Under the list, **Add a niche** takes a name, the words to search for (up to 6, with
commas), the length of the videos to compare, and, if you like, a country and a language.
Type the name of a niche that is on the list, and the form changes that one instead.
**Add the starter set** adds the 24 starter niches that are not on the list yet.

### Nearby

The phrases that come up again and again in a niche's top videos, from more than one
channel, that its own words do not have. Some are niches of their own: **Add** puts one
on the list, and the next look scores it. Under **Added by Hermes** are the niches Hermes
added, each with its reason.

### Elsewhere

Why the scout reads only YouTube, and where to look on TikTok and Instagram yourself, with
a link to TikTok's Creative Center. See [TikTok and Instagram](niches.md#tiktok-and-instagram).

### Scout

Whether the scout has its YouTube key, when Hermes sends it (at 07:00 on your PC's clock),
and when the next look is. **Look now** looks at the niches that are due, as
`fleet niches look` does. Under it: today's YouTube searches, the last looks with what
each one found, and the rules the scout keeps.

**Full screen**, or F, fills the screen with the cockpit: scroll down for the tabs. **Sound
off** turns on its sounds: the wind and the engine, a chime when a niche is added, and
another when a look comes back. It is the same switch as on the lot.

From another device, the biplane shows its niches, but takes no change until the device
has the lab's key, as with the stages. Open the lab's `#key=` address that
`fleet studio --tailnet` printed, then go to the biplane from there.

To see the biplane without a fleet, open `home/studio/biplane.html` from the repository in
your browser. It shows an example with made-up niches, and changes stay on the page.

## Watch from your phone

Start the studio on your PC's Tailscale address instead:

```
fleet studio --tailnet
```

```
Fleet studio: http://my-pc.tailnet-name.ts.net:8740/  (pixel lot: http://my-pc.tailnet-name.ts.net:8740/pixel.html, the lab: http://my-pc.tailnet-name.ts.net:8740/lab.html)
It looks at the VPSs every 20 seconds. Only five places change anything, and only
from this computer: the lab (what the next jobs get), the inside of a stage, where you
say what its videos are about, ask for a change to one, and can delete one (its VPS lets
it go once this computer has it, and this computer keeps its copy in a bin for 30 days),
the zeppelin, where you answer Hermes' pitches, the box office, whose safe keeps the keys
and sign-ins it reads your videos' numbers with, and the biplane, where you keep the niche
scout's list and can give a niche to a VPS.
To use the lab, the stages' insides, the zeppelin, the box office and the biplane on another
of your devices, open http://my-pc.tailnet-name.ts.net:8740/lab.html#key=...
and go on from there. Keep that address to yourself: it lets the device change the lab
and the subjects, change and delete videos, answer pitches, fill the box office's safe,
change the niche scout's list and talk to Hermes (it works until the studio stops).
Press Ctrl+C to stop it.
```

Open that address on your phone, with the Tailscale app connected. It works on your other
devices on your tailnet too. With the fleet's
[Tailscale policy](../tailscale.md), only your own devices can open it.

Your phone can look at the lab and inside the stages with the first address. To change
the lab or a subject, talk with Hermes, delete videos, fill the box office's safe or change the
niche scout's list from the phone, open the address with `#key=` instead, and go to the stages
from the lab. See [The lab](lab.md#from-another-device).

The first time, Windows may ask whether Python may communicate on networks. Allow it on
private networks: Tailscale marks its own network as private on Windows. If you
declined, open **Windows Security**, then **Firewall & network protection**, then
**Allow an app through firewall**, and tick **Private** for Python. On a Mac with the
firewall on, allow Python to accept incoming connections when macOS asks.

Your PC must be on and the studio running for the phone to see it. The page says
*Lost contact* when the studio stops.

## Options

| Option | Meaning |
| --- | --- |
| `--tailnet` | Open it on your PC's Tailscale address, for your phone and your other devices. |
| `--port PORT` | Another port, when something else uses 8740: `fleet studio --port 8750`. |
| `--every SECONDS` | How often it looks at the VPSs. Default 20, at least 5. |
| `--no-browser` | Do not open the browser. |
| `--json` | Look once, print what it saw as JSON, and exit. |

## How it works

`fleet studio` runs a small web server on your PC, the same way the other `fleet`
commands run: nothing is installed and nothing runs on the VPSs. Every 20 seconds it
makes one short SSH connection to each VPS, like `fleet status`, and asks for the
worker's status, the job list and the last step of each running session (from the end
of its `logs/transcript.jsonl`). Both views ask your PC for that every few seconds.

- Without `--tailnet`, only your PC can open the page (`127.0.0.1`). With it, only
  devices on your tailnet can.
- The server answers only requests addressed to your PC by its own name or address, so
  a web page from somewhere else cannot read the studio through your browser.
- The board and the lot only read. The lab, the inside of a stage, the inside of the
  zeppelin, the box office and the biplane are the only pages that send changes. The server takes them
  only from those pages, with the lab's key that only your PC gets (or the `#key=`
  address), as JSON. See [Security](../reference/security.md#the-lab).
- Inside the zeppelin, an answer runs `fleet trends go`, `shift` or `drop` on your PC,
  as if you had typed it, and shows what it printed.
- In the box office, the safe sends what you typed to your PC once. Your PC checks it with
  its platform, saves it in the `publish` folder of your secrets, and never sends it back:
  the page only hears whether it is set. **Count now** runs `fleet boxoffice look` on your
  PC. The box office reads the platforms from your PC, never from a VPS.
- In the biplane, a change runs `fleet niches add`, `remove` or `starter` on your PC, **Make
  videos about it** runs `fleet subject`, and
  **Look now** runs `fleet niches look`. The niche scout reads YouTube from your PC, never
  from a VPS.
- Inside a stage, your PC asks the VPS once a minute for its disk (`fleet-worker space`),
  over the same SSH connection as `fleet status`. A delete runs `fleet-worker delete` on
  the VPS, which refuses a video that is not finished or not pulled yet. Your PC's copy
  goes to the bin, the `.bin` folder in your results folder.
- The page loads its fonts from Google Fonts; everything else comes from your PC.
- The screening room plays the files in your results folder (`results_dir` in
  `fleet.ini`) straight from your PC: only what finished jobs left in their `output`
  folder, and only videos and pictures (MP4, MOV, WebM, PNG, JPEG, WebP, GIF). Nothing
  is uploaded anywhere. MP4 videos play in every common browser.

To see the studio without a fleet, open `home/studio/studio.html` (the board),
`home/studio/pixel.html` (the pixel lot), `home/studio/lab.html` (the lab),
`home/studio/stage.html` (inside a stage), `home/studio/zeppelin.html` (inside the
zeppelin), `home/studio/boxoffice.html` (the box office) or `home/studio/biplane.html`
(inside the biplane) from the repository in your browser. They show an example lot with
made-up jobs, and an example lab, stages, zeppelin, box office and biplane whose changes
stay on the page.

## If something looks wrong

| You see | Do this |
| --- | --- |
| A stage says **No contact** | Your PC cannot reach that VPS: [VPS unreachable](../runbooks/vps-unreachable.md). |
| *worker returned no status (run fleet sync)* | The worker on that VPS is missing or did not answer: run `fleet sync`. A VPS that was never set up needs [Provision a VPS](../vps/provisioning.md) first. |
| `cannot open the studio on 127.0.0.1:8740` | Another program uses the port: `fleet studio --port 8750`. |
| *Lost contact with fleet studio on your PC* | The studio stopped. Run `fleet studio` again. |
| The screen shows colour bars, or the screening room says *No videos yet* | Nothing is collected yet: run `fleet pull`. |
| *This job left no video file that the studio can play* | The job's `output` folder holds no MP4, MOV or WebM file. Look in your results folder, or at the job with `fleet logs vps1 <job-id>`. |
| A video does not play | Your browser cannot play that format. Open the file from your results folder instead. |
| You still hear the old sounds after `fleet sounds add` | Stop `fleet studio` and start it again, then reload the page. |
| You hear nothing with **Sound on** | Click or tap the page once. Check that the browser tab and your device are not muted. |
| Inside a stage: *You can look, but not change* | This device has no lab key. Open the lab's `#key=` address, then go to the stage from there. |
| Inside a stage: *... is not finished on vps2: cancel it first* | The video is being made or waits in the queue. Cancel it first: `fleet cancel vps2 <job-id>`. |
| Inside a stage: *vps2 does not answer, so nothing was deleted* | Your PC cannot reach the VPS now, and nothing changed. Try again later: [VPS unreachable](../runbooks/vps-unreachable.md). |
| Inside a stage: *its worker is older than this fleet command* | Run `fleet sync vps2`, then try again. |
| Inside a stage: *Could not look at vps2* | The VPS did not answer. Only the videos on your PC show until it does. Click **Look again** on the **Machine** tab later. |
| Inside the zeppelin: *You can look, but not answer* | This device has no lab key. Open the lab's `#key=` address, then go to the zeppelin from there. |
| Inside the zeppelin: *pitch 3 is already queued on vps1* | It was answered already, maybe in a message to Hermes. Look under **Answered**. |
| The box office's marquee says **OPENING SOON** | Nothing is set up yet. Go in and fill the safe: see [Box office](box-office.md#set-it-up). |
| Inside the box office: *Shut on this device* | This device has no lab key. Open the lab's `#key=` address, then go to the box office from there. |
| Inside the box office: a problem in red under a channel | A sign-in ended or lost a permission. Do what it says, in the safe. See [Box office](box-office.md#if-something-goes-wrong). |
| The biplane's banner says **NEEDS A YOUTUBE KEY** | The niche scout has no YouTube key yet. It uses the trend looker's: run `fleet trends key`. See [Niche scout](niches.md#start). |
| The biplane's banner says **ADD NICHES TO SCOUT** | Its list is empty. Board it and add a niche or the starter set, or run `fleet niches starter`. |
| Inside the biplane: *You can look, but not change anything* | This device has no lab key. Open the lab's `#key=` address, then go to the biplane from there. |
| `Tailscale is not connected on this computer` | Open Tailscale on your PC and sign in, then run `fleet studio --tailnet` again. |
