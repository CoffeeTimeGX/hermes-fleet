# The pixel lot's, the lab's, the stages', the zeppelin's and the box office's sounds

These files are rendered with [Lumina SFX](https://github.com/LuminaBench/lumina-sfx)
v1.5.0 (commit `dbf1a1487fbbaa26e7335f5d3e2943219a0612c3`), the sound library the VPSs also
use, then saved as small mono MP3 files. `home/studio/pixel.html` plays the `lot-` files,
`home/studio/lab.html` the `lab-` files, and `home/studio/stage.html` the `stage-` files with
some of the others. `home/studio/zeppelin.html` has no files of its own: inside the zeppelin,
`lot-wind` is the wind outside, `lab-fans` the engines, `lab-air` the cabin, `lot-pitch` a
pitch coming in or a go, `lab-print` a shift, `stage-bin` a pitch dropped, and `lab-on` and
`lab-off` the sound switch and a refusal. `home/studio/boxoffice.html` has none of its own
either: in the box office, `lot-town` is the town outside, `lab-air` the hall, `lot-done` a
new count, `lab-print` the safe taking something, `stage-bin` a sign-in forgotten, and
`lab-on` and `lab-off` the sound switch and a refusal. `fleet studio` serves them as
`/sounds/<file>`.

The owner's own sound pack (`fleet sounds add`) plays before these files. It lives beside
`fleet.ini`, never here: put no sound in this folder unless its licence lets a public
repository hold it.

They are **not** under this repository's licence. The Lumina sound designs are under the
*Lumina Open Game Audio License 1.0* (see Lumina's
[LICENSE](https://github.com/LuminaBench/lumina-sfx/blob/main/LICENSE)): they may ship in an
app that needs them at runtime, with no credit required, but must not be shared as a
sound pack, a sample library or a training dataset. The recordings they are built from are
CC0 (public domain).

| File | Lumina sound | Plays when | Recordings |
| --- | --- | --- | --- |
| `lot-slate.mp3` | `book-cover-shut` | a job starts | [buchklapp](https://freesound.org/people/opriema/sounds/749741/) by opriema (CC0-1.0) |
| `lot-done.mp3` | `timer-complete-chime` | a video is done | made by Lumina (no recording) |
| `lot-fail.mp3` | `console-error-buzz` | a job failed | made by Lumina (no recording) |
| `lot-hold.mp3` | `amber-guidance-console-loses-power` | a VPS reached its usage limit | made by Lumina (no recording) |
| `lot-pitch.mp3` | `quest-accepted-chime` | the zeppelin brings a new pitch | made by Lumina (no recording) |
| `lot-bird-1.mp3` | `sparrow-chirps` | birds by day | [House sparrow.wav](https://freesound.org/people/straget/sounds/404663/) by straget (CC0-1.0) |
| `lot-bird-2.mp3` | `robin-song` | birds by day | [Robin singing](https://freesound.org/people/naturenotesuk/sounds/418425/) by naturenotesuk (CC0-1.0) |
| `lot-bird-3.mp3` | `house-sparrow-contact-call` | birds by day | [House sparrow.wav](https://freesound.org/people/straget/sounds/404663/) by straget (CC0-1.0) |
| `lot-cricket.mp3` | `crickets-beneath-a-half-open-window-loop` | crickets on warm nights | [Night crickets](https://freesound.org/people/Vrymaa/sounds/734642/) by Vrymaa (CC0-1.0); [Rustling Leaves.wav](https://freesound.org/people/FunWithSound/sounds/406099/) by FunWithSound (CC0-1.0) |
| `lot-town.mp3` | `local-streetcar-far-side-of-street-loop` | the town, as busy as the roads | [Train Station](https://freesound.org/people/Sam-Mortley/sounds/774271/) by Sam-Mortley (CC0-1.0); [Squeaking tram departing.wav](https://freesound.org/people/dersinnsspace/sounds/417657/) by dersinnsspace (CC0-1.0) |
| `lot-rain.mp3` | `light-rain-loop` | rain | [08-24-rain-car-windscreen](https://freesound.org/people/DanielHren/sounds/750219/) by DanielHren (CC0-1.0) |
| `lot-storm.mp3` | `heavy-storm-rain-loop` | heavy rain, on top of the rain | [08-24-rain-car-windscreen](https://freesound.org/people/DanielHren/sounds/750219/) by DanielHren (CC0-1.0) |
| `lot-wind.mp3` | `slow-wind-gusts-loop` | wind, in snow, fog and cloud | made by Lumina (no recording) |
| `lab-air.mp3` | `environmental-scrubber-bed-loop` | the lab's air, all the time | made by Lumina (no recording) |
| `lab-hum.mp3` | `energy-blade-hum-loop` | the hologram's hum, louder while Hermes works or listens | made by Lumina (no recording) |
| `lab-fans.mp3` | `desk-fan-running-loop` | the server rack's fans | [table fan.wav](https://freesound.org/people/Cambra/sounds/102710/) by Cambra (CC0-1.0) |
| `lab-pods.mp3` | `bubbles-rising-beside-a-submerged-wall-gentle-laps-loop` | the channel pods bubbling | [140816_Brela_HarborSub2.wav](https://freesound.org/people/blaukreuz/sounds/249755/) by blaukreuz (CC0-1.0); [Aquatic sound of some bubble in a swimming pool (underwater recording)](https://freesound.org/people/felix.blume/sounds/208816/) by felix.blume (CC0-1.0); [Water Splash](https://freesound.org/people/felix.blume/sounds/434978/) by felix.blume (CC0-1.0) |
| `lab-ping.mp3` | `hologram-scan-ping` | Hermes answers | made by Lumina (no recording) |
| `lab-ask.mp3` | `panel-advisory-warning-two-hardware-beeps` | Hermes asks you something, or a proposal comes in | [Microwave Beeps](https://freesound.org/people/joe_anderson22/sounds/389214/) by joe_anderson22 (CC0-1.0); [SWITCH BUTTON PRESSING.wav](https://freesound.org/people/EricsSoundschmiede/sounds/457411/) by EricsSoundschmiede (CC0-1.0) |
| `lab-beep.mp3` | `device-connect-beep` | the microphone opens | made by Lumina (no recording) |
| `lab-print.mp3` | `desktop-printer-paper-feed-engagement` | a change is saved: the log printer prints it | [Ratchet Wrench Fast Multiple](https://freesound.org/people/Rudmer_Rotteveel/sounds/591529/) by Rudmer_Rotteveel (CC0-1.0) |
| `lab-on.mp3` | `layer-visibility-toggled-on` | the sound goes on | [Light Switch ON / OFF](https://freesound.org/people/FillSoko/sounds/257958/) by FillSoko (CC0-1.0); [Normal click](https://freesound.org/people/Breviceps/sounds/448086/) by Breviceps (CC0-1.0) |
| `lab-off.mp3` | `layer-visibility-toggled-off` | a change is refused, or something fails | [Normal click](https://freesound.org/people/Breviceps/sounds/448086/) by Breviceps (CC0-1.0); [Light Switch ON / OFF](https://freesound.org/people/FillSoko/sounds/257958/) by FillSoko (CC0-1.0) |
| `stage-reel.mp3` | `projector-reel-running-loop` | inside a stage, while its VPS makes a video | [Old SLR film camera film advance lever and shutter button click](https://freesound.org/people/khenshom/sounds/516486/) by khenshom (CC0-1.0) |
| `stage-arm.mp3` | `demo-record-armed` | inside a stage, when a video starts | made by Lumina (no recording) |
| `stage-bin.mp3` | `metal-desk-drawer-shut-with-paper-inside` | a video is deleted into the bin | [Steel Drawer Open & Close](https://freesound.org/people/The_Isot_is_Back/sounds/643502/) by The_Isot_is_Back (CC0-1.0) |
| `stage-back.mp3` | `steel-drawer-open` | a video comes back out of the bin | [Steel Drawer Open & Close](https://freesound.org/people/The_Isot_is_Back/sounds/643502/) by The_Isot_is_Back (CC0-1.0) |
| `stage-free.mp3` | `reel-deck-eject-release` | a video is pulled to this computer, or freed from its VPS | [SWITCH BUTTON PRESSING.wav](https://freesound.org/people/EricsSoundschmiede/sounds/457411/) by EricsSoundschmiede (CC0-1.0); [Old SLR film camera film advance lever and shutter button click](https://freesound.org/people/khenshom/sounds/516486/) by khenshom (CC0-1.0) |
| `stage-lights.mp3` | `physical-light-switch` | a stage's lights come on as you go in | [Light Switch On Off.flac](https://freesound.org/people/qubodup/sounds/183994/) by qubodup (CC0-1.0) |

## Make them again

With a clone of Lumina SFX at that commit and Node.js 22.20 or newer:

```bash
bash home/studio/sounds/render.sh /path/to/lumina-sfx
```

Add `lot-`, `lab-` or `stage-` after the path to render only those files.

It renders each sound to WAV with Lumina's `scripts/remix.mjs` (in Node's permission
sandbox: it may read the clone and write only its output folder), then encodes the MP3
files here with `ffmpeg`. To change a sound, change its line in `render.sh`, render, and
listen on the pixel lot, in the lab or inside a stage.
