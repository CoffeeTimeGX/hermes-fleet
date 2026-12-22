# Security

The fleet is built so that the most valuable things, your secrets and your PC, are
never exposed to the VPSs, and the VPSs are never exposed to the internet. This page
says what protects what, and where the limits are.

## The short version

- **Secrets stay on your PC.** A VPS receives its own Claude credential, and only the
  keys you add to the same file yourself, for an MCP server in the
  [lab](../operations/lab.md).
- **The VPSs are closed to the internet.** After lockdown, SSH answers only over your
  private Tailscale network, and only your own devices may use it.
- **The VPSs cannot reach your PC or each other.** Connections always start at your PC.
- **The sessions run without root.** Claude Code runs as the unprivileged `fleet` user,
  which may not change the system.
- **A broken or compromised VPS is replaced, not repaired.** It holds nothing that cannot
  be recreated in about fifteen minutes.

## Where every secret lives

| Secret | Where | What it opens |
| --- | --- | --- |
| Claude token or API key, one per VPS | Your PC (`~/.config/fleet/secrets/<vps>/claude.env`) and that VPS (`~/.config/fleet/providers/claude.env`, readable only by `fleet`) | That VPS's Claude account |
| The director's model provider key | The director's `.env` on your PC | Your account with the provider the director runs on |
| Telegram bot token | The director's `.env` | Your bot |
| The token of the lab's own Telegram bot (optional) | Your PC only (`~/.config/fleet/secrets/lab/telegram.json`) | The bot that carries the lab's conversation to your phone |
| Hostinger API tokens (optional) | The director's `.env` | Everything in that Hostinger account |
| Tailscale auth key | Your PC (`~/.config/fleet/secrets/tailscale.env`) | Adding machines to your tailnet as `tag:fleet` |
| The fleet SSH key | Your PC (`~/.ssh/fleet_ed25519`) | The `fleet` and `root` users on every VPS |
| Publishing apps and sign-ins (optional) | Your PC only (`~/.config/fleet/secrets/publish/`) | Uploading to your channels' YouTube, TikTok and Instagram accounts, and reading their videos' numbers for the box office |
| The YouTube API key (optional) | Your PC only (`~/.config/fleet/secrets/publish/`) | Reading public YouTube data for the trend looker, the niche scout and the box office, within your Google Cloud project's quota |
| Keys for the lab's MCP servers (optional) | Your PC (`~/.config/fleet/secrets/<vps>/claude.env`) and that VPS, in the same file as its Claude credential | The outside service, such as a search API |

None of them is in the repository, and none passes through a chat: you type them into
these files yourself, and Hermes is told never to print them or ask for them. How to
change each one: [Rotate credentials](../runbooks/rotate-credentials.md).

## The network

```mermaid
flowchart LR
  pc["Your PC<br/>and your other devices"] -- "SSH, port 22, over Tailscale" --> vps["vps1 ... vps5<br/>(tag:fleet)"]
  vps --x|"blocked by the Tailscale policy"| pc
  vps -- "HTTPS" --> internet["Anthropic's API,<br/>package mirrors, the web"]
  scan["Internet scanners"] --x|"nothing open after lockdown"| vps
```

- **Tailscale's access policy** ([`home/tailscale-policy.example.hujson`](https://github.com/CoffeeTimeGX/hermes-fleet/blob/main/home/tailscale-policy.example.hujson))
  lets your own devices reach each other and port 22 on the VPSs. It gives the VPSs,
  tagged `tag:fleet`, no access to anything on your tailnet.
- **The VPS firewall** (ufw) blocks every incoming connection except from Tailscale, and
  UDP port 41641, which Tailscale uses for direct connections. Before lockdown it also
  allows SSH on the public address, rate limited.
- **SSH** accepts keys only, no passwords. Root may log in with a key only. Only the
  `root` and `fleet` users may log in at all. fail2ban bans an address for an hour after
  five failed logins.
- **Outgoing traffic is open.** The sessions need Anthropic's API, and they download
  tools, fonts and footage as they work. The fleet does not restrict where a VPS
  connects to.

## On each VPS

- **The `fleet` user** runs the worker and every Claude session. It has no password. With
  `sudo` it may only start, stop, restart and query its own worker service.
- **Root** is reached only with the fleet key, and only for setup and repairs: the
  bootstrap, lockdown, reboots and `fleet exec --root`. Hermes asks before it uses it.
- **Security updates** install automatically every day. `fleet health` tells you when
  one needs a reboot.
- **The worker service** runs with `NoNewPrivileges` and a read-only view of the system
  folders.

## The Claude sessions

By default a session runs with `bypassPermissions`: it can run any command the `fleet`
user may run, without asking. That is what lets it work unattended, and it means:

