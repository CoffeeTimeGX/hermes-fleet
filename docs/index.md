# Hermes Fleet

One [Hermes Agent](https://hermes-agent.nousresearch.com/) on your home computer runs a
fleet of up to five Hostinger VPSs. Each VPS runs Claude Code sessions that make videos
about the [subject](operations/subjects.md) you give it, which you can change any day. You
talk to Hermes from the terminal or from Telegram on your phone. Hermes queues each video
on its channel's VPS, watches the VPSs, collects the finished videos and tells you what
happened.

![You tell Hermes "go 3" on Telegram or in the terminal. Hermes, on your home PC, directs the fleet with the fleet command, the studio and the lab, and keeps all the videos. A private Tailscale road, SSH only, takes the jobs out to five Hostinger VPSs and brings the videos back; the VPSs never meet. On each VPS, Claude Code makes one channel's videos on its own account, with your PC on or off. Above it all, the trend looker's zeppelin watches what rises on YouTube in each niche: Hermes pitches, you say go. Beside it, the box office's ticket reads your own videos' views on YouTube, TikTok and Instagram, and works out what works on each channel.](assets/readme/structure.png)

## The fleet at a glance

- **Up to 5 Claude sessions**, one on each VPS. Each VPS lives on its own Hostinger account
  and signs in to its own Claude account. A bigger VPS can run more than one session
  at a time.
- **One director.** Hermes runs only on your home computer, on a model you choose from
  another provider: it does not use Claude. The VPSs run a small job worker and Claude
  Code, nothing else, so a VPS can be rebuilt in a few minutes.
- **A subject and a channel for each VPS.** The subject is what its videos are about, in
  your own words. The channel is the account they go to. Work moves to another VPS only when
  you say so.
- **Work continues while your PC is off.** Each VPS keeps its own queue. When your PC
  comes back, Hermes collects whatever finished in the meantime.
- **Nothing is open to the internet.** Once a VPS is set up, SSH is closed on its public
  address and only your own devices reach it, through your private Tailscale network.
- **Usage limits are handled.** When a Claude account reaches its 5-hour or weekly
  limit, that VPS waits for the reset and then continues the same Claude session.
  New jobs for its channel wait there too, unless you move them.
- **Watch it work.** `fleet studio` opens a page that shows the whole fleet like a film
  lot seen from above: every VPS is a sound stage, with what its Claude session is
  doing right now. The pixel lot draws it as a pixel-art studio where everyone at work
  stands for something real. See [The studio](operations/studio.md).
- **Know what works.** The [box office](operations/box-office.md), the cinema next to the
  lot, counts how each channel's own videos do on YouTube, TikTok and Instagram, through
  their official APIs. Hermes leans on what works when it pitches and plans.
- **Find niches that work.** The [niche scout](operations/niches.md), the banner biplane
  over the town, scores niches on YouTube each morning, beyond your own channels: many
  views a day, room for small channels, and views shared by many.

## Where to start

<div class="grid cards" markdown>

- **[Getting started](getting-started.md)**: the whole path, from an empty PC to the
  first finished video, in order.
- **[How it works](architecture.md)**: the pieces and what happens to a job.
- **[Everyday use](operations/everyday.md)**: what to ask Hermes, and the `fleet`
  commands behind it.
- **[Runbooks](runbooks/index.md)**: what to do when something goes wrong.

</div>

## What is in the repository

| Folder | What it holds |
| --- | --- |
| `home/` | Everything that runs on your PC: the `fleet` command, the studio page, the installers for Windows and for Linux or macOS, Hermes' personality (`SOUL.md`) and its two fleet skills, and templates for your settings and secrets. |
| `vps/` | Everything that runs on a VPS: the first-time setup script, the lockdown script, the job worker and the Claude Code provider. The `fleet` command copies this folder to each VPS. |
| `jobs/examples/` | Sample job files. |
| `docs/` | This site. |
| `tests/` | Automated tests, including a full run against a fake VPS. |

The skills and `CLAUDE.md` files that teach each Claude session how to make videos for
a given channel are a separate step. They plug in as [job templates](operations/job-format.md#templates).
