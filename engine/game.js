(function () {
  "use strict";
  const S = window.PL_SPEC, L = S.level, P = S.palette, A = window.PLArt, C = window.PLCore;
  const cv = document.getElementById("c"), x = cv.getContext("2d");
  const FONT = '"Lilita One","Arial Rounded MT Bold",system-ui,sans-serif';
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  let W = 0, H = 0, D = 1, G = {}, bg = null;
  let board, peril, tiles, parts, floats, busy, drag, shake, state = "boot", stateAt = 0, T = 0, last = 0, paused = false;
  let touched = false, tries = 0, idle = 0, seed = L.seed, buttons = [], texts = [], frames = [];
  const events = [];
  const log = (name) => events.push({ name, t: +T.toFixed(2) });

  // ---- audio: synthesised, and silent until the first touch -------------------------------
  let ac = null;
  function tone(f, d = 0.12, type = "triangle", v = 0.12, to = f) {
    if (!ac || paused) return;
    const o = ac.createOscillator(), g = ac.createGain(), n = ac.currentTime;
    o.type = type; o.frequency.setValueAtTime(f, n); o.frequency.exponentialRampToValueAtTime(to, n + d);
    g.gain.setValueAtTime(v, n); g.gain.exponentialRampToValueAtTime(0.001, n + d);
    o.connect(g).connect(ac.destination); o.start(n); o.stop(n + d);
  }
  function firstTouch() {
    if (touched) return;
    touched = true; log("first_touch");
    try { ac = new (window.AudioContext || window.webkitAudioContext)(); } catch (e) { /* stay silent */ }
  }

  // ---- layout ------------------------------------------------------------------------------
  function resize() {
    D = Math.min(window.devicePixelRatio || 1, 2);
    W = window.innerWidth; H = window.innerHeight;
    cv.width = W * D; cv.height = H * D;
    const land = W > H, pad = Math.min(W, H) * 0.03, safe = Math.max(14, H * 0.025);
    if (land) {
      const s = Math.min((H - safe * 2 - pad) / L.rows, (W * 0.48) / L.cols);
      const bw = s * L.cols, bh = s * L.rows;
      G = { land, s, bx: W - bw - pad * 2, by: (H - bh) / 2, scene: [0, 0, W - bw - pad * 4, H] };
    } else {
      const s = Math.min((W - pad * 2.6) / L.cols, (H * 0.5) / L.rows);
      const bw = s * L.cols, bh = s * L.rows;
      G = { land, s, bx: (W - bw) / 2, by: H - bh - safe - pad, scene: [0, 0, W, H - bh - safe - pad * 2.4] };
    }
    G.pad = pad; G.safe = safe; G.bw = G.s * L.cols; G.bh = G.s * L.rows;
    sprites = null;
  }
  let sprites = null;
  function sprite(k, blast) {
    if (!sprites) sprites = {};
    const key = k + (blast ? "b" : "");
    if (!sprites[key]) {
      const o = document.createElement("canvas"), n = Math.ceil(G.s * D);
      o.width = o.height = n;
      const c = o.getContext("2d");
      c.translate(n / 2, n * 0.48); A.tile(c, k, n * 0.36, blast);
      sprites[key] = o;
    }
    return sprites[key];
  }

  // ---- round -------------------------------------------------------------------------------
  function round() {
    board = new C.Board(L.cols, L.rows, L.kinds, seed, L.goal_kind);
    peril = new C.Peril(L);
    tiles = new Map(); parts = []; floats = []; busy = 0; drag = null; shake = 0; idle = 0;
    sync(true); go("play"); log("start");
  }
  function go(s) { state = s; stateAt = T; }
  function sync(first) {
    const seen = new Set();
    for (let r = 0; r < L.rows; r++)
      for (let c = 0; c < L.cols; c++) {
        const t = board.g[r][c];
        seen.add(t.id);
        let v = tiles.get(t.id);
        if (!v) { v = { x: c, y: first ? r - L.rows - c * 0.35 : t.from !== undefined ? t.from : r, v: 0, pop: t.blast ? 0.4 : 0 }; tiles.set(t.id, v); }
        Object.assign(v, { tx: c, ty: r, k: t.k, blast: t.blast });
      }
    for (const id of [...tiles.keys()]) if (!seen.has(id)) tiles.delete(id);
  }
  const inB = (r, c) => r >= 0 && c >= 0 && r < L.rows && c < L.cols;
  function trySwap(a, b) {
    if (busy > 0 || state !== "play" || !inB(...b)) return;
    idle = 0;
    board.swap(a, b); sync();
    if (!board.runs().length) {
      busy = 0.3; tone(180, 0.12, "square", 0.05, 120); log("bad_swap");
      later(0.16, () => { board.swap(a, b); sync(); });
      return;
    }
    log("match"); busy = 9;
    later(0.17, () => cascade([a, b], 0));
  }
  const timers = [];
  const later = (d, f) => timers.push({ at: T + d, f });
  function cascade(focus, depth) {
    if (state !== "play") return;
    const s = board.step(focus);
    if (!s) { if (board.ensurePlayable()) sync(); busy = 0; return; }
    const kinds = s.cleared.map((q) => q.k);
    for (const q of s.cleared) {
      const px = G.bx + (q.c + 0.5) * G.s, py = G.by + (q.r + 0.5) * G.s, col = A.TILES[q.k];
      for (let i = 0; i < 6; i++) { const a = Math.random() * 7, v = G.s * (1.5 + Math.random() * 3); parts.push({ x: px, y: py, vx: Math.cos(a) * v, vy: Math.sin(a) * v - G.s * 1.5, r: G.s * (0.05 + Math.random() * 0.08), col: col[i % 2], life: 0.55, age: 0 }); }
      if (q.k === L.goal_kind) floats.push({ x: px, y: py, k: q.k, age: -Math.random() * 0.12 });
    }
    peril.clear(kinds);
    if (s.cleared.some((q) => q.blast)) shake = 0.35;
    const cheer = kinds.length >= 7 || depth > 1 ? "Amazing!" : kinds.length >= 4 || depth ? "Great!" : null;
    if (cheer) floats.push({ text: cheer, x: G.bx + G.bw / 2, y: G.by + G.bh * 0.4, age: 0 });
    [0, 4, 7].forEach((n, i) => later(i * 0.05, () => tone(392 * 2 ** ((n + depth * 2) / 12), 0.16)));
    sync();
    later(0.4, () => cascade(null, depth + 1));
  }
  function finish(result) {
    if (state !== "play") return;
    tries++; log(result); go(result); busy = 0;
    if (result === "win") [0, 4, 7, 12].forEach((n, i) => later(i * 0.11, () => tone(523 * 2 ** (n / 12), 0.25)));
    else { shake = 0.5; tone(300, 0.6, "sawtooth", 0.08, 70); }
  }
  function store() { log("cta"); window.PLNet.store(); }
  function retry() { seed += 1; log("retry"); round(); }

  // ---- input -------------------------------------------------------------------------------
  const at = (e) => [Math.floor((e.clientY - G.by) / G.s), Math.floor((e.clientX - G.bx) / G.s)];
  cv.addEventListener("pointerdown", (e) => {
    if (state === "boot" || paused) return;
    firstTouch();
    for (const b of buttons) if (e.clientX >= b.x && e.clientX <= b.x + b.w && e.clientY >= b.y && e.clientY <= b.y + b.h) { drag = { btn: b }; return; }
    const p = at(e);
    if (state === "play" && inB(...p)) {
      if (drag && drag.sel && Math.abs(drag.sel[0] - p[0]) + Math.abs(drag.sel[1] - p[1]) === 1) { const s = drag.sel; drag = null; trySwap(s, p); return; }
      drag = { p, x: e.clientX, y: e.clientY };
    }
  });
  cv.addEventListener("pointermove", (e) => {
    if (!drag || !drag.p) return;
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (Math.max(Math.abs(dx), Math.abs(dy)) < G.s * 0.35) return;
    const p = drag.p, q = Math.abs(dx) > Math.abs(dy) ? [p[0], p[1] + Math.sign(dx)] : [p[0] + Math.sign(dy), p[1]];
    drag = null; trySwap(p, q);
  });
  window.addEventListener("pointerup", (e) => {
    if (drag && drag.btn) {
      const b = drag.btn; drag = null;
      if (e.clientX >= b.x && e.clientX <= b.x + b.w && e.clientY >= b.y && e.clientY <= b.y + b.h && buttons.some((q) => q.id === b.id)) b.act();
    } else if (drag && drag.p) drag = { sel: drag.p };
  });

  // ---- drawing -----------------------------------------------------------------------------
  function fit(str, size, max) {
    x.font = `${size}px ${FONT}`;
    const w = x.measureText(str).width;
    return w > max ? (size * max) / w : size;
  }
  function wrap(str, size, max) {
    x.font = `${size}px ${FONT}`;
    const out = [];
    let line = "";
    for (const w of str.split(" ")) {
      if (line && x.measureText(line + " " + w).width > max) { out.push(line); line = w; } else line = line ? line + " " + w : w;
    }
    return out.concat(line);
  }
  function label(id, str, cx, cy, size, max, fill = "#fff", maxLines = 1) {
    let lines = [str];
    if (maxLines > 1) { while ((lines = wrap(str, size, max)).length > maxLines && size > 10) size *= 0.94; }
    size = Math.min(...lines.map((l) => fit(l, size, max)));
    x.font = `${size}px ${FONT}`; x.textAlign = "center"; x.textBaseline = "middle"; x.lineJoin = "round";
    let w = 0;
    lines.forEach((l, i) => {
      const y = cy + (i - (lines.length - 1) / 2) * size * 1.12;
      x.lineWidth = size * 0.24; x.strokeStyle = P.ink; x.strokeText(l, cx, y + size * 0.05);
      x.fillStyle = fill; x.fillText(l, cx, y);
      w = Math.max(w, x.measureText(l).width);
    });
    const h = lines.length * size * 1.12;
    texts.push({ id, text: str, x: cx - w / 2, y: cy - h / 2, w, h, size });
  }
  function button(id, str, cx, cy, w, h, act, col) {
    const k = 1 + Math.sin(T * 5) * 0.025;
    w *= k; h *= k;
    x.save(); x.lineWidth = h * 0.07;
    x.fillStyle = "rgba(0,0,0,.35)"; x.beginPath(); x.roundRect(cx - w / 2, cy - h / 2 + h * 0.12, w, h, h * 0.32); x.fill();
    const g = x.createLinearGradient(0, cy - h / 2, 0, cy + h / 2); g.addColorStop(0, col[0]); g.addColorStop(1, col[1]);
    x.fillStyle = g; x.strokeStyle = P.ink; x.beginPath(); x.roundRect(cx - w / 2, cy - h / 2, w, h, h * 0.32); x.fill(); x.stroke();
    x.fillStyle = "rgba(255,255,255,.3)"; x.beginPath(); x.roundRect(cx - w * 0.45, cy - h * 0.4, w * 0.9, h * 0.3, h * 0.15); x.fill();
    x.restore();
    label(id, str, cx, cy, h * 0.46, w * 0.84);
    buttons.push({ id, x: cx - w / 2, y: cy - h / 2, w, h, act });
  }
  function scene() {
    const [sx, sy, sw, sh] = G.scene, d = peril.danger;
    x.save(); x.beginPath(); x.rect(sx, sy, sw, sh); x.clip(); x.translate(sx, sy);
    if (bg) {
      const k = Math.max(sw / bg.width, sh / bg.height) * 1.06;
      x.drawImage(bg, (sw - bg.width * k) / 2 + Math.sin(T * 0.4) * sw * 0.015, (sh - bg.height * k) * 0.6, bg.width * k, bg.height * k);
      x.fillStyle = "rgba(8,14,40,.12)"; x.fillRect(0, 0, sw, sh);
    } else A.backdrop(x, sw, sh, P, T);
    const u = Math.min(sh * 0.6, sw * 0.72), foot = sh * 0.88;
    x.save(); x.translate(sw / 2, foot); A.crate(x, u * 0.62, sh * 0.2); x.restore();
    const mood = state === "win" ? "happy" : state === "lose" ? "sad" : d > 0.62 ? "panic" : d > 0.3 ? "worried" : "calm";
    // The end card has its own Otto, so the one in the scene leaves when it opens.
    if (state === "play" || T - stateAt < 0.7) { x.save(); x.translate(sw / 2, foot + 2); A.otto(x, u, T, mood); x.restore(); }
    x.save();
    const hd = state === "win" ? Math.max(0.05, d - (T - stateAt) * 0.9) : d;
    window.PL_HAZARD(x, sw, sh, T, hd);
    x.restore();
    if (d > 0.6 && state === "play") {
      const g = x.createRadialGradient(sw / 2, sh / 2, sh * 0.3, sw / 2, sh / 2, Math.max(sw, sh) * 0.75);
      g.addColorStop(0, "rgba(255,30,30,0)"); g.addColorStop(1, `rgba(255,30,30,${(d - 0.6) * (0.8 + 0.4 * Math.sin(T * 9))})`);
      x.fillStyle = g; x.fillRect(0, 0, sw, sh);
    }
    x.restore();
    return { sx, sy, sw, sh, d };
  }
  function hud({ sx, sy, sw, sh, d }) {
    const top = sy + G.safe, hs = Math.min(sw * 0.105, sh * 0.11);
    label("headline", S.headline, sx + sw / 2, top + hs * 1.0, hs, sw * 0.9, "#fff", 2);
    // danger meter
    const bw = Math.min(sw * 0.62, 340), bh = Math.max(13, sh * 0.035), by = top + hs * 2.45, bx = sx + sw * 0.5 - bw / 2;
    x.lineWidth = bh * 0.25; x.strokeStyle = P.ink; x.fillStyle = "rgba(10,16,44,.75)";
    x.beginPath(); x.roundRect(bx, by, bw, bh, bh / 2); x.fill(); x.stroke();
    x.save(); x.beginPath(); x.roundRect(bx, by, bw, bh, bh / 2); x.clip();
    x.fillStyle = `hsl(${clamp(120 - d * 125, 0, 120)},85%,52%)`; x.fillRect(bx, by, bw * d, bh);
    x.fillStyle = "rgba(255,255,255,.35)"; x.fillRect(bx, by, bw * d, bh * 0.35); x.restore();
    // goal
    const gs = Math.max(30, Math.min(sw * 0.13, sh * 0.13)), gx = sx + sw - gs * 0.95, gy = sy + sh - gs * (G.land ? 1.1 : 0.85);
    x.fillStyle = "rgba(10,16,44,.72)"; x.strokeStyle = P.ink; x.lineWidth = 3;
    x.beginPath(); x.roundRect(gx - gs * 0.75, gy - gs * 0.62, gs * 1.5, gs * 1.24, gs * 0.28); x.fill(); x.stroke();
    x.drawImage(sprite(L.goal_kind), gx - gs * 0.72, gy - gs * 0.42, gs * 0.85, gs * 0.85);
    label("goal", String(Math.max(0, L.goal_count - peril.got)), gx + gs * 0.38, gy, gs * 0.55, gs * 0.7);
    G.goal = [gx - gs * 0.3, gy];
  }
  function grid(dt) {
    const p = G.s * 0.12;
    x.fillStyle = P.panel; x.strokeStyle = P.ink; x.lineWidth = Math.max(3, G.s * 0.07);
    x.beginPath(); x.roundRect(G.bx - p, G.by - p, G.bw + p * 2, G.bh + p * 2, G.s * 0.25); x.fill(); x.stroke();
    for (let r = 0; r < L.rows; r++) for (let c = 0; c < L.cols; c++) {
      x.fillStyle = (r + c) % 2 ? "rgba(255,255,255,.10)" : "rgba(255,255,255,.17)";
      x.beginPath(); x.roundRect(G.bx + c * G.s + 1, G.by + r * G.s + 1, G.s - 2, G.s - 2, G.s * 0.16); x.fill();
    }
    x.save(); x.beginPath(); x.rect(G.bx - p, G.by - p, G.bw + p * 2, G.bh + p * 2); x.clip();
    const sel = drag && (drag.sel || drag.p);
    for (const v of tiles.values()) {
      v.x += (v.tx - v.x) * Math.min(1, dt * 18);
      if (v.y < v.ty - 0.001) { v.v += dt * 55; v.y = Math.min(v.ty, v.y + v.v * dt); if (v.y === v.ty) { v.pop = 0.16; v.v = 0; } }
      else { v.y += (v.ty - v.y) * Math.min(1, dt * 18); v.v = 0; }
      v.pop = Math.max(0, v.pop - dt);
      const on = sel && v.ty === sel[0] && v.tx === sel[1], q = Math.sin(v.pop * 20) * 0.1, n = G.s * (on ? 1.12 : 1);
      x.save(); x.translate(G.bx + (v.x + 0.5) * G.s, G.by + (v.y + 0.5) * G.s); x.scale(1 + q, 1 - q);
      x.drawImage(sprite(v.k, v.blast), -n / 2, -n / 2, n, n); x.restore();
    }
    x.restore();
    // coach mark: points at a goal match until the player acts, and again after 4s idle
    if (state === "play" && busy <= 0 && T - stateAt > 0.7 && (!touched || idle > 4)) {
      const m = hint(), k = (Math.sin(T * 4 - 1.5) + 1) / 2;
      const fx = G.bx + (m.a[1] + 0.5 + (m.b[1] - m.a[1]) * k) * G.s, fy = G.by + (m.a[0] + 0.5 + (m.b[0] - m.a[0]) * k) * G.s;
      x.strokeStyle = "#fff"; x.lineWidth = G.s * 0.07;
      const r0 = Math.min(m.a[0], m.b[0]), c0 = Math.min(m.a[1], m.b[1]);
      x.beginPath(); x.roundRect(G.bx + c0 * G.s, G.by + r0 * G.s, G.s * (1 + Math.abs(m.a[1] - m.b[1])), G.s * (1 + Math.abs(m.a[0] - m.b[0])), G.s * 0.2); x.stroke();
      hand(fx, fy, G.s * 0.95);
    }
  }
  function hand(px, py, s) {
    x.save(); x.translate(px, py); x.rotate(-0.35); x.scale(s, s);
    x.lineWidth = 0.06; x.strokeStyle = P.ink; x.fillStyle = "#fff"; x.lineJoin = "round";
    x.beginPath(); x.roundRect(-0.1, 0, 0.2, 0.62, 0.1); x.roundRect(-0.12, 0.38, 0.56, 0.5, 0.16); x.stroke(); x.fill();
    x.beginPath(); for (const i of [0.1, 0.24, 0.37]) { x.moveTo(i, 0.42); x.lineTo(i, 0.55); } x.lineWidth = 0.035; x.stroke();
    x.restore();
  }
  function hint() {
    const all = board.moves();
    return all.filter((m) => m.kinds.includes(L.goal_kind)).sort((a, b) => b.size - a.size)[0] || all[0];
  }
  function fx(dt) {
    for (const p of parts) { p.age += dt; p.vy += G.s * 14 * dt; p.x += p.vx * dt; p.y += p.vy * dt; x.globalAlpha = clamp(1 - p.age / p.life, 0, 1); x.fillStyle = p.col; x.beginPath(); x.arc(p.x, p.y, p.r, 0, 7); x.fill(); }
    x.globalAlpha = 1; parts = parts.filter((p) => p.age < p.life);
    for (const f of floats) {
      f.age += dt;
      if (f.text) { const k = clamp(f.age * 7, 0, 1); x.globalAlpha = clamp(3 - f.age * 3, 0, 1); label("cheer", f.text, f.x, f.y - f.age * G.s * 0.7, G.s * 0.85 * k + 1, G.bw * 0.9, "#ffe14d"); x.globalAlpha = 1; }
      else if (f.age > 0) { const k = Math.min(1, f.age / 0.55), e = k * k * (3 - 2 * k), n = G.s * (0.9 - e * 0.35); x.drawImage(sprite(f.k), f.x + (G.goal[0] - f.x) * e - n / 2, f.y + (G.goal[1] - f.y) * e - Math.sin(e * 3.14) * G.s - n / 2, n, n); }
    }
    floats = floats.filter((f) => f.age < (f.text ? 1 : 0.55));
  }
  function endcard() {
    const k = clamp((T - stateAt - 0.7) * 3, 0, 1);
    if (!k) return;
    const win = state === "win", m = Math.min(W, H);
    x.fillStyle = `rgba(8,12,38,${0.62 * k})`; x.fillRect(0, 0, W, H);
    const cx = W / 2, u = Math.min(H * (G.land ? 0.44 : 0.3), W * 0.6);
    if (win) { x.save(); x.translate(cx, H * (G.land ? 0.36 : 0.36)); x.rotate(T * 0.25); x.fillStyle = "rgba(255,226,110,.16)"; for (let i = 0; i < 10; i++) { x.rotate(Math.PI / 5); x.beginPath(); x.moveTo(0, 0); x.lineTo(-m * 0.1, -m * 0.75); x.lineTo(m * 0.1, -m * 0.75); x.fill(); } x.restore(); }
    x.save(); x.translate(cx, H * (G.land ? 0.62 : 0.5)); A.otto(x, u, T, win ? "happy" : "sad"); x.restore();
    if (k < 1) return;
    label("result", win ? S.win_line : S.fail_line, cx, H * (G.land ? 0.12 : 0.14), m * 0.105, W * 0.88, win ? "#ffe14d" : "#fff", 2);
    const bw = Math.min(W * 0.74, 360), bh = clamp(m * 0.15, 48, 74), y = H * (G.land ? 0.74 : 0.62);
    const green = ["#7be04a", "#2f9e2b"], blue = ["#5cb8ff", "#1a6fd6"];
    // Store buttons only exist after the player has interacted with the game.
    if (win || tries > 1) { if (touched) button("cta", S.cta, cx, y, bw, bh, store, green); else button("retry", "Play", cx, y, bw, bh, retry, green); }
    else {
      const off = G.land ? bw * 0.54 : 0, dy = G.land ? 0 : bh * 1.35;
      if (touched) { button("retry", "Try again", cx - off, y, bw, bh, retry, green); button("cta", S.cta, cx + off, y + dy, bw * 0.86, bh * 0.86, store, blue); }
      else button("retry", "Try again", cx, y, bw, bh, retry, green);
    }
  }
  function frame(now) {
    requestAnimationFrame(frame);
    const real = (now - last) / 1000; last = now;
    if (paused || state === "boot") return;
    if (W !== window.innerWidth || H !== window.innerHeight) resize();
    const dt = Math.min(0.05, real), t0 = performance.now();
    T += dt; idle += dt; busy = Math.max(0, busy - dt); shake = Math.max(0, shake - dt);
    for (let i = timers.length - 1; i >= 0; i--) if (timers[i].at <= T) timers.splice(i, 1)[0].f();
    if (state === "play") { peril.tick(dt); if (peril.over) { const r = peril.over; finish(r); } }
    buttons = []; texts = [];
    x.setTransform(D, 0, 0, D, 0, 0);
    const g = x.createLinearGradient(0, 0, 0, H); g.addColorStop(0, P.sky_top); g.addColorStop(1, P.panel); x.fillStyle = g; x.fillRect(0, 0, W, H);
    if (shake) x.translate(Math.sin(T * 70) * shake * 14, Math.cos(T * 61) * shake * 10);
    const s = scene();
    if (state === "play") hud(s);
    grid(dt); fx(dt);
    if (state !== "play") endcard();
    frames.push(performance.now() - t0); if (frames.length > 600) frames.shift();
  }

  // Read-only probe used by the QA bot. It ships in every build, so what was tested is
  // byte-for-byte what is exported.
  window.__pl = {
    get state() { return state; }, get danger() { return peril ? peril.danger : 0; }, get busy() { return busy > 0; }, get got() { return peril.got; },
    get tries() { return tries; }, get time() { return T; }, get audio() { return ac ? ac.state : "none"; }, get paused() { return paused; },
    events, get texts() { return texts; }, get frames() { return frames; },
    get buttons() { return buttons.map(({ id, x, y, w, h }) => ({ id, x, y, w, h })); },
    get board() { return { x: G.bx, y: G.by, w: G.bw, h: G.bh, cell: G.s }; }, get scene() { return G.scene; },
    hint: () => hint(),
  };

  resize();
  const boot = () => window.PLNet.start(() => { last = performance.now(); round(); });
  window.PLNet.onView((v) => { paused = !v; last = performance.now(); if (ac) v ? ac.resume() : ac.suspend(); });
  requestAnimationFrame((n) => { last = n; frame(n); });
  const img = new Promise((ok) => {
    const src = (window.PL_ASSETS || {}).background;
    if (!src) return ok();
    const i = new Image(); i.onload = () => { bg = i; ok(); }; i.onerror = ok; i.src = src;
  });
  const font = document.fonts ? document.fonts.load(`20px "Lilita One"`).catch(() => {}) : null;
  Promise.all([img, font]).then(boot);
})();
