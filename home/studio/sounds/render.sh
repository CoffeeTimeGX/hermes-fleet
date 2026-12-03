#!/usr/bin/env bash
# Render the pixel lot's, the lab's and the stages' sounds with Lumina SFX, then save them here as
# small MP3 files.
#   bash home/studio/sounds/render.sh /path/to/lumina-sfx [lot-|lab-|stage-]
# The second argument renders only the files whose names start with it.
# Needs Node.js 22.20+ and ffmpeg (with libmp3lame). See CREDITS.md.
set -euo pipefail

LUMINA="$(cd "${1:?usage: render.sh /path/to/lumina-sfx [lot-|lab-|stage-]}" && pwd)"
ONLY="${2:-}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
[[ -f "$LUMINA/scripts/remix.mjs" ]] || { echo "not a Lumina SFX clone: $LUMINA" >&2; exit 1; }
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/wav" "$WORK/tmp"

# file          Lumina sound                                              MP3 bit rate
while read -r name sound rate; do
  [[ "$name" == "$ONLY"* ]] || continue
  (cd "$LUMINA" && TMPDIR="$WORK/tmp" node --permission --allow-fs-read="$LUMINA" --allow-fs-read="$WORK" \
     --allow-fs-write="$WORK/wav" --allow-fs-write="$WORK/tmp" \
     scripts/remix.mjs "$sound" --id "$name" --format wav --dest "$WORK/wav" </dev/null >/dev/null)
  ffmpeg -nostdin -hide_banner -v error -y -i "$WORK/wav/$name.wav" -map_metadata -1 -ac 1 \
    -codec:a libmp3lame -b:a "$rate" -write_xing 1 "$HERE/$name.mp3"
  echo "$name.mp3  <- $sound"
done <<'LIST'
lot-slate     book-cover-shut                                           96k
lot-done      timer-complete-chime                                      96k
lot-fail      console-error-buzz                                        96k
lot-hold      amber-guidance-console-loses-power                        96k
lot-pitch     quest-accepted-chime                                      96k
lot-bird-1    sparrow-chirps                                            96k
lot-bird-2    robin-song                                                96k
lot-bird-3    house-sparrow-contact-call                                96k
lot-cricket   crickets-beneath-a-half-open-window-loop                  64k
lot-town      local-streetcar-far-side-of-street-loop                   64k
lot-rain      light-rain-loop                                           64k
lot-storm     heavy-storm-rain-loop                                     64k
lot-wind      slow-wind-gusts-loop                                      64k
lab-air       environmental-scrubber-bed-loop                           64k
lab-hum       energy-blade-hum-loop                                     64k
lab-fans      desk-fan-running-loop                                     64k
lab-pods      bubbles-rising-beside-a-submerged-wall-gentle-laps-loop   64k
lab-ping      hologram-scan-ping                                        96k
lab-ask       panel-advisory-warning-two-hardware-beeps                 96k
lab-beep      device-connect-beep                                       96k
lab-print     desktop-printer-paper-feed-engagement                     96k
lab-on        layer-visibility-toggled-on                               96k
lab-off       layer-visibility-toggled-off                              96k
stage-reel    projector-reel-running-loop                               64k
stage-arm     demo-record-armed                                         96k
stage-bin     metal-desk-drawer-shut-with-paper-inside                  96k
stage-back    steel-drawer-open                                         96k
stage-free    reel-deck-eject-release                                   96k
stage-lights  physical-light-switch                                     96k
LIST
