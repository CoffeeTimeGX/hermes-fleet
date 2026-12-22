/* Hermes Fleet Studio: the way between the pixel lot (or the board) and a room: the lab, the
   inside of a stage, the zeppelin's gondola, the box office or the biplane's cockpit. Each room has
   its own way in and out.
   - The lab: the lot dives into its door, two blast doors roll in and slam, their lock turns and its
     bolts slide home. You stand before them, small, while an eye on an arm scans you and jets of
     mist clean you; then the lock turns back and the doors part on a dark room that powers up.
     Going out, the doors seal and part again on the lot around the lab's door.
   - A stage: the lot dives into the stage's door while an iris closes on it, as at the end of an
     old film. An assistant brings down a clapperboard with the stage's number and its VPS in big
     letters, looks at you through it, claps it in a puff of chalk, and the iris opens on the stage
     as its lights come on. Going out: cut, the iris closes, the clapperboard claps the wrap, and the
     iris opens on the lot around the stage's door.
   - The zeppelin: the lot dives toward the gondola as clouds roll up, birds and the sun or the moon
     go by, and a brass porthole comes in with the looker's nameplate, an altimeter and a bell. The
     navigator behind its glass salutes, the bell rings all aboard, and the porthole opens wide on the
     gondola. Going out, the porthole closes, the altimeter winds down, and the clouds lift off the
     lot around the zeppelin.
   - The box office: the lot dives into its doors as red velvet curtains close behind an audience in
     its seats. Two spotlights find the ticket that comes down, a white glove tears its stub off, the
     till rings, and the curtains part on the lobby. Going out, they close on THE END, the audience
     claps and throws roses, and they part on the lot around the box office.
   - The biplane: your gloved hands pull flying goggles down over your eyes, with the scout's
     nameplate; through their lenses the propeller coughs, catches and runs, and both open wide on
     the cockpit. Going out, she comes down with a bounce and a puff of dust from her wheels.
   The lot goes on moving as you dive into it.
   Any key or click skips it. With reduced motion it is a short fade. Its sounds play only when the
   lot's sound is on (the "Sound on" button on the pixel lot). They are made here, unless the owner
   added a sound pack (fleet sounds add): then its way- recordings play. The room opens in the same
   page, in a frame over the lot or the board, so nothing reloads: full screen stays, and the way in
   shows in it. Full screen belongs to the page around:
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
.al-lab .al-cap { background: #0c1114; border: 3px solid #3a444a; box-shadow: 0 0 0 3px #0c1114, 0 0 32px rgba(0,0,0,.6); min-width: min(440px, 86vw); }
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
.airlock.shake, .airlock.jolt { animation: al-shake .3s steps(6) 1; }
@keyframes al-shake { 0% { transform: translate(0,0); } 20% { transform: translate(-7px,3px); } 40% { transform: translate(6px,-4px); } 60% { transform: translate(-4px,2px); } 80% { transform: translate(3px,-1px); } 100% { transform: translate(0,0); } }
.al-skip { position: absolute; right: 16px; bottom: 12px; z-index: 4; margin: 0; font: 500 11px/1 "IBM Plex Mono", ui-monospace, Consolas, monospace; color: rgba(220,230,235,.7); }
.airlock.fade { transition: opacity .25s; }
.airlock.gone { opacity: 0; }
/* A stage: an iris, and a clapperboard with its number and its VPS in big letters. */
.al-px { position: absolute; left: 0; top: 0; image-rendering: pixelated; image-rendering: crisp-edges; }
.fl-slate { position: absolute; left: 50%; top: 45%; z-index: 2; transform: translate(-50%, calc(-50% - 110vh)); transition: transform .34s cubic-bezier(.25,1.3,.45,1); will-change: transform; filter: drop-shadow(0 8px 0 rgba(0,0,0,.5)); }
.al-film.slated .fl-slate { transform: translate(-50%, -50%); }
.al-film.unslate .fl-slate { transform: translate(-50%, calc(-50% + 110vh)); transition: transform .3s cubic-bezier(.6,0,1,.6); }
.fl-slate canvas { position: absolute; left: 0; image-rendering: pixelated; image-rendering: crisp-edges; }
.fl-stick { transform: rotate(-24deg); transition: transform .1s cubic-bezier(.7,0,1,.5); }
.al-film.clap .fl-stick { transform: none; }
.fl-face { transform: translateY(120%); transition: transform .16s cubic-bezier(.3,1.5,.5,1); }
.al-film.peek .fl-face { transform: none; } .al-film.clap .fl-face { transform: translateY(130%); transition-duration: .07s; }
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
.tk-glove { transform: translate(70vw, 26vh); transition: transform .3s cubic-bezier(.2,.8,.3,1); }
.al-show.gloved .tk-glove { transform: none; } .al-show.torn .tk-glove { transform: translate(60vw, 40vh) rotate(24deg); transition: transform .5s cubic-bezier(.5,0,.9,.6); }
.al-show.torn .tk-main { animation: al-tug .18s steps(3) 1; }
@keyframes al-tug { 0% { transform: translateX(0); } 50% { transform: translateX(-6px); } 100% { transform: translateX(0); } }
.al-layer { position: fixed; inset: 0; z-index: 9999; display: block; width: 100%; height: 100%; margin: 0; padding: 0; border: 0; background: #0b1114; }
html.al-in-lab, html.al-in-lab body { overflow: hidden; }
@media (prefers-reduced-motion: reduce) {
  .fl-slate, .fl-stick, .fl-face, .tk, .tk-stub, .tk-glove { transition: none; }
  .al-show.torn .tk-main { animation: none; }
  .airlock.shake, .airlock.jolt { animation: none; }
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
  // Made on the spot with the Web Audio API, and only when the lot's sound is on. A sound pack of the
  // owner's (fleet sounds add) can replace any of it: window.FLEET_SOUNDS, from fleet studio, lists its
  // sounds by name.
  let ac = null, out = null;
  const packed = (name) => Array.isArray(window.FLEET_SOUNDS) && window.FLEET_SOUNDS.includes(name);
  // The file a sound plays from: the pack's own one for this place where it has one, else the usual one.
  const soundFile = (own, usual) => (own && packed(own) ? own : usual);
  function loadSound(name) {  // read and decoded before any click: a context that plays nothing may decode
    const Off = window.OfflineAudioContext || window.webkitOfflineAudioContext;
    if (!Off || !window.fetch || location.protocol === "file:") return Promise.reject(new Error("no sound here"));
    return fetch("sounds/" + name + ".mp3")
      .then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(String(r.status)))))
      .then((data) => new Promise((ok, no) => new Off(1, 1, 44100).decodeAudioData(data, ok, no)));
  }
  // The ways in and out: which recording stands for which of the sounds below, and how loud.
  const WAYS = { dive: ["way-dive", 0.8], slam: ["way-slam", 1], bolts: ["way-bolts", 0.7], scan: ["way-scan", 0.6], granted: ["way-granted", 0.6],
    open: ["way-open", 0.8], power: ["way-power", 0.7], sealed: ["way-sealed", 0.6], whir: ["way-whir", 0.6], swish: ["way-swish", 0.6], pop: ["way-pop", 0.6],
    clap: ["lot-slate", 1], wind: ["way-wind", 0.7], engine: ["way-engine", 0.6], bell: ["way-bell", 0.7], whoosh: ["way-dive", 0.7], thud: ["way-land", 0.9],
    prop: ["way-prop", 0.7], rustle: ["way-rustle", 0.8], tear: ["way-tear", 0.9], kaching: ["way-kaching", 0.8], drum: ["way-drum", 0.7],
    applause: ["way-applause", 0.7], fanfare: ["way-fanfare", 0.7] };
  const wayBuf = {};
  let waysAsked = false;
  function loadWays() {
    if (waysAsked) return;
    waysAsked = true;
    for (const file of new Set(Object.values(WAYS).map((w) => w[0]))) if (packed(file)) loadSound(file).then((b) => { wayBuf[file] = b; }, () => { /* the one made here plays */ });
  }
  function recorded(kind) {  // one of the pack's recordings, once; false while there is none
    const w = WAYS[kind], b = w && wayBuf[w[0]], A = b && audio();
    if (!A) return false;
    const s = A.createBufferSource(), g = A.createGain();
    s.buffer = b; g.gain.value = w[1]; s.connect(g); g.connect(out); s.start();
    return true;
  }
  const soundOn = () => { try { return localStorage.getItem("fleet-lot-sound") === "on"; } catch (e) { return false; } };
  function audio() {
    if (!soundOn()) return null;
    loadWays();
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
    pop() { tone("sine", 420, 760, 0.09, 0.12); },
    clap() { hiss(0.07, 1, "highpass", 1400, 900, 0, 0.002); tone("triangle", 380, 120, 0.09, 0.55); hiss(0.12, 0.4, "bandpass", 700, 400, 0.005, 0.003); },
    // the zeppelin: the wind, the engines, the bell
    wind() { hiss(1.5, 0.42, "bandpass", 260, 1300, 0, 0.6); hiss(1.5, 0.22, "lowpass", 500, 260, 0.2, 0.5); },
    engine() { tone("sawtooth", 44, 52, 1.8, 0.05); tone("sine", 88, 104, 1.8, 0.12); tone("square", 22, 26, 1.8, 0.03); },
    bell() { for (const d of [0, 0.34]) { tone("sine", 1320, 1316, 1.1, 0.16, d); tone("sine", 2640, 2632, 0.6, 0.05, d); tone("sine", 3960, 3950, 0.3, 0.02, d); } },
    whoosh() { hiss(0.8, 0.5, "bandpass", 400, 3200, 0, 0.3); },
    screech() { hiss(0.22, 0.3, "bandpass", 2600, 1500, 0, 0.01); },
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
    drum() { for (let i = 0; i < 16; i++) hiss(0.035, 0.12 + i * 0.012, "bandpass", 240, 200, i * 0.042, 0.003); hiss(0.3, 0.3, "highpass", 5200, 4200, 0.68, 0.004); },
    applause() { for (let i = 0; i < 46; i++) hiss(0.03, 0.1 + (hashN(i) % 9) / 60, "bandpass", 900 + (hashN(i * 3) % 900), 900, 0.1 + i * 0.024 + (hashN(i * 7) % 20) / 1000, 0.002); },
    fanfare() { [[523, 0], [659, 0.12], [784, 0.24], [1046, 0.36]].forEach(([f, d], i) => tone("square", f, f, i === 3 ? 0.55 : 0.14, 0.045, d)); },
    fin() { tone("triangle", 784, 784, 0.32, 0.09); tone("triangle", 659, 659, 0.32, 0.09, 0.26); tone("triangle", 523, 523, 1.0, 0.1, 0.52); },
  };
  for (const kind of Object.keys(SFX)) {  // each plays the pack's recording where there is one
    const made = SFX[kind];
    SFX[kind] = () => { if (kind === "vent" && wayBuf["way-open"]) return; if (!recorded(kind)) made(); };  // the recorded doors bring their own air
  }
  // Asked for as the page opens, or as the sound goes on, so that they are in before the first way in.
  if (soundOn()) loadWays();
  document.addEventListener("click", (e) => { if (e.target && e.target.id === "s-sound") setTimeout(() => { if (soundOn()) loadWays(); }, 0); });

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
    const cg = copy.getContext("2d"), draw = () => { cg.clearRect(0, 0, copy.width, copy.height); cg.drawImage(d.canvas, 0, 0); };
    draw();
    Object.assign(copy.style, { left: (r.left - c.left) + "px", top: (r.top - c.top) + "px", width: r.width + "px", height: r.height + "px" });
    dive.appendChild(copy);
    const tx = Math.round(c.left + c.width / 2 - d.x), ty = Math.round(c.top + c.height / 2 - d.y);
    return { dive, tx, ty, draw };
  }
  const diveAt = (z, m, s) => { z.draw(); z.dive.style.transform = "translate(" + (z.tx * m).toFixed(1) + "px," + (z.ty * m).toFixed(1) + "px) scale(" + s.toFixed(3) + ")"; };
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

  const people = () => window.FleetCast || null;  // who stands in the ways in (cast.js), where the page has them
  const clamp01 = (k) => Math.max(0, Math.min(1, k));
  function beam(g, x, y, a, w, len, col, alpha) {  // a cone of light from (x, y), a the way it points
    g.save(); g.globalAlpha = alpha; g.fillStyle = col; g.beginPath(); g.moveTo(x, y);
    g.lineTo(x + Math.cos(a - w) * len, y + Math.sin(a - w) * len); g.lineTo(x + Math.cos(a + w) * len, y + Math.sin(a + w) * len);
    g.closePath(); g.fill(); g.restore();
  }
  // Bits that fly: puffs of mist, dust and chalk (they grow and fade), petals and sparks.
  function puff(s, x, y, vx, vy, r, col, ms, grow, fall) { (s.bits = s.bits || []).push({ x, y, vx, vy, r, col, ms, grow: grow || 0, fall: fall || 0, t0: performance.now() }); }
  function drawBits(g, s, now) {
    if (!s.bits) return;
    s.bits = s.bits.filter((b) => now - b.t0 < b.ms);
    for (const b of s.bits) {
      const k = Math.max(0, now - b.t0) / b.ms, e = (now - b.t0) / 16;
      g.globalAlpha = 0.8 * (1 - k); disc(g, b.x + b.vx * e * (1 - k * 0.4), b.y + b.vy * e * (1 - k * 0.4) + b.fall * e * e, b.r + b.grow * k, b.col);
    }
    g.globalAlpha = 1;
  }

  // ---------------------------------------------------------------- the lab: blast doors
  // Two leaves of steel in big pixels, drawn once each; their lock, a gear with the lab's name in it,
  // sits across the seam, half on each leaf, and turns as it draws the bolts.
  const STEEL = { dark: "#1b2226", edge: "#2a3136", low: "#3f4a51", mid: "#4d585f", hi: "#5e6b73", lit: "#8fa0a9", yellow: "#f2c230", ink: "#26241f", ok: "#7dffb0" };
  function leafArt(s, side) {  // side -1: the left leaf, 1: the right one; x runs from the seam outward
    const w = Math.ceil(s.W / 2) + 1, H = s.H, [c, g] = mk(w, H), at = (x, wd) => (side < 0 ? w - x - wd : x), R = s.lockR;
    const put = (x, y, wd, h, col) => { g.fillStyle = col; g.fillRect(at(x, wd), y, wd, h); };
    put(0, 0, w, H, STEEL.mid);
    for (let x = 14, i = 0; x < w; x += 26, i++) for (let y = -8, j = 0; y < H; y += 26, j++) {  // plates, riveted at their corners
      const k = hashN(i * 31 + j * 7 + (side > 0 ? 99 : 0));
      put(x, y, 26, 26, [STEEL.mid, "#48535a", "#525e65"][k % 3]);
      put(x, y, 26, 1, STEEL.hi); put(x, y + 25, 26, 1, STEEL.low); put(x + 25, y, 1, 26, STEEL.low); put(x, y, 1, 26, "#56636b");
      for (const [dx, dy] of [[2, 2], [22, 2], [2, 22], [22, 22]]) { put(x + dx, y + dy, 2, 2, STEEL.dark); put(x + dx, y + dy, 1, 1, STEEL.lit); }
      if (k % 7 === 0) { put(x + 7, y + 8, 12, 8, STEEL.dark); for (let q = 0; q < 4; q++) put(x + 8, y + 9 + q * 2, 10, 1, STEEL.low); }  // a vent
      if (k % 11 === 3) for (let q = 0; q < 5; q++) put(x + 6 + q, y + 6 + q, 2, 1, STEEL.hi);  // a scratch
    }
    for (const y of [Math.round(H * 0.13), Math.round(H * 0.8)]) {  // two ribbed bands
      put(0, y - 1, w, 11, STEEL.dark); for (let x = 0; x < w; x += 3) { put(x, y, 2, 9, STEEL.low); put(x, y, 1, 9, STEEL.hi); }
    }
    for (const y of [Math.round(H * 0.26), Math.round(H * 0.66)]) {  // pipes, with their joints
      put(12, y, w - 12, 5, "#2f7f7a"); put(12, y + 1, w - 12, 1, "#57b3ab"); put(12, y + 4, w - 12, 1, "#1d524e");
      for (let x = 24; x < w; x += 34) { put(x, y - 1, 4, 7, STEEL.lit); put(x, y + 5, 4, 1, STEEL.edge); }
    }
    for (let y = 0; y < H; y++) for (let x = 2; x < 11; x++) put(x, y, 1, 1, Math.floor((x + y + 64) / 6) % 2 ? STEEL.ink : STEEL.yellow);  // hazard stripes by the seam
    put(0, 0, 2, H, STEEL.edge); put(11, 0, 1, H, STEEL.edge); put(0, 0, 1, H, STEEL.lit);
    const X = side < 0 ? w : 0, Y = Math.round(H * 0.42);  // the lock's housing
    disc(g, X, Y, R + 9, STEEL.dark); disc(g, X, Y, R + 7, STEEL.hi); disc(g, X, Y, R + 5, STEEL.edge);
    for (let i = 0; i < 12; i++) { const a = (i + 0.5) * Math.PI / 6, x = X + Math.cos(a) * (R + 6), y = Y + Math.sin(a) * (R + 6); g.fillStyle = STEEL.lit; g.fillRect(Math.round(x), Math.round(y), 1, 1); }
    return c;
  }
  function gear(g, X, Y, R, a, word) {  // the lock itself: eight teeth, spokes of light, the word in the middle
    for (let y = -R; y <= R; y++) for (let x = -R; x <= R; x++) {
      const r = Math.hypot(x + 0.5, y + 0.5); if (r > R) continue;
      const q = ((Math.atan2(y, x) - a) / (Math.PI / 4)) % 1, f = q < 0 ? q + 1 : q;
      if (r > R - 4 && f > 0.5) continue;
      g.fillStyle = r > R - 4 ? STEEL.yellow : r > R - 6 ? "#c9992a" : r > 11.5 ? (f < 0.12 || r < 12.6 ? STEEL.ink : x + y < 0 ? STEEL.yellow : "#d9ac2c") : r > 10.5 ? STEEL.edge : "#0c1114";
      g.fillRect(X + x, Y + y, 1, 1);
    }
    letters(g, word, X - Math.round(lettersW(word, false) / 2), Y - 2, STEEL.ok);
  }
  function labDraw(el, now) {
    const s = el.lb, g = s.g, W = s.W, H = s.H, X = Math.round(W / 2), Y = Math.round(H * 0.42), R = s.lockR, t = reduced ? 0 : now - s.t0;
    g.clearRect(0, 0, W, H);
    if (s.dim > 0.01) { g.globalAlpha = 0.75 * s.dim; g.fillStyle = "#04080a"; g.fillRect(0, 0, W, H); g.globalAlpha = 1; }
    const out = Math.round(s.gap * (X + 12)), lw = s.leaf[0].width;
    if (s.gap < 1) {
      if (s.gap > 0 && s.glow > 0.01) for (let i = 1; i < 9; i++) { g.globalAlpha = s.glow * 0.1; g.fillStyle = "#d8fff0"; g.fillRect(X - out - i * 2, 0, out * 2 + i * 4, H); }  // the light from inside, on the edges
      g.globalAlpha = 1;
      g.drawImage(s.leaf[0], X - lw - out, 0); g.drawImage(s.leaf[1], X + out, 0);
      for (const [i, dy] of [-R - 27, -R - 17, R + 10, R + 20].entries()) {  // the bolts, from the right leaf into the left one
        const y = Y + dy, k = clamp01(s.bolt * 1.3 - (i % 2) * 0.3), len = Math.round(26 * k);
        g.fillStyle = STEEL.dark; g.fillRect(X - 15 - out, y - 1, 13, 8); g.fillRect(X + out + 2, y - 1, 14, 8);
        g.fillStyle = "#8e999f"; g.fillRect(X + out + 14 - len, y + 1, len, 4); g.fillStyle = "#c7d0d5"; g.fillRect(X + out + 14 - len, y + 1, len, 1); g.fillStyle = "#5b666c"; g.fillRect(X + out + 14 - len, y + 4, len, 1);
      }
      const [gc, gg] = s.gear; gg.clearRect(0, 0, gc.width, gc.height); gear(gg, R + 1, R + 1, R, s.spin, s.word);
      g.drawImage(gc, 0, 0, R + 1, 2 * R + 3, X - R - 1 - out, Y - R - 1, R + 1, 2 * R + 3); g.drawImage(gc, R + 1, 0, R + 2, 2 * R + 3, X + out, Y - R - 1, R + 2, 2 * R + 3);
      const ok = s.ok > 0.5; for (const d of [-1, 1]) for (let i = 0; i < 3; i++) { g.fillStyle = ok ? STEEL.ok : reduced || Math.floor(t / 180 + i) % 3 === 0 ? "#ff5a3c" : "#5a2018"; g.fillRect(X + d * (R + 14 + i * 4) + (d < 0 ? -out - 2 : out), Y - 1, 2, 3); }
    }
    if (s.floor > 0.01) {  // the grating you stand on
      const y = Math.round(H - (H - s.feet + 6) * s.floor); g.fillStyle = STEEL.dark; g.fillRect(0, y, W, H - y); g.fillStyle = STEEL.hi; g.fillRect(0, y, W, 1);
      for (let x = 0; x < W; x++) { g.fillStyle = Math.floor((x + 3) / 5) % 2 ? STEEL.ink : STEEL.yellow; g.fillRect(x, y + 1, 1, 2); }
      g.fillStyle = STEEL.edge; for (let q = y + 6; q < H; q += 4) g.fillRect(0, q, W, 1); for (let x = 2; x < W; x += 6) g.fillRect(x, y + 5, 1, H - y);
    }
    if (s.lamp > 0.01) for (const x of [9, W - 10]) {  // two beacons turning
      const a = t / 210 + (x > 20 ? Math.PI : 0); for (const q of [0, Math.PI]) beam(g, x, 9, a + q, 0.22, W * 0.7, "#ffb300", 0.13 * s.lamp);
      disc(g, x, 9, 5, STEEL.dark); disc(g, x, 9, 4, Math.cos(a) > 0 ? "#ffd05a" : "#c98500"); g.fillStyle = "#fff3cf"; g.fillRect(Math.round(x + Math.cos(a) * 2), Math.round(9 + Math.sin(a) * 2), 1, 1); g.fillStyle = STEEL.edge; g.fillRect(x - 5, 2, 11, 3);
    }
    if (s.who && s.floor > 0.5) {  // you, small before the doors: you turn round once you are let in
      const FC = people(); if (FC) FC.tall(g, X, s.feet + Math.round((1 - s.floor) * 60), { shirt: "#e9edef", pants: "#2f3a46", coat: true, hair: "#3a2a1e", skin: "#c98d62" }, { act: s.ok > 0.5 ? "salute" : "stand", t: now, back: s.ok <= 0.5 });
    }
    if (s.eye > 0.01) {  // the eye on its arm, its fan of light going over you
      const ex = X, ey = Math.round(-14 + 34 * s.eye), ly = s.line; g.fillStyle = STEEL.low; g.fillRect(ex - 1, 0, 3, Math.max(0, ey - 4)); g.fillStyle = STEEL.lit; g.fillRect(ex - 1, 0, 1, Math.max(0, ey - 4));
      if (ly > 0) {
        g.globalAlpha = 0.14; g.fillStyle = STEEL.ok; g.beginPath(); g.moveTo(ex, ey + 3); g.lineTo(ex - 17, ly); g.lineTo(ex + 18, ly); g.closePath(); g.fill(); g.globalAlpha = 0.3; g.fillRect(ex - 17, ly - 1, 35, 3); g.globalAlpha = 1; g.fillStyle = "#d6ffe6"; g.fillRect(ex - 17, ly, 35, 1);
      }
      disc(g, ex + 0.5, ey, 6, STEEL.dark); disc(g, ex + 0.5, ey, 5, STEEL.lit); disc(g, ex + 0.5, ey, 3, "#0c1114"); g.fillStyle = STEEL.ok; g.fillRect(ex - 1 + Math.round(Math.sin(t / 260)), ey - 1, 3, 3); g.fillStyle = "#ffffff"; g.fillRect(ex - 1 + Math.round(Math.sin(t / 260)), ey - 1, 1, 1);
    }
    drawBits(g, s, now);
  }
  const mist = (s, n, x, y, vx, spread) => { for (let i = 0; i < n; i++) { const k = hashN(Math.floor(performance.now()) * 13 + i * 7), q = (k % 100) / 100; puff(s, x, y + ((k >>> 8) % 9) - 4, vx * (0.4 + q), -0.25 - q * spread, 2 + (k % 3), ["#eef4f7", "#d5e0e6", "#c3d1d9"][k % 3], 500 + (k % 500), 9); } };
  const LAB = {
    build(el, look, dir) {
      el.classList.add("al-lab");
      const s = Object.assign(screenCanvas(el), { t0: performance.now(), gap: 1, bolt: 0, spin: 0, lamp: 0, eye: 0, line: 0, floor: 0, dim: 0, ok: 0, glow: 0, who: dir !== "out", word: String(look.word || "LAB").slice(0, 5) });
      s.lockR = Math.max(17, Math.min(22, Math.round(Math.min(s.W, s.H) * 0.14)));
      s.feet = Math.round(Math.min(s.H * 0.8, s.H - 170 / s.px));  // over the words
      s.leaf = [leafArt(s, -1), leafArt(s, 1)];
      s.gear = mk(2 * s.lockR + 3, 2 * s.lockR + 3);
      el.lb = s;
      el.insertAdjacentHTML("beforeend", CAP.replace("</p></div>", '</p><div class="al-bar">' + "<i></i>".repeat(14) + "</div></div>"));
    },
    loop: labDraw,
    shutNow(el, say, sub) {  // shut at once: where a skip or reduced motion leaves the doors
      el.querySelectorAll(".al-dive").forEach((d) => d.remove());
      el.classList.remove("shake");
      Object.assign(el.lb, { gap: 0, bolt: 1, lamp: 1, eye: 0, line: 0, floor: 1, dim: 1, ok: 1 });
      bar(el, 1);
      text(el, say, sub, true);
      caption(el, true);
      labDraw(el, performance.now());
    },
    // The leaves roll in and slam, the lock turns and the bolts slide home.
    async slam(el, s, stop, z) {
      const from = s.gap;
      await tween(300, (k) => { s.gap = from * (1 - ease.in(k)); s.floor = Math.max(s.floor, k); }, stop);
      if (stop()) return;
      s.gap = 0; s.floor = 1; s.dim = 1;
      if (z) z.dive.remove();
      SFX.slam();
      el.classList.add("shake");
      for (let i = 0; i < 9; i++) { const y = (i / 8) * s.H; puff(s, s.W / 2 - 2, y, -1.1 - (i % 3) * 0.4, -0.1, 2, "#b9c4ca", 520, 6); puff(s, s.W / 2 + 2, y, 1.1 + (i % 3) * 0.4, -0.1, 2, "#b9c4ca", 520, 6); }
      SFX.bolts();
      await tween(320, (k) => { s.bolt = k; s.spin = ease.io(k) * Math.PI * 0.75; s.lamp = k; }, stop);
    },
    // Going in: the dive into the door, the doors, the scan. A skip cuts it short.
    async closeIn(el, o, g, look) {
      const s = el.lb, z = diveIn(el, o), stop = () => g.skipped;
      SFX.dive();
      if (z) await tween(620, (k) => { diveAt(z, ease.io(k), 1 + 5 * ease.in(k)); s.dim = 0.7 * k; s.gap = 1 - 0.35 * ease.in(clamp01(k * 2.4 - 1.4)); }, stop); else await tween(160, (k) => { s.dim = k; }, stop);
      if (g.skipped) return;
      SFX.roll();
      await this.slam(el, s, stop, z);
      if (g.skipped) return;
      text(el, look.scan, look.scanSub);
      caption(el, true);
      SFX.scan();
      const top = s.feet - 36;
      let last = 0;
      await tween(1500, (k) => {  // the scan
        s.eye = ease.out(clamp01(k * 5)) * (1 - ease.in(clamp01(k * 6 - 5)));
        s.line = k > 0.16 && k < 0.86 ? Math.round(top + (s.feet - top) * (0.5 - 0.5 * Math.cos(((k - 0.16) / 0.7) * Math.PI * 4))) : 0;
        bar(el, k);
        const dots = 1 + (Math.floor(k * 5) % 3); text(el, look.scan + ".".repeat(dots) + " ".repeat(3 - dots), look.scanSub);
        if (k - last > 0.045 && k > 0.2 && k < 0.8) { last = k; mist(s, 2, s.W / 2 - 34, s.feet - 2, 0.55, 0.5); mist(s, 2, s.W / 2 + 34, s.feet - 2, -0.55, 0.5); }  // jets of clean mist
      }, stop);
      if (g.skipped) return;
      s.eye = 0; s.line = 0; s.ok = 1;
      bar(el, 1);
      text(el, look.granted, look.welcome, true);
      SFX.granted();
      await wait(620);
    },
    // Going out: the doors seal. A skip cuts it short.
    async sealIn(el, g, look, back) {
      const s = el.lb, stop = () => g.skipped;
      text(el, look.sealing, look.sealingSub);
      caption(el, true);
      SFX.roll();
      await tween(160, (k) => { s.dim = 0.6 * k; s.gap = 1 - 0.3 * k; }, stop);
      if (g.skipped) return;
      await this.slam(el, s, stop, null);
      if (g.skipped) return;
      await tween(620, (k) => { bar(el, k); }, stop);
      if (g.skipped) return;
      s.ok = 1;
      bar(el, 1);
      text(el, look.cleared, back || "Back to the lot", true);
      SFX.sealed();
      await wait(450);
    },
    // The lock turns back and the doors part on what is under them: a room (it powers up) or the lot
    // (it zooms out of the room's door, which opts.door() finds on the screen).
    async open(el, kind, opts, over) {
      const s = el.lb;
      await wait(opts.hold || 280);
      if (over()) return;
      SFX.bolts();
      const spin = s.spin;
      await tween(300, (k) => { s.bolt = 1 - k; s.spin = spin - ease.io(k) * Math.PI; s.lamp = 1 - k * 0.5; }, over);
      if (over()) return;
      SFX.vent(); SFX.open();
      for (let i = 0; i < 26; i++) { const k = hashN(i * 77 + 5), y = (i / 25) * s.H; puff(s, s.W / 2 + (i % 2 ? 2 : -2), y, (i % 2 ? 1 : -1) * (0.5 + (k % 10) / 6), -0.4 - (k % 7) / 9, 3 + (k % 3), ["#eef4f7", "#d5e0e6"][k % 2], 700 + (k % 500), 12); }
      const d = kind === "lot" && opts.door ? opts.door() : null, z = d ? diveIn(el, d) : null;
      if (z) diveAt(z, 1, 6);
      caption(el, false);
      await tween(190, (k) => { s.gap = 0.035 * ease.out(k); s.glow = k; }, over);  // a crack of light first
      if (over()) return;
      await wait(90);
      if (opts.opening) opts.opening();
      await tween(z ? 1000 : 860, (k) => {
        const e = ease.io(k); s.gap = 0.035 + 0.965 * e; s.glow = 1 - k; s.dim = 1 - clamp01(k * 2); s.lamp = 0.5 * (1 - clamp01(k * 1.6)); s.floor = 1 - ease.in(clamp01(k * 1.5));
        if (z) diveAt(z, 1 - ease.io(k), 6 - 5 * ease.out(k));
      }, over);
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
    const skin = ["#c98d62", "#8d5a3a", "#e0ac84", "#6b432a"][hashN(no.length * 31 + no.charCodeAt(0)) % 4], [sc, sg] = mk(w + 26, sh + 26);  // the stick, that claps down on the jaw, a hand on its end
    sg.translate(0, UP);
    stripes(sg, 1, 1, w - 2, sh - 2, look.color, 1);
    sg.fillStyle = SLATE.edge; sg.fillRect(0, 0, w, 1); sg.fillRect(0, sh - 1, w, 1); sg.fillRect(0, 0, 1, sh); sg.fillRect(w - 1, 0, 1, sh);
    sg.fillStyle = "#a7adb2"; sg.fillRect(2, 3, 5, 5); sg.fillStyle = SLATE.edge; sg.fillRect(4, 5, 1, 1);
    const [face, fg] = mk(30, 26), [hold, hg] = mk(30, 34);
    handOn(sg, w - 13, -3, skin, 1); assistant(fg, look.color, skin); handOn(hg, 13, 3, skin, -1);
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
    return { stick: sc, board: bc, face, hold, w, sh, h };
  }
  const UP = 8;  // the room over the stick, for the fingers on it
  function handOn(g, x, y, skin, side) {  // a hand and its black sleeve: side 1 lies on the stick's end, -1 holds the board's edge
    const box = (dx, dy, w, h, c) => { g.fillStyle = c; g.fillRect(x + dx, y + dy, w, h); }, dark = mixHex(skin, "#000000", 0.28), lit = mixHex(skin, "#ffffff", 0.18);
    if (side > 0) {
      for (let i = 0; i < 14; i++) box(12 + i, 6 + i, 12, 9, "#1c1d22");
      box(10, 4, 5, 11, "#e8e4da"); box(0, 4, 12, 9, skin); box(0, 12, 12, 1, dark);
      for (let i = 0; i < 4; i++) { box(i * 3, 0, 3, 8, skin); box(i * 3, 0, 3, 1, lit); box(i * 3 + 2, 1, 1, 7, dark); }
    } else {
      for (let i = 0; i < 16; i++) box(-13 + Math.round(i * 0.4), 14 + i, 13, 4, "#1c1d22");
      box(-9, 13, 12, 4, "#e8e4da"); box(-7, 0, 9, 14, skin); box(-7, 0, 1, 14, dark);
      for (let i = 0; i < 4; i++) { box(0, i * 3 + 1, 8, 3, skin); box(7, i * 3 + 1, 1, 3, lit); box(0, i * 3 + 3, 7, 1, dark); }
    }
  }
  function assistant(g, cap, skin) {  // who claps it: a cap in the stage's colour, a headset, and sunglasses
    const box = (x, y, w, h, c) => { g.fillStyle = c; g.fillRect(x, y, w, h); }, dark = mixHex(skin, "#000000", 0.25);
    box(7, 1, 16, 2, cap); box(5, 3, 20, 6, cap); box(5, 8, 20, 1, mixHex(cap, "#000000", 0.35)); box(8, 2, 6, 2, mixHex(cap, "#ffffff", 0.35)); box(13, 0, 4, 1, mixHex(cap, "#000000", 0.35));
    box(4, 8, 2, 6, "#2b1d14"); box(24, 8, 2, 6, "#2b1d14"); box(6, 9, 18, 17, skin); box(6, 9, 1, 17, dark); box(23, 9, 1, 17, dark);
    box(3, 12, 3, 6, "#26282d"); box(24, 12, 3, 6, "#26282d"); box(3, 6, 1, 7, "#26282d"); box(26, 6, 1, 7, "#26282d"); box(4, 18, 1, 4, "#26282d"); box(5, 22, 5, 1, "#26282d"); box(9, 21, 2, 2, "#4a4d55");
    box(8, 10, 5, 1, "#2b1d14"); box(17, 10, 5, 1, "#2b1d14");
    box(6, 12, 18, 1, "#0d0d10"); box(7, 12, 7, 6, "#0d0d10"); box(16, 12, 7, 6, "#0d0d10"); box(8, 15, 5, 2, "#24314a"); box(17, 15, 5, 2, "#24314a"); box(8, 13, 2, 1, "#ffffff"); box(17, 13, 2, 1, "#ffffff"); box(10, 14, 1, 1, "#ffffff"); box(19, 14, 1, 1, "#ffffff");
    box(14, 18, 2, 2, dark); box(12, 22, 7, 1, "#7a3a32"); box(13, 23, 5, 1, "#fff6e8");
  }
  function irisDraw(el, now) {
    const s = el.fl, g = s.g;
    g.clearRect(0, 0, s.W, s.H);
    if (s.r >= reach(s.x, s.y)) return;  // wide open
    g.fillStyle = SLATE.edge; g.fillRect(0, 0, s.W, s.H);
    const X = s.x / s.px, Y = s.y / s.px, R = s.r / s.px;
    if (R > 0.6) { disc(g, X, Y, R + 1.6, "#34302b"); disc(g, X, Y, R, null); return; }
    for (const x of [2, s.W - 8]) for (let i = -1; i < s.H / 10 + 1; i++) {  // the film's own holes, running by
      const y = Math.round(i * 10 + (reduced ? 0 : (now / 26) % 10)); g.fillStyle = "#3a352f"; g.fillRect(x, y, 6, 6); g.fillStyle = "#191714"; g.fillRect(x + 1, y + 1, 4, 4);
    }
    if (reduced) return;
    beam(g, s.W / 2, -s.H * 0.12, Math.PI / 2, 0.42, s.H * 1.4, "#fff0cf", 0.05 + 0.02 * Math.sin(now / 43) * Math.sin(now / 17));  // the projector's light, dust in it
    for (let i = 0; i < 16; i++) { const h = hashN(i * 91 + 3), y = ((h % s.H) + now / (60 + (h >>> 8) % 60)) % s.H; g.globalAlpha = 0.35; g.fillStyle = "#fff4dc"; g.fillRect(Math.round(s.W / 2 + (((h >>> 12) % 100) / 50 - 1) * (10 + y * 0.42) + Math.sin(now / 900 + i) * 3), Math.round(y), 1, 1); }
    g.globalAlpha = 1;
    drawBits(g, s, now);
    const k = Math.floor(now / 70);  // shut: the specks and the odd scratch of an old film
    g.fillStyle = "rgba(244,236,216,.3)";
    for (let i = 0; i < 7; i++) { const h = hashN(k * 31 + i); g.fillRect(h % s.W, (h >>> 9) % s.H, 1 + ((h >>> 20) % 2), 1); }
    if (k % 9 < 2) { const h = hashN(Math.floor(k / 9) + 7); g.fillStyle = "rgba(244,236,216,.12)"; g.fillRect(h % s.W, 0, 1, s.H); }
  }
  // The clap: the stick comes down, the face behind it goes, and the chalk flies.
  function clapNow(el) {
    const s = el.fl, r = el.querySelector(".fl-slate").getBoundingClientRect();
    el.classList.add("clap", "jolt");
    SFX.clap();
    for (let i = 0; i < 22; i++) { const k = hashN(i * 53 + 11), side = i % 3; puff(s, (side ? r.left + (r.width * i) / 21 : i % 2 ? r.left - 4 : r.right + 4) / s.px, (r.top + (side ? 0 : r.height * 0.1)) / s.px, (side ? ((k % 9) - 4) / 9 : i % 2 ? -0.7 : 0.7), -0.2 - (k % 7) / 14, 1 + (k % 2), "#e9e4d6", 480 + (k % 300), 4); }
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
      const put = (c, cls, x, y) => { Object.assign(c.style, { left: x * k + "px", top: y * k + "px", width: c.width * k + "px", height: c.height * k + "px" }); c.className = cls; c.setAttribute("aria-hidden", "true"); };
      put(art.stick, "fl-stick", 0, -UP); art.stick.style.transformOrigin = 3 * k + "px " + (UP + art.sh) * k + "px";
      put(art.face, "fl-face", Math.round(art.w * 0.6), art.sh - 26); put(art.hold, "fl-hold", -13, art.sh + art.h - 26);
      Object.assign(art.board.style, { top: art.sh * k + "px", width: art.w * k + "px", height: art.h * k + "px" });
      art.board.setAttribute("aria-hidden", "true");
      sl.append(art.face, art.board, art.hold, art.stick);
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
      await wait(420);
      if (g.skipped) return;
      el.classList.add("peek");  // the assistant looks at you through the open clapper
      SFX.pop();
      await wait(620);
      if (g.skipped) return;
      clapNow(el);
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
      await wait(300);
      if (g.skipped) return;
      el.classList.add("peek");
      SFX.pop();
      await wait(460);
      if (g.skipped) return;
      clapNow(el);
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
    const night = P === SKY_PAL.night, sx = Math.round(s.W * 0.82), sy = Math.round(s.H * 0.2);
    if (night) for (let i = 0; i < 70; i++) { const h = hashN(i * 41 + 9); bgg.globalAlpha = 0.4 + (h % 6) / 10; bgg.fillStyle = "#ffffff"; bgg.fillRect(h % s.W, (h >>> 10) % Math.round(s.H * 0.8), 1, 1); }
    for (const [r, a] of [[17, 0.12], [12, 0.2]]) { bgg.globalAlpha = a; disc(bgg, sx, sy, r, night ? "#dfe6ff" : "#fff3c4"); }  // the sun, or the moon
    bgg.globalAlpha = 1; disc(bgg, sx, sy, 7, night ? "#f2efe0" : P === SKY_PAL.dusk ? "#ff9d5c" : "#fff6d0");
    if (night) for (const [dx, dy, r] of [[-2, -2, 1.5], [3, 1, 1.5], [-1, 3, 1]]) disc(bgg, sx + dx, sy + dy, r, "#d6d2bf");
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
      disc(g, X, Y, R, mixHex("#183650", "#7d6a4a", s.lit));
      if (s.lit > 0.3 && people() && R > 14) {  // the navigator behind the glass, who salutes
        const n = Math.ceil(2 * R) + 2, [c, q] = s.pane && s.pane[0].width === n ? s.pane : (s.pane = mk(n, n)), on = performance.now();
        q.globalCompositeOperation = "source-over"; q.clearRect(0, 0, n, n); q.fillStyle = "#5d4b33"; q.fillRect(0, Math.round(n * 0.78), n, n); q.fillStyle = "#8a7350"; q.fillRect(0, Math.round(n * 0.78), n, 1);
        q.save(); q.scale(2, 2);  // near the glass, from the waist up
        people().tall(q, Math.round(n / 4), Math.round(n * 0.2) + 22, { shirt: "#2f7f7a", pants: "#2b3440", coat: true, buttons: "#e8c25f", hat: "captain", skin: "#c98d62", hair: "#3a2a1e" }, { act: s.salute ? "salute" : "stand", t: on, shadow: false });
        q.restore();
        if (!s.mask || s.mask[0].width !== n) { s.mask = mk(n, n); disc(s.mask[1], n / 2, n / 2, R, "#000"); }
        q.globalCompositeOperation = "destination-in"; q.drawImage(s.mask[0], 0, 0); g.globalAlpha = s.glass * Math.min(1, (s.lit - 0.3) * 2); g.drawImage(c, Math.round(X - n / 2), Math.round(Y - n / 2)); g.globalAlpha = s.glass;
      }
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
  function bellAt(g, s, X, y, a, now) {  // the bell over the porthole: it swings when it rings
    const e = s.rang ? (now - s.rang) / 1500 : 2, k = e < 1 ? Math.sin(e * 26) * (1 - e) * 3.2 : 0;
    g.globalAlpha = a; g.fillStyle = BRASS.dark; g.fillRect(X - 1, y - 3, 3, 3);
    for (let r = 0; r < 9; r++) { const w = r < 2 ? 2 : r < 6 ? 3 : r < 8 ? 4 : 5, x = Math.round(X + (k * r) / 8); g.fillStyle = BRASS.dark; g.fillRect(x - w - 1, y + r, 2 * w + 3, 1); g.fillStyle = r === 7 ? BRASS.rivet : BRASS.mid; g.fillRect(x - w, y + r, 2 * w + 1, 1); g.fillStyle = BRASS.lit; g.fillRect(x - w + 1, y + r, 2, 1); }
    g.fillStyle = BRASS.dark; g.fillRect(Math.round(X + k * 1.9) - 1, y + 9, 3, 2); g.globalAlpha = 1;
  }
  // What you see through the goggles: the engine's nose and its propeller, that coughs and catches.
  function lensView(s, R, D) {
    const n = Math.ceil(2 * (D + R)) + 2, m = Math.ceil(2 * R) + 2, [c, g] = s.pane && s.pane[0].width === n && s.pane[0].height === m ? s.pane : (s.pane = mk(n, m)), X = n / 2, Y = m * 0.6, L = m * 0.62;
    g.globalCompositeOperation = "source-over"; g.fillStyle = mixHex(s.pal.mid, "#1f4048", 0.35); g.fillRect(0, 0, n, m); g.fillStyle = mixHex(s.pal.low, "#1f4048", 0.3); g.fillRect(0, Math.round(m * 0.55), n, m);
    for (let i = 0; i < 4; i++) { const h = hashN(i * 17 + 4), x = ((((h % n) - s.prop * 5) % (n + 24)) + n + 24) % (n + 24) - 12; g.fillStyle = mixHex(s.pal.cloud, "#1f4048", 0.2); g.fillRect(Math.round(x), 4 + (h >>> 9) % Math.max(4, Math.round(m * 0.4)), 12, 3); }
    disc(g, X, m + 6, m * 0.5, "#b9861d"); disc(g, X, m + 7, m * 0.47, "#e8b13a");
    const fast = clamp01((s.rev - 0.25) * 1.6);
    if (fast > 0) { g.globalAlpha = 0.3 * fast; disc(g, X, Y, L, "#e8eef2"); g.globalAlpha = 1; }
    for (let q = 0; q < (fast > 0.4 ? 3 : 1); q++) for (const d of [0, Math.PI]) for (let i = 3; i < L; i++) { const a = s.prop + d - q * 0.3; g.globalAlpha = (1 - fast * 0.55) / (q + 1); g.fillStyle = i > L - 4 ? "#f2c230" : "#4a3218"; g.fillRect(Math.round(X + Math.cos(a) * i) - 1, Math.round(Y + Math.sin(a) * i) - 1, 3, 3); }
    g.globalAlpha = 1; disc(g, X, Y, 5, "#8e2219"); disc(g, X, Y, 4, "#d6402f"); g.fillStyle = "#ffb3a0"; g.fillRect(Math.round(X) - 2, Math.round(Y) - 2, 2, 1);
    const [mc, mg] = s.mask && s.mask[0].width === n && s.mask[0].height === m ? s.mask : (s.mask = mk(n, m)); mg.clearRect(0, 0, n, m); for (const x of [R + 1, n - R - 1]) disc(mg, x, m / 2, R, "#000");
    g.globalCompositeOperation = "destination-in"; g.drawImage(mc, 0, 0);
    return c;
  }
  function gloveOn(g, x, y, side) {  // your own hand on the goggles' frame, in leather, its sleeve going down
    const L = LEATHER; for (let i = 0; i < 90; i++) { g.fillStyle = "#4a3020"; g.fillRect(Math.round(x + side * (7 + i * 0.32)) - 7, Math.round(y + 9 + i), 14, 1); g.fillStyle = "#6b4a30"; g.fillRect(Math.round(x + side * (7 + i * 0.32)) - 7, Math.round(y + 9 + i), 3, 1); }
    g.fillStyle = "#e9dcc0"; g.fillRect(Math.round(x + side * 8) - 8, y + 8, 16, 4); g.fillStyle = "#b9a77a"; g.fillRect(Math.round(x + side * 8) - 8, y + 11, 16, 1);
    g.fillStyle = L.mid; g.fillRect(Math.round(x + side * 6) - 6, y - 4, 12, 13); for (let i = 0; i < 4; i++) { const fx = side > 0 ? x - 5 : x - 3; g.fillStyle = L.lit; g.fillRect(fx, y - 5 + i * 3, 9, 2); g.fillStyle = L.dark; g.fillRect(fx, y - 3 + i * 3, 9, 1); }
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
      if (R > 8) { const v = lensView(s, R, D); g.drawImage(v, Math.round(X - v.width / 2), Math.round(Y - v.height / 2)); } else for (const x of xs) disc(g, x, Y, R, "#1f4048");
      for (const x of xs) {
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
    const X = Math.round(W / 2), Y = Math.round(H * 0.42), t = reduced ? 0 : now - s.t0;
    s.prop += reduced ? 0 : (now - (s.was || now)) * (0.002 + 0.028 * s.rev) * (s.rev < 0.5 && Math.floor(now / 130) % 3 === 0 ? 0.2 : 1); s.was = now;
    if (s.sky > 0.6 && !reduced) {
      if (s.D) for (let i = 0; i < 14; i++) { const h = hashN(i * 29 + 1), len = 8 + (h % 14), x = W + 20 - (((h >>> 5) % 997) + t * (0.18 + (h % 7) / 40)) % (W + 60); g.globalAlpha = 0.45 * (s.sky - 0.6) * 2.5; g.fillStyle = "#ffffff"; g.fillRect(Math.round(x), (h >>> 11) % H, len, 1); }  // the wind
      g.globalAlpha = clamp01((s.sky - 0.6) * 2.5); g.fillStyle = s.pal === SKY_PAL.night ? "#aab6dc" : "#26303c";
      for (let i = 0; i < 7; i++) { const q = (i + 1) >> 1, bx = Math.round(-14 + t * 0.055 - q * 7), by = Math.round(H * 0.16 + Math.sin(t / 700) * 4 + (i % 2 ? q : -q) * 4), e = [-1, 0, 1, 0][Math.floor(t / 110 + i * 1.7) % 4]; g.fillRect(bx, by, 1, 1); for (const d of [-1, 1]) { g.fillRect(bx + d, by + (e < 0 ? -1 : 0), 1, 1); g.fillRect(bx + d * 2, by + e, 1, 1); } }  // birds going the same way
      g.globalAlpha = 1;
    }
    if (s.land > 0.01) {  // the ground coming up, the field you land on
      const top = Math.round(H - H * 0.2 * s.land), dark = s.pal === SKY_PAL.night, c = (d, n) => (dark ? n : d); g.fillStyle = c("#6a9a4d", "#16261c"); g.fillRect(0, top, W, H); g.fillStyle = c("#86b364", "#22382a"); g.fillRect(0, top, W, 2);
      g.fillStyle = c("#8d8a80", "#2b2d33"); g.fillRect(0, top + 7, W, 12); g.fillStyle = c("#e9e4d2", "#8d8a80"); for (let x = -20; x < W + 20; x += 20) g.fillRect(Math.round(x - (s.run % 20)), top + 12, 9, 2);
      for (let x = 0; x < W + 30; x += 30) { const q = Math.round(x - (s.run % 30)); g.fillStyle = c("#4a6b38", "#0f1c14"); g.fillRect(q, top + 4, 5, 2); if (dark) { g.fillStyle = "#ffd76a"; g.fillRect(q + 12, top + 5, 1, 1); } }
    }
    if (s.hole + s.ring > 0.5) (s.D ? goggles : porthole)(g, s, X, Y + Math.round(s.drop), s.hole, s.ring);
    if (s.D && s.hands > 0.01) for (const d of [-1, 1]) gloveOn(g, Math.round(X + d * (s.D + s.R0 + s.T - 1)), Math.round(Y + s.drop + (1 - s.hands) * H * 0.8), d);
    drawBits(g, s, now);
    if (!s.D && s.plate > 0.01) bellAt(g, s, X, Math.round(Y - s.R0 - s.T - 13), s.plate, now);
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
      const s = Object.assign(screenCanvas(el), { pal: skyPal(), t0: performance.now(), flash: 0, prop: 0.6, rev: 0, drop: 0, hands: 0, land: 0, run: 0, lit: 0, salute: false, rang: 0 });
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
      Object.assign(s, { sky: 1, rise: 0, lift: 0, hole: s.R0, ring: s.T, glass: 1, plate: 1, alt: el.al.dir === "out" ? 0 : 1, flash: 0, drop: 0, hands: 0, rev: el.al.dir === "out" ? 0 : 1, lit: 1, salute: true, land: el.al.dir === "out" ? 1 : 0 });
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
      if (s.D) {  // your own hands pull the goggles down over your eyes
        SFX.swish();
        Object.assign(s, { hole: s.R0, ring: s.T, hands: 1 });
        await tween(400, (k) => { s.drop = -s.H * 0.75 * (1 - ease.back(k)); }, () => g.skipped);
        if (g.skipped) return;
        el.classList.add("jolt"); SFX.prop();
      } else {
        SFX.engine();
        await tween(380, (k) => { const e = ease.back(k); s.hole = s.R0 * e; s.ring = s.T * e; s.plate = Math.min(1, k * 1.6); }, () => g.skipped);
        if (g.skipped) return;
      }
      await tween(s.D ? 1050 : 900, (k) => { s.alt = ease.io(k); s.lit = clamp01(k * 2.5); s.rev = ease.in(k); if (s.D) { s.hands = 1 - ease.in(clamp01(k * 3 - 0.4)); s.plate = clamp01(k * 3 - 0.6); } }, () => g.skipped);
      if (g.skipped) return;
      s.salute = true;
      if (!s.D) { s.rang = performance.now(); SFX.bell(); }  // the zeppelin's bell; the biplane's propeller has caught by now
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
      let run = 0;
      await tween(900, (k) => { s.glass = Math.min(1, k * 4); s.plate = Math.min(1, k * 3); s.alt = 1 - ease.io(k); s.lit = clamp01(k * 2); s.rev = 1 - k * 0.8; s.land = ease.out(clamp01(k * 1.6 - 0.6)); s.run += (k - run) * (s.D ? 420 : 90) * (1.2 - k); run = k; }, () => g.skipped);
      if (g.skipped) return;
      const dust = (n) => { for (let i = 0; i < n; i++) { const q = hashN(i * 61 + 7); puff(s, s.W * (0.2 + (q % 60) / 100), s.H * 0.9, -0.5 - (q % 9) / 9, -0.15 - (q % 5) / 12, 2 + (q % 3), "#d9cda6", 480 + (q % 300), 6); } };
      SFX.thud(); el.classList.add("jolt"); dust(14);
      if (s.D) {  // she bounces once
        SFX.screech();
        await tween(260, (k) => { s.land = 1 - 0.45 * Math.sin(k * Math.PI); s.drop = 3 * Math.sin(k * Math.PI); s.run += 3 * (1 - k); }, () => g.skipped);
        if (g.skipped) return;
        SFX.thud(); el.classList.remove("jolt"); reflow(el); el.classList.add("jolt"); dust(10);
      } else { s.rang = performance.now(); SFX.bell(); }
      s.salute = true;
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
        await tween(220, (k) => { s.glass = 1 - k; s.flash = 0.7 * (1 - k); s.plate = 1 - k; s.land = Math.min(s.land, 1 - k); }, over);
        if (over()) return;
        await tween(900, (k) => { const e = ease.in(k), R = s.R0 + (s.far - s.R0) * e; s.hole = R; s.ring = s.T * R / s.R0; }, over);
        return;
      }
      const up = s.land;
      await tween(280, (k) => { const e = 1 - ease.in(k); if (s.D) { s.drop = -s.H * 0.8 * (1 - e); s.hands = 1; } else { s.hole = s.R0 * e; s.ring = s.T * e; } s.plate = 1 - clamp01(k * 2); s.land = up * e; }, over);
      Object.assign(s, { hole: 0, ring: 0, hands: 0, land: 0 });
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
  // The audience, from behind: heads and shoulders in the dark, a dog among them. They clap at the end.
  const HEADS = ["plain", "bun", "cap", "curls", "dog", "plain", "hat", "tail"];
  function audience(g, s, now) {
    const t = reduced ? 0 : now - s.t0;
    for (const [row, col, lit] of [[0, "#2c0a11", "#4a1520"], [1, "#160407", "#33101a"]]) {
      const gap = 17, base = s.H + 14 - Math.round(s.crowd * (row ? 20 : 31)), n = Math.ceil(s.W / gap) + 1;
      for (let i = 0; i < n; i++) {
        const k = hashN(i * 13 + row * 101), x = Math.round(i * gap + (row ? 8 : 0) + (k % 5) - 2), kind = HEADS[k % HEADS.length], y = base + ((k >>> 6) % 4) + Math.round(Math.sin(t / 420 + k) * (s.clap ? 1.2 : 0.5)), r = kind === "dog" ? 4 : 4.6;
        const box = (dx, dy, w, h, c) => { g.fillStyle = c || col; g.fillRect(x + dx, y + dy, w, h); };
        if (s.clap && k % 4) { const up = Math.round(6 + 2 * Math.sin(t / 60 + k)), a = Math.floor(t / 90 + k) % 2; box(-8, -up, 2, up + 6); box(7, -up, 2, up + 6); box(-8 + a * 2, -up - 2, 3, 3, lit); box(6 - a * 2, -up - 2, 3, 3, lit); }
        box(-7, 6, 15, 30); box(-6, 5, 13, 1); box(-7, 6, 2, 1, lit); disc(g, x + 0.5, y, r + 0.6, lit); disc(g, x + 1, y + 0.6, r, col);
        if (kind === "bun") disc(g, x + 0.5, y - 6, 2.4, col); else if (kind === "cap") { box(-5, -4, 11, 3); box(-2, -6, 5, 2); } else if (kind === "hat") { box(-7, -3, 15, 1); box(-4, -9, 9, 6); box(-4, -9, 9, 1, lit); } else if (kind === "curls") for (const [dx, dy] of [[-4, -2], [0, -5], [4, -2], [5, 2], [-4, 2]]) disc(g, x + dx + 0.5, y + dy, 2, col); else if (kind === "dog") { box(-6, -6, 3, 7); box(4, -6, 3, 7); } else if (kind === "tail") box(-1, 4, 3, 7);
      }
    }
  }
  function curtainDraw(el, now) {
    const s = el.cu, g = s.g, W = s.W, H = s.H;
    g.clearRect(0, 0, W, H);
    const half = W / 2 + 1, lw = Math.round(half * s.close), sway = reduced ? 0 : Math.sin(now / 650) * 0.7;
    for (let i = 0; i < lw; i++) {
      curtainCol(g, H, i, (i / Math.max(1, lw)) * half, lw - i, sway);
      curtainCol(g, H, W - 1 - i, (i / Math.max(1, lw)) * half, lw - i, -sway);
    }
    if (s.sweep > 0.01 && lw > W * 0.4) for (const d of [-1, 1]) {  // two spotlights look for the middle, and meet there
      const off = (1 - s.meet), x = W / 2 + d * off * (W * 0.3 * Math.cos((now - s.t0) / 260 + (d > 0 ? 1.3 : 0))), y = H * (0.44 + off * 0.12 * Math.sin((now - s.t0) / 210 + d)), lx = d < 0 ? 4 : W - 4, a = Math.atan2(y - 6, x - lx), len = Math.hypot(x - lx, y - 6), r = Math.min(W, H) * (0.2 + 0.14 * s.meet);
      beam(g, lx, 6, a, Math.atan2(r * 0.9, len), len, "#ffe9c0", 0.1 * s.sweep); g.globalAlpha = 0.17 * s.sweep; disc(g, x, y, r, "#ffd9a0"); g.globalAlpha = 0.1 * s.sweep; disc(g, x, y, r * 0.68, "#fff0cf"); g.globalAlpha = 1;
    }
    if (s.foot > 0.01) for (let i = 0, n = 9; i < n; i++) {  // the footlights, lit one after the other from the middle
      const k = clamp01(s.foot * 3 - Math.abs(i - 4) * 0.4), x = Math.round(((i + 0.5) * W) / n), y = H - 4; if (k > 0) beam(g, x, y, -Math.PI / 2, 0.5, H * 0.3, "#ffd9a0", 0.09 * k); g.fillStyle = GILT.dark; g.fillRect(x - 4, y - 1, 9, 4); g.fillStyle = k > 0.5 ? "#fff3cf" : GILT.mid; g.fillRect(x - 3, y - 2, 7, 2);
    }
    if (s.end > 0.01) theEnd(g, s, s.end);
    const vh = Math.max(10, Math.round(H * 0.13));
    if (s.val > 0.01) valance(g, W, Math.round(-vh * (1 - s.val)), vh);
    if (s.crowd > 0.01) audience(g, s, now);
    drawBits(g, s, now);
  }
  function gloveArt() {  // the usher's white glove, a black sleeve with a gilt cuff behind it
    const [c, g] = mk(64, 34), box = (x, y, w, h, q) => { g.fillStyle = q; g.fillRect(x, y, w, h); };
    for (let i = 0; i < 44; i++) { box(22 + i, 8 + Math.round(i * 0.35), 1, 17, i % 9 < 1 ? "#3a1016" : "#5a0f1a"); box(22 + i, 8 + Math.round(i * 0.35), 1, 2, "#86101f"); }
    box(20, 7, 4, 18, GILT.lit); box(23, 7, 1, 18, GILT.dark); box(9, 8, 12, 15, "#f6f4ee"); box(9, 21, 12, 2, "#c9c4b6");
    for (let i = 0; i < 4; i++) { box(1, 9 + i * 3, 10, 3, "#ffffff"); box(1, 11 + i * 3, 10, 1, "#d5d0c2"); box(0, 9 + i * 3, 1, 2, "#e9e5d9"); }
    box(6, 4, 9, 4, "#ffffff"); box(6, 7, 9, 1, "#d5d0c2");
    return c;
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
      el.cu = Object.assign(screenCanvas(el), { t0: performance.now(), close: 0, val: 0, end: 0, sweep: 0, meet: 0, foot: 0, crowd: 0, clap: false });
      if (dir !== "out") {
        const art = ticketArt(), k = Math.max(2, Math.min(7, Math.floor(Math.min((window.innerWidth * 0.72) / (art.w + art.sw), (window.innerHeight * 0.42) / art.h))));
        const tk = document.createElement("div");
        tk.className = "tk";
        tk.setAttribute("aria-hidden", "true");
        Object.assign(tk.style, { width: (art.w + art.sw) * k + "px", height: art.h * k + "px" });
        art.main.className = "tk-main"; art.stub.className = "tk-stub";
        Object.assign(art.main.style, { left: "0px", width: art.w * k + "px", height: art.h * k + "px" });
        Object.assign(art.stub.style, { left: art.w * k + "px", width: art.sw * k + "px", height: art.h * k + "px" });
        const glove = gloveArt();
        glove.className = "tk-glove";
        Object.assign(glove.style, { left: (art.w + art.sw - 9) * k + "px", top: 6 * k + "px", width: glove.width * k + "px", height: glove.height * k + "px" });
        tk.append(art.main, art.stub, glove);
        el.appendChild(tk);
      }
      el.insertAdjacentHTML("beforeend", CAP);
    },
    loop: curtainDraw,
    shutNow(el, say, sub) {
      el.querySelectorAll(".al-dive").forEach((d) => d.remove());
      Object.assign(el.cu, { close: 1, val: 1, sweep: 1, meet: 1, foot: 1, crowd: 1, clap: el.al.dir === "out", end: el.al.dir === "out" ? 1 : 0 });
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
        s.val = Math.min(1, k * 2.2); s.close = ease.io(k); s.crowd = ease.out(clamp01(k * 1.6 - 0.6));
      }, () => g.skipped);
      if (g.skipped) return;
      if (z) z.dive.remove();
      Object.assign(s, { close: 1, val: 1, crowd: 1 });
      text(el, look.scan, look.scanSub);
      caption(el, true);
      SFX.drum();
      await tween(700, (k) => { s.sweep = clamp01(k * 4); s.meet = ease.io(clamp01(k * 1.7 - 0.7)); s.foot = k; }, () => g.skipped);
      if (g.skipped) return;
      el.classList.add("ticketed");
      SFX.swish();
      await wait(520);
      if (g.skipped) return;
      el.classList.add("gloved");
      await wait(400);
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
      await tween(760, (k) => { s.val = Math.min(1, k * 2.2); s.close = ease.io(k); s.crowd = ease.out(clamp01(k * 1.6 - 0.6)); }, () => g.skipped);
      if (g.skipped) return;
      Object.assign(s, { close: 1, val: 1, crowd: 1 });
      await tween(420, (k) => { s.sweep = k; s.meet = ease.out(k); s.end = k; s.foot = k; }, () => g.skipped);
      if (g.skipped) return;
      SFX.fin(); SFX.applause();
      s.clap = true;  // they clap, and throw roses
      for (let i = 0; i < 26; i++) { const q = hashN(i * 47 + 3), x = (q % 100) / 100 * s.W; puff(s, x, s.H - 18, ((s.W / 2 - x) / s.W) * 0.9 + ((q >>> 8) % 9 - 4) / 14, -1.5 - ((q >>> 12) % 8) / 9, 1.2 + (q % 2) * 0.6, ["#ff5a6e", "#e0304a", "#ffb3c0", "#ffffff"][q % 4], 1100 + (q % 500), 0, 0.013); }
      text(el, look.cleared, back || "Back to the lot", true);
      await wait(820);
    },
    // The ticket goes and the curtains part: on the lobby to a fanfare, or on the lot, which zooms out
    // of the box office's doors.
    async open(el, kind, opts, over) {
      const s = el.cu;
      await wait(opts.hold || 280);
      if (over()) return;
      caption(el, false);
      el.classList.add("unticket");
      await tween(220, (k) => { s.sweep = 1 - k; s.foot = 1 - k; s.end = Math.min(s.end, 1 - k); }, over);
      if (over()) return;
      if (opts.opening) opts.opening();
      const d = kind === "lot" && opts.door ? opts.door() : null, z = d ? diveIn(el, d) : null;
      if (z) diveAt(z, 1, 6);
      SFX.rustle();
      if (kind !== "lot") SFX.fanfare();
      await tween(z ? 1050 : 950, (k) => {
        if (z) diveAt(z, 1 - ease.io(k), 6 - 5 * ease.out(k));
        s.close = 1 - ease.io(k); s.crowd = 1 - ease.in(clamp01(k * 1.7));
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
  // kind "lab", "stage", "zeppelin", "boxoffice" or "biplane": opened by lab.html#enter,
  // stage.html?vps=vps2#enter, zeppelin.html#enter, boxoffice.html#enter or biplane.html#enter.
  // kind "lot": opened by pixel.html#from-lab, #from-stage-vps2, #from-zeppelin, #from-boxoffice or
  // #from-biplane, where door() says where that room's door is
  // on the screen, for the lot to zoom out from it. opts.look: the room's look.
  function arrival() {
    const h = String(window.location.hash || "");
    const m = /(?:^#|&)(enter|from-lab|from-zeppelin|from-boxoffice|from-biplane|from-stage-[a-z0-9][a-z0-9-]{0,62})(?=&|$)/.exec(h);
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

  window.FleetAirlock = { enter, leave, arrive, arrival, ready, askFull, fullChanged, stageLook, zeppelinLook, boxofficeLook, biplaneLook, lotLook, sfx: SFX, soundFile,
    get busy() { return !!running; }, get inLab() { return !!layer; }, get embedded() { return embedded(); } };
})();
