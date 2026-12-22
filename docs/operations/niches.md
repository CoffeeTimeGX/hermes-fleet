# Niche scout

The niche scout finds the niches that work on YouTube, beyond your own channels. Each
morning it scores a list of niches from 0 to 100: how many views their top videos get,
how many of those come from small channels, and how many channels share them. Hermes tells
you when a niche climbs into the top three or rises fast. On the studio's pixel lot, the
niche scout is the banner biplane circling the town, with today's best niche on its
banner. Board it to see every niche with its numbers and example videos: see
[Inside the biplane](studio.md#inside-the-biplane).

It runs on your PC, beside Hermes, never on a VPS. It only reads public YouTube numbers,
with the trend looker's key. It never starts a channel, plans a video or queues one: what
to make stays your choice.

The [trend looker](trends.md) is its neighbour with a different job: it watches your own
channels' niches for single videos that rise fast today. The niche scout looks wider and
slower, at whole niches, day after day.

## Start

Type these in PowerShell on Windows, or in a terminal on Linux and macOS.

1. **Give it a YouTube key.** The niche scout uses the trend looker's key. If you have not
   made one yet, follow [Set it up](trends.md#set-it-up) on the trend looker's page, then
   run:

    ```
    fleet trends key
    ```

2. **Give it niches to look at.** The starter set is 24 well-known niches for videos
   without a face on screen, like Space facts, Ocean life and Ancient history:

    ```
    fleet niches starter
    ```

    Or add your own. The words are what it searches YouTube for, any of them:

    ```
    fleet niches add "Volcanoes" --words "volcano, eruption, lava"
    ```

3. **Look now**, or wait for Hermes to send it at 07:00:

    ```
    fleet niches look
    ```

    It looks at up to 30 niches a day. With more on the list, the rest wait for the next
    day's look.

4. **See what works**, the best first:

    ```
    fleet niches
    ```

    ```
    Last look: 07:00. YouTube searches used today by the niche scout: 24 of 30.
    1. Deep sea creatures: 88 of 100. Its top 48 videos get 152,000 views a day each (the
    middle one); 34 of 46 come from small channels (under 100k subscribers); 41 channels
    share them. +62% views a day since its last look, RISING
       small channel: "The anglerfish's light, explained" by Abyss Notes (12,400
       subscribers): 1,200,000 views in 3 days. https://www.youtube.com/watch?v=...
       nearby: giant squid, mariana trench, bioluminescence
    2. Space facts: 82 of 100. ...
    ```

## How it scores a niche

For each niche, one look takes:

- one YouTube search: the 50 most watched videos of the last 14 days that match its
  words. It compares short videos (under 4 minutes) unless you pick another length;
- their views, and their channels' subscribers.

Then it scores the niche out of 100:

| Part | Share of the score | What it measures |
| --- | --- | --- |
| Demand | half | The views a day of a typical top video (the middle one). 100 a day counts for nothing, 100,000 a day or more counts in full. |
| Room | three tenths | The share of the top videos that come from small channels, under 100,000 subscribers. |
| Spread | a fifth | How many different channels share the top videos. |

A niche with many views, many of them on small channels, spread over many channels, is one
a new channel can get into. A niche whose views all go to two big channels scores lower,
however many views it has.

A niche with fewer than 10 videos in two weeks is marked **thin**: too few to judge well.
Try broader words.

Each look also notes the **nearby** phrases: words that come up again and again in the
niche's top videos, from more than one channel, that its own words do not have. Some are
niches of their own, worth adding.

## What Hermes tells you

At 07:00, Hermes' `fleet-niches` job runs `fleet niches look --wake`. Most mornings
nothing changes much, and Hermes is not even woken. Hermes hears from the scout only when:

- a niche comes into the top three; or
- a niche rises fast: its views a day are up 50% or more since its last look. The same
  niche is news again after a week at most.

Then Hermes tells you, in a few short lines, which niches work now and why, with one
example video each, and whether one would suit a new channel or one of yours:

```
Deep sea creatures just came into the top three: 88 of 100, and rising fast (+62% views
a day). Its top videos get about 152,000 views a day, and 34 of 46 come from small
channels. Example: "The anglerfish's light, explained" by Abyss Notes, a channel of
12,400 subscribers, 1.2 million views in 3 days.
It would suit Nature on vps4.
I added "Giant squid" to the scout's list: it came up in many of those videos.
```

Hermes may add up to three nearby niches at a time, 12 in all, and says which and why.
Remove any you don't want. Hermes never starts a channel, plans a video or queues
anything from what the scout finds.

The [daily report](scheduled-checks.md#the-daily-report) lists the three best niches, and
says so when the scout did not look.

## Your list

| You want to | Run |
| --- | --- |
| See the niches, the best first | `fleet niches` |
| Every number, as JSON | `fleet niches --json` |
| Add a niche, or change what one searches for | `fleet niches add "Deep sea" --words "deep sea, ocean creatures"` |
| Search one country, or one language | add `--region US` or `--language en` |
| Judge it by longer videos | add `--length medium` (4 to 20 minutes), `--length long` (over 20) or `--length any` |
| Remove a niche | `fleet niches remove "Deep sea"` |
| Add the starter set | `fleet niches starter` |
| Look now | `fleet niches look` |

You can do the same in the biplane, in `fleet studio`.

## Make videos about a niche

When you like a niche, give it to one of your VPSs. In the biplane, press **Make videos about
it** on the niche, then the VPS. Or type it:

```powershell
fleet subject vps2 "Deep sea creatures"
```

From its next video on, that VPS makes videos about it. Its finished videos and its channel stay
as they are, and you can change it again whenever you like: see [Subjects](subjects.md). With the
button, the [trend looker](trends.md) also takes the niche's search words for that channel, unless
you gave it words of your own.

- The list holds 60 niches at most.
- Each niche is looked at once a day at most. `fleet niches look` takes the niches that
  are due: new ones, and those last looked at 20 hours ago or more.
- When you change what a niche searches for, its numbers start afresh at the next look.

## Its YouTube searches

Google gives each Cloud project 100 YouTube searches a day, apart from its 10,000 quota
units a day for everything else (see Google's
[quota costs](https://developers.google.com/youtube/v3/determine_quota_cost)). The niche
scout and the trend looker share them, since they share the key. So the scout keeps to 30
searches a day by default, one for each niche it looks at, plus 2 quota units for each
niche's videos and channels. The trend looker needs one search per channel at each of its
three looks, 15 a day for 5 channels.

To give the scout more or fewer, set `niche_searches` in the `[defaults]` part of
`fleet.ini` (0 to 100; with 0 it stops looking):

```ini
[defaults]
niche_searches = 30
```

The day starts again at midnight, Pacific time. Need more? Ask Google for more quota for
your project (the **Quotas** page of the YouTube Data API in the Google Cloud console), or
give the niche scout its own key and project.

## TikTok and Instagram

The niche scout reads YouTube only, because YouTube is the only one of the three whose
official API shows anyone's public videos with their views.

- **TikTok**: its Research API is only for non-commercial research, and its Display API,
  the one the [box office](box-office.md) uses, reads only your own account. TikTok's own
  Creative Center shows what is popular on TikTok now, by hashtag, song and creator, in
  many countries. Look there by hand: the biplane links it.
- **Instagram**: searching a hashtag's top posts needs an app with Facebook Login that
  Meta has approved for public content, 30 hashtags a week, and it gives likes and
  comments, not views. The box office signs in with Instagram Login, which reads only your
  own account. So the scout leaves Instagram out.

Many niches that work in YouTube Shorts also work as TikToks and Reels. The box office
shows how your own videos do on all three.

## When something goes wrong

| You see | What it means |
| --- | --- |
| `No YouTube API key yet` | Make one and run `fleet trends key`: see [Start](#start). |
| `N niche(s) wait for tomorrow` | The day's searches are used. Nothing is broken: the next look takes them. |
| `HTTP 403` or `quotaExceeded` | The project's searches or quota for the day are spent, or the YouTube Data API is not on for the key's project. It looks again after midnight, Pacific time. |
| `no video found in the last 14 days` | Nothing matches its words. Try other words with `fleet niches add`. |
| `Few videos: try broader words` | Fewer than 10 videos in two weeks. |
| `niches.json: ... Fix it, or move it away` | The file next to `fleet.ini` is damaged. Move it away to start afresh. |
