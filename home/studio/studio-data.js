/* Hermes Fleet Studio: what the board (index.html) and the pixel lot (pixel.html) share.
   Served by `fleet studio` on your PC, it reads your fleet live from api/studio. Opened
   anywhere else, it shows an example lot with made-up jobs. It only reads. */
(function () {
  "use strict";
  const LIVE = window.FLEET_STUDIO_LIVE === true;
  const POLL_MS = 5000;
  const DAY_MS = 24 * 3600 * 1000;

  // ---------------------------------------------------------------- time and words
  // The studio's clock: now, or the moment a replay shows (setNow). Everything that says how long
  // ago something happened reads it, so a replay reads as if it were that moment.
  let shown = null;
  const now = () => (shown == null ? Date.now() : shown);
  const setNow = (t) => { shown = t == null ? null : Number(t); };
  const when = (iso) => { const t = Date.parse(iso || ""); return Number.isNaN(t) ? null : t; };
  function ago(t) {
    const s = Math.max(0, Math.round((now() - t) / 1000));
    if (s < 10) return "just now";
    if (s < 60) return s + " s ago";
    if (s < 3600) return Math.round(s / 60) + " min ago";
    if (s < 48 * 3600) return Math.round(s / 3600) + " h ago";
    return Math.round(s / 86400) + " days ago";
  }
  function span(t) {
    const s = Math.max(0, Math.floor((now() - t) / 1000));
    if (s < 60) return s + " s";
    const m = Math.floor(s / 60);
    if (m < 60) return m + " min";
    return Math.floor(m / 60) + " h " + String(m % 60).padStart(2, "0") + " min";
  }
  function timecode(t) {
    const s = Math.max(0, Math.floor((now() - t) / 1000));
    const p = (x) => String(x).padStart(2, "0");
    return p(Math.floor(s / 3600)) + ":" + p(Math.floor(s / 60) % 60) + ":" + p(s % 60);
  }
  function clock(sec) {
    const d = new Date(sec * 1000);
    const hm = d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    const today = new Date(now());
    if (d.toDateString() === today.toDateString()) return hm;
    return d.toLocaleDateString([], { weekday: "short" }) + " " + hm;
  }
  // The worker writes times as UTC (2026-01-31T21:42:08Z); show them in this device's time.
  const localTimes = (txt) => String(txt || "").replace(/\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?Z\b/g,
    (iso) => { const t = Date.parse(iso); return Number.isNaN(t) ? iso : clock(t / 1000); });
  // A channel's colour, the same on both pages (its trailer on the lot, its title cards).
  const TRAILER = ["#d6402f", "#2e86c1", "#27ae60", "#8e44ad", "#e67e22", "#16a085", "#c0392b", "#d4ac0d"];
  const hueOf = (s) => { let h = 2166136261; s = String(s || ""); for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return TRAILER[(h >>> 0) % TRAILER.length]; };
  const stageNo = (name, i) => { const m = /(\d+)$/.exec(name || ""); return m ? m[1] : String(i + 1); };
  // A stage's own colour, by its number: its number on the lot, its interior, its socket on the
  // lab's relay switchboard. Five stages, five colours; a sixth starts them again.
  const STAGE_HUES = ["#e0533d", "#3b82d6", "#2fae66", "#9b59d0", "#e89a2c", "#1fb5a8", "#d94f8a", "#b8a12a"];
  const stageHue = (no) => { const k = parseInt(no, 10); return STAGE_HUES[((Number.isFinite(k) && k > 0 ? k : 1) - 1) % STAGE_HUES.length]; };
  const plural = (n, one, many) => n + " " + (n === 1 ? one : many);

  const VERBS = { Bash: "Running", Write: "Writing", Edit: "Editing", MultiEdit: "Editing", Read: "Reading",
    Glob: "Looking for files", Grep: "Searching the files", WebSearch: "Searching the web", WebFetch: "Reading a web page",
    TodoWrite: "Planning", Task: "Handing a part to a helper", Agent: "Handing a part to a helper" };
  // A session's latest step in words: "Running: Render the video", or what it last said.
  function activityText(a) {
    if (!a) return null;
    if (a.kind === "text") return (a.text || "").replace(/\s+/g, " ").trim() || null;
    let detail = String(a.detail || "").replace(/\s+/g, " ").trim();
    if (/^(Write|Edit|MultiEdit|Read)$/.test(a.name) && detail.includes("/")) detail = detail.split("/").pop();
    const verb = VERBS[a.name] || a.name || "Working";
    return detail ? verb + ": " + detail : verb;
  }

  // Who does that on a film: each step of a session is someone's work in the crew.
  function crewKind(a) {
    if (!a) return "operator";
    if (a.kind === "text") return "dp";
    const n = a.name || "", d = String(a.detail || "");
    if (n === "Bash") return /ffmpeg|render|encod|video|audio|mux|subtit|whisper|voice|tts|thumbnail/i.test(d) ? "editor" : "technician";
    if (/^(Write|Edit|MultiEdit|NotebookEdit)$/.test(n)) return "screenwriter";
    if (/^(Read|Glob|Grep|LS)$/.test(n)) return "supervisor";
    if (/^Web/.test(n)) return "researcher";
    if (n === "TodoWrite") return "ad";
    if (n === "Task" || n === "Agent") return "second";
    return "technician";
  }

  // ---------------------------------------------------------------- the fleet
  const jobsOf = (n) => (Array.isArray(n && n.jobs) ? n.jobs : []);
  const claudeOf = (st) => ((st && st.providers) || []).find((p) => p.provider === "claude") || ((st && st.providers) || [])[0] || null;
  const limitOf = (st) => (st && st.limit && Number(st.limit.until) * 1000 > now() ? st.limit : null);
  const finishedSince = (n, cutoff) => jobsOf(n).filter((j) => (when(j.finished_at) || 0) >= cutoff);
  // The VPS's schedule (`fleet schedule`): null when it works 24/7.
  const scheduleOf = (st) => (st && st.schedule && typeof st.schedule === "object" ? st.schedule : null);
  // Why the schedule starts no job now, in this device's time: "back at 08:00", "next random start at 15:05".
  function offNote(sch) {
    const at = sch.until ? clock(Number(sch.until)) : null;
    if (sch.kind === "random") return at ? "next random start at " + at : "no random start time ahead";
    if (!at) return sch.reason || "off duty";
    const why = { dayoff: "day off", rest: "resting", gap: "a pause after the last video", cap: "done for the day" }[sch.kind];
    return (why ? why + ", " : "") + "back at " + at;
  }

  // What a stage is doing, in the words on its door.
  function stageState(n) {
    if (n.pending) return { state: "pending", sign: "Checking", note: "looking at it now" };
    if (n.not_set_up) return { state: "empty", sign: "Not set up", note: "no VPS here yet" };
    if (!n.reachable) return { state: "offline", sign: "No contact", note: "your PC cannot reach it" };
    const st = n.status || {};
    const q = st.queue || {};
    const running = Number(q.running) || 0;
    const lim = limitOf(st);
    const prov = claudeOf(st);
    const service = st.service || "unknown";
    const sch = scheduleOf(st);
    if (service !== "active" && service !== "unknown") return { state: "trouble", sign: "Needs a look", note: "its worker is " + service };
    if (Number(st.heartbeat_age_s) > 180 || Number(st.heartbeat_age_s) < 0) return { state: "trouble", sign: "Needs a look", note: "its worker stopped looking at the queue" };
    if (running > 0) return { state: "rolling", sign: "Rolling", note: running > 1 ? "making " + running + " videos" : "making a video" };
    if (st.paused) return { state: "dark", sign: "Dark", note: st.paused_reason ? "paused: " + st.paused_reason : "paused" };
    if (lim) return { state: "hold", sign: "On hold", note: "until " + clock(Number(lim.until)) };
    if (st.low_disk) return { state: "trouble", sign: "Needs a look", note: "low on disk, new jobs wait" };
    if (prov && !prov.ok) return { state: "trouble", sign: "Needs a look", note: "Claude is not ready" + (prov.error ? ": " + prov.error : "") };
    if (sch && sch.error) return { state: "trouble", sign: "Needs a look", note: "its schedule could not be read" };
    if (sch && sch.open === false) return { state: "off", sign: "Off duty", note: offNote(sch) };
    const more = !sch || !sch.until ? "" : sch.kind === "extra" ? ", extra time until " + clock(Number(sch.until))
      : sch.note && sch.note !== "working" ? ", on duty until " + clock(Number(sch.until)) : "";
    return { state: "standby", sign: "Standing by", note: "ready for the next job" + more };
  }

  // What a VPS makes: its subject, in the owner's words (`fleet subject`), and the channels that have
  // names of their own. A channel named after the VPS says nothing new, so it is left out.
  function makesOf(n, most) {
    const cut = (s) => (most && s.length > most ? s.slice(0, most - 1).trimEnd() + "\u2026" : s);
    const all = (n.channels || []).map(String), subject = String(n.subject || ""), any = all.some((c) => c.toLowerCase() === "all");
    const chans = all.filter((c) => c.toLowerCase() !== "all" && c !== n.name);
    const names = chans.join(", ") || (all.includes(n.name) ? n.name : "");
    return { subject, chans, any, short: cut(subject || names || (any ? "any channel" : "no subject yet")),
      words: subject ? subject + (chans.length ? " (" + chans.join(", ") + ")" : "") : names || (any ? "any channel" : "no subject yet") };
  }

  // ---------------------------------------------------------------- the past
  // The lot as it stood at a past moment T, rebuilt from the times on each job: a job not yet sent
  // is left out, a job started and not yet finished was rolling, a hold for the usage limit counts
  // from its start to its end. What the record cannot say (a pause, a VPS out of reach, who was
  // doing what) stays as it is now. The replay on both pages uses it.
  function at(snap, T) {
    if (!snap || T == null) return snap;
    const recent = Date.now() - T < 90000;
    const nodes = (snap.nodes || []).map((n) => {
      if (!n.reachable || !n.status) return n;
      const st = n.status, l = st.limit, since = l ? Number(l.since) * 1000 : null;
      const lim = l && since <= T && Number(l.until) * 1000 > T ? l : null;
      const jobs = [];
      for (const j0 of jobsOf(n)) {
        if (j0.state === "moved") { jobs.push(j0); continue; }  // when it left is not on record
        const sub = when(j0.submitted_at), go = when(j0.started_at), fin = when(j0.finished_at);
        const born = sub != null ? sub : go != null ? go : fin;
        if (born == null || born > T) continue;
        let state;
        if (fin != null && fin <= T) state = j0.state;
        else if (go != null && go <= T) {
          const putBack = j0.state === "inbox" || j0.state === "outgoing";  // started, then sent back to wait
          state = !putBack || (since != null && go < since && T < since) ? "running" : j0.state;
        } else state = j0.state === "outgoing" ? "outgoing" : "inbox";
        const j = Object.assign({}, j0, { state });
        if (state !== "done" && state !== "failed") Object.assign(j, { finished_at: null, duration_s: null, exit_code: null, pulled: false });
        if (state === "inbox" && (go == null || go > T)) j.started_at = null;
        if (state !== j0.state || (j.reason && /usage limit/i.test(j.reason) && !lim)) j.reason = null;
        jobs.push(j);
      }
      const c = (s) => jobs.filter((j) => j.state === s).length;
      const queue = Object.assign({}, st.queue, { inbox: c("inbox"), running: c("running"), done: c("done"), failed: c("failed"),
        unpulled: jobs.filter((j) => j.state === "done" && !j.pulled).length });
      return Object.assign({}, n, { status: Object.assign({}, st, { limit: lim, queue }), jobs, activity: recent ? n.activity : {} });
    });
    return Object.assign({}, snap, { nodes, replay: true, generated_at: new Date(T).toISOString(),
      screenings: (snap.screenings || []).filter((s) => (when(s.finished_at) || 0) <= T) });
  }
  // Each VPS's last 24 hours for the replay strip: its takes (done, failed or still rolling, or
  // stopped by the usage limit) and its holds, as [from, to, kind] in milliseconds.
  function spans(snap) {
    const t = Date.now(), t0 = t - DAY_MS;
    return ((snap && snap.nodes) || []).map((n) => {
      const out = [], st = n.status || {}, since = st.limit ? Number(st.limit.since) * 1000 : null;
      for (const j of jobsOf(n)) {
        const go = when(j.started_at);
        if (go == null || j.state === "moved") continue;
        let to = when(j.finished_at), kind = j.state;
        if (to == null) {
          if (j.state === "running") to = t;
          else if (since != null && since > go) { to = since; kind = "held"; } else continue;
        }
        if (to >= t0) out.push([Math.max(go, t0), Math.min(to, t), kind]);
      }
      if (st.limit) {
        const a = since, b = Math.min(t, Number(st.limit.until) * 1000);
        if (b > t0 && a < t) out.push([Math.max(a, t0), b, "hold"]);
      }
      return { name: n.name, reachable: !!n.reachable, spans: out };
    });
  }

  // ---------------------------------------------------------------- the replay strip
  // The last 24 hours, one row for each VPS, with a playhead. Drag or click it, or use the arrow
  // keys (10 minutes, or an hour with Shift), Page Up and Down (3 hours), Home and End. Calls
  // o.onPick(t) with the moment picked; set(snap, t) draws it (t null: now, live). o.palette
  // gives the colours, or a function that returns them (read again at each drawing).
  function strip(cv, o) {
    const base = { bg: "#111", row: "#232323", grid: "rgba(255,255,255,.16)", text: "#bdb7a8", done: "#4caf61",
      failed: "#e0533f", running: "#e3b54b", held: "#b59a45", hold: "#7d76c4", head: "#ffffff", font: "10px sans-serif", names: 0 };
    const colours = () => Object.assign({}, base, typeof o.palette === "function" ? o.palette() : o.palette || {});
    let rows = [], T = null, down = false, pal = colours();
    cv.tabIndex = 0;
    cv.style.touchAction = "none";
    cv.setAttribute("role", "slider");
    cv.setAttribute("aria-label", o.label || "Moment to replay, in the last 24 hours");
    cv.setAttribute("aria-valuemin", "0");
    cv.setAttribute("aria-valuemax", "1440");
    const range = () => { const t = Date.now(); return [t - DAY_MS, t]; };
    const inner = (w) => [pal.names, Math.max(10, w - pal.names - 3)];
    function draw() {
      pal = colours();
      const dpr = window.devicePixelRatio || 1, w = Math.max(60, cv.clientWidth), h = Math.max(16, cv.clientHeight);
      const bw = Math.round(w * dpr), bh = Math.round(h * dpr);
      if (cv.width !== bw || cv.height !== bh) { cv.width = bw; cv.height = bh; }
      const g = cv.getContext("2d"), [a, b] = range(), [x0, iw] = inner(w), axis = h >= 34 ? 12 : 0;
      const X = (t) => x0 + ((t - a) / (b - a)) * iw, n = Math.max(1, rows.length), rh = (h - axis) / n;
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      g.fillStyle = pal.bg; g.fillRect(0, 0, w, h);
      g.font = pal.font;
      rows.forEach((r, i) => {
        const y = Math.round(i * rh) + 1, rr = Math.max(2, Math.round(rh) - 2);
        g.fillStyle = pal.row; g.fillRect(x0, y, iw, rr);
        if (pal.names) { g.fillStyle = pal.text; g.fillText(r.name, 2, y + rr / 2 + 4, pal.names - 6); }
        for (const [s, e, kind] of r.spans) {
          g.fillStyle = pal[kind] || pal.done;
          g.fillRect(Math.round(X(s)), y + (kind === "hold" ? Math.floor(rr / 3) : 0), Math.max(2, Math.round(X(e) - X(s))), kind === "hold" ? Math.max(1, Math.ceil(rr / 3)) : rr);
        }
      });
      for (let k = Math.ceil(a / 3600000) * 3600000; k <= b; k += 3600000) {
        const x = Math.round(X(k)), hr = new Date(k).getHours();
        g.fillStyle = pal.grid; g.fillRect(x, 0, 1, h - axis + (axis && hr % 6 === 0 ? 3 : 0));
        if (axis && hr % 6 === 0 && x + 30 < w) { g.fillStyle = pal.text; g.fillText(String(hr).padStart(2, "0") + ":00", x + 2, h - 2); }
      }
      const x = Math.round(X(T == null ? b : T));
      g.fillStyle = pal.head; g.fillRect(x - 1, 0, 2, h - axis + 2);
      g.fillRect(x - 3, 0, 6, 2);
    }
    function aria() {
      const [a, b] = range(), t = T == null ? b : T;
      cv.setAttribute("aria-valuenow", String(Math.round((t - a) / 60000)));
      cv.setAttribute("aria-valuetext", T == null ? "Now, live" : clock(t / 1000));
    }
    const tAt = (e) => {
      const r = cv.getBoundingClientRect(), [a, b] = range(), [x0, iw] = inner(r.width);
      return a + Math.max(0, Math.min(1, (e.clientX - r.left - x0) / iw)) * (b - a);
    };
    cv.addEventListener("pointerdown", (e) => {
      if (e.pointerType === "mouse" && e.button !== 0) return;
      down = true;
      try { cv.setPointerCapture(e.pointerId); } catch (err) { /* the drag ends where the pointer leaves */ }
      o.onPick(tAt(e));
    });
    cv.addEventListener("pointermove", (e) => { if (down) o.onPick(tAt(e)); });
    const up = () => { down = false; };
    cv.addEventListener("pointerup", up);
    cv.addEventListener("pointercancel", up);
    cv.addEventListener("keydown", (e) => {
      const [a, b] = range(), cur = T == null ? b : T, hr = 3600000;
      const to = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1 }[e.key];
      let t = null;
      if (to) t = cur + to * (e.shiftKey ? hr : hr / 6);
      else if (e.key === "PageUp") t = cur - 3 * hr;
      else if (e.key === "PageDown") t = cur + 3 * hr;
      else if (e.key === "Home") t = a;
      else if (e.key === "End") t = b;
      if (t == null) return;
      e.preventDefault();
      o.onPick(Math.max(a, Math.min(b, t)));
    });
    return { set(snap, t) { rows = spans(snap); T = t == null ? null : t; aria(); draw(); }, draw };
  }

  // ---------------------------------------------------------------- the screening room
  // The finished videos you have collected (fleet pull), newest first, play here in a box over the
  // page. fleet studio serves them from your results folder on your PC; the example has none.
  let box = null;
  function play(s, art) {
    if (!box) {
      const css = document.createElement("style");
      css.textContent = ".fs-play{padding:0;border:3px solid #f4efe2;background:#141210;color:#f4efe2;max-width:min(96vw,760px);box-shadow:6px 6px 0 rgba(0,0,0,.45)}" +
        ".fs-play::backdrop{background:rgba(8,7,6,.72)}.fs-play .fs-head{display:flex;gap:12px;align-items:flex-start;justify-content:space-between;padding:10px 12px 8px}" +
        ".fs-play b{font-size:16px;line-height:1.25}.fs-play small{display:block;color:#bdb7a8;font-size:12.5px;margin-top:3px}" +
        ".fs-play button{font:inherit;font-weight:600;font-size:13px;color:#141210;background:#f4efe2;border:0;padding:6px 9px;cursor:pointer}" +
        ".fs-play button:hover{background:#fff}.fs-play button:focus-visible{outline:3px solid #e3b54b;outline-offset:2px}" +
        ".fs-play .fs-body{background:#000;display:flex;justify-content:center}" +
        ".fs-play video,.fs-play .fs-art{display:block;max-width:100%;max-height:min(76vh,960px)}.fs-play .fs-art{image-rendering:pixelated;width:min(70vw,240px);height:auto}" +
        ".fs-play p{margin:0;padding:9px 12px 11px;font-size:13px;color:#d9d3c4;max-width:62ch}";
      document.head.appendChild(css);
      box = document.createElement("dialog");
      box.className = "fs-play";
      box.setAttribute("aria-label", "Screening room");
      box.innerHTML = '<div class="fs-head"><div><b></b><small></small></div><button type="button">Close</button></div><div class="fs-body"></div><p hidden></p>';
      document.body.appendChild(box);
      box.querySelector("button").addEventListener("click", () => box.close());
      box.addEventListener("click", (e) => { if (e.target === box) box.close(); });  // a click beside the box
      box.addEventListener("close", () => {
        const v = box.querySelector("video");
        if (v) { v.pause(); v.removeAttribute("src"); v.load(); }
        box.querySelector(".fs-body").textContent = "";
      });
    }
    const t = when(s.finished_at);
    box.querySelector("b").textContent = s.title || s.id;
    box.querySelector("small").textContent = [s.channel, s.node, t ? "finished " + clock(t / 1000) : ""].filter(Boolean).join(" · ");
    const body = box.querySelector(".fs-body"), note = box.querySelector("p");
    body.textContent = "";
    if (s.video) {
      const v = document.createElement("video");
      v.controls = true; v.autoplay = true; v.playsInline = true; v.preload = "auto";
      if (s.poster) v.poster = s.poster;
      v.src = s.video;
      body.appendChild(v);
      note.hidden = true;
    } else {
      if (art) { art.classList.add("fs-art"); body.appendChild(art); }
      note.hidden = false;
      note.textContent = s.example ? "This is the example lot: there are no real videos here. On your PC, fleet studio plays the videos you have collected with fleet pull."
        : "This job left no video file that the studio can play.";
    }
    if (!box.open) { if (box.showModal) box.showModal(); else box.setAttribute("open", ""); }
    box.querySelector("button").focus();
  }

  // ---------------------------------------------------------------- the example lot
  // Five stages and a day of made-up jobs, with times relative to now. It moves on now and then:
  // a take ends, the next script starts, a new one comes in.
  const TITLES = {
    "Space Facts": ["The Great Red Spot", "How rockets steer", "Venus is hotter than Mercury", "The Oort cloud", "The life of a star", "Neutron stars", "Why Pluto is a dwarf planet"],
    History: ["The invention of paper", "Lighthouses of the ancient world", "The first coins", "Medieval castles", "The first calendars", "Canals that changed trade"],
    Nature: ["Why cats purr", "Fireflies", "Penguins in winter", "Coral reefs", "The monarch's long flight", "Tide pools"],
  };
  const STEPS = [{ kind: "tool", name: "WebSearch", detail: "facts and sources for the script" }, { kind: "tool", name: "Write", detail: "/home/fleet/fleet/work/script.md" },
    { kind: "tool", name: "Bash", detail: "Make the voice-over" }, { kind: "tool", name: "Bash", detail: "Render the 1080x1920 video with ffmpeg" },
    { kind: "text", text: "The video is rendered. Checking that it plays from start to end." }];
  // The starter ideas, as `fleet ideas` lists them until you change the list (STARTER_IDEAS in the CLI).
  const IDEAS = [
    { title: "Post everywhere", note: "Each short also goes to Facebook Reels and Pinterest, through their official APIs. Same video, more reach.", status: "idea" },
    { title: "Go multilingual", note: "A dubbed copy of each video in Spanish, Portuguese or Hindi, with translated captions, for extra channels.", status: "idea" },
    { title: "Answer comments early", note: "In a video's first hours, Hermes drafts replies on Telegram for you to send, and keeps viewers' questions as new topics.", status: "idea" },
    { title: "Titles people search for", note: "Before it names a video, Hermes checks what people search for and the videos it would compete with.", status: "idea" },
    { title: "Remake the hits", note: "When a video takes off, the Sunday plan suggests a part 2 or a new angle.", status: "idea" },
    { title: "Affiliate links", note: "Matching links from your own list go in each description, with the disclosure line.", status: "idea" },
    { title: "Run series", note: "Recurring formats like \"Part 3\" or \"Day 12 of...\", planned in the week plan, so viewers come back.", status: "idea" },
    { title: "Trend looker", note: "The zeppelin over the lot. Three times a day it looks at what is rising on YouTube in each channel's niche, Hermes pitches a video on it, and \"go\" makes it next in that channel's queue.", status: "built" },
  ];
  let made = 0;
  function exampleJob(ch, o) {
    const t = when(o.submitted_at) || Date.now(), d = new Date(t), p = (x) => String(x).padStart(2, "0");
    made += 1;
    const id = d.getUTCFullYear() + p(d.getUTCMonth() + 1) + p(d.getUTCDate()) + "-" + p(d.getUTCHours()) + p(d.getUTCMinutes()) + p(d.getUTCSeconds()) +
      "-" + ch.toLowerCase().replace(/[^a-z0-9]+/g, "-") + "-" + ((made * 7919 + 104729) % 60466176).toString(36).padStart(5, "0").slice(-5);
    return Object.assign({ id, channel: ch, provider: "claude", attempts: 1, limit_waits: 0, pulled: false }, o);
  }
  // The trend looker's last look, as `fleet trends` keeps it: what rises in each channel's niche,
  // and the videos Hermes pitched on it.
  function exampleTrends(t, iso) {
    const hr = 3600000, find = (id, title, by, views, hours) => ({ id: "yt:" + id, title, by, views, hours, vph: Math.floor(views / hours) });
    const watch = (channel, on, words, finds) => ({ channel, on, words, off: false, min_vph: 1000, finds });
    return {
      key: true, last_look: iso(2 * hr + 14 * 60000), errors: [], quota: { used: 606, budget: 2000 },
      channels: [
        watch("Cooking", "vps3", ["easy dinners", "one pan"], [find("ex-c1", "Crispy rice in 10 minutes", "Home Wok", 18400, 9), find("ex-c2", "Air fryer churros", "Snack Lab", 3100, 12)]),
        watch("History", "vps2", ["ancient Rome", "old maps"], [find("ex-h1", "Why Rome's coins shrank", "Coin Stories", 51000, 30)]),
        watch("Mysteries", "vps5", ["Mysteries"], []),
        watch("Nature", "vps4", ["ocean animals", "birds"], [find("ex-n1", "Octopus opens a jar", "Reef Cam", 140000, 20), find("ex-n2", "Owl's first flight", "Wild Nest", 9800, 16)]),
        watch("Space Facts", "vps1", ["black holes", "planets", "rockets"], [find("ex-s1", "Black hole spaghetti, explained", "Sky Lab", 48000, 4), find("ex-s2", "Mars in 4K", "Orbit Daily", 22000, 30)]),
      ],
      pitches: [
        { n: 3, channel: "Space Facts", title: "Why black holes make spaghetti", status: "waiting", at: iso(2 * hr + 10 * 60000),
          brief: "What a black hole does to a star that comes too close, in simple words, with a fresh angle.",
          // "shift 3" would also turn today's other planned videos to the trend, each on its own VPS
          can_shift: true, swaps: [
            { id: 41, title: "The oldest maps of the stars", was: { channel: "History", title: "How Rome built its roads", time: "15:00", on: "vps2", status: "approved" } },
            { id: 42, title: "What astronauts eat for dinner", was: { channel: "Cooking", title: "One-pan lemon chicken", time: "17:00", on: "vps3", status: "approved" } },
            { id: 43, title: "Animals that went to space", was: { channel: "Nature", title: "Why owls turn their heads", time: "19:00", on: "vps4", status: "draft" } },
          ] },
        { n: 2, channel: "History", title: "The coins that built Rome", status: "go", at: iso(26 * hr), node: "vps2", job_id: "" },
      ],
    };
  }
  // ---------------------------------------------------------------- the example box office
  // Each example channel's own videos on YouTube, TikTok and Instagram, made up, and what works,
  // worked out as fleet works it out (box_analysis, box_lines). The box office's lobby shows it all;
  // the lot's marquee reads boxSummary() of it, and the zeppelin's analysis boxZeppelin().
  const BOX_PLATS = ["youtube", "tiktok", "instagram"];
  const BOX_NAME = { youtube: "YouTube", tiktok: "TikTok", instagram: "Instagram" };
  const views = (n) => Number(n || 0).toLocaleString("en-US");
  const EX_TITLES = {
    "Space Facts": ["Mars in a minute", "Black holes eat light", "Secrets of Saturn's rings", "Why the Moon is grey", "Rockets explained", "Secrets of the Sun",
      "How big is the Sun?", "The coldest place in space", "Facts about Venus", "Secrets of Jupiter's storm", "What is a light year?", "Comet facts for kids",
      "Europa's hidden ocean", "Why Mars is red"],
    History: ["Roman roads", "The Silk Road", "Secrets of the pyramids", "Ancient Olympic games", "The first maps", "How the printing press spread",
      "The first postal service", "Secrets of Roman coins", "Who built Stonehenge?", "Facts about Vikings", "The Library of Alexandria", "Why Rome fell"],
    Cooking: ["Crispy roast potatoes", "Fluffy pancakes", "Tomato sauce from scratch", "One pan lemon chicken", "Bread in three ingredients",
      "Secrets of crispy rice", "The perfect boiled egg", "Knife skills for beginners", "Easy dinners in 10 minutes", "One pan pasta"],
    Nature: ["How octopuses change colour", "How whales sleep", "The secret life of bees", "Why leaves change colour", "Owls in a minute",
      "Secrets of the deep sea", "Facts about frogs", "How ants build cities", "Why cats purr", "Octopus opens a jar", "Birds that talk"],
    Mysteries: [],
  };
  // [YouTube, TikTok, Instagram]: a handle, true (set up), or what it still needs
  const EX_SETUP = {
    "Space Facts": ["@spacefacts", true, "@spacefacts"], History: ["@historyinminutes", "its TikTok sign-in", "@history.minutes"],
    Cooking: ["@onepancooking", "a TikTok sign-in that may read its videos (video.list)", "its Instagram token"],
    Nature: ["@wildminutes", true, "@wild.minutes"], Mysteries: ["the YouTube API key and its handle", "its TikTok sign-in", "its Instagram token"],
  };
  const EX_TYPICAL = { "Space Facts": [900, 2600, 700], History: [1400, 0, 520], Cooking: [2200, 0, 0], Nature: [3100, 9800, 1600] };
  function rand(seed) { let x = (seed >>> 0) || 1; return () => { x ^= x << 13; x >>>= 0; x ^= x >>> 17; x ^= x << 5; x >>>= 0; return x / 4294967296; }; }
  function median(xs) { const s = xs.slice().sort((a, b) => a - b), n = s.length; return !n ? 0 : n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2; }
  const STOP = new Set("a an and are as at be been but by can could did do does for from had has have he her his i if in into is it its just me my not of on or our she so than that the their them then there these they this those to too us was we were will with you your".split(" "));
  const wordsOf = (t) => Array.from(new Set((String(t || "").toLowerCase().match(/[\p{L}\p{N}]+/gu) || []).filter((w) => w.length >= 3 && !STOP.has(w) && !/^\d+$/.test(w)))).sort();
  // What works, as fleet works it out (box_analysis), for the example's own numbers.
  function analyse(c, now) {
    const plats = {}, videos = [];
    for (const p of BOX_PLATS) {
      const vids = c.raw[p] || [];
      if (!vids.length) continue;
      const hrs = (v) => (now - Date.parse(v.published)) / 3600000;
      const judged = vids.filter((v) => hrs(v) >= 48).slice(0, 30), typical = judged.length >= 3 ? median(judged.map((v) => v.views)) : 0;
      const week = vids.filter((v) => hrs(v) >= 0 && hrs(v) <= 168);
      plats[p] = { videos: vids.length, judged: judged.length, typical: Math.round(typical), followers: c.followers[p], looked: c.looked[p],
        week: { videos: week.length, views: week.reduce((a, v) => a + v.views, 0) } };
      for (const v of vids) { const h = hrs(v); videos.push(Object.assign({}, v, { platform: p, hours: Math.round(h * 10) / 10, x: typical && h >= 48 ? Math.round((v.views / typical) * 100) / 100 : null })); }
    }
    const judged = videos.filter((v) => v.x != null && v.hours <= 60 * 24), week = videos.filter((v) => v.hours >= 0 && v.hours <= 168);
    const scored = week.filter((v) => v.x != null);
    const best = scored.length ? scored.reduce((a, b) => (b.x > a.x || (b.x === a.x && b.views > a.views) ? b : a)) : week.length ? week.reduce((a, b) => (b.views > a.views ? b : a)) : null;
    const ranked = judged.slice().sort((a, b) => b.x - a.x);
    const byWord = {};
    for (const v of judged) for (const w of wordsOf(v.title)) (byWord[w] = byWord[w] || []).push(v.x);
    const need = judged.length < 20 ? 2 : 3, r2 = (v) => Math.round(v * 100) / 100;
    const rows = Object.entries(byWord).filter(([, xs]) => xs.length >= need).map(([word, xs]) => ({ word, x: r2(median(xs)), videos: xs.length }));
    const better = rows.filter((r) => r.x >= 1.3).sort((a, b) => b.x - a.x || b.videos - a.videos || (a.word < b.word ? -1 : 1)).slice(0, 5);
    const worse = rows.filter((r) => r.x <= 0.75).sort((a, b) => a.x - b.x || b.videos - a.videos || (a.word < b.word ? -1 : 1)).slice(0, 5);
    const groups = {};
    for (const v of judged) if (v.seconds > 0) (groups[v.seconds <= 60 ? "under a minute" : v.seconds <= 180 ? "of one to three minutes" : "over three minutes"] = groups[v.seconds <= 60 ? "under a minute" : v.seconds <= 180 ? "of one to three minutes" : "over three minutes"] || []).push(v.x);
    const meds = Object.fromEntries(Object.entries(groups).filter(([, xs]) => xs.length >= 3).map(([k, xs]) => [k, median(xs)]));
    let length = null;
    if (Object.keys(meds).length >= 2) {
      const top = Object.keys(meds).reduce((a, b) => (meds[b] > meds[a] ? b : a)), rest = median(Object.entries(groups).filter(([k]) => k !== top).flatMap(([, xs]) => xs));
      if (rest > 0 && meds[top] >= 1.25 * rest) length = { best: top, x: Math.round((meds[top] / rest) * 10) / 10 };
    }
    const mine = judged.filter((v) => v.pitched).map((v) => v.x);
    const recent = judged.filter((v) => v.hours <= 16 * 24).map((v) => v.x), before = judged.filter((v) => v.hours > 16 * 24 && v.hours <= 30 * 24).map((v) => v.x);
    const pick = (v) => v && { id: v.id, title: v.title, url: v.url, platform: v.platform, views: v.views, x: v.x, hours: v.hours };
    return { platforms: plats, best: pick(best), hits: ranked.filter((v) => v.x >= 1.5).slice(0, 3).map(pick), misses: ranked.slice().reverse().filter((v) => v.x <= 0.5).slice(0, 3).map(pick),
      better, worse, length, pitched: mine.length ? { videos: mine.length, x: r2(median(mine)) } : null,
      trend: recent.length >= 3 && before.length >= 3 && median(before) > 0 ? { pct: Math.round((median(recent) / median(before) - 1) * 100), recent: recent.length, before: before.length } : null,
      judged: judged.length, videos };
  }
  // The same words as fleet's box_lines.
  function linesOf(a) {
    const out = [], typ = BOX_PLATS.filter((p) => a.platforms[p] && a.platforms[p].typical).map((p) => BOX_NAME[p] + " " + views(a.platforms[p].typical) + " views");
    if (typ.length) out.push("A typical video: " + typ.join(", ") + ".");
    const b = a.best;
    if (b) out.push('Best this week: "' + b.title + '" on ' + BOX_NAME[b.platform] + ", " + views(b.views) + " views" + (b.x != null ? ", " + b.x + "x a typical one." : b.hours < 48 ? " (too new to judge)." : " (too few videos yet to judge)."));
    for (const [k, w] of [["better", "Doing better"], ["worse", "Doing worse"]]) if (a[k].length) out.push(w + ": titles with " + a[k].slice(0, 4).map((r) => '"' + r.word + '" (' + r.x + "x, " + r.videos + " videos)").join(", ") + ".");
    if (a.length) out.push("Videos " + a.length.best + " do " + a.length.x + "x better than the others.");
    if (a.pitched) out.push("Videos from trend pitches: " + a.pitched.x + "x a typical one (" + a.pitched.videos + " video" + (a.pitched.videos === 1 ? "" : "s") + ").");
    if (a.trend) out.push((a.trend.pct >= 0 ? "Up " : "Down ") + Math.abs(a.trend.pct) + "%: the videos of the last two weeks against the two weeks before.");
    return out;
  }
  const dayKey = (t) => { const d = new Date(t), p = (x) => String(x).padStart(2, "0"); return d.getFullYear() + "-" + p(d.getMonth() + 1) + "-" + p(d.getDate()); };
  function exampleBox(lot) {
    lot = lot || exampleLot();
    const t = Date.now(), hr = 3600000, iso = (h) => new Date(t - h * hr).toISOString();
    const chans = [];
    for (const n of lot.nodes || []) for (const ch of n.channels || []) chans.push([ch, n.name]);
    if (!chans.length) chans.push(["Space Facts", "vps1"]);
    const out = { example: true, generated_at: iso(0), fleet_version: "1.20.0", writable: true, local: true, every_hours: 3, young_hours: 48,
      kept_in: "~/.config/fleet/secrets/publish", keys: { youtube: true, tiktok_app: true }, tiktok_redirect: "http://127.0.0.1:8741/callback/",
      last_look: iso(1.2), quota: { used: 36, most: 600 }, channels: [], looks: [] };
    for (const [ch, on] of chans) {
      const r = rand(Array.from(ch).reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 16777619), 2166136261)), su = EX_SETUP[ch] || [false, false, false];
      const typ = EX_TYPICAL[ch] || [0, 0, 0], titles = EX_TITLES[ch] || [], c = { channel: ch, on, raw: {}, followers: {}, looked: {}, notes: {}, setup: {} };
      BOX_PLATS.forEach((p, i) => {
        const s = su[i], ready = s === true || (typeof s === "string" && s.startsWith("@"));
        c.setup[p] = ready ? { ready: true, account: typeof s === "string" ? s : "", title: p === "youtube" ? ch : "", needs: "", since: iso(24 * 20), publishes: p === "tiktok" }
          : { ready: false, needs: typeof s === "string" ? s : "", account: "" };
        if (!ready || !typ[i] || !titles.length) return;
        c.looked[p] = iso(1.2);
        c.followers[p] = Math.round(typ[i] * (3 + r() * 6));
        const vids = [];
        for (let k = 0; k < Math.min(titles.length, 11 + Math.floor(r() * 3)); k++) {
          const title = titles[(k * 5 + i) % titles.length], h = 9 + k * (26 + r() * 10);
          let f = Math.exp((r() - 0.5) * 1.4);
          if (/secret/i.test(title)) f *= 2.3; if (/facts/i.test(title)) f *= 0.35;
          const pitched = ch === "Space Facts" && (k === 2 || k === 6);  // made from trend pitches: they do well here
          if (pitched) f *= 3.6;
          const seconds = p === "youtube" && k % 4 === 3 ? 420 + Math.floor(r() * 300) : k % 3 === 2 ? 75 + Math.floor(r() * 90) : 34 + Math.floor(r() * 25);
          if (seconds <= 60) f *= 1.6;
          vids.push({ id: (p === "youtube" ? "yt:" : p === "tiktok" ? "tt:" : "ig:") + ch.slice(0, 2).toLowerCase() + k, title, published: iso(h), url: "",
            views: Math.max(12, Math.round(typ[i] * f * Math.min(1, h / 60))), likes: 0, seconds, pitched });
        }
        c.raw[p] = vids;
      });
      if (ch === "Nature") c.notes.instagram = { text: "Instagram said HTTP 400: Error validating access token: Session has expired", since: iso(5) };
      const a = analyse(c, t), vids = a.videos;
      delete a.videos;
      const days = [];
      for (let k = 13; k >= 0; k--) {
        const row = {};
        BOX_PLATS.forEach((p, i) => { if (c.raw[p]) row[p] = Math.round(typ[i] * (0.35 + r() * 0.6) * (1 + (13 - k) / 18) * (k === 0 ? 0.55 : 1)); });
        days.push([dayKey(t - k * 24 * hr), row]);
      }
      out.channels.push({ channel: ch, on, setup: c.setup, notes: c.notes, followers: c.followers, looked: c.looked, days, analysis: a, lines: linesOf(a),
        videos: Object.fromEntries(BOX_PLATS.map((p) => [p, vids.filter((v) => v.platform === p)])) });
    }
    for (let k = 0; k < 10; k++) {
      const v = {}, g = {};
      for (const c of out.channels) for (const p of BOX_PLATS) if ((c.videos[p] || []).length) { v[p] = (v[p] || 0) + c.videos[p].length; g[p] = (g[p] || 0) + Math.round(400 + ((k * 37) % 11) * 90); }
      out.looks.push({ at: iso(1.2 + 3 * k), units: 3 * out.channels.filter((c) => c.setup.youtube.ready).length, videos: v, gained: k === 9 ? {} : g,
        errors: k < 2 ? ["Instagram for Nature: Instagram said HTTP 400: Error validating access token: Session has expired"] : [] });
    }
    out.best = boxBest(out);
    return out;
  }
  function boxBest(d) {
    let best = null;
    for (const c of d.channels || []) for (const p of BOX_PLATS) for (const v of ((c.videos || {})[p] || [])) {
      if (v.hours >= 0 && v.hours <= 168 && (!best || v.views > best.views)) best = { channel: c.channel, platform: p, title: v.title, views: v.views, url: v.url || "", hours: v.hours };
    }
    return best;
  }
  // The lot's marquee and its queue, as fleet's boxoffice_summary.
  function boxSummary(d) {
    const chans = d.channels || [], today = dayKey(Date.now());
    const notes = [];
    for (const c of chans) for (const p of Object.keys(c.notes || {}).sort()) notes.push(BOX_NAME[p] + " for " + c.channel + ": " + c.notes[p].text);
    let ready = 0, vids = 0, gained = 0;
    for (const c of chans) {
      for (const p of BOX_PLATS) { if (((c.setup || {})[p] || {}).ready) ready += 1; vids += ((c.videos || {})[p] || []).length; }
      const row = (c.days || []).find((x) => x[0] === today);
      if (row) for (const v of Object.values(row[1])) gained += v;
    }
    return { last_look: d.last_look || null, ready, of: BOX_PLATS.length * chans.length, every_hours: d.every_hours || 3, videos: vids, today: gained,
      best: boxBest(d), problems: notes.length, note: notes.length ? notes[0].slice(0, 300) : "" };
  }
  // What the zeppelin's analysis reads, as fleet's boxoffice_zeppelin.
  function boxZeppelin(d) {
    return { last_look: d.last_look || null, every_hours: d.every_hours || 3, channels: (d.channels || []).map((c) => {
      const has = BOX_PLATS.some((p) => ((c.videos || {})[p] || []).length);
      return { channel: c.channel, on: c.on, ready: BOX_PLATS.filter((p) => ((c.setup || {})[p] || {}).ready),
        lines: has ? c.lines.slice() : [], analysis: has ? JSON.parse(JSON.stringify(c.analysis)) : null, notes: has ? Object.assign({}, c.notes) : {} };
    }) };
  }
  // ---------------------------------------------------------------- the example niche scout
  // The banner biplane's niches, made up, as `fleet niches` keeps them (niches_snapshot): each one's
  // numbers from its last look, a few example videos, the phrases its top videos share, and a
  // month of its scores. The biplane's cockpit shows it all; the lot's banner reads nicheSummary().
  const NICHE_LENGTHS = { short: "short videos (under 4 minutes)", medium: "videos of 4 to 20 minutes",
    long: "videos over 20 minutes", any: "videos of any length" };
  const NICHE_STARTER = ["Space facts", "Animal facts", "Ocean life", "Dinosaurs", "Ancient history", "Military history", "Mythology",
    "Geography", "Megaprojects", "How things work", "Science experiments", "Human body", "Psychology", "Unsolved mysteries",
    "Natural disasters", "Aviation", "Cars", "Rockets and space travel", "AI news", "Personal finance", "Easy recipes", "Life hacks",
    "Survival skills", "Weird history"];
  const SUBJECTS = { vps1: "Space: planets, stars and missions", vps2: "Everyday life in the ancient world", vps3: "Easy recipes with few ingredients", vps4: "How animals live", vps5: "Unsolved mysteries" };
  function exampleNiches() {
    const t = Date.now(), hr = 3600000, iso = (back) => new Date(t - back).toISOString(), day = (k) => new Date(t - k * 86400000).toISOString().slice(0, 10);
    const ex = (title, by, subs, views, days) => ({ id: "ex-" + (title.length * 7919 % 99991), title, by, url: "", views, subs, days, vpd: Math.round(views / days),
      small: subs != null && subs < 100000 });
    // name, words, score, views a day, small of known, videos, channels, change, examples, nearby, by, why
    const rows = [
      ["Deep sea creatures", ["deep sea", "ocean creatures"], 88, 152000, [34, 46], 48, 41, 0.62,
        [ex("The anglerfish's light, explained", "Abyss Notes", 12400, 1200000, 3), ex("A squid the size of a bus", "Tide Facts", 3100, 640000, 4)],
        ["giant squid", "mariana trench", "bioluminescence"]],
      ["Space facts", ["space facts", "universe", "planets"], 82, 98000, [29, 47], 50, 38, 0.08,
        [ex("How big is VY Canis Majoris?", "Star Sizes", 41000, 2100000, 6), ex("A day on every planet", "Orbit Kid", 8800, 520000, 5)],
        ["black hole", "solar system", "light year"]],
      ["Ancient history", ["ancient history", "ancient civilizations"], 77, 61000, [25, 44], 47, 36, -0.04,
        [ex("What Romans ate for breakfast", "Old Table", 22000, 410000, 7), ex("The lost city under the sand", "Dig Notes", 64000, 380000, 9)],
        ["roman empire", "egypt", "bronze age"]],
      ["Megaprojects", ["megaprojects", "engineering marvels"], 71, 44000, [17, 42], 46, 31, 0.21,
        [ex("The tunnel under the sea, in 60 seconds", "Build Big", 9100, 300000, 8)], ["tallest building", "bridge", "the line"]],
      ["Volcanoes", ["volcano", "eruption"], 68, 39000, [21, 40], 41, 30, 0.55,
        [ex("Lava meets the ocean", "Fire Earth", 5200, 280000, 4)], ["lava", "iceland", "supervolcano"], "hermes",
        "It came up next to Natural disasters: three small channels passed 200,000 views this week."],
      ["Dinosaurs", ["dinosaurs", "prehistoric animals"], 64, 35000, [18, 45], 49, 28, -0.12,
        [ex("The biggest dinosaur ever found", "Fossil Minute", 87000, 260000, 6)], ["t rex", "megalodon", "jurassic"]],
      ["Personal finance", ["personal finance", "money tips"], 52, 41000, [6, 48], 50, 19, 0.02,
        [ex("Where your paycheck goes", "Money Big", 2400000, 900000, 5)], ["side hustle", "credit card"]],
      ["Easy recipes", ["easy recipes", "quick meals"], 47, 12000, [9, 44], 46, 22, -0.31,
        [ex("Three-ingredient bread", "Pan Club", 1300000, 180000, 9)], ["air fryer", "pasta"]],
      ["Life hacks", ["life hacks", "useful tips"], 39, 8200, [7, 39], 43, 15, -0.18,
        [ex("Ten hacks for your phone", "Hack House", 3800000, 120000, 12)], ["phone", "cleaning"]],
    ];
    const niches = rows.map((r, i) => {
      const [niche, words, score, vpd, [small, known], videos, channels, change, examples, nearby, by, why] = r;
      const hist = [];
      for (let k = 13; k >= 1; k--) {  // the days before: its views a day before the change, give or take a little
        const wob = 1 + Math.sin((i + 1) * k * 0.9) * (k === 1 ? 0 : 0.06);
        hist.push([day(k), Math.max(0, Math.min(100, Math.round(score - change * 12 + Math.sin(k + i) * 2))), Math.round(vpd / (1 + change) * wob)]);
      }
      hist.push([day(0), score, vpd]);
      return { key: niche.toLowerCase().replace(/[^a-z0-9]+/g, "-"), rank: i + 1, niche, words, region: "", language: i === 2 ? "en" : "",
        length: "short", by: by || "owner", why: why || "", looked_at: iso((2 + i * 0.1) * hr), change, rising: change >= 0.5,
        stats: { videos, views_day: vpd, channels, small, known, small_views_day: Math.round(vpd * 0.7), score, thin: false,
          parts: { demand: Math.round(Math.min(1, Math.max(0, (Math.log10(vpd + 1) - 2) / 3)) * 100) / 100, room: Math.round(small / known * 100) / 100,
            spread: Math.round(channels / videos * 100) / 100 } },
        history: hist, examples, nearby, error: "" };
    });
    niches.push({ key: "unsolved-mysteries", rank: null, niche: "Unsolved mysteries", words: ["unsolved mysteries", "unexplained"], region: "", language: "",
      length: "short", by: "owner", why: "", looked_at: null, change: null, rising: false, stats: null, history: [], examples: [], nearby: [], error: "" });
    const last = t - 2 * hr;
    return { example: true, generated_at: iso(0), fleet_version: "1.20.0", writable: true, youtube_key: true, days: 14, small: 100000, every_hours: 20,
      at_hour: 7, most: 60, by_hermes_most: 12, rise: 0.5, lengths: NICHE_LENGTHS, starter: NICHE_STARTER.slice(), tiktok_trends: "",
      channels: [{ channel: "Cooking", on: "vps3" }, { channel: "History", on: "vps2" }, { channel: "Mysteries", on: "vps5" }, { channel: "Nature", on: "vps4" },
        { channel: "Space Facts", on: "vps1" }],
      nodes: Object.keys(SUBJECTS).map((name) => ({ name, subject: SUBJECTS[name], language: "" })),
      niches, last_look: new Date(last).toISOString(),
      looks: [[0, 9, 9, 0, []], [24, 9, 9, 0, []], [48, 10, 9, 0, ["Megaprojects: YouTube said HTTP 503: the service is busy, try again later"]], [72, 9, 9, 0, []]]
        .map(([back, searches, looked, waits, errors]) => ({ at: new Date(last - back * hr).toISOString(), searches, looked, waits, errors })),
      searches: { used: 9, most: 30 } };
  }
  // The lot's banner, as fleet's niches_summary: the best three niches, and when it last looked.
  function nicheSummary(d) {
    const rows = (d.niches || []).filter((n) => n.stats && n.stats.videos);
    return { key: !!d.youtube_key, count: (d.niches || []).length, last_look: d.last_look || null, errors: ((d.looks || [])[0] || {}).errors || [],
      top: rows.slice(0, 3).map((n) => ({ niche: n.niche, score: n.stats.score, views_day: n.stats.views_day, change: n.change, rising: !!n.rising })),
      searches: Object.assign({}, d.searches || { used: 0, most: 30 }) };
  }
  function exampleLot() {
    const t = Date.now(), min = 60000, iso = (back) => new Date(t - back).toISOString();
    // a finished take: started a minutes ago, finished b minutes ago
    const past = (ch, title, a, b, o) => exampleJob(ch, Object.assign({ state: "done", title, submitted_at: iso((a + 6 + (a % 4) * 5) * min),
      started_at: iso(a * min), finished_at: iso(b * min), duration_s: (a - b) * 60, exit_code: 0, pulled: true }, o));
    const claude = [{ provider: "claude", installed: true, ok: true, version: "2.1.300 (Claude Code)", auth: "oauth-token", credential_age_days: 23 }];
    const status = (o) => Object.assign({ service: "active", heartbeat_age_s: 2, paused: false, limit: null, low_disk: false,
      disk_free_gb: 71.3, disk_free_pct: 74, min_free_gb: 5, load1: 0.4, cpus: 2, mem_available_mb: 6100, mem_total_mb: 7900,
      uptime_s: 12 * 86400 + 3 * 3600, max_parallel: 1, stuck_handovers: 0, reboot_required: false, worker_version: "1.20.0",
      providers: claude, queue: {} }, o);
    const SF = "Space Facts", HI = "History", CO = "Cooking", NA = "Nature";
    const snap = {
      demo: true, generated_at: iso(6000), every: 20, fleet_version: "1.20.0",
      ideas: IDEAS.map((i) => Object.assign({}, i)), ideas_starter: true,
      trends: exampleTrends(t, iso),
      lab: { skills: 3, agents: 2, rules: 2, mcp: 1, tools_off: 2, harness: true,
        waiting: [{ n: 3, line: "turn off the tool WebSearch for Cooking", why: "Cooking jobs spent a third of their turns searching for recipes that are already in the brief", by: "Hermes" }] },
      nodes: [
        { name: "vps1", subject: SUBJECTS.vps1, channels: [SF], sessions: 1, reachable: true, status: status({ load1: 1.9 }),
          jobs: [
            exampleJob(SF, { state: "running", title: "Saturn's rings in 60 seconds", submitted_at: iso(31 * min), started_at: iso(12 * min + 41000) }),
            exampleJob(SF, { state: "inbox", title: "Europa's hidden ocean", submitted_at: iso(31 * min) }),
            exampleJob(SF, { state: "inbox", title: "The Kuiper belt", submitted_at: iso(31 * min) }),
            past(SF, "Why Mars is red", 120, 70, { pulled: false }), past(SF, "How big is the Sun?", 300, 240),
            past(SF, "How comets get their tails", 660, 612), past(SF, "Why the Moon has phases", 935, 880),
            past(SF, "The coldest place in space", 1190, 1132), past(SF, "What is a light year?", 1420, 1365),
          ] },
        { name: "vps2", subject: SUBJECTS.vps2, channels: [HI], sessions: 1, reachable: true, status: status({ load1: 1.7, disk_free_gb: 68, disk_free_pct: 71, uptime_s: 3 * 86400 }),
          jobs: [
            exampleJob(HI, { state: "running", title: "The Library of Alexandria", submitted_at: iso(52 * min), started_at: iso(47 * min + 5000), attempts: 2, limit_waits: 1 }),
            exampleJob(HI, { state: "inbox", title: "Who built the pyramids?", submitted_at: iso(52 * min) }),
            past(HI, "Ancient Olympic games", 170, 110), past(HI, "The first postal service", 360, 300),
            past(HI, "How the printing press spread", 790, 720),
            past(HI, "The Silk Road", 842, 800, { state: "failed", exit_code: 1, reason: "Claude Code exited with code 1" }),
            past(HI, "The first maps", 1075, 1012), past(HI, "Roman roads", 1330, 1270),
          ] },
        { name: "vps3", subject: SUBJECTS.vps3, channels: [CO], sessions: 1, reachable: true,
          status: status({ load1: 0.05, uptime_s: 40 * 86400, limit: { provider: "claude", kind: "weekly", message: "You've hit your weekly limit", since: (t - 120 * min) / 1000, until: (t + 38 * 60 * min) / 1000 } }),
          jobs: [
            exampleJob(CO, { state: "inbox", title: "Bread in three ingredients", submitted_at: iso(180 * min), started_at: iso(140 * min), limit_waits: 1, reason: "usage limit: You've hit your weekly limit; continues after the reset" }),
            exampleJob(CO, { state: "outgoing", title: "The perfect boiled egg", submitted_at: iso(180 * min), reason: "being handed over to vps4" }),
            past(CO, "Knife skills for beginners", 480, 300, { state: "failed", exit_code: 124, reason: "timed out after 180m" }),
            past(CO, "Crispy roast potatoes", 900, 845), past(CO, "Tomato sauce from scratch", 1150, 1090), past(CO, "Fluffy pancakes", 1400, 1340),
          ] },
        { name: "vps4", subject: SUBJECTS.vps4, channels: [NA], sessions: 1, reachable: true, status: status({ disk_free_gb: 74.9, disk_free_pct: 78, load1: 0.1, reboot_required: true,
            schedule: { open: false, kind: "gap", reason: "pause after a video", until: (t + 35 * min) / 1000, tz: "UTC",
              summary: "works around the clock; a 1h pause after each video" } }),
          jobs: [
            past(NA, "How octopuses change colour", 120, 25, { pulled: false }), past(NA, "How whales sleep", 610, 560),
            past(NA, "The secret life of bees", 1000, 950), past(NA, "Why leaves change colour", 1260, 1205),
          ] },
        { name: "vps5", subject: SUBJECTS.vps5, channels: ["Mysteries"], sessions: 1, reachable: false, error: "ssh: connect to host vps5 port 22: Connection timed out" },
      ],
    };
    snap.screenings = [];
    for (const n of snap.nodes) {
      if (!n.reachable) continue;
      recount(n);
      for (const j of n.jobs) if (j.state === "done") snap.screenings.push(screening(n, j));
    }
    snap.screenings.sort((a, b) => when(b.finished_at) - when(a.finished_at));
    snap.boxoffice = boxSummary(exampleBox(snap));  // the box office's marquee, from its own made-up numbers
    snap.niches = nicheSummary(exampleNiches());  // the biplane's banner, from its own made-up niches
    busy(snap);
    return snap;
  }
  const screening = (n, j) => ({ node: n.name, id: j.id, channel: j.channel, title: j.title, finished_at: j.finished_at, video: null, poster: null, example: true });
  function recount(n) {  // the queue as the worker would count it
    const c = (s) => n.jobs.filter((j) => j.state === s).length;
    n.status.queue = { inbox: c("inbox"), running: c("running"), done: c("done"), failed: c("failed"), unpulled: n.jobs.filter((j) => j.state === "done" && !j.pulled).length };
  }
  function busy(snap) {  // what each example session is doing, a new step every 40 seconds
    const t = Date.now();
    for (const n of snap.nodes) {
      if (!n.reachable) continue;
      n.activity = {};
      for (const j of n.jobs.filter((x) => x.state === "running")) {
        const k = Math.floor((t - when(j.started_at)) / 40000);
        n.activity[j.id] = Object.assign({ mtime: (t - 4000 - (k % 3) * 5000) / 1000 }, STEPS[Math.max(0, k) % STEPS.length]);
      }
    }
  }
  let turn = 0;
  function move(snap) {  // one stage moves on: its take ends, its next script starts or one comes in
    const t = Date.now(), iso = (x) => new Date(x).toISOString();
    for (const n of snap.nodes) {  // an example pause that is over ends
      const s = n.status && n.status.schedule;
      if (s && s.until && Number(s.until) * 1000 <= t) n.status.schedule = null;
    }
    const open = snap.nodes.filter((n) => n.reachable && !(n.status.limit && Number(n.status.limit.until) * 1000 > t)
      && !(n.status.schedule && n.status.schedule.open === false));
    if (!open.length) return;
    const n = open[turn++ % open.length], ch = n.channels[0], list = TITLES[ch] || [ch + " #" + (turn + 1)];
    const fresh = () => exampleJob(ch, { state: "inbox", title: list[(made + turn) % list.length], submitted_at: iso(t - 60000) });
    const run = n.jobs.find((j) => j.state === "running");
    if (run) {
      Object.assign(run, { state: "done", finished_at: iso(t), duration_s: Math.round((t - when(run.started_at)) / 1000), exit_code: 0 });
      snap.screenings.unshift(screening(n, run));
      snap.screenings.length = Math.min(snap.screenings.length, 24);
    }
    let next = n.jobs.find((j) => j.state === "inbox");
    if (!run && !next) { next = fresh(); n.jobs.unshift(next); }
    if (next) Object.assign(next, { state: "running", started_at: iso(t) });
    if (run && n.jobs.filter((j) => j.state === "inbox").length < 1) n.jobs.unshift(fresh());
    n.jobs = n.jobs.filter((j) => j.state !== "done" && j.state !== "failed" || when(j.finished_at) > t - DAY_MS).slice(0, 14);
    recount(n);
  }

  // Calls onLook(snapshot, contact) after every look at the lot: every 5 seconds from
  // fleet studio on your PC, or every 20 seconds for the example (which moves on every 75).
  function watch(onLook) {
    if (LIVE) {
      let snap = null;
      const poll = async () => {
        let contact = true;
        try {
          const r = await fetch("api/studio", { cache: "no-store" });
          if (!r.ok) throw new Error("HTTP " + r.status);
          snap = await r.json();
        } catch (e) {
          contact = false;
        }
        onLook(snap, contact);
      };
      poll();
      setInterval(poll, POLL_MS);
    } else {
      const snap = exampleLot();
      const look = () => { snap.generated_at = new Date().toISOString(); busy(snap); onLook(snap, true); };
      onLook(snap, true);
      setInterval(look, 20000);
      setInterval(() => { move(snap); look(); }, 75000);
    }
  }

  window.FleetStudio = { LIVE, POLL_MS, DAY_MS, now, setNow, when, ago, span, timecode, clock, localTimes, hueOf, stageNo, stageHue, STAGE_HUES, plural,
    VERBS, activityText, crewKind, jobsOf, claudeOf, limitOf, scheduleOf, offNote, finishedSince, stageState, makesOf, at, spans, strip, play, exampleLot, exampleSteps: (n) => busy({ nodes: [n] }), exampleBox, boxBest, boxSummary, boxZeppelin, exampleNiches, nicheSummary, watch };
})();
