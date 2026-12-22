/* Hermes Fleet Studio: the way between the pixel lot (or the board) and a room: the lab, the
   inside of a stage, the zeppelin's gondola, the box office or the biplane's cockpit. Each room has
   its own way in and out.
   - The lab: the lot dives into its door, two blast doors slam shut, a scan checks you and lets
     you in, then the doors open on a dark room that powers up. Going out, the doors seal and the
     lot opens again around the lab's door.
   - A stage: the lot dives into the stage's door while an iris closes on it, as at the end of an
     old film. A clapperboard comes down with the stage's number and its VPS in big letters, claps,
     and the iris opens on the stage as its lights come on. Going out: cut, the iris closes, the
     clapperboard claps the wrap, and the iris opens on the lot around the stage's door.
   - The zeppelin: the lot dives toward the gondola as clouds roll up, a brass porthole comes in
     with the looker's nameplate and an altimeter, the bell rings all aboard, and the porthole opens
     wide on the gondola. Going out, the porthole closes, the altimeter winds down, and the clouds
     lift off the lot around the zeppelin.
   - The box office: the lot dives into its doors as red velvet curtains close, a ticket comes down
     and its stub is torn, the till rings, and the curtains part on the lobby. Going out, they close
     on THE END and part on the lot around the box office.
   - The biplane: as the zeppelin, through flying goggles on a leather strap instead of a porthole,
     with the scout's nameplate; the propeller catches, and both lenses open wide on the cockpit.
   Any key or click skips it. With reduced motion it is a short fade. Its sounds play only when the
   lot's sound is on (the "Sound on" button on the pixel lot), and they are made here, nothing is
   loaded. The room opens in the same page, in a frame over the lot or the board, so nothing
   reloads: full screen stays, and the way in shows in it. Full screen belongs to the page around:
   the room asks it, and hears when it changes. Back closes the room. Where no frame can open, the
   room opens as a page of its own (lab.html#enter, stage.html?vps=vps2#enter, zeppelin.html#enter,
   boxoffice.html#enter, biplane.html#enter), as from a link opened in a new tab.
   Used by pixel.html, the board, lab.html, stage.html, zeppelin.html, boxoffice.html and
   biplane.html; it needs nothing else and works from a plain file too. */
