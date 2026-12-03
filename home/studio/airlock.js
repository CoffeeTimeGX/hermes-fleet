/* Hermes Fleet Studio: the airlock between the pixel lot (or the board) and a room: the lab, or
   the inside of a stage. Going in, the lot dives into the room's door, two blast doors slam shut,
   a scan checks you and lets you in, then the doors open on a dark room that powers up. Going
   out, the doors seal and the lot opens again around the room's door. Any key or click skips
   it. With reduced motion it is a short fade. Its sounds play only when the lot's sound is on
   (the "Sound on" button on the pixel lot), and they are made here, nothing is loaded.
   The doors wear the room's look: LAB in green on hazard stripes for the lab, a stage's number
   in its own colour for a stage (stageLook). The room opens in the same page, in a frame over
   the lot or the board, so nothing reloads: full screen stays, and the doors show in it. Full
   screen belongs to the page around: the room asks it, and hears when it changes. Back closes
   the room. Where no frame can open, the room opens as a page of its own (lab.html#enter,
   stage.html?vps=vps2#enter), as from a link opened in a new tab.
   Used by pixel.html, the board, lab.html and stage.html; it needs nothing else and works from a
   plain file too. */
(function () {
  "use strict";
  const reduced = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const wait = (ms) => new Promise((ok) => setTimeout(ok, ms));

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
.al-stripe { position: absolute; top: 0; bottom: 0; width: 34px; background: repeating-linear-gradient(-45deg, var(--al-stripe, #f2c230) 0 16px, #26241f 16px 32px); }
.al-l .al-stripe { right: 10px; } .al-r .al-stripe { left: 10px; }
.al-band { position: absolute; left: 0; right: 0; height: 22px; background: repeating-linear-gradient(90deg, #2a3136 0 6px, #3a444a 6px 12px); }
.al-band.t { top: 14%; } .al-band.b { bottom: 14%; }
.al-emblem { position: absolute; top: 50%; width: 260px; height: 260px; margin-top: -130px; border-radius: 50%;
  background: conic-gradient(var(--al-stripe, #f2c230) 0 12.5%, #26241f 0 25%, var(--al-stripe, #f2c230) 0 37.5%, #26241f 0 50%, var(--al-stripe, #f2c230) 0 62.5%, #26241f 0 75%, var(--al-stripe, #f2c230) 0 87.5%, #26241f 0);
  box-shadow: 0 0 0 8px #2a3136; }
.al-l .al-emblem { right: -130px; } .al-r .al-emblem { left: -130px; }
.al-emblem::after { content: ""; position: absolute; inset: 26px; border-radius: 50%; background: #1b2226; box-shadow: inset 0 0 0 4px #3a444a; }
.al-word { position: absolute; top: 50%; z-index: 1; font: 700 64px/1 "Pixelify Sans", "Courier New", monospace; color: var(--al-ink, #7dffb0); letter-spacing: .06em; text-shadow: 0 0 14px var(--al-ink, rgba(125,255,176,.55)); white-space: nowrap; }
.al-l .al-word { right: 0; transform: translate(50%, -50%); } .al-r .al-word { left: 0; transform: translate(-50%, -50%); }
.al-bolt { position: absolute; left: 50%; width: 96px; height: 20px; margin-left: -48px; z-index: 2; background: linear-gradient(180deg, #c7d0d5 0 30%, #8e999f 30% 70%, #5b666c 70%); border: 2px solid #20272b; transform: translateX(64px); opacity: 0; transition: transform .12s steps(3), opacity .1s; }
.airlock.locked .al-bolt { transform: none; opacity: 1; }
.al-bolt.b1 { top: 22%; } .al-bolt.b2 { top: 34%; } .al-bolt.b3 { top: 66%; } .al-bolt.b4 { top: 78%; }
.al-bolt.b2, .al-bolt.b4 { transition-delay: .07s; }
.al-plate { position: absolute; left: 50%; bottom: 7%; z-index: 3; transform: translateX(-50%); min-width: min(440px, 86vw); padding: 12px 18px 14px; background: #0c1114; border: 3px solid #3a444a; box-shadow: 0 0 0 3px #0c1114, 0 0 32px rgba(0,0,0,.6); text-align: center; opacity: 0; transition: opacity .15s; }
.airlock.locked .al-plate { opacity: 1; }
.al-say { font: 700 22px/1.1 "Pixelify Sans", "Courier New", monospace; letter-spacing: .12em; color: #ffcf4a; text-transform: uppercase; }
.al-say.ok { color: #7dffb0; text-shadow: 0 0 12px rgba(125,255,176,.6); }
.al-sub { margin-top: 6px; font: 500 12px/1.2 "IBM Plex Mono", ui-monospace, Consolas, monospace; color: #93a3ab; }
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
.airlock.shake { animation: al-shake .3s steps(6) 1; }
@keyframes al-shake { 0% { transform: translate(0,0); } 20% { transform: translate(-7px,3px); } 40% { transform: translate(6px,-4px); } 60% { transform: translate(-4px,2px); } 80% { transform: translate(3px,-1px); } 100% { transform: translate(0,0); } }
.al-steam { position: absolute; left: 50%; bottom: -40px; z-index: 2; width: 0; height: 0; }
.al-steam i { position: absolute; width: 120px; height: 120px; margin: -60px; border-radius: 50%; background: radial-gradient(circle, rgba(235,242,245,.9) 0 30%, rgba(235,242,245,.35) 55%, rgba(235,242,245,0) 70%); opacity: 0; }
.airlock.venting .al-steam i { animation: al-puff 1.1s ease-out forwards; }
.al-steam i:nth-child(2) { animation-delay: .08s !important; } .al-steam i:nth-child(3) { animation-delay: .16s !important; } .al-steam i:nth-child(4) { animation-delay: .05s !important; }
@keyframes al-puff { 0% { opacity: .95; transform: translate(0,0) scale(.4); } 100% { opacity: 0; transform: translate(var(--dx), -260px) scale(2.4); } }
.al-skip { position: absolute; right: 16px; bottom: 12px; z-index: 4; font: 500 11px/1 "IBM Plex Mono", ui-monospace, Consolas, monospace; color: rgba(220,230,235,.7); }
.airlock.fade { transition: opacity .25s; }
.airlock.gone { opacity: 0; }
.al-layer { position: fixed; inset: 0; z-index: 9999; display: block; width: 100%; height: 100%; margin: 0; padding: 0; border: 0; background: #0b1114; }
html.al-in-lab, html.al-in-lab body { overflow: hidden; }
@media (prefers-reduced-motion: reduce) {
  .al-door, .airlock.opening .al-l, .airlock.opening .al-r, .al-bolt, .al-shade { transition: none; }
  .airlock.locked .al-beacon, .airlock.scanning .al-scan, .airlock.venting .al-steam i, .airlock.shake { animation: none; }
}`;
  function addStyle() {
    if (document.getElementById("airlock-style")) return;
    const s = document.createElement("style");
    s.id = "airlock-style"; s.textContent = CSS;
    document.head.appendChild(s);
  }
  // ---------------------------------------------------------------- the rooms
  // What the doors and their plate say, by room. The lab's is the default; a stage's comes from
  // stageLook(number, VPS name, colour), the same on the lot and inside the stage.
  const LAB_LOOK = { word: "LAB", ink: "", stripe: "", title: "The lab", scan: "Decontaminating",
    scanSub: "Hold still: the lab keeps the fleet's tools clean", granted: "Access granted", welcome: "Welcome to the lab",
    opening: "Opening the lab", sealing: "Sealing the lab", sealingSub: "Your changes are saved: the next jobs get them",
    cleared: "Exit cleared", from: "from-lab" };
  const lookOf = (o) => Object.assign({}, LAB_LOOK, (o && o.look) || {});
  function stageLook(no, name, color) {
    const n = String(no || "").slice(0, 4), v = String(name || "").replace(/[^a-z0-9-]/g, "").slice(0, 63);
    return { word: "STAGE " + n, ink: color || "", stripe: color || "", title: "Stage " + n, scan: "Checking your pass",
      scanSub: "Quiet on the set: stage " + n + " (" + v + ") is through these doors", granted: "Welcome to stage " + n,
      welcome: v + ": its videos, its disk and its memory", opening: "Opening stage " + n, sealing: "Closing stage " + n,
      sealingSub: "Its videos stay as you left them", cleared: "Exit cleared", from: "from-stage-" + v };
  }
  const esc = (t) => String(t).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  function door(side, look) {
    return '<div class="al-door al-' + side + '"><div class="al-band t"></div><div class="al-band b"></div><div class="al-stripe"></div>' +
      '<div class="al-emblem"></div><div class="al-word">' + esc(look.word) + "</div></div>";
  }
  function build(say, sub, host, look) {
    addStyle();
    look = look || LAB_LOOK;
    const el = document.createElement("div");
    el.className = "airlock";
    if (look.ink) el.style.setProperty("--al-ink", look.ink);
    if (look.stripe) el.style.setProperty("--al-stripe", look.stripe);
    el.setAttribute("role", "status");
    el.setAttribute("aria-live", "polite");
    el.innerHTML = '<div class="al-shade"></div>' + door("l", look) + door("r", look) +
      '<div class="al-bolt b1"></div><div class="al-bolt b2"></div><div class="al-bolt b3"></div><div class="al-bolt b4"></div>' +
      '<div class="al-beacon l"></div><div class="al-beacon r"></div><div class="al-scan"></div>' +
      '<div class="al-steam"><i style="--dx:-160px"></i><i style="--dx:150px"></i><i style="--dx:-60px"></i><i style="--dx:70px"></i></div>' +
      '<div class="al-plate"><p class="al-say"></p><p class="al-sub"></p><div class="al-bar">' + "<i></i>".repeat(14) + "</div></div>" +
      '<p class="al-skip">Press any key to skip</p>';
    text(el, say, sub);  // the emblem and the room's word sit across the seam: each door shows its half
    (host || fsHost()).appendChild(el);
    return el;
  }
  function text(el, say, sub, ok) {
    const s = el.querySelector(".al-say"), b = el.querySelector(".al-sub");
    s.textContent = say || ""; s.classList.toggle("ok", !!ok);
    b.textContent = sub || "";
  }
  function bar(el, k) {
    const cells = el.querySelectorAll(".al-bar i");
    cells.forEach((c, i) => c.classList.toggle("on", i < Math.round(k * cells.length)));
  }
  const reflow = (el) => void el.offsetWidth;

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
  };

  // ---------------------------------------------------------------- the sequences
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
  // In full screen only the full screen element shows, so the doors go into it. A whole page in
  // full screen (the lot's, the board's) takes them in its body, as out of it.
  const fsEl = () => document.fullscreenElement || document.webkitFullscreenElement || null;
  function fsHost() {
    const f = fsEl();
    return f && f !== document.documentElement && !/^(CANVAS|VIDEO|IMG|IFRAME)$/.test(f.tagName) ? f : document.body;
  }
  // Shut at once: where a skip or reduced motion leaves the doors.
  function shutNow(el, say, sub) {
    el.querySelectorAll(".al-dive").forEach((d) => d.remove());
    el.classList.remove("scanning", "shake");
    el.classList.add("shut", "locked", "dim");
    bar(el, 1);
    text(el, say, sub, true);
  }
  // A copy of the lot, pixels and all, blown up around the lab's door. d: { canvas, clip, x, y }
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
    return { dive, toMiddle: "translate(" + Math.round(c.left + c.width / 2 - d.x) + "px," + Math.round(c.top + c.height / 2 - d.y) + "px) " };
  }

  // Going in: the dive into the door, the doors, the scan. A skip cuts it short.
  async function closeIn(el, o, g, look) {
    if (o.x != null) { el.style.setProperty("--fx", o.x + "px"); el.style.setProperty("--fy", o.y + "px"); }
    // 1. Dive into the door, while the door comes to the middle of the view.
    let dive = null, toMiddle = "";
    if (o.canvas && o.clip && o.x != null) {
      try {
        ({ dive, toMiddle } = diveOf(o));
        dive.style.transition = "transform .8s cubic-bezier(.6,0,.95,.5), filter .8s";
        el.insertBefore(dive, el.firstChild);
      } catch (e) { dive = null; }
    }
    reflow(el);
    el.classList.add("dim");
    SFX.dive();
    if (dive) { dive.style.transform = toMiddle + "scale(9)"; dive.style.filter = "brightness(1.35) saturate(1.2)"; }
    await wait(dive ? 520 : 120);
    if (g.skipped) return;
    // 2. The blast doors roll in and slam.
    SFX.roll();
    el.classList.add("shut");
    await wait(420);
    if (g.skipped) return;
    SFX.slam();
    el.classList.add("shake");
    if (dive) dive.remove();
    await wait(160);
    el.classList.add("locked");
    SFX.bolts();
    await wait(260);
    if (g.skipped) return;
    // 3. The scan.
    el.classList.add("scanning");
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
  }
  // Going out: the doors seal. A skip cuts it short.
  async function sealIn(el, g, look, back) {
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
  }
  // The doors open on what is under them: kind "lab" (the lab powers up) or "lot" (the lot
  // zooms out of the lab's door, which opts.door() finds on the screen). A skip ends it at
  // once. It resolves true when it was skipped or cut to a fade.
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
      (async () => {
        await wait(opts.hold || 280);
        if (over) return;
        el.classList.remove("locked");
        SFX.bolts();
        await wait(260);
        if (over) return;
        el.classList.add("venting", "opening");
        SFX.vent(); SFX.open();
        reflow(el);
        el.classList.remove("shut", "dim");
        if (opts.opening) opts.opening();
        let dive = null;
        const d = kind === "lot" && opts.door ? opts.door() : null;
        if (d && d.canvas && d.clip) {
          try {
            const z = diveOf(d);
            dive = z.dive;
            dive.style.transform = z.toMiddle + "scale(7)";
            el.insertBefore(dive, el.firstChild);
            reflow(dive);
            dive.style.transition = "transform 1s cubic-bezier(.2,.6,.25,1)";
            dive.style.transform = "translate(0px,0px) scale(1)";
          } catch (e) { dive = null; }
        }
        await wait(dive ? 1020 : 820);
        if (over) return;
        if (kind !== "lot") SFX.power();
        finish(false);
      })();
    });
  }

  // ---------------------------------------------------------------- the lab in the same page
  // The page you are on keeps the lab in a frame named LAYER: lab.html knows it is in it by that
  // name, and the two talk with messages (ready, opening, opened, full, leave). A message moves no
  // page anywhere but the studio's own views.
  const LAYER = "fleet-lab";
  let layer = null;  // { frame, host, from, o, title, token, pushed }
  function embedded() { try { return window.parent !== window && window.name === LAYER; } catch (e) { return false; } }
  function toParent(msg) { try { window.parent.postMessage(msg, "*"); } catch (e) { /* no page around */ } }
  function tell(frame, what, more) { try { frame.contentWindow.postMessage(Object.assign({ fleetLab: what }, more || {}), "*"); } catch (e) { /* the lab is gone */ } }
  // The lab's frame, under the shut doors: it resolves once the lab has drawn itself, or with null
  // where no frame opens here (a page that may not be framed, or a frame that stays silent).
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
  // Back closes the lab, as it did when the lab was a page of its own.
  function pushLab() {
    try { history.pushState({ fleetLab: layer.token }, ""); layer.pushed = true; } catch (e) { /* Back leaves the page */ }
  }
  function popLab(L) {
    try { if (L.pushed && history.state && history.state.fleetLab === L.token) history.back(); } catch (e) { /* it stays */ }
  }

  // Full screen, for the lab in its frame: the page around goes full screen, all of it, and the
  // lab fills it. o.isFull() and o.toggleFull() are the page's own (the lot's); without them, the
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

  // Into the lab. o: { href, from ("lot" or "board": the lab opens over this page; without it, the
  // lab opens as a page of its own), host (where the doors and the lab go; by default the full
  // screen element or the body), canvas, clip, x, y (the lab's door on the screen), door() (the
  // same, for the way out), opened(), closed() (the page under the lab rests and wakes),
  // isFull(), toggleFull() (the page's full screen, see above) }
  async function enter(o) {
    o = o || {};
    const page = o.href || "lab.html";
    if (running || layer) return;
    running = "enter";
    const host = o.host || fsHost(), look = lookOf(o);
    const el = build(look.scan, look.scanSub, host, look);
    let skipNow = () => {};
    const g = guard(el, () => skipNow());
    if (reduced) { shutNow(el, look.granted, look.opening); await wait(250); }
    else { await closeIn(el, o, g, look); shutNow(el, look.granted, look.opening); }
    const got = o.from ? await openLayer(page, host, el, look.title) : null;
    if (!got) { g.stop(); go(page + "#enter"); return; }  // no frame here: the room opens as a page of its own
    layer = { frame: got.frame, host, from: o.from, o, look, title: document.title, token: Date.now() + ":" + Math.random(), pushed: false };
    document.documentElement.classList.add("al-in-lab");
    fullChanged();  // the lab lays itself out for full screen, or not, behind the shut doors
    if (got.title) document.title = got.title;
    if (o.opened) o.opened();
    const skipped = await openDoors(el, g, (fn) => { skipNow = fn; }, "lab", { hold: 200, opening: () => tell(got.frame, "opening") });
    tell(got.frame, "opened", { skipped });
    running = null;
    pushLab();
    try { got.frame.focus(); } catch (e) { /* the lab takes the next click */ }
  }

  // Out of the lab's frame: the doors seal over the lab, the frame goes, and the doors open on the
  // page under it. To the other view, its page loads behind the shut doors.
  async function closeLayer(to, boardHref, fromHistory) {
    if (!layer || running) return;
    running = "leave";
    const L = layer, look = L.look || LAB_LOOK;
    const el = build(look.sealing, look.sealingSub, L.host, look);
    let skipNow = () => {};
    const g = guard(el, () => skipNow());
    const back = to === "board" ? "Back to the board" : "Back to the lot";
    if (reduced) { shutNow(el, look.cleared, back); await wait(250); }
    else { await sealIn(el, g, look, back); shutNow(el, look.cleared, back); }
    L.frame.remove();
    layer = null;
    document.documentElement.classList.remove("al-in-lab");
    document.title = L.title;
    if (to !== L.from) { g.stop(); go(to === "lot" ? "pixel.html#" + look.from : boardHref); return; }
    if (!fromHistory) popLab(L);
    if (L.o.closed) L.o.closed();
    await openDoors(el, g, (fn) => { skipNow = fn; }, "lot", { hold: 200, door: L.o.door });
    running = null;
  }
  window.addEventListener("message", (e) => {
    if (!layer || !e.data || e.source !== layer.frame.contentWindow) return;
    const what = e.data.fleetLab;
    if (what === "leave") closeLayer(e.data.to === "back" ? layer.from : e.data.to === "board" ? "board" : "lot",
      e.data.href === "studio.html" ? "studio.html" : "index.html", false);
    else if (what === "full" && !running) toggleFull(layer.o);  // the lab's Full screen button or F key
    else if (what === "ready" && !running) { fullChanged(); tell(layer.frame, "opened", { skipped: true }); }  // the lab loaded again in its frame
  });
  window.addEventListener("popstate", (e) => {
    if (layer && !running && !(e.state && e.state.fleetLab === layer.token)) closeLayer(layer.from, "", true);
  });

  // Out of the lab, back to the lot. In the lab's frame, the page around does it (closeLayer).
  async function leave(o) {
    o = o || {};
    if (embedded()) { toParent({ fleetLab: "leave", to: o.to === "board" || o.to === "back" ? o.to : "lot", href: String(o.href || "") }); return; }
    const look = lookOf(o), href = (o.href || "pixel.html") + "#" + look.from;
    if (running) return;
    running = "leave";
    const el = build(look.sealing, look.sealingSub, null, look);
    if (reduced) {
      shutNow(el, look.cleared, "Back to the lot");
      await wait(250);
      go(href);
      return;
    }
    const g = guard(el, () => go(href));
    await sealIn(el, g, look);
    if (g.skipped) return;
    g.stop();
    go(href);
  }

  // In the lab's frame: the page around waits for this before it opens its doors, and says when
  // they open and when it goes in or out of full screen. opts: { opening(), opened(skipped),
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

  // The second half, on a page of its own: the doors stand shut, then open.
  // kind "lab" or "stage": opened by lab.html#enter or stage.html?vps=vps2#enter. kind "lot":
  // opened by pixel.html#from-lab or #from-stage-vps2, where door() says where that room's door
  // is on the screen, for the lot to zoom out from it. opts.look: the room's look.
  function arrival() {
    const h = String(window.location.hash || "");
    const m = /(?:^#|&)(enter|from-lab|from-stage-[a-z0-9][a-z0-9-]{0,62})(?=&|$)/.exec(h);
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
    const el = build("", "", null, look);
    text(el, kind === "lot" ? look.cleared : look.granted, kind === "lot" ? "Opening the lot" : look.opening, true);
    bar(el, 1);
    el.classList.add("shut", "locked", "dim");
    let skipNow = () => {};
    const g = guard(el, () => skipNow());
    const skipped = await openDoors(el, g, (fn) => { skipNow = fn; }, kind, opts);
    running = null;
    if (opts.opened) opts.opened(skipped);
    return true;
  }

  // Back and forward keep pages in memory: a page that comes back must not stand behind shut doors.
  window.addEventListener("pageshow", (e) => {
    if (!e.persisted) return;
    document.querySelectorAll(".airlock").forEach((x) => x.remove());
    if (!layer) {
      document.querySelectorAll(".al-layer").forEach((x) => x.remove());
      document.documentElement.classList.remove("al-in-lab");
    }
    running = null;
  });

  // In the lab's frame, the Full screen button asks the page around (its answer comes as full(on)).
  function askFull() { if (!embedded()) return false; toParent({ fleetLab: "full" }); return true; }

  window.FleetAirlock = { enter, leave, arrive, arrival, ready, askFull, fullChanged, stageLook, sfx: SFX,
    get busy() { return !!running; }, get inLab() { return !!layer; }, get embedded() { return embedded(); } };
})();
