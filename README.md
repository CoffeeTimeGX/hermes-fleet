<p align="center">
  <img src="docs/assets/readme/title.png" width="100%" alt="HERMES FLEET, in pixel letters over the studio's pixel lot at sunset: five sound stages around the director's office, the lab's glass dome, and the zeppelin over the lot. Under the title: one Hermes agent on your PC directs five VPSs that make videos.">
</p>

One [Hermes Agent](https://hermesagent.com/) on your home PC runs a fleet
of five Hostinger VPSs. Each VPS runs Claude Code sessions that make videos about its own
subject: anything you like, changed whenever you like. You talk to Hermes in the terminal or on Telegram. It queues each video on
its channel's VPS, watches the VPSs, collects the finished videos and tells you what
happened. Hermes runs on a model you choose from another provider, not on Claude.

**Documentation: <https://coffeetimegx.github.io/hermes-fleet/>**

## How it fits together

![You tell Hermes "go 3" on Telegram or in the terminal. Hermes, on your home PC, directs the fleet with the fleet command, the studio and the lab, and keeps all the videos. A private Tailscale road, SSH only, takes the jobs out to five Hostinger VPSs and brings the videos back; the VPSs never meet. On each VPS, Claude Code makes one channel's videos on its own account, with your PC on or off. Above it all, the trend looker's zeppelin watches what rises on YouTube in each niche: Hermes pitches, you say go. Beside it, the box office's ticket reads your own videos' views on YouTube, TikTok and Instagram, and works out what works on each channel.](docs/assets/readme/structure.png)

1. **You** ask Hermes for videos, in plain words: *"Make three shorts for Space Facts:
   Saturn's rings, Europa's ocean and the Kuiper belt."*
2. **Hermes**, on your PC, turns that into `fleet` commands. It writes one job per
   video and queues each one on the VPS that makes that channel.
3. **The road** is your private [Tailscale](https://tailscale.com/) network. Your PC
   reaches each VPS over SSH on it, and nothing else does: once a VPS is set up, its SSH
   is closed to the internet. The VPSs never talk to each other.
4. **Each VPS** works through its own queue with Claude Code, signed in to its own Claude
   account, also while your PC is off. When a Claude account reaches its usage limit,
   that VPS waits for the reset and goes on with the same session.
5. **Back home**, Hermes collects the finished videos every 30 minutes and sends you
   each one's summary, with what the video check found. Each morning it sends a report
   on the whole fleet. You publish the good ones to YouTube, TikTok or Instagram when
   you say so.
6. **The trend looker**, the zeppelin, looks three times a day at what rises on YouTube
   in each channel's niche. When a video takes off, Hermes pitches you one of your own on
   the subject. Nothing is made until you say *go*.
7. **The box office**, the cinema next to the lot, counts every 3 hours how each
   channel's own videos do on YouTube, TikTok and Instagram, through each platform's
   official API. It works out what works on each channel, and Hermes leans on it when it
   pitches and when it plans the week.
8. **The niche scout**, the banner biplane over the town, looks each morning past your
   own channels, at which niches work on YouTube: many views a day, room for small
   channels, and views shared by many. Hermes tells you when a niche climbs into the top
   three or rises fast.

## The interface

You run the fleet in three ways, and they all do the same things: talk to Hermes, type
`fleet` commands, or open the studio.

### Talk to Hermes

On Telegram from your phone, or in the terminal on your PC (`hermes -p director`).
Hermes runs the commands for you and reports back:

| You ask | Hermes runs |
| --- | --- |
| *"How is the fleet?"* | `fleet status` |
| *"vps1 makes videos about old cars from now on."* | `fleet subject vps1 "Old cars"` |
| *"Make a 60-second short for Space Facts about Saturn's rings."* | writes a job, then `fleet dispatch` |
| *"Collect the finished videos."* | `fleet pull` |
| *"Plan next week."* then *"Approve all."* | `fleet plan`, then `fleet plan approve all` |
| *"Go 3."* or *"Shift 3."* | `fleet trends go 3` or `fleet trends shift 3` |
| *"What works on Space Facts?"* | `fleet boxoffice --channel "Space Facts"` |
| *"Which niches work?"* | `fleet niches` |
| *"Put that video on YouTube and TikTok."* | `fleet publish vps1 <job-id> --to youtube,tiktok` |

For anything that changes a server or moves work to another VPS, Hermes says what it
will run and waits for your yes. More in
[Everyday use](https://coffeetimegx.github.io/hermes-fleet/operations/everyday/).

### The `fleet` command

Everything Hermes does, you can do yourself, in PowerShell on Windows or any terminal on
Linux and macOS:

```
fleet status
```

```
NODE  SERVICE                   QUEUED  RUNNING  DONE  FAILED  UNPULLED  DISK FREE      LOAD  PROVIDERS
vps1  active                    0       1/1      12    1       0         71.3 GB (74%)  1.92  claude:ok
vps2  active                    2       1/1      9     0       1         68.0 GB (71%)  2.1   claude:ok
vps3  active LIMIT until 17:05  1       0/1      14    0       0         70.2 GB (73%)  0.04  claude:ok
```

See the [command reference](https://coffeetimegx.github.io/hermes-fleet/reference/cli/).

### The studio

```
fleet studio
```

This opens a page in your browser that shows the whole fleet like a film lot seen from
above: your PC is the director's office, the road is Tailscale, and every VPS is a sound
stage. It runs on your PC only (`fleet studio --tailnet` to watch from your phone), and
it has a few rooms, each a click from the others.

**The board** shows the facts at a glance. Each stage has a lamp over its door (red
while it rolls, green when it is ready, amber at a usage limit), a slate for each running
job with the session's latest step, and the jobs waiting at its door. A strip replays the
last 24 hours, and a screening room plays the videos you collected.

<p align="center"><img src="docs/assets/studio.png" width="88%" alt="The studio board: five stage cards with their lamps, what each Claude session is doing, the queue and today's finished videos."></p>

**The pixel lot** draws the same fleet as a pixel-art studio. Everyone on it stands for
something real: click a person to see the real value behind them. The light follows your
clock, the seasons and the weather change, and with sound on you hear a slate clap when
a job starts and a chime when a video is done.

<p align="center"><img src="docs/assets/studio-pixel.png" width="88%" alt="The pixel lot: the five sound stages around the director's office, the crews at work, the lab's dome, the zeppelin over the lot, the biplane over the hills with its banner, and the box office across the boulevard with its queue."></p>

**Inside a stage** is the room where one VPS makes its videos: every video it made,
where each one is and how big, the VPS's memory and disk, and buttons to watch, pull or
delete a video. A deleted video waits 30 days in a bin on your PC. Every stage has the
same room, in its own colour and number.

<p align="center"><img src="docs/assets/stage.png" width="88%" alt="Inside stage 2: a pixel-art room with the vault of film cans, the screen, the machine room and the disk and memory dials, and the list of its videos beside it."></p>

**The lab** is where you set what every job works with: skills, subagents, standing
orders, tools, MCP servers and harness settings, per channel. Hermes can only propose a change
there; you approve it. Its hologram is a third way to talk to Hermes, by voice too.

<p align="center"><img src="docs/assets/lab.png" width="88%" alt="The lab: a pixel-art room with the hologram, the channel pods and the server rack, and its console of skills, tools and proposals."></p>

**The zeppelin** is the trend looker's gondola. Board it to see what rises in each
channel's niche, and answer Hermes' pitches with one button: **Go** makes the video next
on its VPS, **Go and shift the day** also turns today's other videos to the trend, and
**Drop** lets it go.

<p align="center"><img src="docs/assets/zeppelin.png" width="88%" alt="Inside the zeppelin: the gondola with the trend board, the ticker, the pitch table and the windows on the sky, and a pitch that waits for an answer, with what the box office says works on its channel."></p>

**The box office** is the cinema across the boulevard, next to the lot: a picture palace
that fills a whole block, with a red carpet across its plaza. Its marquee shows
the week's most watched video, and its queue grows with the day's new views. Inside, you
see how each channel's own videos do on YouTube, TikTok and Instagram, and what works:
each video against a typical one of its channel, the words in titles that do better or
worse, and how the videos from trend pitches did. Its safe takes the keys and sign-ins it
reads with. They go in, and never come back out: not to the page, not to Hermes, not to
a VPS.

<p align="center"><img src="docs/assets/boxoffice.png" width="88%" alt="Inside the box office: a pixel-art cinema lobby with the now showing board, the chart of the views, the ticket booth, the queue and the safe in the wall, and each channel's numbers on YouTube, TikTok and Instagram beside it."></p>

**The biplane** is the niche scout's cockpit. It circles the town with today's best niche
on its banner. Board it to see every niche with its score out of 100, its numbers and
example videos, the nearby niches to try, and where to look on TikTok and Instagram
yourself.

<p align="center"><img src="docs/assets/biplane.png" width="88%" alt="Inside the biplane: a pixel-art cockpit with the propeller, the wings and the town below, and on its panel the niche board with the top five niches, the fuel gauge, the clock, the radio, the throttle and the binoculars; beside it, the best niche, Deep sea creatures, 88 of 100, with its numbers."></p>

Each room has its own way in. A stage closes on its clapperboard, with the stage's
number, its VPS and its channels, and claps before the doors open. The zeppelin takes you
up through the clouds to a brass porthole. The box office closes its red curtains and
tears your ticket. The biplane pulls flying goggles over your eyes until the propeller
catches. The lab seals you in behind blast doors.

<table>
  <tr>
    <td><img src="docs/assets/way-in-stage.png" alt="The way into stage 2: an assistant in sunglasses behind a clapperboard in the stage's blue, with STAGE 2, VPS2 and the channel History, and the words Quiet on the set."></td>
    <td><img src="docs/assets/way-in-zeppelin.png" alt="Boarding the zeppelin: clouds, the navigator who salutes in a brass porthole, the name plate THE TREND LOOKER, an altimeter at 1200 feet, and the words All aboard!"></td>
  </tr>
  <tr>
    <td><img src="docs/assets/way-in-boxoffice.png" alt="The way into the box office: red curtains, a ticket that says ADMIT ONE, HERMES FLEET STUDIO, THE BOX OFFICE, an usher's white glove on its stub, and the words Tickets, please."></td>
    <td><img src="docs/assets/way-in-biplane.png" alt="Boarding the biplane: two gloved hands pull flying goggles down over the clouds, the propeller starts behind the glass, and the words Goggles on."></td>
  </tr>
</table>

The board and the lot only watch. The lab, a stage's inside, the zeppelin, the box office
and the biplane change things, and only from your PC, or from a device you gave the lab's key. See
[The studio](https://coffeetimegx.github.io/hermes-fleet/operations/studio/). To look
around without a fleet, open `home/studio/pixel.html` from this repository in your
browser: it shows an example lot.

## What you get

- **5 Claude sessions**, one per VPS, each VPS on its own Hostinger account and Claude
  account, used openly. Bigger VPSs can run more sessions at once.
- **Work continues while your PC is off.** Each VPS keeps its own queue and results.
- **Nothing is open to the internet.** SSH reaches the VPSs only over your private
  Tailscale network, and the VPSs cannot reach your PC or each other.
- **One channel per VPS.** Work moves to another VPS only when you say so
  (`fleet handover`, `fleet relay`).
- **Usage limits are handled.** A VPS that reaches its Claude limit waits for the reset,
  then continues the same session. New jobs for its channel wait there too.
- **A week plan.** On Sundays Hermes sends you next week's topics; nothing is made until
  you approve them.
- **Nothing unpulled is ever deleted.** A VPS lets go of a video only once your PC has
  it, and your PC keeps a deleted video in a bin for 30 days.
- **Your own numbers, read the official way.** The box office reads your channels' views
  only through the YouTube, TikTok and Instagram APIs, with your own key and sign-ins, and
  never posts.
- **Niches that work, beyond your own.** The niche scout scores niches on YouTube each
  morning, with your own key and within Google's free searches, and never posts.

## Quick start

On Windows, in a normal PowerShell window:

```powershell
irm https://raw.githubusercontent.com/CoffeeTimeGX/hermes-fleet/main/home/install.ps1 | iex
```

On Linux or macOS:

```bash
git clone https://github.com/CoffeeTimeGX/hermes-fleet ~/hermes-fleet
cd ~/hermes-fleet && ./home/install.sh
```

Then follow [Getting started](https://coffeetimegx.github.io/hermes-fleet/getting-started/):
Hermes' model and Telegram, Tailscale, the five VPSs, and a first test job on each.

## What is in the repository

| Folder | What it holds |
| --- | --- |
| `home/` | What runs on your PC: the `fleet` command, the installers, Hermes' `SOUL.md` and its two fleet skills, and templates for your settings and secrets. |
| `home/studio/` | The studio's pages: the board, the pixel lot, the lab, the stages' insides, the zeppelin, the box office and the biplane, with their sounds. Each is one file with no build step, and each opens as an example from the repository. |
| `vps/` | What runs on a VPS: the setup and lockdown scripts, the job worker and the Claude Code provider. `fleet` copies this folder to each VPS. |
| `jobs/examples/` | Example jobs. |
| `docs/` | The documentation site. |
| `tests/` | Unit tests, a local end-to-end test and a full run against a fake VPS. |

Your inventory, secrets and SSH key live on your PC outside the repository, in
`~/.config/fleet/` and `~/.ssh/`. Never commit them.

## Development

```bash
python3 -m unittest discover -s tests -v    # unit tests
bash tests/e2e-local.sh                     # three fake VPSs on this machine
bash tests/vps-container.sh                 # a fake Hostinger VPS in Docker, over real SSH
pip install -r requirements-docs.txt
mkdocs serve                                # preview the docs at http://127.0.0.1:8000
```

See [`AGENTS.md`](AGENTS.md) for the rules every change must keep, and the
[handoff page](https://coffeetimegx.github.io/hermes-fleet/handoff/) for the full
picture.
