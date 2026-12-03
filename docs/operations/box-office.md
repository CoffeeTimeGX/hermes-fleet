# Box office

The box office counts how each channel's own videos do on YouTube, TikTok and Instagram,
and works out what works on each channel. Hermes reads it before it pitches you a video
on a trend, and when it plans the week. The zeppelin shows it under **What works**.

On the studio's pixel lot, the box office is the cinema across the boulevard, next to the
lot. Its marquee shows today's new views and the week's most watched video, and the longer
its queue, the more views came in today. Go inside to see every number, and to fill its
safe with the keys and sign-ins it reads with: see
[Inside the box office](studio.md#inside-the-box-office).

![Inside the box office: the lobby on the left, the channels' numbers on the right](../assets/boxoffice.png)

It runs on your PC, beside Hermes, never on a VPS. It reads only through each platform's
official API, with your own key and sign-ins. It never posts, and it changes nothing on
your accounts.

## What it reads

| Platform | What it needs | What it reads |
| --- | --- | --- |
| YouTube | The YouTube API key of the [trend looker](trends.md), and the channel's handle. YouTube's numbers are public, so there is no sign-in. | The newest 50 public videos, with their views, likes, comments and length, and the channel's subscribers. |
| TikTok | The channel's TikTok sign-in, allowed to read its videos. It needs TikTok's Display API in your TikTok app. | The newest 40 public videos, with their views, likes, comments, shares and length. |
| Instagram | The channel's Instagram token, with the permission to read its insights. | The videos and Reels among the newest 30 posts, with their likes and comments, and the views, reach, saves and shares of the newest Reels. |

TikTok and Instagram use the same sign-ins as [publishing](publishing.md). Sign a channel
in once, and both work.

## How a day goes

1. **Every 3 hours**, Hermes' `fleet-boxoffice` job runs `fleet boxoffice look --quiet`.
   It reads every channel that is set up, on each platform, and keeps the numbers on your
   PC. It is a plain script: Hermes' model is not woken, and you get no message when all
   is well.
2. **When a platform stops answering** for a channel, for example because a sign-in ended
   or a handle changed, you get one message, once:

    ```
    Box office: the YouTube numbers of Space Facts stopped coming: YouTube knows no channel @spacefacts. Fix it in the box office's safe (fleet studio), or: fleet boxoffice youtube "Space Facts" @handle
    ```

    The other platforms and channels go on. Until you fix it, the problem shows in the
    safe, in the morning report and in `fleet boxoffice`.

3. **When a video rises** in a channel's niche, Hermes reads what works on that channel
   before it pitches, and leans toward it. Inside the zeppelin, the pitch shows those lines
   too. See [Trend looker](trends.md).
4. **On Sundays**, when Hermes plans next week, it reads `fleet boxoffice` too. See
   [Week plan](week-plan.md).
5. **Each morning**, the [daily report](scheduled-checks.md#the-daily-report) says how many
   new views came in, the week's most watched video, and what needs a fix.

## Set it up

You set it up in the box office's safe, in `fleet studio`, or with commands in a terminal
on your PC. Both do the same. Set up what you use: one platform is enough to start.

### YouTube

**1. The YouTube API key.** It is the trend looker's key. If you made one for the trend
looker, there is nothing to do. If not, make one as in
[Set up the trend looker](trends.md#set-it-up), steps 1 to 5. Then put it in the safe,
under **YouTube API key**, or type:

```powershell
fleet boxoffice key
```

Paste the key and press Enter. It stays hidden while you paste. It is the same as
`fleet trends key`: the trend looker and the [niche scout](niches.md) get it too.

**2. Each channel's handle.** In the safe, under the channel, type its YouTube handle (like
`@spacefacts`), the link to the channel or its channel id, and press **Save**. Or:

```powershell
fleet boxoffice youtube "Space Facts" @spacefacts
```

The box office checks the channel with YouTube first, and says its name.

### TikTok

TikTok reads with the same app as [publishing](publishing.md#tiktok). If you have none yet,
make it as described there, steps 1 to 5, then come back here.

1. Sign in at [TikTok for Developers](https://developers.tiktok.com/) and open your app.
   Under **Products**, click **Add products** and add **Display API**. Make sure the app
   has the scope `video.list`.
2. Submit the app for review again, as for publishing. Explain the new part: *"The app
   also reads my own channel's video numbers, on my own computer, for my own use."* The
   box office can read the videos once TikTok has approved it.
3. Put the app's **client key** and **client secret** in the safe, under **TikTok app**.
   If publishing already has them, the safe says **Set**: skip this.
4. Sign each channel in. In the safe, under the channel, press **Sign in with TikTok**.
   Your browser opens TikTok: sign in with the channel's TikTok account and allow the
   app. Or type:

    ```powershell
    fleet boxoffice login tiktok --channel "Space Facts"
    ```

TikTok sends the browser back to your PC (`http://127.0.0.1:8741/callback/`, the same
address as for publishing). So **Sign in with TikTok** works only in the box office on the
PC that runs `fleet studio`, not on your phone.

A channel that is signed in for publishing signs in once more: the new sign-in can then
both read and publish. The box office and publishing keep one sign-in for each channel.

### Instagram

Instagram reads with the same Meta app and the same kind of token as
[publishing](publishing.md#instagram). The account must be a professional account
(Business or Creator).

1. The token needs the permission `instagram_business_manage_insights`, beside
   `instagram_business_basic`, to read the views. The Instagram product of your Meta app
   offers both. If your app does not have it, add it on the app's **App Review** page.
2. Make a token for the channel's account, as for publishing: in your app's dashboard,
   open **Instagram**, then **API setup with Instagram login**, and click
   **Generate token** next to the account.
3. Paste it in the safe, under the channel, in **Its access token**, and press **Put it in
   the safe**. Or type:

    ```powershell
    fleet boxoffice login instagram --channel "Space Facts"
    ```

    It is not shown while you paste.

A token without the insights permission still gives the likes and comments. The box office
then says what is missing.

### Then

**Create Hermes' job,** in a terminal on your PC:

```powershell
fleet hermes-cron
```

It adds `fleet-boxoffice` and leaves the jobs you already have.

**Count once now,** to see it work:

```powershell
fleet boxoffice look
```

Or press **Count now** on the box office's **Counts** tab.

## The safe

The safe is where the box office keeps what it reads with: the YouTube API key, your TikTok
app's keys, and each channel's TikTok sign-in and Instagram token.

![The box office's safe: the YouTube API key and the TikTok app, each set, and a box for a new key](../assets/boxoffice-safe.png)

- **What can be checked is checked first.** Google checks the YouTube key, and Instagram
  the token. Nothing is saved when they refuse it. TikTok checks your app's keys at the
  first sign-in.
- **It stays on your PC,** in `~/.config/fleet/secrets/publish/` (on Windows,
  `%USERPROFILE%\.config\fleet\secrets\publish\`), where only your user may read it.
- **It never comes back out.** The safe shows only what is set, never a key or a token:
  not on the page, not to Hermes, not to a VPS.
- **Only your PC can fill it,** or a device you gave the lab's key (the `#key=` address
  that `fleet studio --tailnet` prints). TikTok's sign-in works only on your PC.
- **Forget** takes a channel's sign-in out of the safe. Press it twice: it asks
  **Sure? Forget it** first. The box office stops reading that platform for that
  channel, and publishing there needs a new sign-in. To cut the app off at the platform
  too, remove it in the account's settings there. For YouTube, **Forget** stops reading
  the channel's handle. The numbers already read stay.

## What works

The box office judges a video once it is two days old. It compares its views with a
typical video of the same channel on the same platform: the middle one of its newest
videos, up to 30, that are two days old or more. 2x is twice the usual, 0.5x half. So a
small platform and a big one weigh the same. A platform needs three such videos before
the box office can judge.

From the videos of the last 60 days, it says:

- **A typical video** on each platform, and the **best this week**.
- **Doing better** and **doing worse**: the words in titles whose videos do 1.3x or more,
  or 0.75x or less. A word counts once 2 judged videos have it, or 3 once 20 videos are
  judged.
- **Length**: when videos under a minute, of one to three minutes, or over three minutes
  do at least a quarter better than the others.
- **Videos from trend pitches**: how the videos you said *go* to did.
- **Up or down**: the videos of the last two weeks against the two weeks before.

`fleet boxoffice` prints it all:

```
fleet boxoffice
```

```
Last look: 09:00. Hermes looks every 3 hours with its fleet-boxoffice job.
History (made on vps2)
  YouTube @historyin60: no video yet
  TikTok: not read yet: it needs its TikTok sign-in (fleet boxoffice login tiktok --channel "History", or the box office's safe)
  Instagram: not read yet: it needs its Instagram token (fleet boxoffice login instagram --channel "History", or the box office's safe)
Space Facts (made on vps1)
  YouTube @spacefacts: 12 videos, a typical one 1,285 views, 4 this week with 4,010 views, 7,416 subscribers
  TikTok: 11 videos, a typical one 4,580 views, 3 this week with 13,836 views, 20,595 followers
  Instagram @spacefacts: 9 videos, a typical one 1,886 views, 3 this week with 4,210 views, 3,120 followers
  Best this week: "The secrets of the Big Bang" on TikTok, 10,574 views, 2.31x a typical one.
  Doing better: titles with "secrets" (1.71x, 8 videos).
  Doing worse: titles with "facts" (0.46x, 8 videos).
  Up 3%: the videos of the last two weeks against the two weeks before.
```

Hermes gets the same lines for a channel when it pitches. It leans toward what works, but
it is a hint, not a rule: a good trend can still be worth a video that the numbers do not
favour yet.

## How much it costs

Nothing:

- **YouTube.** A look at one channel uses 3 units of the API key's 10,000 a day: the
  channel, its list of uploads and its videos' numbers, 1 unit each. Eight looks a day at
  5 channels use 120. The box office stops at 600 a day, so the rest stays for the trend
  looker and for uploads. YouTube's day starts again at midnight, Pacific time.
- **TikTok.** Two pages of 20 videos at each look.
- **Instagram.** The newest 30 posts, and the views of up to 6 Reels at each look, the
  newest first. A Reel older than 14 days keeps the views of the last look that asked.

## Good to know

- It reads only your own channels, through each platform's official API, with keys and
  sign-ins of your own. It does not scrape pages, and it never posts. These are the ways
  each platform offers for this.
- The numbers stay on your PC, in `~/.config/fleet/boxoffice.json`: the newest 50 videos
  of each channel on each platform, the new views of the last 60 days, and the last 60
  looks.
- **New views** are what a look found since the one before. A new video counts whole on
  its first look. The first look at a channel only sets where it starts.
- A video you sent with `fleet publish` is linked to the job that made it: on YouTube and
  Instagram by its id, on TikTok by its caption, because TikTok's inbox gives no id. That
  is how the box office knows which videos came from trend pitches.
- Instagram says its numbers can be up to 48 hours late, and that some of them are not
  available for accounts with fewer than 100 followers.
- An Instagram token lasts 60 days. The box office makes it new once a day while it reads,
  as publishing does. A TikTok sign-in lasts about a year.
- It reads the channels of `fleet.ini` (the `channels` of each VPS). A channel you take
  out there is no longer read.

## Commands

| Command | What it does |
| --- | --- |
| `fleet boxoffice` | What the box office knows: each channel on each platform, and what works. `--channel "Space Facts"` shows one channel, `--json` everything. |
| `fleet boxoffice look` | Reads the numbers now. |
| `fleet boxoffice youtube "Space Facts" @spacefacts` | Says which YouTube channel is the channel's. A link or a channel id works too, and `""` stops reading it. |
| `fleet boxoffice login tiktok --channel "Space Facts"` | Signs a channel in to TikTok, so the box office can read its videos. |
| `fleet boxoffice login instagram --channel "Space Facts"` | Saves a channel's Instagram token. |
| `fleet boxoffice forget tiktok --channel "Space Facts"` | Forgets a channel's sign-in on one platform (`youtube`, `tiktok` or `instagram`). |
| `fleet boxoffice key` | Saves the YouTube API key, like `fleet trends key`. |

## If something goes wrong

| Message | What to do |
| --- | --- |
| `not read yet: it needs its YouTube handle` | Give it in the safe, or with `fleet boxoffice youtube "<channel>" @handle`. |
| `not read yet: it needs the YouTube API key` | [Make one](trends.md#set-it-up) and put it in the safe, or run `fleet boxoffice key`. |
| `it needs a TikTok sign-in that may read its videos`, or `TikTok did not let the box office read the videos` | Add the Display API to your TikTok app ([TikTok](#tiktok), steps 1 and 2), then sign in again. |
| `TikTok sends the sign-in back to the computer that runs fleet studio` | Press **Sign in with TikTok** in the box office on that PC, not on another device. |
| `Instagram gives the likes and comments but not the views` | The token lacks `instagram_business_manage_insights`. Make a new token with it and put it in the safe. |
| `the box office spent its 600 quota units of today` | It reads YouTube again after midnight, Pacific time. |
| `Google did not take the key, so nothing was saved` | Check the key, and that the YouTube Data API v3 is on in its Google Cloud project. |
| `Box office: no look in that time`, in the morning report | Hermes' job is missing: run `fleet hermes-cron`, and keep the Hermes gateway running. |