- it can read and change every workspace on its VPS, not just its own,
- it can read its VPS's Claude credential,
- it can reach anything on the internet.

Anthropic recommends this mode only for isolated environments. The fleet's VPSs are
isolated in the ways that matter here: each is a machine of its own that does only this
work, holds no other secret, and cannot reach your PC or the other VPSs. They are not
cut off from the internet, because the sessions need it.

The realistic risk is **prompt injection**: a web page, file or video description that a
session reads could contain instructions that trick it, for example into sending its
credential somewhere or deleting work on its VPS. The damage stays on that VPS and that
Claude account, and you can rebuild the one and rotate the other. To lower the risk for
jobs that read content you do not trust:

- give them an exact list of tools with `"permission_mode": "dontAsk"` and
  `allowed_tools` (see [Job format](../operations/job-format.md#permissions)),
- keep web research and production in separate jobs,
- prefer API keys with a spend limit for that kind of work.

**What comes back to your PC** is files made by an unattended session. Open videos and
images as usual. Treat scripts or programs in a job's `output/` like any code you
downloaded: read them before you run them.

## On your PC

Your PC holds every secret, and the fleet key has no passphrase so that the scheduled
checks can use it. Protect the PC accordingly:

- a password or PIN on your user account, and a screen lock,
- disk encryption (BitLocker on Windows, FileVault on macOS, LUKS on Linux),
- updates for the system, Tailscale and Hermes.

The studio (`fleet studio`) is a small web server that runs only while you keep it open.
It listens on `127.0.0.1`, so only your PC can open it, or with `--tailnet` on your PC's
Tailscale address, which the fleet's policy lets only your own devices reach. It answers
only requests addressed to those names, and shows what `fleet status` and `fleet jobs`
show plus each running session's latest step. The board and the lot change nothing; the
lab is the one page that does, as the next section says. The screening room serves the videos and pictures that finished jobs left in your results
folder, and nothing else from your disk: no listings, no other file types, nothing
outside a job's `output` folder.

**Publishing** sends videos from your PC to YouTube, TikTok and Instagram with their
official APIs, through apps of your own. The sign-ins never leave your PC. YouTube
uploads are private and TikTok uploads wait in your inbox; only an Instagram post is
public at once, and the command needs `--now` for it. Instagram fetches the video from
a public link, so for those few minutes the fleet shares that one file with Tailscale
Funnel, on a random secret path, and switches it off again. Nothing else on your PC is
shared. See [Publishing](../operations/publishing.md).

**The box office** reads your channels' numbers from your PC, with each platform's
official API and the same sign-ins as publishing, and it never posts. Its safe, in the
studio, takes keys and sign-ins. It checks them with the platform when it can, saves them
in the same `publish/` folder, and never sends them back: not to the page, not to Hermes,
not to a VPS. The page only learns whether each one is set. A TikTok sign-in starts only
on your PC itself, because TikTok sends it back to `127.0.0.1`. See
[Box office](../operations/box-office.md#the-safe).

**The niche scout** reads public YouTube numbers from your PC, with the trend looker's key,
and it never posts. It tells YouTube nothing about your channels: it sends the words of the
niches on its list as searches, then asks for the numbers of the videos and channels they
found. See [Niche scout](../operations/niches.md).

Hermes runs commands in your user account. Its guardrails are its instructions
(`SOUL.md` and the skills), the approvals it asks for before risky steps, and a deny list
that `fleet init` sets: no `fleet exec all ... rm -rf`, no reading the secrets folder or
its own `.env`. Telegram reaches Hermes only from the user ids in
`TELEGRAM_ALLOWED_USERS`. These are guardrails, not a sandbox, so keep the bot to
yourself.

**Allow everything mode** (`fleet allow everything`) takes away the approvals: Hermes runs
its commands without asking, and plan topics and its proposals count as approved. What
cannot be undone stays with you. See
[Allow everything mode](../operations/allow-everything.md) for what it changes and what
it never covers. You turn it on, at your own keyboard: the command is on Hermes' deny list
and its instructions forbid it. That too is a guardrail, not a sandbox.

## The lab

The [lab](../operations/lab.md) changes the lab's file on your PC, and Hermes' own skills
and routines. The jobs get the lab's parts when your PC sends them. Two things connect to
the VPSs, from your PC and only when you ask: the lab's relay switchboard, which moves
queued videos and a channel's keys through your PC (see [The relay](../operations/relay.md)),
and the inside of a stage, where you delete a video (see
[Inside a stage](../operations/studio.md#inside-a-stage)). Inside the zeppelin you answer
Hermes' pitches, which can queue a video on a VPS (see
[Inside the zeppelin](../operations/studio.md#inside-the-zeppelin)). The box office
connects to no VPS: its safe keeps keys on your PC (see
[Inside the box office](../operations/studio.md#inside-the-box-office)). The biplane
connects to no VPS either: it changes the niche scout's list on your PC (see
[Inside the biplane](../operations/studio.md#inside-the-biplane)).

**Who can change it.** The studio takes a change only from the lab's own page, the
inside of a stage, the inside of the zeppelin, the box office or the biplane: addressed to the studio's own name, from a page of that same address
(its `Origin`), as JSON, and with the lab's key. Your PC gets the key with the page. Another device needs the address
with `#key=` that `fleet studio --tailnet` prints, and the key is new each time the
studio starts. A web page from anywhere else cannot send a change through your browser,
and it cannot show the studio inside its own page to trick a click: the studio lets only
its own pages do that, as the lot does with the lab. Keep the `#key=` address to yourself: on your tailnet, it lets a device change the lab and
the subjects, change and delete videos, answer pitches, fill the box office's safe, change the niche scout's list and
talk to Hermes as you.

**Deleting videos.** A VPS deletes a video only once your PC has it: its worker refuses
the rest. Your PC's copy goes to a bin for 30 days first. Only the studio's own pages,
with the key, can ask for a delete.

**Relays.** A relay never moves a Claude credential, `CLAUDE_*`, `ANTHROPIC_*` or `FLEET_*`
values: each VPS keeps working on its own account. The keys it moves are the ones the
lab's MCP servers name for that channel. They go over the same SSH connection as
`fleet secrets push`, into a file only the `fleet` user can read, `relay/<channel>/keys.env`,
and only that channel's relayed jobs get them. They go once the relay ends and its last
job there is done.

**Keys for MCP servers.** The lab refuses a key in an MCP server's settings: you write
`${NAME}`, and the value goes into the VPS's `claude.env` with `fleet secrets push claude`.
From there, like the Claude credential, the job's session can read it. Use keys with a
spend limit and only the rights the server needs. An MCP server runs on the VPS with the
job's rights, so add only servers you trust, from their official packages.

**Switches are guardrails, not walls.** A tool switched off becomes a deny rule in the
job's `.claude/settings.local.json`, and Claude Code applies deny rules in every
permission mode. But in the default `bypassPermissions` mode, a session can change the
files in its own workspace, that settings file included, without asking. The switches keep
a job on the path you chose; they do not stop a session that a prompt injection turned
against them. For a hard limit, give the job an exact list of tools with
`"permission_mode": "dontAsk"` and `allowed_tools` (see
[Job format](../operations/job-format.md#permissions)).

**Hermes at the hologram** is the same director as in its terminal and on Telegram, with
the same deny list and approvals. Before a risky command, it asks in a card, and the lab
offers only **Allow once** and **Deny**: never "always allow". Without an answer, Hermes
takes a no. In basic mode it cannot ask, so a risky command does not run.

**The lab's conversation on Telegram** is optional. When you connect it, fleet studio on
your PC reads the messages of a bot you made for it, and sends that bot what is said and
done in the conversation: your messages, Hermes' answers, its steps with the start of
their results, and its questions. So that text passes through Telegram, as your chat with
the director does. The studio only connects out to `api.telegram.org`: nothing on your PC
is opened. It hears one private chat, the first one that sends the code the lab showed
(15 minutes, five wrong tries at most), and checks both the chat and the sender on every
message and button. That chat can do what the lab's key lets a device do at the hologram:
write to Hermes, stop it, and answer its questions with **Allow once** or **Deny**. The
token is kept in `secrets/lab/telegram.json`, never goes back to a page, and is not
written in an error.

**Voice.** What you type goes from the browser only to your PC, where Hermes reads it as
it reads your Telegram messages. When you talk, your browser turns your voice into words:
on your device when it can, otherwise it may send the recording to an online speech
service, and the lab tells you before the first time. Hermes' answers are read aloud only
by a voice on your device.

## The repository is public

It contains no secrets, addresses or personal details: your inventory, secrets and keys
live outside it, and `.gitignore` refuses the usual secret file names (`*.env`,
`fleet.ini`, `secrets/`, SSH keys). The example files hold empty values only. If a secret
is ever committed by mistake, change it at once: removing it from the history does not
undo the leak.

## If something is compromised

| What | Do this |
| --- | --- |
| A VPS behaves strangely, or may have been broken into | [Rebuild it](../runbooks/rebuild-vps.md), then rotate its Claude credential. |
| A Claude token or key leaked | [Rotate credentials](../runbooks/rotate-credentials.md) for that VPS. |
| Your PC was lost or stolen | [If your PC is lost or stolen](../runbooks/rotate-credentials.md#if-your-pc-is-lost-or-stolen) |
| The fleet SSH key may have been copied | [The fleet SSH key](../runbooks/rotate-credentials.md#the-fleet-ssh-key) |