(function () {
  "use strict";
  const reduced = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const wait = (ms) => new Promise((ok) => setTimeout(ok, ms));
  const ease = { in: (k) => k * k * k, out: (k) => 1 - Math.pow(1 - k, 3), io: (k) => (k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2),
    back: (k) => 1 + 2.4 * Math.pow(k - 1, 3) + 1.4 * Math.pow(k - 1, 2) };
  // step(k) for k from 0 to 1, frame by frame, over ms. It stops early, false, once stop() says so.
  function tween(ms, step, stop) {
    return new Promise((done) => {
      const t0 = performance.now();
      const f = (now) => {
        if (stop && stop()) { done(false); return; }
        const k = Math.min(1, Math.max(0, (now - t0) / ms));
        step(k);
        if (k >= 1) done(true); else requestAnimationFrame(f);
      };
      requestAnimationFrame(f);
    });
  }
  function hashN(n) { n = Math.imul((n | 0) ^ ((n | 0) >>> 16), 0x45d9f3b); n = Math.imul(n ^ (n >>> 16), 0x45d9f3b); return (n ^ (n >>> 16)) >>> 0; }

  // ---------------------------------------------------------------- the look
  const CSS = `
.airlock { position: fixed; inset: 0; z-index: 10000; overflow: hidden; cursor: progress; }
.airlock * { box-sizing: border-box; }
.al-dive { position: fixed; overflow: hidden; will-change: transform; image-rendering: pixelated; }
.al-dive canvas { position: absolute; image-rendering: pixelated; }
.al-shade { position: absolute; inset: 0; background: radial-gradient(ellipse at var(--fx, 50%) var(--fy, 50%), rgba(0,0,0,0) 0 18%, rgba(4,8,10,.92) 70%); opacity: 0; transition: opacity .55s ease-in; }
.airlock.dim .al-shade { opacity: 1; }
.al-door { position: absolute; top: 0; bottom: 0; width: calc(50% + 1px); overflow: hidden;
  background-color: #4d585f;
  background-image:
    radial-gradient(circle at 9px 9px, #9aa6ad 0 2px, #2c3338 2px 3px, transparent 3px),
    linear-gradient(180deg, transparent 0 calc(100% - 4px), rgba(0,0,0,.42) calc(100% - 4px)),
    linear-gradient(90deg, rgba(255,255,255,.06) 0 50%, rgba(0,0,0,.08) 50%);
  background-size: 48px 48px, 100% 96px, 96px 100%;
  transition: transform .42s cubic-bezier(.75,0,1,.7); will-change: transform; }
.al-l { left: 0; transform: translateX(-101%); box-shadow: inset -10px 0 0 #2a3136; }
.al-r { right: 0; transform: translateX(101%); box-shadow: inset 10px 0 0 #2a3136; }
.airlock.shut .al-l, .airlock.shut .al-r { transform: none; }
.airlock.opening .al-l, .airlock.opening .al-r { transition: transform .8s cubic-bezier(.45,0,.2,1); }
.al-stripe { position: absolute; top: 0; bottom: 0; width: 34px; background: repeating-linear-gradient(-45deg, #f2c230 0 16px, #26241f 16px 32px); }
.al-l .al-stripe { right: 10px; } .al-r .al-stripe { left: 10px; }
.al-band { position: absolute; left: 0; right: 0; height: 22px; background: repeating-linear-gradient(90deg, #2a3136 0 6px, #3a444a 6px 12px); }
.al-band.t { top: 14%; } .al-band.b { bottom: 14%; }
.al-emblem { position: absolute; top: 50%; width: 260px; height: 260px; margin-top: -130px; border-radius: 50%;
  background: conic-gradient(#f2c230 0 12.5%, #26241f 0 25%, #f2c230 0 37.5%, #26241f 0 50%, #f2c230 0 62.5%, #26241f 0 75%, #f2c230 0 87.5%, #26241f 0);
  box-shadow: 0 0 0 8px #2a3136; }
.al-l .al-emblem { right: -130px; } .al-r .al-emblem { left: -130px; }
.al-emblem::after { content: ""; position: absolute; inset: 26px; border-radius: 50%; background: #1b2226; box-shadow: inset 0 0 0 4px #3a444a; }
.al-word { position: absolute; top: 50%; z-index: 1; font: 700 64px/1 "Jersey 25", "Pixelify Sans", "Courier New", monospace; color: #7dffb0; letter-spacing: .06em; text-shadow: 0 0 14px rgba(125,255,176,.55); white-space: nowrap; }
.al-l .al-word { right: 0; transform: translate(50%, -50%); } .al-r .al-word { left: 0; transform: translate(-50%, -50%); }
.al-bolt { position: absolute; left: 50%; width: 96px; height: 20px; margin-left: -48px; z-index: 2; background: linear-gradient(180deg, #c7d0d5 0 30%, #8e999f 30% 70%, #5b666c 70%); border: 2px solid #20272b; transform: translateX(64px); opacity: 0; transition: transform .12s steps(3), opacity .1s; }
.airlock.locked .al-bolt { transform: none; opacity: 1; }
.al-bolt.b1 { top: 22%; } .al-bolt.b2 { top: 34%; } .al-bolt.b3 { top: 66%; } .al-bolt.b4 { top: 78%; }
.al-bolt.b2, .al-bolt.b4 { transition-delay: .07s; }
.al-plate { position: absolute; left: 50%; bottom: 7%; z-index: 3; transform: translateX(-50%); min-width: min(440px, 86vw); padding: 12px 18px 14px; background: #0c1114; border: 3px solid #3a444a; box-shadow: 0 0 0 3px #0c1114, 0 0 32px rgba(0,0,0,.6); text-align: center; opacity: 0; transition: opacity .15s; }
.airlock.locked .al-plate { opacity: 1; }
.al-say { margin: 0; font: 700 22px/1.1 "Jersey 25", "Pixelify Sans", "Courier New", monospace; letter-spacing: .12em; color: #ffcf4a; text-transform: uppercase; }
.al-say.ok { color: #7dffb0; text-shadow: 0 0 12px rgba(125,255,176,.6); }
.al-say canvas { display: block; margin: 2px auto; image-rendering: pixelated; }
.al-say.ok canvas { filter: drop-shadow(0 0 6px rgba(125,255,176,.6)); }
.al-film .al-say.ok canvas, .al-sky .al-say.ok canvas { filter: none; }
.al-sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
.al-sub { margin: 6px 0 0; font: 500 12px/1.3 "IBM Plex Mono", ui-monospace, Consolas, monospace; color: #93a3ab; }
.al-bar { display: flex; gap: 3px; margin-top: 10px; height: 10px; }
.al-bar i { flex: 1; background: #1f2a2f; }
.al-bar i.on { background: #7dffb0; box-shadow: 0 0 6px rgba(125,255,176,.7); }
.al-scan { position: absolute; left: 0; right: 0; top: -4px; height: 3px; z-index: 3; background: #7dffb0; box-shadow: 0 0 22px 6px rgba(125,255,176,.55); opacity: 0; }
.airlock.scanning .al-scan { opacity: 1; animation: al-scan 1s cubic-bezier(.4,0,.6,1) 2 alternate; }
@keyframes al-scan { from { top: -4px; } to { top: 100%; } }
.al-beacon { position: absolute; top: 18px; z-index: 3; width: 38px; height: 38px; border-radius: 50%; border: 3px solid #20272b; background: conic-gradient(#ffb300 0 22%, #6b4a00 0 50%, #ffb300 0 72%, #6b4a00 0); opacity: 0; }
.al-beacon.l { left: 18px; } .al-beacon.r { right: 18px; }
.airlock.locked .al-beacon { opacity: 1; animation: al-spin .6s linear infinite; box-shadow: 0 0 26px 6px rgba(255,179,0,.45); }
@keyframes al-spin { to { transform: rotate(1turn); } }
.airlock.shake, .airlock.jolt { animation: al-shake .3s steps(6) 1; }
@keyframes al-shake { 0% { transform: translate(0,0); } 20% { transform: translate(-7px,3px); } 40% { transform: translate(6px,-4px); } 60% { transform: translate(-4px,2px); } 80% { transform: translate(3px,-1px); } 100% { transform: translate(0,0); } }
.al-steam { position: absolute; left: 50%; bottom: -40px; z-index: 2; width: 0; height: 0; }
.al-steam i { position: absolute; width: 120px; height: 120px; margin: -60px; border-radius: 50%; background: radial-gradient(circle, rgba(235,242,245,.9) 0 30%, rgba(235,242,245,.35) 55%, rgba(235,242,245,0) 70%); opacity: 0; }
.airlock.venting .al-steam i { animation: al-puff 1.1s ease-out forwards; }
.al-steam i:nth-child(2) { animation-delay: .08s !important; } .al-steam i:nth-child(3) { animation-delay: .16s !important; } .al-steam i:nth-child(4) { animation-delay: .05s !important; }
@keyframes al-puff { 0% { opacity: .95; transform: translate(0,0) scale(.4); } 100% { opacity: 0; transform: translate(var(--dx), -260px) scale(2.4); } }
.al-skip { position: absolute; right: 16px; bottom: 12px; z-index: 4; margin: 0; font: 500 11px/1 "IBM Plex Mono", ui-monospace, Consolas, monospace; color: rgba(220,230,235,.7); }
.airlock.fade { transition: opacity .25s; }
.airlock.gone { opacity: 0; }
/* A stage: an iris, and a clapperboard with its number and its VPS in big letters. */
.al-px { position: absolute; left: 0; top: 0; image-rendering: pixelated; image-rendering: crisp-edges; }
.fl-slate { position: absolute; left: 50%; top: 45%; z-index: 2; transform: translate(-50%, calc(-50% - 110vh)); transition: transform .34s cubic-bezier(.25,1.3,.45,1); will-change: transform; filter: drop-shadow(0 8px 0 rgba(0,0,0,.5)); }
.al-film.slated .fl-slate { transform: translate(-50%, -50%); }
.al-film.unslate .fl-slate { transform: translate(-50%, calc(-50% + 110vh)); transition: transform .3s cubic-bezier(.6,0,1,.6); }
.fl-slate canvas { position: absolute; left: 0; image-rendering: pixelated; image-rendering: crisp-edges; }
.fl-stick { top: 0; transform: rotate(-24deg); transition: transform .1s cubic-bezier(.7,0,1,.5); }
.al-film.clap .fl-stick { transform: none; }
.al-cap { position: absolute; left: 50%; bottom: 6%; z-index: 3; transform: translateX(-50%); width: max-content; max-width: min(640px, 92vw); padding: 10px 18px 12px; text-align: center; opacity: 0; transition: opacity .15s; }
.al-cap.on { opacity: 1; }
.al-film .al-cap { background: #000; border: 3px solid #f4ecd8; box-shadow: 0 0 0 3px #000; }
.al-film .al-say, .al-film .al-say.ok { color: #fff6e0; text-shadow: none; }
.al-film .al-sub { color: #e6dfcf; }
.al-film .al-skip { color: rgba(244,236,216,.75); }
/* The zeppelin: the sky, its clouds, a brass porthole and the looker's nameplate. */
.al-sky .al-cap { background: #10233a; border: 3px solid #f3ead2; box-shadow: 0 0 0 3px #10233a, 0 8px 24px rgba(0,0,0,.35); }
.al-sky .al-say, .al-sky .al-say.ok { color: #ffffff; text-shadow: none; }
.al-sky .al-sub { color: #dbe8f5; }
.al-sky .al-skip { color: #10233a; background: rgba(243,234,210,.85); padding: 4px 6px; }
/* The box office: red velvet curtains, a ticket at the door, THE END on the way out. */
.al-show .al-cap { background: #2a0a10; border: 3px solid #e3b54b; box-shadow: 0 0 0 3px #2a0a10, 0 8px 24px rgba(0,0,0,.45); }
.al-show .al-say, .al-show .al-say.ok { color: #ffe9b0; text-shadow: none; }
.al-show .al-say.ok canvas { filter: none; }
.al-show .al-sub { color: #f1d9c0; }
.al-show .al-skip { color: rgba(255,233,176,.85); }
.tk { position: absolute; left: 50%; top: 42%; z-index: 2; transform: translate(-50%, calc(-50% - 110vh)); transition: transform .4s cubic-bezier(.25,1.25,.45,1); will-change: transform; filter: drop-shadow(0 6px 0 rgba(0,0,0,.45)); }
.al-show.ticketed .tk { transform: translate(-50%, -50%) rotate(-3deg); }
.al-show.unticket .tk { transform: translate(-50%, calc(-50% - 110vh)) rotate(-8deg); transition: transform .32s cubic-bezier(.6,0,1,.6); }
.tk canvas { position: absolute; top: 0; image-rendering: pixelated; image-rendering: crisp-edges; }
.tk-stub { transition: transform .6s cubic-bezier(.5,0,.9,.6), opacity .6s; transform-origin: 0 0; }
.al-show.torn .tk-stub { transform: translate(28px, 46vh) rotate(38deg); opacity: 0; }
.al-show.torn .tk-main { animation: al-tug .18s steps(3) 1; }
@keyframes al-tug { 0% { transform: translateX(0); } 50% { transform: translateX(-6px); } 100% { transform: translateX(0); } }
.al-layer { position: fixed; inset: 0; z-index: 9999; display: block; width: 100%; height: 100%; margin: 0; padding: 0; border: 0; background: #0b1114; }
html.al-in-lab, html.al-in-lab body { overflow: hidden; }
@media (prefers-reduced-motion: reduce) {
  .al-door, .airlock.opening .al-l, .airlock.opening .al-r, .al-bolt, .al-shade, .fl-slate, .fl-stick, .tk, .tk-stub { transition: none; }
  .al-show.torn .tk-main { animation: none; }
  .airlock.locked .al-beacon, .airlock.scanning .al-scan, .airlock.venting .al-steam i, .airlock.shake, .airlock.jolt { animation: none; }
}`;
  function addStyle() {
    if (document.getElementById("airlock-style")) return;
    const s = document.createElement("style");
    s.id = "airlock-style"; s.textContent = CSS;
    document.head.appendChild(s);
  }
  const esc = (t) => String(t).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const reflow = (el) => void el.offsetWidth;

  // ---------------------------------------------------------------- the rooms
  // What each way in says, by room. The lab's is the default; a stage's comes from stageLook(number,
  // VPS name, colour, channels), the zeppelin's from zeppelinLook(), the box office's from
  // boxofficeLook(), the biplane's from biplaneLook(), the same on the lot and inside.
  const LAB_LOOK = { style: "lab", word: "LAB", title: "The lab", scan: "Decontaminating",
    scanSub: "Hold still: the lab keeps the fleet's tools clean", granted: "Access granted", welcome: "Welcome to the lab",
    opening: "Opening the lab", sealing: "Sealing the lab", sealingSub: "Your changes are saved: the next jobs get them",
    cleared: "Exit cleared", from: "from-lab" };
  const lookOf = (o) => Object.assign({}, LAB_LOOK, (o && o.look) || {});
  function stageLook(no, name, color, channels) {
    const n = String(no || "?").slice(0, 4), v = String(name || "").replace(/[^a-z0-9-]/g, "").slice(0, 63);
    const ch = (Array.isArray(channels) ? channels : []).map((c) => String(c).slice(0, 40)).filter(Boolean).slice(0, 4);
    return { style: "film", no: n, name: v, color: /^#[0-9a-f]{6}$/i.test(color || "") ? color : "#e0533d", channels: ch, title: "Stage " + n,
      scan: "Quiet on the set", scanSub: "Stage " + n + ": " + v + (ch.length ? ", making " + ch.join(", ") : ""),
      granted: "Action!", welcome: "Stage " + n + ": " + v + "'s videos, its disk and its memory", opening: "Rolling on stage " + n,
      sealing: "Cut!", sealingSub: "Stage " + n + ": " + v + "'s videos stay as you left them", cleared: "That's a wrap", from: "from-stage-" + v };
  }
  function zeppelinLook() {
    return { style: "sky", title: "The zeppelin", scan: "Boarding the zeppelin", scanSub: "The trend looker's gondola, over the lot",
      granted: "All aboard!", welcome: "What rises on YouTube, and Hermes' pitches for your channels", opening: "Up we go",
      sealing: "Coming down", sealingSub: "Back to the lot below", cleared: "Landed", from: "from-zeppelin" };
  }
  function boxofficeLook() {
    return { style: "show", title: "The box office", scan: "Tickets, please",
      scanSub: "The box office: how your channels' own videos do on YouTube, TikTok and Instagram", granted: "Enjoy the show!",
      welcome: "Each channel's numbers, what works, and the safe for your keys", opening: "Curtain up",
      sealing: "The end", sealingSub: "The numbers keep coming: Hermes sends the box office to count them every 3 hours",
      cleared: "Thanks for coming", from: "from-boxoffice" };
  }
  // The pixel lot, opened over the board: a slate, as for a stage.
  function lotLook() {
    return { style: "film", no: "LOT", big: "THE LOT", roll: "LOT", name: "all", color: "#e3b54b", channels: ["every channel"], title: "Pixel lot", scan: "Everyone on set",
      scanSub: "The whole fleet at work, drawn as a film lot", granted: "Action!", welcome: "Every stage and every crew, live",
      opening: "Out on the lot", sealing: "Back to the office", sealingSub: "The lot keeps rolling", cleared: "The board", from: "from-board" };
  }
  function biplaneLook() {
    return { style: "sky", frame: "goggles", plate: "THE NICHE SCOUT", title: "The biplane", scan: "Goggles on",
      scanSub: "The niche scout's biplane, over the town", granted: "Contact!",
      welcome: "Which niches work on YouTube, beyond your own channels", opening: "Up and away",
      sealing: "Coming in to land", sealingSub: "Back to the lot below", cleared: "Landed", from: "from-biplane" };
  }

  // ---------------------------------------------------------------- pixel letters
  // The lot's own letters: 3 x 5 (one octal digit a row) and 5 x 7 (one number a row).
  const F3 = {
    "0": "75557", "1": "26227", "2": "71747", "3": "71317", "4": "55711", "5": "74717", "6": "74757", "7": "71222",
    "8": "75757", "9": "75717", A: "25755", B: "65656", C: "34443", D: "65556", E: "74647", F: "74644", G: "34553",
    H: "55755", I: "72227", J: "11152", K: "55655", L: "44447", M: "57755", N: "65555", O: "25552", P: "65644",
    Q: "25563", R: "65655", S: "34216", T: "72222", U: "55557", V: "55552", W: "55775", X: "55255", Y: "55222",
    Z: "71247", ".": "00002", ",": "00024", "!": "22202", "?": "71202", "'": "22000", ":": "02020", "-": "00700",
    "/": "11244", "&": "25253", "#": "57575", "+": "02720", "(": "24442", ")": "21112", " ": "00000",
  };
  const F5 = {
    A: [14, 17, 17, 31, 17, 17, 17], B: [30, 17, 17, 30, 17, 17, 30], C: [14, 17, 16, 16, 16, 17, 14], D: [28, 18, 17, 17, 17, 18, 28],
    E: [31, 16, 16, 30, 16, 16, 31], F: [31, 16, 16, 30, 16, 16, 16], G: [14, 17, 16, 23, 17, 17, 15], H: [17, 17, 17, 31, 17, 17, 17],
    I: [14, 4, 4, 4, 4, 4, 14], J: [7, 2, 2, 2, 2, 18, 12], K: [17, 18, 20, 24, 20, 18, 17], L: [16, 16, 16, 16, 16, 16, 31],
    M: [17, 27, 21, 21, 17, 17, 17], N: [17, 17, 25, 21, 19, 17, 17], O: [14, 17, 17, 17, 17, 17, 14], P: [30, 17, 17, 30, 16, 16, 16],
    Q: [14, 17, 17, 17, 21, 18, 13], R: [30, 17, 17, 30, 20, 18, 17], S: [15, 16, 16, 14, 1, 1, 30], T: [31, 4, 4, 4, 4, 4, 4],
    U: [17, 17, 17, 17, 17, 17, 14], V: [17, 17, 17, 17, 17, 10, 4], W: [17, 17, 17, 21, 21, 21, 10], X: [17, 17, 10, 4, 10, 17, 17],
    Y: [17, 17, 10, 4, 4, 4, 4], Z: [31, 1, 2, 4, 8, 16, 31], "0": [14, 17, 19, 21, 25, 17, 14], "1": [4, 12, 4, 4, 4, 4, 14],
    "2": [14, 17, 1, 2, 4, 8, 31], "3": [31, 2, 4, 2, 1, 17, 14], "4": [2, 6, 10, 18, 31, 2, 2], "5": [31, 16, 30, 1, 1, 17, 14],
    "6": [6, 8, 16, 30, 17, 17, 14], "7": [31, 1, 2, 4, 8, 8, 8], "8": [14, 17, 17, 14, 17, 17, 14], "9": [14, 17, 17, 15, 1, 2, 12],
    "!": [4, 4, 4, 4, 4, 0, 4], ".": [0, 0, 0, 0, 0, 12, 12], "-": [0, 0, 0, 31, 0, 0, 0], "'": [4, 4, 8, 0, 0, 0, 0],
    ":": [0, 12, 12, 0, 12, 12, 0], "?": [14, 17, 1, 2, 4, 0, 4], "/": [1, 1, 2, 4, 8, 16, 16], ",": [0, 0, 0, 0, 12, 4, 8],
    "&": [12, 18, 20, 8, 21, 18, 13], "#": [10, 10, 31, 10, 31, 10, 10], "(": [2, 4, 8, 8, 8, 4, 2], ")": [8, 4, 2, 2, 2, 4, 8],
    " ": [0, 0, 0, 0, 0, 0, 0],
  };
  // Text at (x, y) in pixels of s x s; big: the 5 x 7 letters. It returns the width.
  function letters(g, str, x, y, col, big, s) {
    s = s || 1;
    const cw = big ? 5 : 3, ch = big ? 7 : 5;
    g.fillStyle = col;
    let cx = 0;
    for (const c of String(str).toUpperCase()) {
      const gl = big ? F5[c] : F3[c];
      if (gl) for (let r = 0; r < ch; r++) {
        const bits = big ? gl[r] : parseInt(gl[r], 8);
        for (let k = 0; k < cw; k++) if (bits & (1 << (cw - 1 - k))) g.fillRect(Math.round(x) + (cx + k) * s, Math.round(y) + r * s, s, s);
      }
      cx += cw + 1;
    }
    return lettersW(str, big, s);
  }
  const lettersW = (str, big, s) => Math.max(0, String(str).length * ((big ? 6 : 4) * (s || 1)) - (s || 1));
  function fitLetters(str, room, big) {  // as much of it as fits in room pixels, ".." where it is cut
    str = String(str).toUpperCase();
    if (lettersW(str, big) <= room) return str;
    while (str.length > 1 && lettersW(str + "..", big) > room) str = str.slice(0, -1);
    return str + "..";
  }
  function mk(w, h) { const c = document.createElement("canvas"); c.width = Math.max(1, w); c.height = Math.max(1, h); const g = c.getContext("2d"); g.imageSmoothingEnabled = false; return [c, g]; }
  // A disc of pixels, row by row: a colour fills it, null clears it.
  function disc(g, X, Y, R, col) {
    if (!(R > 0)) return;
    const y0 = Math.max(0, Math.floor(Y - R)), y1 = Math.min(g.canvas.height, Math.ceil(Y + R));
    if (col) g.fillStyle = col;
    for (let y = y0; y < y1; y++) {
      const dy = y + 0.5 - Y, h = R * R - dy * dy;
      if (h <= 0) continue;
      const w = Math.sqrt(h), a = Math.max(0, Math.round(X - w)), b = Math.min(g.canvas.width, Math.round(X + w));
      if (b > a) { if (col) g.fillRect(a, y, b - a, 1); else g.clearRect(a, y, b - a, 1); }
    }
  }
  // The size of one pixel of the way in, in CSS pixels: about 150 of them across the short side.
  const pixelSize = () => Math.max(3, Math.round(Math.min(window.innerWidth, window.innerHeight) / 150));
  function screenCanvas(el) {
    const px = pixelSize(), W = Math.ceil(window.innerWidth / px), H = Math.ceil(window.innerHeight / px);
    const [c, g] = mk(W, H);
    c.className = "al-px";
    c.style.width = W * px + "px"; c.style.height = H * px + "px";
    el.appendChild(c);
    return { c, g, px, W, H };
  }
  const reach = (x, y) => Math.hypot(Math.max(x, window.innerWidth - x), Math.max(y, window.innerHeight - y)) + 12;
  function caption(el, on) { const c = el.querySelector(".al-cap"); if (c) c.classList.toggle("on", on); }
  const CAP = '<div class="al-cap"><p class="al-say"></p><p class="al-sub"></p></div><p class="al-skip">Press any key to skip</p>';

  // ---------------------------------------------------------------- the sound
  // Made on the spot with the Web Audio API, and only when the lot's sound is on.
  let ac = null, out = null;
  const soundOn = () => { try { return localStorage.getItem("fleet-lot-sound") === "on"; } catch (e) { return false; } };
  function audio() {
    if (!soundOn()) return null;
    const ACtx = window.AudioContext || window.webkitAudioContext;
    if (!ACtx) return null;
    if (!ac) {
      try {
        ac = new ACtx();
        const comp = ac.createDynamicsCompressor();
        out = ac.createGain(); out.gain.value = 0.55;
        out.connect(comp); comp.connect(ac.destination);
      } catch (e) { ac = null; return null; }
    }
    if (ac.state === "suspended") ac.resume().catch(() => {});
    return ac;
  }
  function env(g, at, a, peak, dur) {
    g.gain.setValueAtTime(0.0001, at);
    g.gain.exponentialRampToValueAtTime(peak, at + a);
    g.gain.exponentialRampToValueAtTime(0.0001, at + dur);
  }
  function tone(type, f0, f1, dur, peak, delay) {
    const A = audio(); if (!A) return;
    const at = A.currentTime + (delay || 0), o = A.createOscillator(), g = A.createGain();
    o.type = type; o.frequency.setValueAtTime(f0, at);
    if (f1 !== f0) o.frequency.exponentialRampToValueAtTime(f1, at + dur);
    env(g, at, Math.min(0.02, dur / 4), peak, dur);
    o.connect(g); g.connect(out); o.start(at); o.stop(at + dur + 0.05);
  }
  let whiteBuf = null;
  function hiss(dur, peak, type, f0, f1, delay, attack) {
    const A = audio(); if (!A) return;
    if (!whiteBuf) {
      whiteBuf = A.createBuffer(1, A.sampleRate * 2, A.sampleRate);
      const d = whiteBuf.getChannelData(0);
      for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    }
    const at = A.currentTime + (delay || 0), s = A.createBufferSource(), f = A.createBiquadFilter(), g = A.createGain();
    s.buffer = whiteBuf; s.loop = true;
    f.type = type; f.Q.value = 0.8; f.frequency.setValueAtTime(f0, at);
    if (f1 !== f0) f.frequency.exponentialRampToValueAtTime(f1, at + dur);
    env(g, at, attack || 0.03, peak, dur);
    s.connect(f); f.connect(g); g.connect(out); s.start(at); s.stop(at + dur + 0.05);
  }
  const SFX = {
    // the lab
    dive() { hiss(0.75, 0.5, "bandpass", 320, 2600, 0, 0.5); tone("sine", 140, 60, 0.7, 0.18, 0.05); },
    roll() { tone("sawtooth", 62, 96, 0.42, 0.09); hiss(0.42, 0.12, "lowpass", 300, 500); },
    slam() {
      tone("sine", 96, 34, 0.5, 0.95); hiss(0.18, 0.7, "lowpass", 900, 200);
      tone("square", 410, 395, 0.35, 0.05, 0.01); tone("square", 637, 610, 0.3, 0.035, 0.01);
    },
    bolts() { for (let i = 0; i < 4; i++) { hiss(0.04, 0.4, "highpass", 2400, 2400, 0.05 + i * 0.07, 0.003); tone("square", 1800, 1200, 0.03, 0.04, 0.05 + i * 0.07); } },
    scan() { for (let i = 0; i < 8; i++) tone("square", 880 + (i % 2) * 220, 880 + (i % 2) * 220, 0.05, 0.05, i * 0.24); hiss(1.8, 0.16, "highpass", 3500, 5000, 0.1, 0.4); },
    granted() { tone("square", 1046, 1046, 0.09, 0.08); tone("square", 1568, 1568, 0.16, 0.08, 0.11); },
    vent() { hiss(1.1, 0.55, "highpass", 1800, 4200, 0, 0.02); },
    open() { tone("sawtooth", 90, 55, 0.8, 0.08); hiss(0.8, 0.12, "lowpass", 400, 250); },
    power() { tone("sine", 40, 120, 0.9, 0.3); tone("triangle", 220, 440, 0.6, 0.05, 0.5); tone("triangle", 330, 660, 0.6, 0.04, 0.62); },
    sealed() { tone("square", 784, 784, 0.08, 0.07); tone("square", 523, 523, 0.14, 0.07, 0.1); },
    // a stage: the projector, the clapperboard
    whir() { for (let i = 0; i < 14; i++) tone("square", 1900, 1500, 0.012, 0.035, i * 0.052); hiss(0.8, 0.14, "bandpass", 900, 1600, 0, 0.2); tone("sawtooth", 55, 70, 0.8, 0.05); },
    swish() { hiss(0.28, 0.35, "bandpass", 700, 2600, 0, 0.05); },
    clap() { hiss(0.07, 1, "highpass", 1400, 900, 0, 0.002); tone("triangle", 380, 120, 0.09, 0.55); hiss(0.12, 0.4, "bandpass", 700, 400, 0.005, 0.003); },
    // the zeppelin: the wind, the engines, the bell
    wind() { hiss(1.5, 0.42, "bandpass", 260, 1300, 0, 0.6); hiss(1.5, 0.22, "lowpass", 500, 260, 0.2, 0.5); },
    engine() { tone("sawtooth", 44, 52, 1.8, 0.05); tone("sine", 88, 104, 1.8, 0.12); tone("square", 22, 26, 1.8, 0.03); },
    bell() { for (const d of [0, 0.34]) { tone("sine", 1320, 1316, 1.1, 0.16, d); tone("sine", 2640, 2632, 0.6, 0.05, d); tone("sine", 3960, 3950, 0.3, 0.02, d); } },
    whoosh() { hiss(0.8, 0.5, "bandpass", 400, 3200, 0, 0.3); },
    thud() { tone("sine", 92, 38, 0.4, 0.7); hiss(0.2, 0.4, "lowpass", 600, 150); },
    // the biplane: its propeller coughs, catches and runs
    prop() {
      let at = 0;
      for (let i = 0; i < 22; i++) { tone("square", 58 + i * 2, 50 + i * 2, 0.05, 0.06 * Math.min(1, (i + 1) / 5), at); at += Math.max(0.045, 0.16 - i * 0.01); }
      hiss(1.6, 0.2, "lowpass", 260, 900, 0.15, 0.5);
    },
    // the box office: the curtains, a ticket torn at the door, the till, a fanfare and the end
    rustle() { hiss(1.1, 0.34, "lowpass", 900, 420, 0, 0.35); hiss(1.0, 0.16, "bandpass", 300, 760, 0.1, 0.45); },
    tear() {
      for (let i = 0; i < 9; i++) hiss(0.026, 0.45, "highpass", 2400 + (i % 3) * 600, 2400 + (i % 3) * 600, i * 0.017, 0.002);
      hiss(0.14, 0.38, "bandpass", 3200, 1700, 0.16, 0.004);
    },
    kaching() {
      tone("sine", 150, 60, 0.16, 0.45); hiss(0.06, 0.3, "highpass", 1800, 1800, 0, 0.002);
      tone("sine", 2093, 2090, 0.9, 0.16, 0.08); tone("sine", 2637, 2630, 0.8, 0.11, 0.08); tone("triangle", 4186, 4180, 0.4, 0.04, 0.08);
    },
    fanfare() { [[523, 0], [659, 0.12], [784, 0.24], [1046, 0.36]].forEach(([f, d], i) => tone("square", f, f, i === 3 ? 0.55 : 0.14, 0.045, d)); },
    fin() { tone("triangle", 784, 784, 0.32, 0.09); tone("triangle", 659, 659, 0.32, 0.09, 0.26); tone("triangle", 523, 523, 1.0, 0.1, 0.52); },
  };

  // ---------------------------------------------------------------- the way in, shared
  // A copy of the lot, pixels and all, to blow up around a door. d: { canvas, clip, x, y }.
  // tx, ty: how far the door moves to come to the middle of the view.
  function diveOf(d) {
    const r = d.canvas.getBoundingClientRect(), c = d.clip;
    const dive = document.createElement("div");
    dive.className = "al-dive";
    Object.assign(dive.style, { left: c.left + "px", top: c.top + "px", width: c.width + "px", height: c.height + "px",
      transformOrigin: (d.x - c.left) + "px " + (d.y - c.top) + "px" });
    const copy = document.createElement("canvas");
    copy.width = d.canvas.width; copy.height = d.canvas.height;
    copy.getContext("2d").drawImage(d.canvas, 0, 0);
    Object.assign(copy.style, { left: (r.left - c.left) + "px", top: (r.top - c.top) + "px", width: r.width + "px", height: r.height + "px" });
    dive.appendChild(copy);
    const tx = Math.round(c.left + c.width / 2 - d.x), ty = Math.round(c.top + c.height / 2 - d.y);
    return { dive, tx, ty, toMiddle: "translate(" + tx + "px," + ty + "px) " };
  }
  const diveAt = (z, m, s) => { z.dive.style.transform = "translate(" + (z.tx * m).toFixed(1) + "px," + (z.ty * m).toFixed(1) + "px) scale(" + s.toFixed(3) + ")"; };
  function diveIn(el, o) {  // the copy of the lot under the way in, or null
    if (!(o && o.canvas && o.clip && o.x != null)) return null;
    try { const z = diveOf(o); el.insertBefore(z.dive, el.firstChild); return z; } catch (e) { return null; }
  }
  function text(el, say, sub, ok) {
    const s = el.querySelector(".al-say"), b = el.querySelector(".al-sub");
    s.classList.toggle("ok", !!ok);
    sayInPixels(s, say || "");
    b.textContent = sub || "";
  }
  // The big line, in the way in's own pixel letters: a web font's C and O look alike at this size, and
  // "Cut!" must not read "Out!". The words stay in the page, out of sight, for a screen reader.
  function sayInPixels(s, str) {
    const up = String(str).replace(/[\u2018\u2019]/g, "'").replace(/\u2026/g, "...").toUpperCase(), col = getComputedStyle(s).color;
    const room = Math.min(640, window.innerWidth * 0.92) - 40, sig = up + "|" + col + "|" + Math.round(room);
    if (s.dataset.sig === sig) return;
    s.dataset.sig = sig;
    const w = lettersW(up, true, 1), [c, g] = mk(w, 7), k = Math.max(1, Math.min(3, Math.floor(room / Math.max(1, w))));
    letters(g, up, 0, 0, col, true, 1);
    c.style.width = w * k + "px"; c.style.height = 7 * k + "px";
    c.setAttribute("aria-hidden", "true");
    const r = document.createElement("span");
    r.className = "al-sr"; r.textContent = str;
    s.replaceChildren(r, c);
  }
  function bar(el, k) {
    const cells = el.querySelectorAll(".al-bar i");
    cells.forEach((c, i) => c.classList.toggle("on", i < Math.round(k * cells.length)));
  }

  // ---------------------------------------------------------------- the lab: blast doors
  const LAB = {
    build(el, look) {
      el.innerHTML = '<div class="al-shade"></div>' + this.door("l", look) + this.door("r", look) +
        '<div class="al-bolt b1"></div><div class="al-bolt b2"></div><div class="al-bolt b3"></div><div class="al-bolt b4"></div>' +
        '<div class="al-beacon l"></div><div class="al-beacon r"></div><div class="al-scan"></div>' +
        '<div class="al-steam"><i style="--dx:-160px"></i><i style="--dx:150px"></i><i style="--dx:-60px"></i><i style="--dx:70px"></i></div>' +
        '<div class="al-plate"><p class="al-say"></p><p class="al-sub"></p><div class="al-bar">' + "<i></i>".repeat(14) + "</div></div>" +
        '<p class="al-skip">Press any key to skip</p>';
    },
    door(side, look) {  // the emblem and the room's word sit across the seam: each door shows its half
      return '<div class="al-door al-' + side + '"><div class="al-band t"></div><div class="al-band b"></div><div class="al-stripe"></div>' +
        '<div class="al-emblem"></div><div class="al-word">' + esc(look.word || "LAB") + "</div></div>";
    },
    shutNow(el, say, sub) {  // shut at once: where a skip or reduced motion leaves the doors
      el.querySelectorAll(".al-dive").forEach((d) => d.remove());
      el.classList.remove("scanning", "shake");
      el.classList.add("shut", "locked", "dim");
      bar(el, 1);
      text(el, say, sub, true);
    },
    // Going in: the dive into the door, the doors, the scan. A skip cuts it short.
    async closeIn(el, o, g, look) {
      if (o.x != null) { el.style.setProperty("--fx", o.x + "px"); el.style.setProperty("--fy", o.y + "px"); }
      const z = diveIn(el, o);  // 1. Dive into the door, while the door comes to the middle of the view.
      if (z) z.dive.style.transition = "transform .8s cubic-bezier(.6,0,.95,.5), filter .8s";
      reflow(el);
      el.classList.add("dim");
      SFX.dive();
      if (z) { z.dive.style.transform = z.toMiddle + "scale(9)"; z.dive.style.filter = "brightness(1.35) saturate(1.2)"; }
      await wait(z ? 520 : 120);
      if (g.skipped) return;
      SFX.roll();  // 2. The blast doors roll in and slam.
      el.classList.add("shut");
      await wait(420);
      if (g.skipped) return;
      SFX.slam();
      el.classList.add("shake");
      if (z) z.dive.remove();
      await wait(160);
      el.classList.add("locked");
      SFX.bolts();
      await wait(260);
      if (g.skipped) return;
      el.classList.add("scanning");  // 3. The scan.
      SFX.scan();
      const t0 = performance.now();
      while (performance.now() - t0 < 1700) {
        bar(el, (performance.now() - t0) / 1700);
        text(el, look.scan + ".".repeat(1 + (Math.floor((performance.now() - t0) / 300) % 3)), look.scanSub);
        await wait(60);
        if (g.skipped) return;
      }
      bar(el, 1);
      text(el, look.granted, look.welcome, true);
      SFX.granted();
      await wait(520);
    },
    // Going out: the doors seal. A skip cuts it short.
    async sealIn(el, g, look, back) {
      reflow(el);
      el.classList.add("dim");
      SFX.roll();
      el.classList.add("shut");
      await wait(420);
      if (g.skipped) return;
      SFX.slam();
      el.classList.add("shake", "locked");
      SFX.bolts();
      const t0 = performance.now();
      while (performance.now() - t0 < 900) {
        bar(el, (performance.now() - t0) / 900);
        await wait(50);
        if (g.skipped) return;
      }
      bar(el, 1);
      text(el, look.cleared, back || "Back to the lot", true);
      SFX.sealed();
      await wait(450);
    },
    // The doors open on what is under them: a room (it powers up) or the lot (it zooms out of the
    // room's door, which opts.door() finds on the screen).
    async open(el, kind, opts, over) {
      await wait(opts.hold || 280);
      if (over()) return;
      el.classList.remove("locked");
      SFX.bolts();
      await wait(260);
      if (over()) return;
      el.classList.add("venting", "opening");
      SFX.vent(); SFX.open();
      reflow(el);
      el.classList.remove("shut", "dim");
      if (opts.opening) opts.opening();
      const z = kind === "lot" && opts.door ? diveIn(el, opts.door()) : null;
      if (z) {
        z.dive.style.transform = z.toMiddle + "scale(7)";
        reflow(z.dive);
        z.dive.style.transition = "transform 1s cubic-bezier(.2,.6,.25,1)";
        z.dive.style.transform = "translate(0px,0px) scale(1)";
      }
      await wait(z ? 1020 : 820);
      if (over()) return;
      if (kind !== "lot") SFX.power();
    },
  };

  // ---------------------------------------------------------------- a stage: the iris and the slate
  // The iris is a canvas of big pixels over the view: black, with a round hole that closes on the
  // stage's door and opens on the stage. The clapperboard is pixel art too, in the lot's letters:
  // the stage's number and its VPS in cream on the dark board, its colour only on the stripes.
  const SLATE = { board: "#22211f", edge: "#0b0a09", rim: "#6d665a", chalk: "#d8d0bd", ink: "#fff4dc", soft: "#b7af9c", dark: "#161513" };
  function stripes(g, x0, y0, w, h, col, dir) {
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      g.fillStyle = Math.floor((x + (dir > 0 ? y : h - y) + 64) / 7) % 2 ? SLATE.dark : col;
      g.fillRect(x0 + x, y0 + y, 1, 1);
    }
  }
  function slateArt(look, dir) {
    const no = String(look.no || "?"), big = look.big || "STAGE " + no, bigW = lettersW(big, true, 2);
    const w = Math.max(124, bigW + 20), sh = 11, jaw = 8, h = 84;
    const [sc, sg] = mk(w, sh);  // the stick, that claps down on the jaw
    stripes(sg, 1, 1, w - 2, sh - 2, look.color, 1);
    sg.fillStyle = SLATE.edge; sg.fillRect(0, 0, w, 1); sg.fillRect(0, sh - 1, w, 1); sg.fillRect(0, 0, 1, sh); sg.fillRect(w - 1, 0, 1, sh);
    sg.fillStyle = "#a7adb2"; sg.fillRect(2, 3, 5, 5); sg.fillStyle = SLATE.edge; sg.fillRect(4, 5, 1, 1);
    const [bc, g] = mk(w, h);  // the board, with its jaw
    g.fillStyle = SLATE.edge; g.fillRect(0, 0, w, h);
    stripes(g, 1, 1, w - 2, jaw - 1, look.color, -1);
    g.fillStyle = SLATE.rim; g.fillRect(1, jaw, w - 2, h - jaw - 1);
    g.fillStyle = SLATE.board; g.fillRect(2, jaw + 1, w - 4, h - jaw - 3);
    g.fillStyle = SLATE.chalk;
    g.fillRect(4, 12, w - 8, 1); g.fillRect(4, h - 5, w - 8, 1); g.fillRect(4, 12, 1, h - 16); g.fillRect(w - 5, 12, 1, h - 16);
    letters(g, "HERMES FLEET STUDIO", 7, 15, SLATE.soft);
    letters(g, big, Math.round((w - bigW) / 2), 23, SLATE.ink, true, 2);
    g.fillStyle = SLATE.chalk; g.fillRect(4, 40, w - 8, 1);
    const room = w - 31, name = look.name || "?", nameBig = lettersW(name, true) <= room;
    letters(g, "VPS", 7, 45, SLATE.soft);
    letters(g, fitLetters(name, room, nameBig), 23, nameBig ? 44 : 45, SLATE.ink, nameBig);
    letters(g, "CH.", 7, 54, SLATE.soft);
    letters(g, fitLetters((look.channels || []).join(", ") || "-", room, false), 23, 54, SLATE.ink);
    g.fillStyle = SLATE.chalk; g.fillRect(4, 61, w - 8, 1);
    const cells = [["ROLL", look.roll || "A" + no], ["SCENE", dir === "out" ? "OUT" : "IN"], ["TAKE", "1"]], cw = (w - 8) / 3;
    cells.forEach(([k, v], i) => {
      const x = Math.round(4 + i * cw);
      if (i) { g.fillStyle = SLATE.chalk; g.fillRect(x, 61, 1, h - 66); }
      letters(g, k, x + 4, 64, SLATE.soft);
      letters(g, fitLetters(v, Math.round(cw) - 7, true), x + 4, 71, SLATE.ink, true);
    });
    return { stick: sc, board: bc, w, sh, h };
  }
  function irisDraw(el, now) {
    const s = el.fl, g = s.g;
    g.clearRect(0, 0, s.W, s.H);
    if (s.r >= reach(s.x, s.y)) return;  // wide open
    g.fillStyle = SLATE.edge; g.fillRect(0, 0, s.W, s.H);
    const X = s.x / s.px, Y = s.y / s.px, R = s.r / s.px;
    if (R > 0.6) { disc(g, X, Y, R + 1.6, "#34302b"); disc(g, X, Y, R, null); return; }
    if (reduced) return;
    const k = Math.floor(now / 70);  // shut: the specks and the odd scratch of an old film
    g.fillStyle = "rgba(244,236,216,.3)";
    for (let i = 0; i < 7; i++) { const h = hashN(k * 31 + i); g.fillRect(h % s.W, (h >>> 9) % s.H, 1 + ((h >>> 20) % 2), 1); }
    if (k % 9 < 2) { const h = hashN(Math.floor(k / 9) + 7); g.fillStyle = "rgba(244,236,216,.12)"; g.fillRect(h % s.W, 0, 1, s.H); }
  }
  const FILM = {
    build(el, look, dir) {
      el.classList.add("al-film");
      const s = Object.assign(screenCanvas(el), { x: window.innerWidth / 2, y: window.innerHeight / 2, r: 1e6 });
      s.r = reach(s.x, s.y);
      el.fl = s;
      const art = slateArt(look, dir), k = Math.max(2, Math.min(7, Math.floor(Math.min(window.innerWidth * 0.86 / art.w, window.innerHeight * 0.56 / (art.h + art.sh)))));
      const sl = document.createElement("div");
      sl.className = "fl-slate";
      Object.assign(sl.style, { width: art.w * k + "px", height: (art.h + art.sh) * k + "px" });
      Object.assign(art.stick.style, { width: art.w * k + "px", height: art.sh * k + "px", transformOrigin: 3 * k + "px " + art.sh * k + "px" });
      Object.assign(art.board.style, { top: art.sh * k + "px", width: art.w * k + "px", height: art.h * k + "px" });
      art.stick.className = "fl-stick";
      art.board.setAttribute("aria-hidden", "true");
      sl.append(art.board, art.stick);
      el.appendChild(sl);
      el.insertAdjacentHTML("beforeend", CAP);
    },
    loop: irisDraw,
    shutNow(el, say, sub) {
      el.querySelectorAll(".al-dive").forEach((d) => d.remove());
      el.classList.remove("unslate", "jolt");
      el.classList.add("slated", "clap");
      el.fl.r = 0;
      text(el, say, sub, true);
      caption(el, true);
      irisDraw(el, performance.now());
    },
    // Going in: the iris closes on the door as the lot dives into it, then the slate comes down and claps.
    async closeIn(el, o, g, look) {
      const s = el.fl, z = diveIn(el, o);
      if (o.x != null) { s.x = o.x; s.y = o.y; }
      const x0 = s.x, y0 = s.y, r0 = reach(s.x, s.y);
      SFX.whir();
      await tween(z ? 780 : 560, (k) => {
        const m = ease.io(k);
        if (z) { diveAt(z, m, 1 + 5 * ease.in(k)); s.x = x0 + z.tx * m; s.y = y0 + z.ty * m; }
        s.r = r0 * (1 - ease.in(k));
      }, () => g.skipped);
      if (g.skipped) return;
      s.r = 0;
      if (z) z.dive.remove();
      text(el, look.scan, look.scanSub);
      caption(el, true);
      el.classList.add("slated");
      SFX.swish();
      await wait(980);
      if (g.skipped) return;
      el.classList.add("clap", "jolt");
      SFX.clap();
      text(el, look.granted, look.welcome, true);
      await wait(640);
    },
    // Going out: cut. The iris closes on the stage, and the slate claps the wrap.
    async sealIn(el, g, look, back) {
      const s = el.fl;
      text(el, look.sealing, look.sealingSub);
      caption(el, true);
      SFX.whir();
      await tween(560, (k) => { s.r = reach(s.x, s.y) * (1 - ease.in(k)); }, () => g.skipped);
      if (g.skipped) return;
      s.r = 0;
      el.classList.add("slated");
      SFX.swish();
      await wait(700);
      if (g.skipped) return;
      el.classList.add("clap", "jolt");
      SFX.clap();
      text(el, look.cleared, back || "Back to the lot", true);
      await wait(560);
    },
    // The slate drops away and the iris opens: on the stage as its lights come on, or on the lot,
    // which zooms out of the stage's door.
    async open(el, kind, opts, over) {
      const s = el.fl;
      await wait(opts.hold || 280);
      if (over()) return;
      el.classList.add("unslate");
      SFX.swish();
      await wait(240);
      if (over()) return;
      caption(el, false);
      const d = kind === "lot" && opts.door ? opts.door() : null, z = d ? diveIn(el, d) : null;
      const mx = window.innerWidth / 2, my = window.innerHeight / 2;
      if (z) { diveAt(z, 1, 6); s.x = d.x + z.tx; s.y = d.y + z.ty; } else { s.x = mx; s.y = my; }
      if (opts.opening) opts.opening();
      SFX.whir();
      await tween(z ? 980 : 760, (k) => {
        const m = ease.io(k);
        if (z) { diveAt(z, 1 - m, 6 - 5 * ease.out(k)); s.x = d.x + z.tx * (1 - m); s.y = d.y + z.ty * (1 - m); }
        s.r = reach(s.x, s.y) * ease.in(k) * 1.05;
      }, over);
    },
  };

  // ---------------------------------------------------------------- the zeppelin: clouds and a porthole
  // The sky follows this device's clock, as on the lot: day, dusk or dawn, or night. The clouds are
  // drawn once each, then drift past; the porthole, its nameplate and the altimeter are drawn with
  // every frame, at the size the way in has come to.
  const SKY_PAL = {
    day: { top: "#4c97e3", mid: "#86c3f1", low: "#cfe8f8", cloud: "#f2f7fb", hi: "#ffffff", under: "#c9d9e8" },
    dusk: { top: "#3a3f86", mid: "#b2739a", low: "#f2a873", cloud: "#f1d8cf", hi: "#fff1e8", under: "#c398a6" },
    night: { top: "#060a1d", mid: "#0f1a40", low: "#25336a", cloud: "#4b5884", hi: "#66739f", under: "#343e68" },
  };
  const BRASS = { dark: "#4a3110", mid: "#c9962e", lit: "#e8c25f", rivet: "#f6dd8a", plate: "#f3ead2", plateLow: "#ddcfa9", ink: "#2b1d0e", night: "#10233a" };
  function skyPal() { const d = new Date(), h = d.getHours() + d.getMinutes() / 60; return h < 5.5 || h >= 20.5 ? SKY_PAL.night : h < 7.5 || h >= 18 ? SKY_PAL.dusk : SKY_PAL.day; }
  function mixHex(a, b, k) {
    const p = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)), A = p(a), B = p(b);
    return "#" + A.map((v, i) => Math.round(v + (B[i] - v) * k).toString(16).padStart(2, "0")).join("");
  }
  function skySprites(s) {
    const P = s.pal, [bg, bgg] = mk(s.W, s.H);
    for (let y = 0; y < s.H; y++) {  // the sky in bands, as on the lot
      const f = Math.floor((y / s.H) * 12) / 12;
      bgg.fillStyle = f < 0.55 ? mixHex(P.top, P.mid, f / 0.55) : mixHex(P.mid, P.low, (f - 0.55) / 0.45);
      bgg.fillRect(0, y, s.W, 1);
    }
    s.bg = bg;
    const n = Math.round((s.W * s.H) / 650) + 8;
    s.clouds = [];
    for (let i = 0; i < n; i++) {
      const r = 6 + (hashN(i * 7 + 1) % 10), k = 3 + (hashN(i * 7 + 2) % 3), puffs = [];
      for (let j = 0; j < k; j++) puffs.push([(j - (k - 1) / 2) * r * 0.95 + (hashN(i * 13 + j) % 5) - 2, -(hashN(i * 17 + j) % Math.max(1, Math.round(r * 0.55))), r * (0.7 + (hashN(i * 19 + j) % 4) / 10)]);
      const w = Math.ceil(k * r * 0.95 + 3 * r), h = Math.ceil(3 * r), [c, g] = mk(w, h), ox = w / 2, oy = h * 0.62;
      for (const [dx, dy, pr] of puffs) disc(g, ox + dx, oy + dy + 2, pr, P.under);
      for (const [dx, dy, pr] of puffs) disc(g, ox + dx, oy + dy, pr, P.cloud);
      for (const [dx, dy, pr] of puffs) disc(g, ox + dx - pr * 0.25, oy + dy - pr * 0.3, pr * 0.55, P.hi);
      s.clouds.push({ c, ox, oy, x: hashN(i * 7 + 3) % (s.W + 80), y: (hashN(i * 7 + 4) % (s.H + 30)) - 15, v: 0.5 + (hashN(i * 7 + 5) % 9) / 10 });
    }
    s.clouds.sort((a, b) => a.y - b.y);
  }
  function porthole(g, s, X, Y, R, T) {
    if (!(R + T > 0.5)) return;
    disc(g, X, Y, R + T + 1, BRASS.dark);
    disc(g, X, Y, R + T, BRASS.mid);
    disc(g, X - T * 0.2, Y - T * 0.2, R + T * 0.55, BRASS.lit);  // the light catches its top left
    disc(g, X, Y, R + 1, BRASS.dark);
    if (s.glass < 1) disc(g, X, Y, R, null);
    if (s.glass > 0) {
      g.globalAlpha = s.glass;
      disc(g, X, Y, R, "#183650");
      g.fillStyle = "rgba(160,210,238,.55)";
      for (let i = 0; i < Math.round(R * 0.75); i++) g.fillRect(Math.round(X - R * 0.6 + i), Math.round(Y - i), 2, 1);
      for (let i = 0; i < Math.round(R * 0.35); i++) g.fillRect(Math.round(X - R * 0.2 + i), Math.round(Y + R * 0.22 - i), 1, 1);
      g.globalAlpha = 1;
    }
    for (let i = 0; i < 8; i++) {
      const a = (i + 0.5) * Math.PI / 4, q = Math.max(1, Math.round(T / 4));
      const x = Math.round(X + Math.cos(a) * (R + T / 2)), y = Math.round(Y + Math.sin(a) * (R + T / 2));
      g.fillStyle = BRASS.dark; g.fillRect(x - q + 1, y - q + 1, 2 * q, 2 * q);
      g.fillStyle = BRASS.rivet; g.fillRect(x - q, y - q, 2 * q, 2 * q);
    }
  }
  // The biplane's goggles: two lenses on a leather strap, at X - D and X + D. Their frames go first,
  // then their holes, so that the lenses, opened wide, merge into one view.
  const LEATHER = { dark: "#2b180a", mid: "#5c3a1d", lit: "#7e5431", stitch: "#c09a62" };
  function goggles(g, s, X, Y, R, T) {
    if (!(R + T > 0.5)) return;
    const k = Math.min(1, R / s.R0), D = s.D * k, xs = [X - D, X + D];
    const sh = Math.max(1, Math.round(T * 0.85)), sy = Math.round(Y - sh);  // the strap round your head
    g.globalAlpha = k;
    g.fillStyle = LEATHER.dark; g.fillRect(0, sy - 1, s.W, 2 * sh + 2);
    g.fillStyle = LEATHER.mid; g.fillRect(0, sy, s.W, 2 * sh);
    g.fillStyle = LEATHER.lit; g.fillRect(0, sy, s.W, 1);
    if (sh > 2) { g.fillStyle = LEATHER.stitch; for (let x = 1; x < s.W; x += 3) { g.fillRect(x, sy + 1, 1, 1); g.fillRect(x, sy + 2 * sh - 2, 1, 1); } }
    g.globalAlpha = 1;
    for (const x of xs) {  // a leather cup, then a brass rim
      disc(g, x, Y, R + T + 1, LEATHER.dark);
      disc(g, x, Y, R + T, LEATHER.mid);
      disc(g, x - T * 0.2, Y - T * 0.25, R + T * 0.72, LEATHER.lit);
      disc(g, x, Y, R + T * 0.5 + 1, BRASS.dark);
      disc(g, x, Y, R + T * 0.5, BRASS.mid);
      disc(g, x - T * 0.12, Y - T * 0.12, R + T * 0.32, BRASS.lit);
      disc(g, x, Y, R + 1, BRASS.dark);
    }
    const bw = Math.round(2 * (D - R)), bh = Math.max(2, Math.round(T * 0.5)), by = Math.round(Y - T * 0.4 - bh / 2);
    if (bw > 0) {  // the bridge over your nose
      g.fillStyle = BRASS.dark; g.fillRect(Math.round(X - bw / 2), by - 1, bw, bh + 2);
      g.fillStyle = BRASS.mid; g.fillRect(Math.round(X - bw / 2), by, bw, bh);
      g.fillStyle = BRASS.lit; g.fillRect(Math.round(X - bw / 2), by, bw, 1);
    }
    for (const x of xs) {  // the screws on each rim
      for (let i = 0; i < 4; i++) {
        const a = (i + 0.5) * Math.PI / 2, rr = R + T * 0.25;
        g.fillStyle = BRASS.rivet; g.fillRect(Math.round(x + Math.cos(a) * rr), Math.round(Y + Math.sin(a) * rr), 1, 1);
      }
    }
    if (s.glass < 1) for (const x of xs) disc(g, x, Y, R, null);
    if (s.glass > 0) {
      g.globalAlpha = s.glass;
      for (const x of xs) {
        disc(g, x, Y, R, "#1f4048");
        g.fillStyle = "rgba(196,232,226,.55)";
        for (let i = 0; i < Math.round(R * 0.7); i++) g.fillRect(Math.round(x - R * 0.55 + i), Math.round(Y - i * 0.9), 2, 1);
        for (let i = 0; i < Math.round(R * 0.3); i++) g.fillRect(Math.round(x - R * 0.1 + i), Math.round(Y + R * 0.25 - i), 1, 1);
      }
      g.globalAlpha = 1;
    }
  }
  const lensXs = (s, X) => (s.D ? [X - s.D, X + s.D] : [X]);
  function nameplate(g, s, X, y, a) {
    const t = s.plateText, big = lettersW(t, true) + 12 <= s.W - 4, tw = lettersW(t, big), w = tw + 10, h = big ? 13 : 11, x = Math.round(X - w / 2);
    g.globalAlpha = a;
    g.fillStyle = BRASS.dark; g.fillRect(x - 1, y - 1, w + 2, h + 2);
    g.fillStyle = BRASS.plate; g.fillRect(x, y, w, h);
    g.fillStyle = BRASS.plateLow; g.fillRect(x, y + h - 2, w, 2);
    letters(g, t, x + 5, y + 3, BRASS.ink, big);
    g.fillStyle = "#a07a2c";
    for (const [sx, sy] of [[x + 2, y + 2], [x + w - 3, y + 2], [x + 2, y + h - 3], [x + w - 3, y + h - 3]]) g.fillRect(sx, sy, 1, 1);
    g.globalAlpha = 1;
    return y + h + 1;
  }
  function altimeter(g, s, x, y, a) {
    const r = 9;
    g.globalAlpha = a;
    disc(g, x, y, r + 2, BRASS.dark); disc(g, x, y, r + 1, BRASS.mid); disc(g, x, y, r, BRASS.plate);
    g.fillStyle = BRASS.ink;
    for (let i = 0; i <= 8; i++) { const an = Math.PI * (0.75 + 1.5 * i / 8); g.fillRect(Math.round(x + Math.cos(an) * (r - 1.6) - 0.5), Math.round(y + Math.sin(an) * (r - 1.6) - 0.5), 1, 1); }
    const an = Math.PI * (0.75 + 1.5 * Math.max(0, Math.min(1, s.alt)));
    g.fillStyle = "#c0392b";
    for (let i = 0; i < r - 2; i++) g.fillRect(Math.round(x + Math.cos(an) * i - 0.5), Math.round(y + Math.sin(an) * i - 0.5), 1, 1);
    g.fillStyle = BRASS.ink; g.fillRect(Math.round(x - 0.5), Math.round(y - 0.5), 1, 1);
    const ft = Math.round((s.alt * 1200) / 50) * 50 + " FT", w = lettersW(ft) + 4;
    g.fillStyle = BRASS.night; g.fillRect(Math.round(x - w / 2), y + r + 4, w, 7);
    letters(g, ft, Math.round(x - w / 2) + 2, y + r + 5, "#ffffff");
    g.globalAlpha = 1;
  }
  function skyDraw(el, now) {
    const s = el.sk, g = s.g, W = s.W, H = s.H;
    g.clearRect(0, 0, W, H);
    if (s.sky > 0.004) { g.globalAlpha = Math.min(1, s.sky); g.drawImage(s.bg, 0, 0); g.globalAlpha = 1; }
    const off = s.rise * (H + 70) - s.lift * (H + 90), drift = reduced ? 0 : (now - s.t0) * 0.006;
    if (off < H + 60 && off > -(H + 85)) for (const c of s.clouds) {
      const span = W + 80, x = ((((c.x - drift * c.v) % span) + span) % span) - 40;
      g.drawImage(c.c, Math.round(x - c.ox), Math.round(c.y + off - c.oy));
    }
    const X = Math.round(W / 2), Y = Math.round(H * 0.42);
    if (s.hole + s.ring > 0.5) (s.D ? goggles : porthole)(g, s, X, Y, s.hole, s.ring);
    if (s.plate > 0.01) {
      nameplate(g, s, X, Math.round(Y + s.R0 + s.T + 5), s.plate);
      const ax = X + s.D + s.R0 + s.T + 16, bx = X - s.D - s.R0 - s.T - 16, ay = Math.round(Y + s.R0 * 0.3);
      if (ax + 12 < W) altimeter(g, s, ax, ay, s.plate); else if (bx - 12 > 0) altimeter(g, s, bx, ay, s.plate);
    }
    if (s.flash > 0.01) { g.globalAlpha = s.flash; for (const x of lensXs(s, X)) disc(g, x, Y, s.hole, "#ffffff"); g.globalAlpha = 1; }
  }
  const SKY = {
    build(el, look, dir) {
      el.classList.add("al-sky");
      const s = Object.assign(screenCanvas(el), { pal: skyPal(), t0: performance.now(), flash: 0 });
      s.plateText = String(look.plate || "THE TREND LOOKER").toUpperCase().slice(0, 24);
      if (look.frame === "goggles") {  // two lenses side by side, a little gap between them
        s.R0 = Math.max(6, Math.round(Math.min(s.W * 0.15, s.H * 0.2))); s.T = Math.max(3, Math.round(s.R0 * 0.2)); s.D = s.R0 + s.T + 3;
      } else {
        s.R0 = Math.round(Math.min(s.W, s.H) * 0.22); s.T = Math.max(3, Math.round(s.R0 * 0.16)); s.D = 0;
      }
      s.far = Math.hypot(s.W, s.H);  // a hole this wide shows the whole room
      skySprites(s);
      if (dir === "out") Object.assign(s, { sky: 1, rise: 0, lift: 0, hole: s.far, ring: s.T * s.far / s.R0, glass: 0, plate: 0, alt: 1 });
      else Object.assign(s, { sky: 0, rise: 1, lift: 0, hole: 0, ring: 0, glass: 1, plate: 0, alt: 0 });
      el.sk = s;
      el.insertAdjacentHTML("beforeend", CAP);
    },
    loop: skyDraw,
    shutNow(el, say, sub) {
      el.querySelectorAll(".al-dive").forEach((d) => d.remove());
      const s = el.sk;
      Object.assign(s, { sky: 1, rise: 0, lift: 0, hole: s.R0, ring: s.T, glass: 1, plate: 1, alt: el.al.dir === "out" ? 0 : 1, flash: 0 });
      text(el, say, sub, true);
      caption(el, true);
      skyDraw(el, performance.now());
    },
    // Boarding: the lot dives toward the gondola (or the cockpit) as the clouds roll up; the porthole
    // (or the goggles) comes in, the altimeter climbs, and the zeppelin's bell rings.
    async closeIn(el, o, g, look) {
      const s = el.sk, z = diveIn(el, o);
      SFX.wind();
      await tween(z ? 900 : 640, (k) => {
        if (z) diveAt(z, ease.io(k), 1 + 5 * ease.in(k));
        s.rise = 1 - ease.out(k);
        s.sky = Math.max(0, Math.min(1, (k - 0.25) / 0.6));
      }, () => g.skipped);
      if (g.skipped) return;
      if (z) z.dive.remove();
      Object.assign(s, { rise: 0, sky: 1 });
      text(el, look.scan, look.scanSub);
      caption(el, true);
      if (s.D) SFX.prop(); else SFX.engine();
      await tween(380, (k) => { const e = ease.back(k); s.hole = s.R0 * e; s.ring = s.T * e; s.plate = Math.min(1, k * 1.6); }, () => g.skipped);
      if (g.skipped) return;
      await tween(900, (k) => { s.alt = ease.io(k); }, () => g.skipped);
      if (g.skipped) return;
      if (!s.D) SFX.bell();  // the zeppelin's bell; the biplane's propeller has caught by now
      text(el, look.granted, look.welcome, true);
      await wait(620);
    },
    // Coming down: the porthole (or the goggles) closes, and the altimeter winds down to the lot.
    async sealIn(el, g, look, back) {
      const s = el.sk;
      text(el, look.sealing, look.sealingSub);
      caption(el, true);
      if (s.D) SFX.prop(); else SFX.engine();
      SFX.wind();
      await tween(700, (k) => { const e = ease.out(k), R = s.far + (s.R0 - s.far) * e; s.hole = R; s.ring = s.T * R / s.R0; }, () => g.skipped);
      if (g.skipped) return;
      await tween(900, (k) => { s.glass = Math.min(1, k * 4); s.plate = Math.min(1, k * 3); s.alt = 1 - ease.io(k); }, () => g.skipped);
      if (g.skipped) return;
      SFX.thud(); if (!s.D) SFX.bell();
      text(el, look.cleared, back || "Back to the lot", true);
      await wait(520);
    },
    // The porthole opens wide on the gondola; or it goes, and the clouds lift off the lot, which
    // zooms out of the zeppelin.
    async open(el, kind, opts, over) {
      const s = el.sk;
      await wait(opts.hold || 280);
      if (over()) return;
      caption(el, false);
      if (opts.opening) opts.opening();
      if (kind !== "lot") {
        SFX.whoosh();
        await tween(220, (k) => { s.glass = 1 - k; s.flash = 0.7 * (1 - k); s.plate = 1 - k; }, over);
        if (over()) return;
        await tween(900, (k) => { const e = ease.in(k), R = s.R0 + (s.far - s.R0) * e; s.hole = R; s.ring = s.T * R / s.R0; }, over);
        return;
      }
      await tween(240, (k) => { const e = 1 - ease.in(k); s.hole = s.R0 * e; s.ring = s.T * e; s.plate = e; }, over);
      if (over()) return;
      const d = opts.door ? opts.door() : null, z = d ? diveIn(el, d) : null;
      if (z) diveAt(z, 1, 6);
      SFX.wind();
      await tween(z ? 1050 : 800, (k) => {
        if (z) diveAt(z, 1 - ease.io(k), 6 - 5 * ease.out(k));
        s.lift = ease.in(k); s.sky = 1 - ease.out(k);
      }, over);
    },
  };
  // ---------------------------------------------------------------- the box office: curtains and a ticket
  // Red velvet curtains, drawn with every frame in big pixels: their folds bunch up as they gather
  // at the sides, a valance with gold swags and tassels hangs over them, a fringe runs along the
  // floor. Closed, a spotlight falls on them, for the ticket going in or THE END going out. The
  // ticket is pixel art too, in the lot's letters, and its stub tears off at the door.
  const VELVET = ["#43060f", "#640b17", "#86101f", "#a6172a", "#c32637", "#dc4048", "#ee6a62"];
  const GILT = { dark: "#7a5512", mid: "#c9962e", lit: "#e8c25f", hi: "#fbe3a0" };
  function curtainCol(g, H, x, u, fromEdge, sway) {  // one column of a curtain: u is where on the cloth it is
    const f = Math.cos(((u + sway) / 9) * Math.PI * 2), k = 1 + Math.max(0, Math.min(4, Math.floor(((f + 1) / 2) * 4.99)));
    const c = fromEdge <= 1 ? VELVET[0] : fromEdge === 2 ? VELVET[Math.max(0, k - 2)] : VELVET[k];
    const top = Math.round(H * 0.22), low = Math.round(H * 0.86);
    g.fillStyle = VELVET[Math.max(0, VELVET.indexOf(c) - 1)]; g.fillRect(x, 0, 1, top);  // darker up under the valance
    g.fillStyle = c; g.fillRect(x, top, 1, low - top);
    g.fillStyle = VELVET[Math.max(0, VELVET.indexOf(c) - 1)]; g.fillRect(x, low, 1, H - 3 - low);
    g.fillStyle = x % 2 ? GILT.mid : GILT.dark; g.fillRect(x, H - 3, 1, 1);  // the fringe along the floor
    g.fillStyle = x % 2 ? GILT.lit : GILT.mid; g.fillRect(x, H - 2, 1, 1);
    if (x % 3 === 0) { g.fillStyle = GILT.dark; g.fillRect(x, H - 1, 1, 1); }
  }
  function valance(g, W, y0, vh) {  // the top: a gilt rod, then swags of velvet with a gold hem and tassels
    const sw = Math.max(14, Math.round(W / 9));
    for (let x = 0; x < W; x++) {
      const k = (x % sw) / sw, drop = Math.round(4 * Math.sin(Math.PI * k)), bot = y0 + vh - 4 + drop;
      const fold = Math.cos((x / 5) * Math.PI * 2) > 0.3 ? VELVET[3] : VELVET[2];
      g.fillStyle = fold; g.fillRect(x, y0, 1, Math.max(0, bot - y0));
      g.fillStyle = GILT.lit; g.fillRect(x, bot, 1, 1);
      g.fillStyle = GILT.dark; g.fillRect(x, bot + 1, 1, 1);
      if (x % sw === 0) { g.fillStyle = GILT.mid; g.fillRect(x, bot, 1, 4); g.fillStyle = GILT.lit; g.fillRect(x - 1, bot + 4, 3, 2); }
    }
    g.fillStyle = GILT.dark; g.fillRect(0, y0, W, 3);
    g.fillStyle = GILT.lit; g.fillRect(0, y0, W, 1);
  }
  function theEnd(g, s, a) {  // THE END in gold, in the spotlight
    const str = "THE END", k = Math.max(1, Math.min(3, Math.floor((s.W * 0.6) / lettersW(str, true, 1)))), w = lettersW(str, true, k);
    const x = Math.round((s.W - w) / 2), y = Math.round(s.H * 0.4 - (7 * k) / 2);
    g.globalAlpha = a;
    letters(g, str, x + 1, y + 1, "#2a0408", true, k);
    letters(g, str, x, y, GILT.hi, true, k);
    g.fillStyle = GILT.mid;
    g.fillRect(x, y - 4, w, 1); g.fillRect(x, y + 7 * k + 3, w, 1);
    g.fillRect(Math.round(s.W / 2) - 1, y - 6, 3, 1); g.fillRect(Math.round(s.W / 2) - 1, y + 7 * k + 5, 3, 1);
    g.globalAlpha = 1;
  }
  function curtainDraw(el, now) {
    const s = el.cu, g = s.g, W = s.W, H = s.H;
    g.clearRect(0, 0, W, H);
    const half = W / 2 + 1, lw = Math.round(half * s.close), sway = reduced ? 0 : Math.sin(now / 650) * 0.7;
    for (let i = 0; i < lw; i++) {
      curtainCol(g, H, i, (i / Math.max(1, lw)) * half, lw - i, sway);
      curtainCol(g, H, W - 1 - i, (i / Math.max(1, lw)) * half, lw - i, -sway);
    }
    if (s.spot > 0.01 && lw > W * 0.4) {
      g.globalAlpha = 0.22 * s.spot; disc(g, W / 2, H * 0.44, Math.min(W, H) * 0.36, "#ffd9a0");
      g.globalAlpha = 0.14 * s.spot; disc(g, W / 2, H * 0.44, Math.min(W, H) * 0.24, "#fff0cf");
      g.globalAlpha = 1;
    }
    if (s.end > 0.01) theEnd(g, s, s.end);
    const vh = Math.max(10, Math.round(H * 0.13));
    if (s.val > 0.01) valance(g, W, Math.round(-vh * (1 - s.val)), vh);
  }
  function ticketArt() {  // the ticket and its stub: ADMIT ONE, the studio's name and a number
    const w = 96, sw = 28, h = 44, paper = "#f3e3b5", band = "#b3262e", ink = "#5a1a14", soft = "#b89a62";
    const [mc, g] = mk(w, h), [sc, t] = mk(sw, h), no = String(1000 + (Math.floor(Date.now() / 1000) % 9000));
    for (const [cx, w0] of [[g, w], [t, sw]]) {
      cx.fillStyle = paper; cx.fillRect(0, 0, w0, h);
      cx.fillStyle = "#dcc78f"; cx.fillRect(0, h - 2, w0, 2);
      cx.fillStyle = band; cx.fillRect(0, 6, w0, 15);
      cx.fillStyle = soft; for (let x = 2; x < w0 - 1; x += 4) { cx.fillRect(x, 2, 2, 1); cx.fillRect(x, h - 5, 2, 1); }
    }
    letters(g, "ADMIT ONE", Math.round((w - lettersW("ADMIT ONE", true)) / 2), 10, "#fff1d0", true);
    letters(g, "HERMES FLEET STUDIO", Math.round((w - lettersW("HERMES FLEET STUDIO")) / 2), 25, ink);
    letters(g, "THE BOX OFFICE", Math.round((w - lettersW("THE BOX OFFICE")) / 2), 32, band);
    disc(g, 0, h / 2, 4, null);  // the notch the usher's punch makes
    letters(t, "ADMIT", Math.round((sw - lettersW("ADMIT")) / 2), 8, "#fff1d0");
    letters(t, "ONE", Math.round((sw - lettersW("ONE")) / 2), 14, "#fff1d0");
    letters(t, "NO.", Math.round((sw - lettersW("NO.")) / 2), 25, soft);
    letters(t, no, Math.round((sw - lettersW(no)) / 2), 32, ink);
    for (let y = 0; y < h; y += 3) t.clearRect(0, y, 1, 2);  // the perforation it tears along
    return { main: mc, stub: sc, w, sw, h };
  }
  const SHOW = {
    build(el, look, dir) {
      el.classList.add("al-show");
      el.cu = Object.assign(screenCanvas(el), { close: 0, val: 0, spot: 0, end: 0 });
      if (dir !== "out") {
        const art = ticketArt(), k = Math.max(2, Math.min(7, Math.floor(Math.min((window.innerWidth * 0.72) / (art.w + art.sw), (window.innerHeight * 0.42) / art.h))));
        const tk = document.createElement("div");
        tk.className = "tk";
        tk.setAttribute("aria-hidden", "true");
        Object.assign(tk.style, { width: (art.w + art.sw) * k + "px", height: art.h * k + "px" });
        art.main.className = "tk-main"; art.stub.className = "tk-stub";
        Object.assign(art.main.style, { left: "0px", width: art.w * k + "px", height: art.h * k + "px" });
        Object.assign(art.stub.style, { left: art.w * k + "px", width: art.sw * k + "px", height: art.h * k + "px" });
        tk.append(art.main, art.stub);
        el.appendChild(tk);
      }
      el.insertAdjacentHTML("beforeend", CAP);
    },
    loop: curtainDraw,
    shutNow(el, say, sub) {
      el.querySelectorAll(".al-dive").forEach((d) => d.remove());
      Object.assign(el.cu, { close: 1, val: 1, spot: 1, end: el.al.dir === "out" ? 1 : 0 });
      if (el.al.dir !== "out") el.classList.add("ticketed", "torn");
      text(el, say, sub, true);
      caption(el, true);
      curtainDraw(el, performance.now());
    },
    // Going in: the lot dives into the box office's doors as the curtains close; a ticket comes down,
    // its stub is torn off, and the till rings.
    async closeIn(el, o, g, look) {
      const s = el.cu, z = diveIn(el, o);
      SFX.rustle();
      await tween(z ? 820 : 600, (k) => {
        if (z) diveAt(z, ease.io(k), 1 + 5 * ease.in(k));
        s.val = Math.min(1, k * 2.2); s.close = ease.io(k);
      }, () => g.skipped);
      if (g.skipped) return;
      if (z) z.dive.remove();
      Object.assign(s, { close: 1, val: 1 });
      text(el, look.scan, look.scanSub);
      caption(el, true);
      await tween(240, (k) => { s.spot = k; }, () => g.skipped);
      if (g.skipped) return;
      el.classList.add("ticketed");
      SFX.swish();
      await wait(900);
      if (g.skipped) return;
      el.classList.add("torn", "jolt");
      SFX.tear();
      text(el, look.granted, look.welcome, true);
      await wait(280);
      if (g.skipped) return;
      SFX.kaching();
      await wait(420);
    },
    // Going out: the curtains close on THE END.
    async sealIn(el, g, look, back) {
      const s = el.cu;
      text(el, look.sealing, look.sealingSub);
      caption(el, true);
      SFX.rustle();
      await tween(760, (k) => { s.val = Math.min(1, k * 2.2); s.close = ease.io(k); }, () => g.skipped);
      if (g.skipped) return;
      Object.assign(s, { close: 1, val: 1 });
      await tween(420, (k) => { s.spot = k; s.end = k; }, () => g.skipped);
      if (g.skipped) return;
      SFX.fin();
      text(el, look.cleared, back || "Back to the lot", true);
      await wait(700);
    },
    // The ticket goes and the curtains part: on the lobby to a fanfare, or on the lot, which zooms out
    // of the box office's doors.
    async open(el, kind, opts, over) {
      const s = el.cu;
      await wait(opts.hold || 280);
      if (over()) return;
      caption(el, false);
      el.classList.add("unticket");
      await tween(220, (k) => { s.spot = 1 - k; s.end = Math.min(s.end, 1 - k); }, over);
      if (over()) return;
      if (opts.opening) opts.opening();
      const d = kind === "lot" && opts.door ? opts.door() : null, z = d ? diveIn(el, d) : null;
      if (z) diveAt(z, 1, 6);
      SFX.rustle();
      if (kind !== "lot") SFX.fanfare();
      await tween(z ? 1050 : 950, (k) => {
        if (z) diveAt(z, 1 - ease.io(k), 6 - 5 * ease.out(k));
        s.close = 1 - ease.io(k);
        s.val = k < 0.55 ? 1 : 1 - ease.in((k - 0.55) / 0.45);
      }, over);
    },
  };
  const styleOf = (look) => (look && look.style === "film" ? FILM : look && look.style === "sky" ? SKY : look && look.style === "show" ? SHOW : LAB);

  // ---------------------------------------------------------------- the sequences
  // build: the way in over the page, in its room's style, for going in ("in") or out ("out").
  function build(say, sub, host, look, dir) {
    addStyle();
    look = look || LAB_LOOK;
    const S = styleOf(look), el = document.createElement("div");
    el.className = "airlock";
    el.setAttribute("role", "status");
    el.setAttribute("aria-live", "polite");
    el.al = { S, look, dir: dir || "in" };
    S.build(el, look, el.al.dir);
    text(el, say, sub);
    (host || fsHost()).appendChild(el);
    if (S.loop) {
      const f = (now) => { if (!el.isConnected) return; S.loop(el, now); requestAnimationFrame(f); };
      S.loop(el, performance.now());
      requestAnimationFrame(f);
    }
    return el;
  }
  const shutNow = (el, say, sub) => el.al.S.shutNow(el, say, sub);
  let running = null;
  function guard(el, onSkip) {  // any key, click or tap skips to the end
    let skipped = false;
    const skip = (e) => {
      if (skipped) return;
      skipped = true;
      if (e && e.preventDefault) e.preventDefault();
      onSkip();
    };
    const stop = () => {
      window.removeEventListener("keydown", skip, true);
      el.removeEventListener("pointerdown", skip);
    };
    window.addEventListener("keydown", skip, true);
    el.addEventListener("pointerdown", skip);
    return { stop, get skipped() { return skipped; } };
  }
  function go(href) { window.location.assign(href); }
  // In full screen only the full screen element shows, so the way in goes into it. A whole page in
  // full screen (the lot's, the board's) takes it in its body, as out of it.
  const fsEl = () => document.fullscreenElement || document.webkitFullscreenElement || null;
  function fsHost() {
    const f = fsEl();
    return f && f !== document.documentElement && !/^(CANVAS|VIDEO|IMG|IFRAME)$/.test(f.tagName) ? f : document.body;
  }
  // The way in opens on what is under it: kind "lot" (the lot zooms out of the room's door, which
  // opts.door() finds on the screen) or a room. A skip ends it at once. It resolves true when it
  // was skipped or cut to a fade.
  function openDoors(el, g, onSkip, kind, opts) {
    return new Promise((done) => {
      let over = false;
      const finish = (skipped) => {
        if (over) return;
        over = true;
        g.stop();
        el.remove();
        done(skipped);
      };
      onSkip(() => finish(true));
      if (g.skipped) { finish(true); return; }
      if (reduced) {
        el.classList.add("fade");
        setTimeout(() => el.classList.add("gone"), 120);
        setTimeout(() => finish(true), 380);
        return;
      }
      el.al.S.open(el, kind, opts, () => over).then(() => finish(false), () => finish(true));
    });
  }

  // ---------------------------------------------------------------- the room in the same page
  // The page you are on keeps the room in a frame named LAYER: the room knows it is in it by that
  // name, and the two talk with messages (ready, opening, opened, full, leave). A message moves no
  // page anywhere but the studio's own views.
  const LAYER = "fleet-lab";
  let layer = null;  // { frame, host, from, o, look, title, token, pushed }
  function embedded() { try { return window.parent !== window && window.name === LAYER; } catch (e) { return false; } }
  function toParent(msg) { try { window.parent.postMessage(msg, "*"); } catch (e) { /* no page around */ } }
  function tell(frame, what, more) { try { frame.contentWindow.postMessage(Object.assign({ fleetLab: what }, more || {}), "*"); } catch (e) { /* the room is gone */ } }
  // The room's frame, under the closed way in: it resolves once the room has drawn itself, or with
  // null where no frame opens here (a page that may not be framed, or a frame that stays silent).
  function openLayer(page, host, el, title) {
    return new Promise((done) => {
      const frame = document.createElement("iframe");
      frame.className = "al-layer";
      frame.name = LAYER;
      frame.title = title || "The lab";
      frame.setAttribute("allow", "microphone; autoplay");
      let over = false, here = false, quiet = 0;
      const finish = (title) => {
        if (over) return;
        over = true;
        clearTimeout(late); clearTimeout(quiet);
        window.removeEventListener("message", onMsg);
        document.removeEventListener("securitypolicyviolation", onCsp);
        if (title == null) frame.remove();
        done(title == null ? null : { frame, title });
      };
      const onMsg = (e) => {
        if (e.source !== frame.contentWindow || !e.data) return;
        if (e.data.fleetLab === "here") here = true;
        else if (e.data.fleetLab === "ready") finish(typeof e.data.title === "string" ? e.data.title.slice(0, 120) : "");
      };
      const onCsp = (e) => { if (/^(frame|child)-src/.test(e.effectiveDirective || e.violatedDirective || "")) finish(null); };
      window.addEventListener("message", onMsg);
      document.addEventListener("securitypolicyviolation", onCsp);
      frame.addEventListener("load", () => { if (!here) quiet = setTimeout(() => { if (!here) finish(null); }, 1500); });
      const late = setTimeout(() => finish(null), 15000);
      frame.src = page;
      host.insertBefore(frame, el);
    });
  }
  // Back closes the room, as it did when the room was a page of its own.
  function pushLab() {
    try { history.pushState({ fleetLab: layer.token }, ""); layer.pushed = true; } catch (e) { /* Back leaves the page */ }
  }
  function popLab(L) {
    try { if (L.pushed && history.state && history.state.fleetLab === L.token) history.back(); } catch (e) { /* it stays */ }
  }

  // Full screen, for the room in its frame: the page around goes full screen, all of it, and the
  // room fills it. o.isFull() and o.toggleFull() are the page's own (the lot's); without them, the
  // page itself goes in and out.
  function fullOn(o) { return o && o.isFull ? !!o.isFull() : !!fsEl(); }
  function toggleFull(o) {
    if (o && o.toggleFull) { o.toggleFull(); return; }
    const root = document.documentElement;
    if (fsEl()) { const ex = document.exitFullscreen || document.webkitExitFullscreen; if (ex) ex.call(document); return; }
    const req = root.requestFullscreen || root.webkitRequestFullscreen;
    try { const pr = req && req.call(root, { navigationUI: "hide" }); if (pr && pr.catch) pr.catch(() => {}); } catch (e) { /* no full screen here */ }
  }
  function fullChanged() { if (layer) tell(layer.frame, "full", { on: fullOn(layer.o) }); }
  document.addEventListener("fullscreenchange", fullChanged);
  document.addEventListener("webkitfullscreenchange", fullChanged);

  // Into a room. o: { href, look (the room's: the lab's by default), from ("lot" or "board": the
  // room opens over this page; without it, the room opens as a page of its own), host (where the
  // way in and the room go; by default the full screen element or the body), canvas, clip, x, y
  // (the room's door on the screen), door() (the same, for the way out), opened(), closed() (the
  // page under the room rests and wakes), isFull(), toggleFull() (the page's full screen, see above) }
  async function enter(o) {
    o = o || {};
    const page = o.href || "lab.html";
    if (running || layer) return;
    running = "enter";
    const host = o.host || fsHost(), look = lookOf(o);
    const el = build(look.scan, look.scanSub, host, look, "in");
    let skipNow = () => {};
    const g = guard(el, () => skipNow());
    if (reduced || o.quick) { shutNow(el, look.granted, look.opening); await wait(o.quick ? 0 : 250); }  // quick: the way out of a room just shut
    else { await el.al.S.closeIn(el, o, g, look); shutNow(el, look.granted, look.opening); }
    const got = o.from ? await openLayer(page, host, el, look.title) : null;
    if (!got) { g.stop(); go(page + "#enter"); return; }  // no frame here: the room opens as a page of its own
    layer = { frame: got.frame, host, from: o.from, o, look, title: document.title, token: Date.now() + ":" + Math.random(), pushed: false };
    document.documentElement.classList.add("al-in-lab");
    fullChanged();  // the room lays itself out for full screen, or not, behind the closed way in
    if (got.title) document.title = got.title;
    if (o.opened) o.opened();
    const skipped = await openDoors(el, g, (fn) => { skipNow = fn; }, "room", { hold: 200, opening: () => tell(got.frame, "opening") });
    tell(got.frame, "opened", { skipped });
    running = null;
    pushLab();
    try { got.frame.focus(); } catch (e) { /* the room takes the next click */ }
  }

  // Out of the room's frame: the way out closes over the room, the frame goes, and it opens on the
  // page under it. To the other view, its page loads behind the closed way out.
  async function closeLayer(to, boardHref, fromHistory, quick) {
    if (!layer || running) return;
    running = "leave";
    const L = layer, look = L.look || LAB_LOOK;
    const el = build(look.sealing, look.sealingSub, L.host, look, "out");
    let skipNow = () => {};
    const g = guard(el, () => skipNow());
    const back = to === "board" ? "Back to the board" : "Back to the lot";
    if (reduced || quick) { shutNow(el, look.cleared, back); await wait(quick ? 0 : 250); }
    else { await el.al.S.sealIn(el, g, look, back); shutNow(el, look.cleared, back); }
    L.frame.remove();
    layer = null;
    document.documentElement.classList.remove("al-in-lab");
    document.title = L.title;
    if (to !== L.from) {
      g.stop();
      if (L.o.closed) L.o.closed();
      // The other view without loading a page, so full screen stays: from a room over the board, the
      // lot opens over the board; from a room over the lot that is itself over the board, the board
      // closes the lot. Only a page of its own loads the other view.
      if (to === "lot" && L.from === "board") { el.remove(); running = null; enter({ href: "pixel.html", from: "board", look: lotLook(), host: L.host, quick: true }); return; }
      if (to === "board" && embedded()) { running = null; toParent({ fleetLab: "leave", to: "board", quick: true }); return; }
      go(to === "lot" ? "pixel.html#" + look.from : boardHref);
      return;
    }
    if (!fromHistory) popLab(L);
    if (L.o.closed) L.o.closed();
    await openDoors(el, g, (fn) => { skipNow = fn; }, "lot", { hold: 200, door: L.o.door });
    running = null;
  }
  window.addEventListener("message", (e) => {
    if (!layer || !e.data || e.source !== layer.frame.contentWindow) return;
    const what = e.data.fleetLab;
    if (what === "leave") closeLayer(e.data.to === "back" ? layer.from : e.data.to === "board" ? "board" : "lot",
      e.data.href === "studio.html" ? "studio.html" : "index.html", false, !!e.data.quick);
    else if (what === "full" && !running) toggleFull(layer.o);  // the room's Full screen button or F key
    else if (what === "ready" && !running) { fullChanged(); tell(layer.frame, "opened", { skipped: true }); }  // the room loaded again in its frame
  });
  window.addEventListener("popstate", (e) => {
    if (layer && !running && !(e.state && e.state.fleetLab === layer.token)) closeLayer(layer.from, "", true);
  });

  // Out of a room, back to the lot. In the room's frame, the page around does it (closeLayer).
  async function leave(o) {
    o = o || {};
    if (embedded()) { toParent({ fleetLab: "leave", to: o.to === "board" || o.to === "back" ? o.to : "lot", href: String(o.href || "") }); return; }
    const look = lookOf(o), href = (o.href || "pixel.html") + "#" + look.from;
    if (running) return;
    running = "leave";
    const el = build(look.sealing, look.sealingSub, null, look, "out");
    if (reduced) {
      shutNow(el, look.cleared, "Back to the lot");
      await wait(250);
      go(href);
      return;
    }
    const g = guard(el, () => go(href));
    await el.al.S.sealIn(el, g, look);
    if (g.skipped) return;
    g.stop();
    go(href);
  }

  // In the room's frame: the page around waits for this before it opens the way in, and says when
  // it opens and when it goes in or out of full screen. opts: { opening(), opened(skipped),
  // full(on) }. Outside a frame it does nothing.
  if (embedded()) toParent({ fleetLab: "here" });
  function ready(opts) {
    if (!embedded()) return false;
    opts = opts || {};
    window.addEventListener("message", (e) => {
      if (e.source !== window.parent || !e.data) return;
      if (e.data.fleetLab === "opening" && opts.opening) opts.opening();
      else if (e.data.fleetLab === "opened" && opts.opened) opts.opened(!!e.data.skipped);
      else if (e.data.fleetLab === "full" && opts.full) opts.full(!!e.data.on);
    });
    let sent = false;
    const send = () => { if (!sent) { sent = true; toParent({ fleetLab: "ready", title: document.title }); } };
    requestAnimationFrame(() => requestAnimationFrame(send));
    setTimeout(send, 300);
    return true;
  }

  // The second half, on a page of its own: the way in stands closed, then opens.
  // kind "lab", "stage", "zeppelin" or "boxoffice": opened by lab.html#enter, stage.html?vps=vps2#enter,
  // zeppelin.html#enter or boxoffice.html#enter. kind "lot": opened by pixel.html#from-lab,
  // #from-stage-vps2, #from-zeppelin or #from-boxoffice, where door() says where that room's door is
  // on the screen, for the lot to zoom out from it. opts.look: the room's look.
  function arrival() {
    const h = String(window.location.hash || "");
    const m = /(?:^#|&)(enter|from-lab|from-zeppelin|from-boxoffice|from-stage-[a-z0-9][a-z0-9-]{0,62})(?=&|$)/.exec(h);
    return m ? m[1] : null;
  }
  function clearHash(word) {
    const h = String(window.location.hash || "").replace(/^#/, "").split("&").filter((x) => x && x !== word).join("&");
    try { history.replaceState(null, "", window.location.pathname + window.location.search + (h ? "#" + h : "")); } catch (e) { /* a plain file */ }
  }
  async function arrive(kind, opts) {
    opts = opts || {};
    const word = arrival(), look = lookOf(opts);
    if (!word || (kind === "lot") !== word.startsWith("from-")) return false;
    clearHash(word);
    running = "arrive";
    const el = build("", "", null, look, kind === "lot" ? "out" : "in");
    shutNow(el, kind === "lot" ? look.cleared : look.granted, kind === "lot" ? "Opening the lot" : look.opening);
    let skipNow = () => {};
    const g = guard(el, () => skipNow());
    const skipped = await openDoors(el, g, (fn) => { skipNow = fn; }, kind === "lot" ? "lot" : "room", opts);
    running = null;
    if (opts.opened) opts.opened(skipped);
    return true;
  }

  // Back and forward keep pages in memory: a page that comes back must not stand behind a closed way in.
  window.addEventListener("pageshow", (e) => {
    if (!e.persisted) return;
    document.querySelectorAll(".airlock").forEach((x) => x.remove());
    if (!layer) {
      document.querySelectorAll(".al-layer").forEach((x) => x.remove());
      document.documentElement.classList.remove("al-in-lab");
    }
    running = null;
  });

  // In the room's frame, the Full screen button asks the page around (its answer comes as full(on)).
  function askFull() { if (!embedded()) return false; toParent({ fleetLab: "full" }); return true; }

  window.FleetAirlock = { enter, leave, arrive, arrival, ready, askFull, fullChanged, stageLook, zeppelinLook, boxofficeLook, biplaneLook, lotLook, sfx: SFX,
    get busy() { return !!running; }, get inLab() { return !!layer; }, get embedded() { return embedded(); } };
})();
