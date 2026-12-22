---
name: fleet-provision
description: Set up, repair or extend fleet VPSs. Bootstrap a fresh Hostinger VPS, join it to Tailscale, close public SSH, install or update Claude Code, push credentials, sync worker code and set what each VPS makes videos about.
version: 1.5.0
metadata:
  hermes:
    tags: [fleet, provisioning, hostinger, tailscale, claude-code]
    category: fleet
    requires_toolsets: [terminal]
---

# Fleet provisioning

## When to use
"Set up vps3", "I rebuilt vps2 on Hostinger", "install Claude on the VPSs", "update
Claude Code everywhere", "new API key for vps4", "add a sixth VPS", "vps3 makes the
History channel now", "I only have three VPSs".

## New or rebuilt VPS
Follow `docs/vps/provisioning.md` in the fleet repository. In short:
1. Confirm with the owner: node name, Hostinger account, public IP, and that the VPS
   was created with the fleet SSH key (`~/.ssh/fleet_ed25519.pub`) and Ubuntu 24.04.
2. Put `public_ip` under the node's section in `~/.config/fleet/fleet.ini`. For a
   rebuilt VPS, also run `fleet forget-host <vps>`.
3. `fleet bootstrap <vps> --public` (root over the public IP, about 5 minutes).
4. `fleet ping <vps>` must work over Tailscale (host = the node name).
5. `fleet lockdown <vps>` closes public SSH. Ask the owner first.
6. `fleet provider install claude <vps>` (it installs the VPS skills too, such as
   `lumina-sfx`)
7. `fleet secrets push claude <vps>`. The file `~/.config/fleet/secrets/<vps>/claude.env`
   must already be filled in by the owner; if it is not, ask them to do it.
8. `fleet provider check claude <vps> --smoke` must print `smoke: ok`.
9. `fleet status <vps>` must show the service active and `claude:ok`.
10. Ask the owner what its videos are about, and set it in their own words:
    `fleet subject <vps> "<their words>"` (see "Subject and channel").

The owner may set up fewer than five VPSs, in any order and on any day. A VPS without a
`public_ip` that was never reached is only `not set up yet`: `all` leaves it out, and it
needs nothing. `fleet ping` tells when a new one answers.

## Subject and channel
Each VPS section in `~/.config/fleet/fleet.ini` has two lines for its videos:
- `subject`: what they are about, any text. Set it with `fleet subject <vps> "..."` when the
  owner says so, never on your own.
- `channels`: the account or accounts (comma separated) the videos go to. Leave it empty until
  the owner names one: the channel then goes by the VPS's name, such as `vps1`. Name it with
  `fleet subject <vps> --channel "<name>"`, before its first sign-in to YouTube, TikTok or
  Instagram: what was saved under the old name stays under it, and the command says what.
  `all` takes any channel that no other VPS names.
- Names match loosely: "Space Facts", "space-facts" and "SPACE FACTS" are one channel.
- Both affect new jobs only. Queued jobs stay where they are unless the owner asks for
  `fleet handover`. Check with `fleet list` and `fleet doctor`.

## Updates
- Worker or adapter code changed in the repository: `git pull` in the repo, then
  `fleet sync`. Running jobs keep running.
- Update Claude Code: `fleet provider install claude all` (add `--version <x.y.z>` to
  pin one version), then `fleet provider check claude all`.
- The VPS skills (`vps/skills/skills.json`) changed with a `git pull`:
  `fleet skills install all`, then `fleet skills` must print `ok` for each skill.
- New credentials: the owner updates `~/.config/fleet/secrets/<vps>/claude.env`; then
  `fleet secrets push claude <vps>` and a `--smoke` check.
- More sessions on a VPS: change `sessions` in `fleet.ini`, then
  `fleet bootstrap <vps> --skip-upgrade`.

## Pitfalls
- `--public` is only for the first bootstrap. Afterwards the node is reached by its
  Tailscale name.
- Never run `fleet lockdown` before `fleet ping <vps>` works over Tailscale.
- Locked out: the owner opens the VPS in Hostinger hPanel, clicks "Web console" on the
  Overview page, and runs `bash /home/fleet/fleet/app/lockdown.sh --undo`.
- Claude Code refuses unattended mode as root, so providers always run as `fleet`.
- A subscription token from `claude setup-token` expires after a year; `fleet health`
  warns about a month before.

## Verification
`fleet health` lists no problems for the node, and the `--smoke` check passes.
