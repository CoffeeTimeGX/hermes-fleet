/* Hermes Fleet Studio: the people and the animals, and how they move, on the lot and in every room.
   One small figure with joints draws everyone: the hips rise and fall with each step, the feet stay
   where they are put down, the arms swing against the legs, and heads turn, blink and talk. There
   are two sizes of it: small on the lot (14 rows of pixels from the shoes to the hair) and tall in
   the rooms (20 rows).
   - look: what someone looks like: skin, hair, shirt, pants, hat, coat, shades, what they hold.
   - act: what they do: stand, walk, talk, write, type, sip, sweep, fix, film, wave, clap, sleep...
     An act is a few poses, so a small figure is drawn once for each pose and kept.
   - routine(): what someone does while nothing else is going on, a few seconds of each thing. It
     follows from the clock and the person alone, so nothing has to remember it.
   - walker(): someone in a room who goes where you send them, round the furniture, and gets on with
     the work there. Nobody sends them anywhere for a while: they pick the next thing themselves.
   The dog, the cat, the pigeons and the butterflies are drawn here too, and the few small things every
   view shares: the corners round what the pointer is on, the ring where you click, dust in the light.
   With reduced motion everyone stands still. It needs nothing else, and works from a plain file.
   Used by pixel.html, lab.html, stage.html, zeppelin.html, boxoffice.html and biplane.html. */
