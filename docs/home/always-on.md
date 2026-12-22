# Keep it running

## What needs your PC, and what does not

The VPSs do the work, and they **do not need your PC** to do it. A VPS keeps working
through its queue when your PC is off, asleep or offline, and it keeps every finished
job until your PC has downloaded it.

Your PC is needed for:

- talking to Hermes (terminal or Telegram),
- queuing new jobs,
- the scheduled checks: health alerts every 10 minutes, pulls every 30 minutes and the
  daily report.

So you can queue a day of work in the morning and turn the PC off. When it is back on,
the next scheduled pull collects everything that finished, and the health check tells
you about anything that went wrong.

If you want alerts and Telegram replies at any hour, keep the PC awake and logged in.

## Keep the gateway running

The scheduled checks, Telegram and the lab's chat all live in one program on your PC: the
Hermes gateway. Run this once:

```
fleet gateway keep
```

It does three things:

1. It installs the gateway so that it starts when you log in (`hermes gateway install`).
2. It starts the gateway now if it is not running.
3. On Windows, it adds a watch: a scheduled task named `Fleet_Gateway_Watch` that looks
   every 10 minutes and starts the gateway again if it is gone. It runs while you are
   logged in, on battery too, and right after the PC wakes up.

To see how it is doing, at any time:

```
fleet gateway
```

```
Hermes gateway (it runs the scheduled checks, Telegram and the lab's chat)
  running now:                  yes (last sign of life 20 seconds ago)
  starts when you log in:       yes (windows)
  watched every 10 minutes:     yes
```

It also lists the gateway's last stops that nothing announced, with how long it stayed
off, and each time the watch started it again. `fleet doctor` has the same two checks.

If a line says `cannot tell`, your Hermes is too old to answer that. Run `hermes update`,
then `fleet gateway keep` again.

One thing is not in the gateway: the lab's own Telegram bot. It lives in `fleet studio`, so
the lab's conversation [on your phone](../operations/lab.md#on-your-phone-with-telegram)
works only while the studio runs. Your chat with the director's bot does not need the studio.

### Why the gateway stops

A gateway that was never installed does not come back by itself:

- **Started by the Hermes desktop app.** It ends when you shut down or restart the PC, or
  when Windows restarts for an update. It stays off until you open the app again.
- **Started by a chat.** When no gateway runs, the first chat starts one for itself. That
  one stops again after 10 minutes with nothing to do.
- **After `hermes update`.** The update stops the gateway, and on Windows the new one
  sometimes does not start.
- **A full disk.** Hermes cannot write its state. `fleet gateway` warns under 1 GB free.

`fleet gateway keep` covers the first three. Linux and macOS need no watch: there, the
service that Hermes installs restarts by itself.

### Stop it on purpose

The watch starts a stopped gateway again within 10 minutes. To stop the gateway and keep
it stopped, turn the watch off first:

```
fleet gateway off
hermes gateway stop
```

`fleet gateway keep` turns everything back on. `hermes update` needs nothing: the watch
leaves a gateway alone while Hermes updates it.

## Windows

- **No sleep on mains power.** *Settings > System > Power & battery > Screen and sleep*:
  set *When plugged in, put my device to sleep after* to **Never**. The screen can still
  turn off.
- **Laptops:** in *Control Panel > Power Options > Choose what closing the lid does*, set
  *When I close the lid (Plugged in)* to **Do nothing**.
- **Stay logged in.** The Hermes gateway starts when you log in and stops when you log
  out. Lock the screen (++windows+l++) instead of signing out.
- **Windows Update restarts.** After an update restart, Hermes comes back when you log
  in again, once you ran `fleet gateway keep`. Set your *active hours* in *Settings > Windows Update > Advanced options* so
  restarts happen when they disturb least.
- **Tailscale** runs as a Windows service and starts with Windows. Nothing to do.

Check after a restart: `fleet gateway`.

## Linux

- Turn off automatic suspend in your desktop's power settings, or for good:

    ```bash
    sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
    ```

- If nobody stays logged in, let your user's background services run anyway:

    ```bash
    sudo loginctl enable-linger $USER
    ```

## macOS

- *System Settings > Energy* (desktop Macs) or *Battery > Options* (laptops): turn on
  **Prevent automatic sleeping when the display is off**. From a terminal, the same for
  when the Mac is on its charger: `sudo pmset -c sleep 0`.

## After the PC was off

Nothing to do. Within 30 minutes the scheduled pull downloads what finished, and within
10 minutes the health check reports open problems. To catch up at once, ask Hermes
*"collect the finished videos and tell me what happened while I was away"*, or run
`fleet pull` and `fleet health`.