(function () {
  "use strict";
  const reduced = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const RAD = Math.PI / 180, TAU = Math.PI * 2, INK = "#1d1a18";
  function hash(s) { let h = 2166136261; s = String(s); for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; }
  const clamp = (v) => Math.max(0, Math.min(255, Math.round(v)));
  const shades = new Map();
  function shade(h, f) {  // lighter (f over 0) or darker, kept, as the same few are asked for all the time
    const key = h + f;
    if (shades.has(key)) return shades.get(key);
    const n = parseInt(h.slice(1), 16), c = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((v) => clamp(f >= 0 ? v + (255 - v) * f : v * (1 + f)));
    const out = "#" + ((1 << 24) | (c[0] << 16) | (c[1] << 8) | c[2]).toString(16).slice(1);
    shades.set(key, out);
    return out;
  }

  // ---------------------------------------------------------------- the figure
  // Measures in pixels: the legs above the shoes, the body, each half of an arm, half a step, how
  // thick an arm is, how high a foot is lifted, how much higher the seat of a chair is.
  const SMALL = { leg: 3, body: 4, arm: 1.5, stride: 2, thick: 1, lift: 1, seat: 2, face: 2 };
  const TALL = { leg: 5, body: 7, arm: 2.6, stride: 3, thick: 2, lift: 2, seat: 3, face: 3 };
  // A pose: up lifts the hips (or lowers them), breath lets the shoulders down, lean and nod move the head, turn looks
  // back over the shoulder, back shows them from behind, near and far are the arms (upper and lower half, in degrees:
  // 0 hangs, 90 points ahead, 180 is straight up), feet are where each foot stands and how high, both puts the far hand
  // in front too.
  const POSE = { up: 0, breath: 0, lean: 0, nod: 0, turn: false, back: false, blink: false, mouth: false, near: [0, 0], far: [0, 0], feet: null, sit: false, both: false, sees: false, tilt: 0, flap: 0 };
  function figure(f, B, o, pose) {  // f(x, y, w, h, colour) with x 0 in the middle and y 0 on the ground
    const p = Object.assign({}, POSE, pose), T = B === TALL, sit = p.sit;
    const sk = o.skin || "#e0ac84", sh = o.shirt || "#3b3f46", pa = o.pants || "#2f2f36", shD = shade(sh, -0.28), paD = shade(pa, -0.28), shoe = o.shoes || "#2a2522";
    const seat = sit ? B.seat : 0, body = sit && !T ? B.body - 1 : B.body;
    const hip = sit ? -3 - seat - (T ? 1 : 0) : -(B.leg + 1) - p.up, top = hip - body + p.breath, lean = p.lean, hand = o.gloves || sk;
    // the arms: from the shoulder to the elbow to the hand
    const arm = (sx, a, col, front) => {
      const e = [sx + lean + B.arm * Math.sin(a[0] * RAD), top + B.arm * Math.cos(a[0] * RAD)], h = [e[0] + B.arm * Math.sin(a[1] * RAD), e[1] + B.arm * Math.cos(a[1] * RAD)];
      const n = Math.max(2, Math.ceil(B.arm * 2)), at = (k) => (k <= 0.5 ? [sx + lean + (e[0] - sx - lean) * k * 2, top + (e[1] - top) * k * 2] : [e[0] + (h[0] - e[0]) * (k * 2 - 1), e[1] + (h[1] - e[1]) * (k * 2 - 1)]);
      for (let i = 0; i < n; i++) { const q = at(i / n); f(Math.round(q[0]), Math.round(q[1]), B.thick, B.thick, col); }
      const hx = Math.round(h[0]), hy = Math.round(h[1]);
      f(hx, hy, B.thick, T ? 1 : 1, hand); if (T && Math.abs(Math.cos(a[1] * RAD)) < 0.75) f(hx, hy, B.thick, B.thick, hand);
      return [hx, hy, front];
    };
    const sN = 3, sF = T ? -4 : -3;
    arm(sF, p.far, shD);
    // the legs
    if (sit) {
      const y = hip, s = T ? 1 : 0, tap = p.feet ? p.feet[0][1] : 0;
      f(-2, y, 6 + s, 2 + s, pa); f(-2, y, 6 + s, 1, paD);
      f(2 + s, y + 2 + s, 2, -y - 3 - s + 1 - seat + (T ? 3 : 2) - 1, paD);
      f(2 + s, y + 2 + s, 2, Math.max(1, -(y + 2 + s)), paD); f(2 + s, -tap, 3, 1, shoe);
    } else {
      const ft = p.feet || [[1, 0], [-2, 0]], stand = !p.feet;
      const leg = (hx, foot, col, near) => {
        const y0 = hip + 1, y1 = -1 - foot[1], n = Math.max(1, y1 - y0 + 1), bend = foot[1] > 0 ? 1 : 0;
        for (let i = 0; i < n; i++) { const k = n < 2 ? 1 : i / (n - 1); f(Math.round(hx + (foot[0] - hx) * k + Math.sin(k * Math.PI) * bend), y0 + i, 2, 1, col); }
        f(Math.round(foot[0]), -foot[1], near || foot[0] > 0 ? 3 : 2, 1, shoe);
      };
      leg(stand ? -2 : -1, ft[1], paD, false);
      leg(stand ? 1 : 0, ft[0], pa, true);
      f(-2, hip, 5, 1, pa);
    }
    if (p.back) { const h = arm(sN, p.near, shD); held(f, B, o, p, h, top); }  // from behind, both arms are on the far side of the body
    // the body, and what is worn on it
    f(-2 + lean, top, 5, hip - top, sh); f(-2 + lean, top, 1, hip - top, shD);
    if (o.vest) { f(-2 + lean, top + 1, 5, 1, o.vest); f(lean, top, 1, hip - top, o.vest); }
    if (o.coat) {  // a long coat, open at the front, its hem swinging with each step
      const low = sit ? 1 : T ? 3 : 1, cD = shade(sh, -0.16);
      f(-2 + lean, hip, 5, low, sh); f(-2 + lean, hip, 1, low, shD); if (T && !sit) f(-3 - p.flap, hip + 1, 1, low - 1, shD);
      if (p.back) f(lean, hip - 1, 1, low + 1, cD); else f(lean, top + 1, 1, hip - top + low - 1, cD);
    }
    if (o.tie && !p.back) { f(lean, top, 2, 1, "#f2f2f2"); f(lean + 1, top + 1, 1, T ? 4 : 2, o.tie); }
    if (o.buttons && !p.back) for (let y = top + 1; y < hip; y += 2) f(lean, y, 1, 1, o.buttons);
    if (o.belt) f(-2, hip, 5, 1, o.belt);
    if (o.trim) f(-2 + lean, top, 5, 1, o.trim);
    if (o.scarf) { f(-2 + lean, top, 5, 1, o.scarf); f(-3 - (p.flap ? 1 : 0), top + 1, 1, 2, o.scarf); }
    headOf(f, B, o, p, lean, top - 1 + p.nod);
    if (p.back) return;
    const h = arm(sN, p.near, sh);
    if (p.both) f(h[0] - 1, h[1] + (T ? 1 : 0), B.thick, 1, hand);
    held(f, B, o, p, h, top);
  }
  function headOf(f0, B, o, p, x0, chin) {
    const f = p.turn ? (x, y, w, h, c) => f0(x0 - x - w + 1, y, w, h, c) : (x, y, w, h, c) => f0(x0 + x, y, w, h, c);
    const T = B === TALL, sk = o.skin || "#e0ac84", hr = o.hair || "#2b1d14", brow = chin - B.face, hy = brow - 2, eye = T ? brow + 1 : brow;
    f(-1, chin, 3, 1, sk); f(T ? -2 : -1, brow, T ? 5 : 4, B.face, sk);
    if (o.style === "bald") { f(-1, hy, 3, 1, sk); f(-2, hy + 1, 5, 1, sk); f(-2, brow, 1, 2, hr); }
    else { f(-1, hy, T ? 4 : 3, 1, hr); f(-2, hy + 1, 5, 1, hr); f(-2, brow, 1, 2, hr); }
    if (o.style === "long") { f(T ? -3 : -2, brow, 1, T ? 6 : 5, hr); f(T ? -2 : -1, chin, 1, 2, hr); }
    if (o.style === "bun") f(p.back ? -1 : -3, hy - (p.back ? 1 : 0), 2 + (p.back ? 1 : 0), 2, hr);
    if (p.back) {  // the back of the head: hair down to the neck, or past it
      if (o.style === "bald") f(-2, eye, T ? 5 : 4, 1, hr); else f(-2, brow, T ? 5 : 4, o.style === "long" ? B.face + 2 : B.face - 1, hr);
      if (o.shades || o.goggles) f(-2, eye, T ? 5 : 4, 1, "#17171b");
    } else {
      if (o.beard) { f(0, chin - (T ? 1 : 0), 3, T ? 2 : 1, hr); }
      const lid = shade(sk, -0.25);
      if (T) { f(0, eye, 1, 1, p.blink ? lid : INK); f(2, eye, 1, 1, p.blink ? lid : INK); } else f(1, eye, 1, 1, p.blink ? lid : INK);
      if (p.mouth) f(1, T ? chin - 1 : chin, T ? 2 : 1, 1, "#7a3b2a");
    }
    const hc = o.hatC || "#2f4a7a", hD = shade(hc, -0.3);
    if (p.back) {  // a hat from behind has no peak and no badge
      if (o.hat === "cap" || o.hat === "guard" || o.hat === "captain" || o.hat === "beret") { f(-1, hy - 1, 3, 1, hc); f(-2, hy, 5, 2, hc); if (o.hat === "captain") f(-3, hy - 1, 7, 1, hc); return; }
      if (o.hat === "headset") { f(-2, hy, 5, 1, "#222222"); f(-2, hy + 2, 1, 2, "#222222"); f(2, hy + 2, 1, 2, "#222222"); return; }
      if (o.hat === "hood") { f(-2, hy, 5, B.face + 2, hc); return; }
    }
    switch (o.hat) {
      case "cap": f(-1, hy - 1, 3, 1, hc); f(-2, hy, 5, 2, hc); f(2, hy + 1, 2, 1, hD); break;
      case "hard": f(-1, hy - 1, 3, 1, hc); f(-2, hy, 5, 2, hc); f(-3, hy + 1, 7, 1, shade(hc, -0.2)); break;
      case "beret": f(-2, hy - 1, 4, 1, hc); f(-2, hy, 6, 1, hc); break;
      case "guard": f(-2, hy - 1, 5, 2, hc); f(0, hy - 1, 1, 1, "#e3b54b"); f(1, hy + 1, 3, 1, "#151515"); break;
      case "headset": f(-2, hy, 5, 1, "#222222"); f(-2, hy + 2, 1, 2, "#222222"); f(2, chin, 2, 1, "#222222"); break;
      case "hood": f(-2, hy, 5, 1, hc); f(-2, hy + 1, 2, 4, hc); f(2, hy + 1, 1, 2, hc); break;
      case "captain": f(-2, hy - 2, 5, 1, hc); f(-3, hy - 1, 7, 2, hc); f(1, hy - 1, 1, 1, "#e3b54b"); f(0, hy + 1, 4, 1, "#151515"); break;
      case "pillbox": f(-2, hy - 2, 5, 3, hc); f(-2, hy, 5, 1, "#e3b54b"); break;
      case "chef": f(-3, hy - 4, 7, 2, "#ffffff"); f(-2, hy - 2, 5, 3, "#f1f1ee"); f(-2, hy, 5, 1, "#d8d8d2"); break;
      case "pirate": f(-3, hy, 7, 1, "#1c1c1f"); f(-2, hy - 1, 5, 1, "#1c1c1f"); f(-1, hy - 2, 3, 1, "#1c1c1f"); f(0, hy - 1, 1, 1, "#ffffff"); break;
      case "crown": f(-2, hy, 5, 1, "#e3b54b"); for (const x of [-2, 0, 2]) f(x, hy - 1, 1, 1, "#ffe08a"); break;
      case "wizard": f(-3, hy + 1, 8, 1, hD); f(-2, hy, 5, 1, hc); f(-2, hy - 1, 4, 1, hc); f(-1, hy - 2, 2, 1, hc); f(-1, hy - 3, 1, 1, hc); f(0, hy - 1, 1, 1, "#ffe08a"); break;
      case "cowboy": f(-4, hy + 1, 9, 1, hc); f(-1, hy - 1, 4, 2, hc); f(-1, hy, 4, 1, hD); break;
      case "santa": f(-2, hy + 1, 5, 1, "#ffffff"); f(-2, hy, 5, 1, "#d63a2f"); f(-3, hy - 1, 4, 1, "#d63a2f"); f(-4, hy, 1, 1, "#ffffff"); break;
      case "astro": f(-3, hy, 7, 6, "#eef2f5"); f(-2, hy - 1, 5, 1, "#eef2f5"); if (!p.back) { f(-1, hy + 2, 4, 3, "#2a3550"); f(0, hy + 2, 2, 1, "#8fb7e8"); } return;
      case "helmet": f(-2, hy - 1, 5, 1, "#c6ccd2"); f(-3, hy, 7, 5, "#aab2ba"); if (!p.back) f(0, hy + 2, 4, 1, "#1b1d22"); f(-1, hy - 3, 1, 2, "#c0392b"); f(-2, hy - 2, 1, 1, "#c0392b"); return;
      default:
    }
    if (p.back) return;
    if (p.sees) f(1, eye - (T ? 1 : 0), 3, T ? 2 : 1, "#1e1e22");
    else if (o.shades) {  // sunglasses, as everyone in the videos wears them
      if (T) { f(-2, eye - 1, 5, 1, "#0d0d10"); f(-1, eye, 2, 1, "#0d0d10"); f(2, eye, 1, 1, "#0d0d10"); if (p.glint) f(-1, eye - 1, 1, 1, "#ffffff"); }
      else { f(0, eye, 3, 1, "#0d0d10"); if (p.glint) f(1, eye, 1, 1, "#ffffff"); }
    } else if (o.goggles) { f(-2, eye, 1, 1, "#2b3338"); f(T ? -1 : 0, eye, T ? 4 : 3, 1, o.goggles); if (p.glint) f(0, eye, 1, 1, "#ffffff"); }
  }
  function held(f, B, o, p, h, top) {  // what they hold, in the near hand
    const T = B === TALL, x = h[0], y = h[1], w = T ? 1 : 0;
    switch (p.prop === undefined ? o.prop : p.prop) {
      case "clipboard": f(x, y - 1, 2 + w, 3 + w, "#c79a5e"); f(x, y, 2 + w, 1 + w, "#f2efe6"); break;
      case "script": f(x, y - 1, 2 + w, 3 + w, "#f4f1e8"); f(x, y, 1 + w, 1, "#9a948a"); break;
      case "megaphone": f(x, y - 1, 1, 1 + w, "#ece6d6"); f(x + 1, y - 2, 1 + w, 3 + w, "#ece6d6"); f(x + 2 + w, y - 2, 1, 3 + w, "#d6402f"); break;
      case "flashlight": f(x + 1, y - 1, 1, 2, "#3a3a3a"); f(x + 1, y - 1, 1, 1, "#fff3b0"); break;
      case "wrench": f(x + 1, y - 2 + (p.tilt ? 1 : 0), 1, 3, "#9aa3a8"); f(x + (p.tilt ? 2 : 0), y - 3 + (p.tilt ? 1 : 0), 1, 1, "#c6ccd0"); break;
      case "hammer": if (p.tilt) { f(x + 1, y, 2, 1, "#8b5a33"); f(x + 3, y - 1, 1, 3, "#6d757b"); } else { f(x, y - 3, 1, 3, "#8b5a33"); f(x - 1, y - 4, 3, 1, "#6d757b"); } break;
      case "can": f(x, y - 1, 2 + w, 2 + w, "#5b5f63"); f(x, y - 1, 2 + w, 1, "#8d9296"); break;
      case "coffee": f(x + 1, y - 1, 1 + w, 2, "#f4f1e8"); f(x + 1, y - 2, 1 + w, 1, "#6b4a32"); break;
      case "phone": f(x, y - 1, 1, 2, "#15171a"); break;
      case "popcorn": f(x, y - 1, 2 + w, 3, "#f3ead2"); f(x, y - 1, 1, 3, "#d6402f"); f(x, y - 2, 2 + w, 1, "#fff6d8"); break;
      case "book": f(x, y - 1, 3 + w, 2 + w, p.tilt ? "#f4f1e8" : "#8b3b3b"); if (p.tilt) f(x + 1, y - 1, 1, 2 + w, "#b9b2a2"); break;
      case "tablet": f(x, y - 2, 2 + w, 3 + w, "#1f2a33"); f(x, y - 1, 2 + w, 1 + w, "#7fe0ff"); break;
      case "camera": f(x, y - 2, 4 + w, 3 + w, "#22252b"); f(x + 4 + w, y - 1, 2, 1 + w, "#3a3f48"); f(x + 5 + w, y - 1, 1, 1, "#8fb7e8"); f(x + 1, y - 4 - w, 2, 2, "#3a3f48"); break;
      case "slate": f(x, y - 2, 4 + w, 3 + w, "#1c1c1f"); f(x + 1, y - 1, 2 + w, 1, "#f4f1e8"); if (p.tilt) { f(x, y - 4, 2, 1, "#f4f1e8"); f(x + 2, y - 5, 2, 1, "#1c1c1f"); } else f(x, y - 3, 4 + w, 1, "#f4f1e8"); break;
      case "pen": f(x + 1 + w, y - 2, 1, 2 + w, o.propC || "#c0392b"); break;
      case "flask": f(x + 1, y - 4 - w, 1, 2, "#dff6f8"); f(x, y - 2 - w, 3, 1, "#dff6f8"); f(x - w, y - 1 - w, 3 + 2 * w, 2 + w, o.propC || "#7dffb0"); break;
      case "ticket": f(x + 1, y - 1, 3, 2, "#f0c060"); f(x + 2, y - 1, 1, 1, "#b8862e"); break;
      case "brush": f(x + 1, y - 2, 1, 2, "#e3b54b"); f(x + 1, y - 3, 1, 1, "#e88aa0"); break;
      case "box": f(x - 1, y - 2, 4 + w, 4 + w, "#b98a55"); f(x - 1, y - 2, 4 + w, 1, "#d8ad74"); f(x + 1, y - 2, 1, 4 + w, "#8f6638"); break;
      case "balloon": f(x, y - 6, 1, 6, "#d9d4c8"); f(x - 1, y - 10, 3, 4, o.propC || "#e0533d"); f(x, y - 11, 1, 1, o.propC || "#e0533d"); f(x, y - 9, 1, 1, "#ffffff"); break;
      case "boom": f(x, top - 5, 1, 7, "#2b2b30"); f(x + 1, top - 6, 3, 1, "#2b2b30"); f(x + 4, top - 7, 3, 1, "#2b2b30"); f(x + 7, top - 7, 3, 2, "#6b7078"); break;
      case "broom": {  // held in both hands, the brush sweeping ahead of the feet
        const bx = 4 + (p.tilt || 0), y0 = top - 1;
        for (let i = 0; i < -y0; i++) f(Math.round(x + ((bx - x) * i) / -y0), y0 + i, 1, 1, "#8b5a33");
        f(bx - 1, -1, 3, 2, "#d8b45a"); break;
      }
      default:
    }
  }

  // ---------------------------------------------------------------- what they do
  // Each act: which of its poses it is at (at, from the time in ms), and the pose. A walk goes by the
  // way gone, one pose for each pixel, so that a foot on the ground stays where it is.
  const arms = (n, f, more) => Object.assign({ near: n, far: f }, more || {});
  const every = (ms, n) => (t) => Math.floor(t / ms) % n;
  function gait(i, n, B, run) {
    const k = i / n, s = B.stride, lift = B.lift, c = Math.cos(k * TAU);
    const foot = (q) => { q = ((q % 1) + 1) % 1; return q < 0.5 ? [Math.round(s - 4 * s * q), 0] : [Math.round(-s + 4 * s * (q - 0.5)), Math.round(lift * Math.sin((q - 0.5) * TAU))]; };
    const up = Math.abs(Math.sin(k * TAU)) > 0.8 ? 1 : 0;
    return { feet: [foot(k), foot(k + 0.5)], up, near: [-30 * c * (run ? 1.5 : 1), -30 * c + 22 + (run ? 50 : 0)], far: [30 * c, 30 * c + 18], flap: up, lean: run ? 1 : 0 };
  }
  const ACTS = {
    stand: { at: () => 0, pose: () => ({}) },
    walk: { pose: (i, B) => gait(i, 4 * B.stride, B) },
    run: { pose: (i, B) => gait(i, 4 * B.stride, B, true) },
    carry: { pose: (i, B) => Object.assign(gait(i, 4 * B.stride, B), arms([25, 100], [25, 100], { both: true })) },
    hold: { at: () => 0, pose: () => arms([25, 100], [20, 95], { both: true }) },
    talk: { at: (t) => [0, 1, 2, 1, 3, 0, 2][hash(Math.floor(t / 280)) % 7], talks: true, pose: (i) => arms([[20, 80], [45, 115], [70, 100], [30, 60]][i], [[0, 5], [-10, 20], [0, 10], [10, 40]][i]) },
    write: { at: (t) => (Math.floor(t / 900) % 4 === 3 ? 0 : 1 + Math.floor(t / 130) % 2), pose: (i) => arms([20, 95 + (i === 2 ? 14 : 0)], [15, 95], { both: true, nod: i ? 1 : 0 }) },
    point: { at: every(700, 2), talks: true, pose: (i) => arms([88, 88 + i * 8], [0, 10]) },
    wave: { at: (t) => [0, 1, 2, 1][Math.floor(t / 150) % 4], pose: (i) => arms([150, 160 + i * 22], [0, 6]) },
    sip: { at: (t, u) => (u < 260 ? 1 : u < 1300 ? 2 : u < 1560 ? 1 : 0), prop: "coffee", pose: (i) => arms([[25, 95], [35, 125], [40, 165]][i], [0, 5], { nod: 0, breath: 0 }) },
    phone: { at: every(900, 2), talks: true, prop: "phone", pose: (i) => arms([35, 172], [0, i ? 60 : 10]) },
    look: { at: (t) => Math.floor(t / 1900) % 3, sees: true, pose: (i) => arms([60, 150], [40, 140], { both: true, turn: i === 2, lean: i === 1 ? 1 : 0 }) },
    chalk: { at: (t) => (Math.floor(t / 2600) % 4 === 3 ? 0 : 1 + Math.floor(t / 150) % 4), focus: true, prop: "pen", pose: (i) => arms(i ? [100 + (i % 2) * 6, 112 + [0, 14, 4, 20][i - 1]] : [30, 70], [0, 14]) },
    press: { at: (t) => (Math.floor(t / 1700) % 5 === 4 ? 0 : [1, 2, 1, 0][Math.floor(t / 190) % 4]), focus: true, pose: (i) => arms([[24, 60], [52, 84], [40, 70]][i], [[14, 50], [36, 70], [52, 84]][i], { nod: i ? 1 : 0 }) },
    reach: { at: (t) => [0, 1, 2, 1][Math.floor(t / 420) % 4], pose: (i) => arms([138 + i * 10, 158 + i * 10], [0, 20], { up: i === 2 ? 1 : 0 }) },
    pull: { at: (t) => [0, 1, 2, 2, 1, 0, 0, 0][Math.floor(t / 260) % 8], pose: (i) => arms([[70, 100], [55, 80], [35, 60]][i], [[60, 95], [45, 75], [25, 55]][i], { both: true, lean: i === 2 ? -1 : 0 }) },
    peer: { at: (t) => Math.floor(t / 1500) % 3, pose: (i) => arms(i === 1 ? [40, 150] : [20, 40], [-35, 60], { lean: 1, nod: i === 2 ? 1 : 0 }) },
    slate: { at: (t, u) => (u % 1900 < 620 ? 1 : 0), prop: "slate", pose: (i) => arms([70, 105], [50, 100], { tilt: i, both: true }) },
    float: { at: every(430, 4), focus: true, pose: (i) => arms([[38, 20], [50, 34], [58, 48], [50, 34]][i], [[-38, -20], [-50, -34], [-58, -48], [-50, -34]][i], { feet: [[1, i === 1 || i === 2 ? 1 : 0], [-2, i > 1 ? 1 : 0]] }) },
    up: { at: every(420, 2), pose: (i) => arms([165, 175 + i * 10], [-160, 180 - i * 10]) },
    fix: { at: every(170, 2), pose: (i) => arms([130, 160 + i * 14], [-150, 175], { tilt: i, up: 0 }) },
    hammer: { at: (t) => (Math.floor(t / 1500) % 4 === 3 ? 0 : [0, 0, 1][Math.floor(t / 130) % 3]), prop: "hammer", pose: (i) => arms(i ? [40, 80] : [80, 150], [10, 60], { tilt: i, lean: i }) },
    sweep: { at: (t) => [0, 1, 2, 1][Math.floor(t / 210) % 4], prop: "broom", pose: (i) => arms([20 + i * 12, 60 + i * 10], [10, 70], { both: true, tilt: i - 1, lean: i === 2 ? 1 : 0 }) },
    film: { at: (t) => Math.floor(t / 1700) % 2, pose: (i) => arms([60, 100], [50, 95], { both: true, lean: 1, nod: i }) },
    clap: { at: every(150, 2), pose: (i) => arms(i ? [40, 120] : [60, 80], [40, 110], { both: !i }) },
    cheer: { at: every(170, 4), pose: (i) => arms([165, 170 + (i % 2) * 20], [-165, -170 - (i % 2) * 20], { up: i === 1 || i === 2 ? 2 : 0, feet: i === 1 || i === 2 ? [[1, 1], [-2, 1]] : null, mouth: true }) },
    dance: { at: every(230, 4), pose: (i) => arms(i % 2 ? [140, 170] : [40, 100], i % 2 ? [-20, 40] : [-140, -170], { up: i % 2, lean: i === 1 ? 1 : i === 3 ? -1 : 0, feet: i % 2 ? [[2, 0], [-2, 0]] : [[1, i ? 1 : 0], [-2, i ? 0 : 1]] }) },
    bow: { at: (t, u) => (u < 250 ? 1 : u < 1100 ? 2 : u < 1350 ? 1 : 0), pose: (i) => arms([10 + i * 30, 30 + i * 30], [0, 0], { lean: i, nod: i, breath: i === 2 ? 1 : 0 }) },
    chat: { at: (t) => [0, 1, 0, 2][hash(Math.floor(t / 420)) % 4], talks: true, pose: (i) => arms([[0, 5], [30, 90], [15, 60]][i], [0, 5]) },
    steer: { at: every(640, 4), focus: true, pose: (i) => arms([[76, 104], [90, 120], [76, 104], [60, 88]][i], [[60, 88], [46, 74], [60, 88], [76, 104]][i]) },
    salute: { at: () => 0, pose: () => arms([88, 196], [0, 0]) },
    hips: { at: () => 0, pose: () => arms([-35, 60], [35, -60]) },
    sit: { at: (t) => (Math.floor(t / 2300) % 3 === 0 ? Math.floor(t / 180) % 2 : 0), sit: true, pose: (i) => arms([15, 70], [10, 60], { feet: [[2, i], [0, 0]] }) },
    type: { at: every(120, 4), sit: true, focus: true, pose: (i) => arms([28, 92 + (i === 1 ? 14 : i === 3 ? -8 : 0)], [30, 90], { both: i % 2 === 0, nod: 0 }) },
    read: { at: (t) => (t % 3200 < 260 ? 1 : 0), sit: true, focus: true, prop: "book", pose: (i) => arms([22, 108], [22, 104], { both: true, tilt: 1, nod: i }) },
    scribble: { at: every(140, 3), sit: true, focus: true, prop: "script", pose: (i) => arms([20, 90 + i * 9], [20, 90], { both: true, nod: 1 }) },
    direct: { at: (t) => [0, 1, 2, 1][hash(Math.floor(t / 330)) % 4], sit: true, talks: true, pose: (i) => arms([[70, 120], [95, 110], [40, 130]][i], [10, 60]) },
    sleep: { at: every(1500, 2), sit: true, asleep: true, pose: (i) => arms([10, 60], [10, 55], { nod: 1, breath: i ? 1 : 0, blink: true }) },
    ride: { at: every(260, 2), sit: true, focus: true, pose: (i) => arms([35, 85], [35, 85], { both: true, breath: i }) },
  };

  // What someone does when nothing else is going on: a few seconds of each act in the list. "fix:wrench"
  // is an act with something in the hand.
  function routine(list, t, seed) {
    const still = reduced || !list || !list.length, len = 2400 + (seed % 9) * 260, tt = t + (seed % 7919), n = Math.floor(tt / len);
    const [act, prop] = ((still ? list && list[0] : list[hash(seed + ":" + n) % list.length]) || "stand").split(":");
    return Object.assign({ act, u: still ? 5000 : tt - n * len }, prop ? { prop } : {});
  }

  // ---------------------------------------------------------------- drawing someone
  const keys = new WeakMap(), sprites = new Map();
  const keyOf = (o) => { let k = keys.get(o); if (!k) { k = JSON.stringify(o); keys.set(o, k); } return k; };
  const SW = 25, SH = 27, SX = 11, SY = 23;  // room for a raised arm, a tall hat and a boom, on both sides
  function mk(w, h) { const c = document.createElement("canvas"); c.width = w; c.height = h; const g = c.getContext("2d"); g.imageSmoothingEnabled = false; return [c, g]; }
  // The pose of someone now, and the key it is kept under. a: { act, t, u, seed, dist, sit, mouth, prop }.
  function poseOf(B, a) {
    const name = ACTS[a.act] ? a.act : "stand", A = ACTS[name], t = reduced ? 0 : a.t || 0, seed = a.seed || 0, moves = name === "walk" || name === "run" || name === "carry";
    let i;
    if (moves) { const n = 4 * B.stride; i = reduced ? 0 : ((Math.round(a.dist != null ? a.dist : t / 90) % n) + n) % n; }
    else i = reduced ? 0 : A.at(t + (a.u == null ? seed % 1000 : 0), a.u == null ? 5000 : a.u);
    const pose = Object.assign({}, A.pose(i, B), { sit: a.sit == null ? !!A.sit : !!a.sit });
    if (A.sees) pose.sees = true;
    if (A.prop && pose.prop === undefined) pose.prop = A.prop;
    if (a.prop !== undefined) pose.prop = a.prop;
    if (a.back) pose.back = true;
    let key = name + i + (pose.prop || "") + (pose.sit ? "s" : "") + (a.back ? "B" : "");
    if (reduced && moves) { pose.feet = null; pose.up = 0; }
    if (!reduced) {
      if (!A.asleep && (t + seed * 3) % (2500 + (seed % 2700)) < 130) { pose.blink = true; key += "b"; }
      if (!moves && !a.back && !A.focus && !A.asleep && !A.sees && (t + seed * 7) % (6200 + (seed % 5200)) < 1100) { pose.turn = !pose.turn; key += "t"; }
      if (!moves && !A.asleep && !pose.up && (t + seed * 11) % (2500 + (seed % 700)) < 1050) { pose.breath = 1; key += "h"; }
      if ((A.talks || a.mouth) && hash(Math.floor((t + seed) / 120)) % 3) { pose.mouth = true; key += "m"; }
      if ((t + seed * 13) % 5200 < 130) { pose.glint = true; key += "g"; }
    }
    return [pose, key];
  }
  const inks = (g, x, y, d) => (dx, dy, w, h, c) => { if (w > 0 && h > 0) { g.fillStyle = c; g.fillRect(x + (d > 0 ? dx : 1 - dx - w), y + dy, w, h); } };
  function small(g, x, y, o, a) {  // someone on the lot, their shoes on row y
    const [pose, k] = poseOf(SMALL, a), key = keyOf(o) + k + (a.flip ? "<" : ">");
    let c = sprites.get(key);
    if (!c) {
      let sg;
      [c, sg] = mk(SW, SH);
      figure(inks(sg, a.flip ? SW - 1 - SX : SX, SY, a.flip ? -1 : 1), SMALL, o, pose);
      if (sprites.size > 4000) sprites.clear();
      sprites.set(key, c);
    }
    g.drawImage(c, x - (a.flip ? SW - 1 - SX : SX), y - SY);
  }
  function tall(g, x, y, o, a) {  // someone in a room, with their shadow
    const sh = g.globalAlpha;
    if (a.shadow !== false) { g.globalAlpha = 0.35 * sh; g.fillStyle = "#0b0c0e"; for (let dy = -2; dy <= 2; dy++) { const w = Math.round(5 * Math.sqrt(Math.max(0, 1 - (dy * dy) / 6))); g.fillRect(x - w, y + dy, 2 * w + 1, 1); } g.globalAlpha = sh; }
    figure(inks(g, x, y, a.flip ? -1 : 1), TALL, o, poseOf(TALL, a)[0]);
  }
  function portrait(g, x, y, o, a) { figure(inks(g, x, y, 1), SMALL, o, poseOf(SMALL, a || { act: "stand", t: 0 })[0]); }

  // ---------------------------------------------------------------- walking about in a room
  // The way round the furniture, in a room of w x d tiles. blocks: the floor each piece stands on,
  // [x0, y0, x1, y1]. The room is cut in half tiles; the ways spread out from where someone goes until
  // they reach where they are, and a step in between is left out wherever the next is in plain sight.
  function paths(w, d, blocks) {
    const W = w * 2, D = d * 2, shut = new Uint8Array(W * D), mid = (i) => [((i % W) + 0.5) / 2, (Math.floor(i / W) + 0.5) / 2];
    for (let i = 0; i < W * D; i++) {
      const [x, y] = mid(i);
      if (x < 0.9 || y < 0.9 || x > w - 0.4 || y > d - 0.4 || blocks.some((b) => x > b[0] - 0.35 && x < b[2] + 0.35 && y > b[1] - 0.35 && y < b[3] + 0.35)) shut[i] = 1;
    }
    const nearest = (p) => {  // the open half tile nearest to a point
      let best = 0, least = Infinity;
      for (let i = 0; i < W * D; i++) if (!shut[i]) { const m = mid(i), k = (m[0] - p[0]) ** 2 + (m[1] - p[1]) ** 2; if (k < least) { least = k; best = i; } }
      return best;
    };
    const sight = (a, b) => {
      const n = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) * 5);
      for (let k = 1; k < n; k++) if (shut[Math.floor((a[1] + ((b[1] - a[1]) * k) / n) * 2) * W + Math.floor((a[0] + ((b[0] - a[0]) * k) / n) * 2)]) return false;
      return true;
    };
    return (from, to) => {
      const a = nearest(from), b = nearest(to), next = new Int32Array(W * D).fill(-1), q = [b];
      next[b] = b;
      for (let h = 0; h < q.length && next[a] < 0; h++) {
        const i = q[h], x = i % W, y = (i - x) / W;
        for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [-1, 1], [1, -1], [-1, -1]]) {
          const nx = x + dx, ny = y + dy, j = ny * W + nx;
          if (nx < 0 || ny < 0 || nx >= W || ny >= D || shut[j] || next[j] >= 0 || (dx && dy && (shut[y * W + nx] || shut[j - dx]))) continue;
          next[j] = i; q.push(j);
        }
      }
      if (next[a] < 0) return [to];
      const all = [from], way = [];
      for (let i = a; ; i = next[i]) { all.push(mid(i)); if (i === b) break; }
      all.push(to);
      for (let k = 0; k < all.length - 1;) { let j = all.length - 1; while (j > k + 1 && !sight(all[k], all[j])) j--; way.push(all[j]); k = j; }
      return way;
    };
  }
  // Someone who goes where you send them, and goes about their work there: what they do on the way
  // follows from how far they walked, and what they do at a station from its list of acts. A spot is
  // [x, y, the way they face there]: "-x" and "-y" are the back walls, so you see them from behind.
  const FACE = { "-x": [true, true], "-y": [false, true], "+x": [false, false], "+y": [true, false] };  // flipped? from behind?
  function walker(o) {
    const w = Object.assign({ gx: 0, gy: 0, to: null, way: [], flip: false, back: false, dist: 0, gone: 0, idle: 0, stay: 9000, stops: 0,
      speed: 2.9, seed: 7, acts: ["stand"], at: null, room: null, tour: null, pause: [6000, 8000] }, o);
    w.go = (spot, acts, stay) => {  // stay: how long before they go somewhere else by themselves
      if (!spot) return;
      w.to = spot; w.next = acts || null; w.stay = stay || 9000; w.gone = 0;
      w.way = w.room && !reduced ? w.room([w.gx, w.gy], spot) : [spot];
    };
    w.move = (dt) => {
      if (!w.to) {
        w.idle += dt;
        if (w.tour && !reduced && w.idle > w.stay) {  // tour(): where they may go by themselves, [spot, acts] each
          const list = w.tour(), h = hash(w.seed + ":" + (w.stops += 1)), s = list[h % list.length];
          if (s) w.go(s[0], s[1], w.pause[0] + (h % w.pause[1])); else w.idle = 0;
        }
        return;
      }
      w.gone += dt;
      const p = w.way[0], last = w.way.length < 2, dx = p[0] - w.gx, dy = p[1] - w.gy, d = Math.hypot(dx, dy);
      const v = (w.speed * Math.min(1, 0.3 + w.gone / 420, last ? 0.4 + d : 1) * dt) / 1000;  // they get going, and slow down as they arrive
      if (d <= v || reduced) {
        w.gx = p[0]; w.gy = p[1]; w.way.shift();
        if (!w.way.length) { const f = FACE[w.to[2]]; if (f) w.flip = f[0]; w.back = !!(f && f[1]); w.to = null; w.at = w.next || w.at; w.idle = 0; }
        return;
      }
      const mx = (dx / d) * v, my = (dy / d) * v;
      w.gx += mx; w.gy += my; w.dist += Math.hypot((mx - my) * 8, (mx + my) * 4);
      if (Math.abs(dx - dy) > 0.05) w.flip = dx - dy < 0;
      w.back = dx + dy < -0.05;
    };
    w.act = (t) => (w.to ? { act: w.walks || "walk", dist: w.dist, prop: w.prop } : routine(w.at || w.acts, t, w.seed));
    w.draw = (g, P, t, o2, more) => {
      const p = P(w.gx, w.gy, 0);
      tall(g, p[0], p[1], o2 || w.look, Object.assign({ t, seed: w.seed, flip: w.flip, back: w.back }, w.act(t), more || {}));
      return p;
    };
    return w;
  }

  // ---------------------------------------------------------------- the animals
  const rows = (g, x, y, art, pal, flip) => {  // a drawing in letters, its last row on row y
    const h = art.length;
    for (let r = 0; r < h; r++) for (let c = 0; c < art[r].length; c++) {
      const col = pal[art[r][c]];
      if (col) { g.fillStyle = col; g.fillRect(x + (flip ? art[r].length - 1 - c : c) - (art[r].length >> 1), y - h + 1 + r, 1, 1); }
    }
  };
  // A dog in sunglasses: o { coat, dark, collar }, dist in pixels; it wags its tail, and sits when it stops.
  const DOG = {
    walk: [["......dd..", "......bggg", "t..cbbbbn.", ".bbbbbb...", ".bbbbbb...", ".b.b.b.b.."], ["......dd..", "t.....bggg", ".t.cbbbbn.", ".bbbbbb...", ".bbbbbb...", "..bb..bb.."]],
    sit: [["....dd..", "....bggg", "...cbbbn", "..bbbb..", ".bbbbb..", "tbbb.b.."], ["....dd..", "....bggg", "...cbbbn", "..bbbb..", "tbbbbb..", ".bbb.b.."]],
  };
  function dog(g, x, y, t, o) {
    const pal = { b: o.coat || "#c8935a", d: o.dark || "#7a5230", t: o.coat || "#c8935a", g: "#0d0d10", n: "#1d1a18", c: o.collar || "#d6402f" };
    const k = reduced ? 0 : o.sit ? Math.floor(t / 170) % 2 : Math.floor((o.dist || t / 90) / 2) % 2;
    rows(g, x, y, (o.sit ? DOG.sit : DOG.walk)[k], pal, o.flip);
  }
  const CAT = {
    sit: [[".b.b....", ".bbb....", ".gbg....", ".bbb....", ".bbbb..t", ".bbbbb.t", ".b.bbbt."], [".b.b....", ".bbb....", ".gbg....", ".bbb..t.", ".bbbb..t", ".bbbbb.t", ".b.bbbt."]],
    nap: [["........", ".b......", "bbbbbbb.", "bbbbbbbt", ".bbbbtt."], ["........", ".b.bbb..", "bbbbbbb.", "bbbbbbbt", ".bbbbtt."]],
    walk: [["........t.", ".b.b....t.", ".gbg...t..", ".bbbbbbb..", "..bbbbbb..", "..b.b.b.b."], [".......t..", ".b.b....t.", ".gbg...t..", ".bbbbbbb..", "..bbbbbb..", "...bb.bb.."]],
  };
  function cat(g, x, y, t, o) {
    const act = o.act || "sit", b = o.coat || "#4a4f57", blink = act === "nap" || (!reduced && t % 4100 < 160);
    const pal = { b, t: b, g: o.shades ? "#0d0d10" : blink ? shade(b, -0.3) : "#ffd84a" };
    rows(g, x, y, CAT[act][reduced ? 0 : act === "nap" ? Math.floor(t / 1400) % 2 : act === "walk" ? Math.floor((o.dist || t / 90) / 2) % 2 : Math.floor(t / 1700) % 3 === 0 ? Math.floor(t / 210) % 2 : 0], pal, o.flip);
  }
  const PIGEON = { stand: ["..h", "bbh", "bb.", ".f."], peck: ["...", "bb.", "bbh", ".fh"], fly: [["w...w", ".wbh.", "..b.."], [".....", "wwbhw", "..b.."]] };
  function pigeon(g, x, y, t, o) {
    const pal = { b: o.coat || "#8a92a0", h: "#5c6472", w: "#b9c0ca", f: "#c9745a" };
    if (o.fly) rows(g, x, y, PIGEON.fly[reduced ? 0 : Math.floor((t + (o.seed || 0)) / 90) % 2], pal, o.flip);
    else rows(g, x, y, !reduced && hash(Math.floor((t + (o.seed || 0)) / 260) + ":" + o.seed) % 3 === 0 ? PIGEON.peck : PIGEON.stand, pal, o.flip);
  }
  function butterfly(g, x, y, t, col) {  // two wings that open and close
    const o = reduced || Math.floor(t / 110) % 2;
    g.fillStyle = col; g.fillRect(x - (o ? 1 : 0), y, 1, 1); g.fillRect(x + (o ? 1 : 0), y, 1, 1); if (o) g.fillRect(x - 1, y - 1, 1, 1), g.fillRect(x + 1, y - 1, 1, 1);
    g.fillStyle = "#2b2522"; g.fillRect(x, y, o ? 1 : 0, 1);
  }

  // ---------------------------------------------------------------- the small things every view shares
  const dot = (g, x, y, w, h, col) => { g.fillStyle = col; g.fillRect(Math.round(x), Math.round(y), w, h); };
  const smooth = (k) => { k = Math.max(0, Math.min(1, k)); return k * k * (3 - 2 * k); };
  // Claude Code's tools as icons, 7 x 7: on the lab's pegboard, and over whoever uses one on a stage.
  const ICONS = {
    Bash: ["#######", "#.....#", "#.#...#", "#..#..#", "#.#.###", "#.....#", "#######"],
    Read: [".###...", "#...#..", "#...#..", "#...#..", ".####..", "....##.", ".....##"],
    Edit: [".....##", "....###", "...###.", "..###..", ".###...", "##.....", "#......"],
    Write: ["#####..", "#...##.", "#.##..#", "#.....#", "#.###.#", "#.....#", "#######"],
    WebSearch: ["..###..", ".#.#.#.", "#..#..#", "#######", "#..#..#", ".#.#.#.", "..###.."],
    WebFetch: ["...#...", "...#...", ".#.#.#.", "..###..", "...#...", "#.....#", "#######"],
    Agent: ["...#...", ".#####.", "#.....#", "#.#.#.#", "#.....#", ".#####.", ".#...#."],
    Skill: [".#####.", "##...##", "##.#.##", "##...##", "##.#.##", "##...##", ".#####."],
    Monitor: [".......", "..###..", ".#...#.", "#..#..#", ".#...#.", "..###..", "......."],
    Workflow: ["..#.#..", ".#####.", "##...##", ".#.#.#.", "##...##", ".#####.", "..#.#.."],
    NotebookEdit: ["######.", "#....##", "#.##.#.", "#....##", "#.##.#.", "#....##", "######."],
    tag: ["...###.", "..#...#", ".#..#.#", "#.....#", "#....#.", ".#..#..", "..##..."],
  };
  function icon(g, rows, x, y, col) { for (let r = 0; r < rows.length; r++) for (let c = 0; c < rows[r].length; c++) if (rows[r][c] === "#") dot(g, x + c, y + r, 1, 1, col); }
  // A bubble over someone's head, its tip at x, y: a tool's icon, or three dots when they talk.
  function bubble(g, x, y, t, tool, col) {
    const up = reduced ? 0 : Math.round(Math.sin(t / 420) * 0.8), x0 = Math.round(x) - 5, y0 = Math.round(y) - 14 + up;
    dot(g, x0 + 1, y0, 11, 11, "#f7f4ea"); dot(g, x0, y0 + 1, 13, 9, "#f7f4ea"); dot(g, x0 + 4, y0 + 11, 3, 1, "#f7f4ea"); dot(g, x0 + 5, y0 + 12, 1, 1, "#f7f4ea");
    if (tool) icon(g, ICONS[tool] || ICONS.tag, x0 + 3, y0 + 2, col || "#2b2f38");
    else for (let i = 0; i < 3; i++) dot(g, x0 + 3 + i * 3, y0 + 5 - (!reduced && Math.floor(t / 180) % 5 === i ? 1 : 0), 2, 2, col || "#2b2f38");
  }
  // Round whatever the pointer is on, four corners that close in (k from 0 to 1).
  function corners(g, r, k, col) {
    const o = Math.round((1 - k) * 5) + 1, x0 = Math.round(r.x) - o, y0 = Math.round(r.y) - o, x1 = Math.round(r.x + r.w) + o, y1 = Math.round(r.y + r.h) + o, n = Math.max(2, Math.min(5, Math.round(Math.min(r.w, r.h) / 5)));
    for (const [cx, cy, sx, sy] of [[x0, y0, 1, 1], [x1, y0, -1, 1], [x0, y1, 1, -1], [x1, y1, -1, -1]]) {
      for (const [d, c] of [[1, "rgba(20,17,13,.55)"], [0, col]]) { dot(g, sx > 0 ? cx : cx - n + 1, cy + d, n, 1, c); dot(g, cx, (sy > 0 ? cy : cy - n + 1) + d, 1, n, c); }
    }
  }
  // Where you click, a ring that opens on the ground (k from 0 to 1).
  function ring(g, x, y, k, col, r) {
    const a = g.globalAlpha, rx = 3 + k * (r || 11), n = Math.round(12 + rx * 1.6);
    g.globalAlpha = a * (1 - k);
    for (let j = 0; j < n; j++) { const q = (j / n) * TAU; dot(g, x + Math.cos(q) * rx, y + Math.sin(q) * rx * 0.5, 1, 1, col); }
    g.globalAlpha = a;
  }
  // The pointer in a room: over() says what it is on, click() where you clicked, draw() shows both.
  function pointer(col) {
    const p = { on: null, since: 0, now: 0, rings: [] };
    p.over = (r) => { if ((r && r.key) !== (p.on && p.on.key)) p.since = p.now; p.on = r; };
    p.click = (x, y, hit) => { if (!reduced) p.rings.push({ x, y, hit, t0: p.now }); };
    p.draw = (g, t, picked) => {
      p.now = t;
      if (p.on && p.on.key !== picked) corners(g, p.on, reduced ? 1 : smooth((t - p.since) / 160), "#ffffff");
      p.rings = p.rings.filter((r) => t - r.t0 < 420);
      for (const r of p.rings) if (t >= r.t0) ring(g, r.x, r.y, (t - r.t0) / 420, r.hit ? col || "#ffe39a" : "#ffffff");
    };
    return p;
  }
  // Soft light round a point: rings that add up toward the middle, r wide, a strong.
  function glow(g, x, y, r, col, a) {
    const was = g.globalAlpha, n = 7;
    g.fillStyle = col;
    for (let i = 0; i < n; i++) {
      const q = Math.round(r * (1 - i / n) ** 0.9); g.globalAlpha = (was * a) / n * (1 + i / n);
      for (let dy = -q; dy <= q; dy++) { const w = Math.round(Math.sqrt(Math.max(0, q * q - dy * dy))); g.fillRect(Math.round(x) - w, Math.round(y) + dy, 2 * w + 1, 1); }
    }
    g.globalAlpha = was;
  }
  // Whoever sleeps says so: letters that rise from their head, bigger as they go.
  function zzz(g, x, y, t) {
    const a = g.globalAlpha;
    for (let i = 0; i < 3; i++) {
      const k = reduced ? 0.3 + i * 0.3 : ((t / 2600) + i / 3) % 1, s = k < 0.45 ? 3 : 4, x0 = x + 2 + k * 7 + Math.sin(k * 7) * 1.5, y0 = y - k * 13;
      g.globalAlpha = a * Math.min(1, k * 5) * (1 - k * k);
      dot(g, x0, y0, s, 1, "#ffffff"); for (let q = 1; q < s - 1; q++) dot(g, x0 + s - 1 - q, y0 + q, 1, 1, "#ffffff"); dot(g, x0, y0 + s - 1, s, 1, "#ffffff");
    }
    g.globalAlpha = a;
  }
  // Specks of dust that drift up through the light, n of them in the box x, y, w, h.
  function dust(g, t, n, x, y, w, h, col, seed) {
    const a = g.globalAlpha;
    if (!reduced) for (let i = 0; i < n; i++) {
      const s = hash(seed + ":" + i), k = (((t / 1000) * (1.5 + (s % 40) / 10) + (s % 997)) % h) / h;
      g.globalAlpha = a * Math.sin(k * Math.PI) * (0.35 + 0.65 * Math.abs(Math.sin(t / 700 + s)));
      dot(g, x + ((s >>> 9) % w) + Math.sin(t / (900 + (s % 700)) + s) * 3, y + h - k * h, 1, 1, col);
    }
    g.globalAlpha = a;
  }

  window.FleetCast = { small, tall, portrait, routine, walker, paths, dog, cat, pigeon, butterfly, corners, ring, pointer, dust, glow, zzz, icon, bubble, ICONS, shade, hash, ACTS, reduced };
})();
