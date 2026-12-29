// House art, drawn in code: the tiles and Otto, the character. Locked on purpose, so every
// generated variant stays on-model and one build can animate any mood without extra assets.
(function () {
  "use strict";
  const INK = "#3b2417";
  const TILES = [
    ["#ff8fb1", "#e0457b"], // shell
    ["#ffc24d", "#f07f13"], // starfish
    ["#8fe06a", "#2f9e44"], // kelp leaf
    ["#7fdcff", "#1787e0"], // drop
    ["#d3a6ff", "#8443d6"], // pearl gem
  ];
  function shape(c, k, s) {
    c.beginPath();
    if (k === 0) {
      c.moveTo(0, s * 0.8);
      c.bezierCurveTo(-s * 0.4, s * 0.72, -s * 1.1, s * 0.1, -s * 0.82, -s * 0.35);
      for (let i = 0; i < 4; i++) {
        const a = -0.82 + i * 0.41;
        c.quadraticCurveTo(s * (a + 0.13) * 1.05, -s * (1.02 - Math.abs(a + 0.2) * 0.35), s * (a + 0.41), -s * (i === 3 ? 0.35 : 0.68));
      }
      c.bezierCurveTo(s * 1.1, s * 0.1, s * 0.4, s * 0.72, 0, s * 0.8);
    } else if (k === 1) {
      for (let i = 0; i < 5; i++) {
        const a = -Math.PI / 2 + (i * 2 * Math.PI) / 5, b = a + Math.PI / 5;
        const p = [Math.cos(a - 0.2) * s, Math.sin(a - 0.2) * s], q = [Math.cos(a + 0.2) * s, Math.sin(a + 0.2) * s];
        i ? c.lineTo(...p) : c.moveTo(...p);
        c.quadraticCurveTo(Math.cos(a) * s * 1.18, Math.sin(a) * s * 1.18, ...q);
        c.lineTo(Math.cos(b) * s * 0.55, Math.sin(b) * s * 0.55);
      }
    } else if (k === 2) {
      c.moveTo(-s * 0.72, s * 0.78);
      c.bezierCurveTo(-s * 1.05, -s * 0.35, -s * 0.1, -s * 0.95, s * 0.85, -s * 0.85);
      c.bezierCurveTo(s * 1.0, s * 0.15, s * 0.3, s * 1.0, -s * 0.72, s * 0.78);
    } else if (k === 3) {
      c.moveTo(0, -s);
      c.bezierCurveTo(s * 0.25, -s * 0.45, s * 0.8, -s * 0.05, s * 0.74, s * 0.35);
      c.bezierCurveTo(s * 0.66, s * 1.02, -s * 0.66, s * 1.02, -s * 0.74, s * 0.35);
      c.bezierCurveTo(-s * 0.8, -s * 0.05, -s * 0.25, -s * 0.45, 0, -s);
    } else {
      const p = [[-0.5, -0.78], [0.5, -0.78], [0.95, -0.2], [0, 0.88], [-0.95, -0.2]];
      p.forEach(([x, y], i) => (i ? c.lineTo(x * s, y * s) : c.moveTo(x * s, y * s)));
    }
    c.closePath();
  }
  function tile(c, k, s, blast) {
    c.save();
    c.lineJoin = "round";
    const [hi, lo] = TILES[k];
    c.save();
    c.translate(0, s * 0.1);
    shape(c, k, s); c.fillStyle = "rgba(10,20,50,.35)"; c.fill();
    c.restore();
    const g = c.createLinearGradient(0, -s, 0, s);
    g.addColorStop(0, hi); g.addColorStop(1, lo);
    shape(c, k, s); c.fillStyle = g; c.fill();
    c.save(); c.clip();
    c.strokeStyle = "rgba(255,255,255,.35)"; c.lineWidth = s * 0.09; c.lineCap = "round";
    c.beginPath();
    if (k === 0) for (const x of [-0.5, -0.17, 0.17, 0.5]) { c.moveTo(0, s * 0.7); c.lineTo(x * s * 1.1, -s * 0.5); }
    if (k === 2) { c.moveTo(-s * 0.6, s * 0.65); c.quadraticCurveTo(-s * 0.1, 0, s * 0.6, -s * 0.6); }
    if (k === 4) { c.moveTo(-s, -s * 0.2); c.lineTo(s, -s * 0.2); c.moveTo(-s * 0.4, -s * 0.2); c.lineTo(0, s * 0.8); c.lineTo(s * 0.4, -s * 0.2); c.lineTo(0, -s * 0.78); c.lineTo(-s * 0.4, -s * 0.2); }
    c.stroke();
    if (k === 1) { c.fillStyle = "rgba(255,255,255,.55)"; for (let i = 0; i < 5; i++) { const a = -Math.PI / 2 + (i * 2 * Math.PI) / 5; c.beginPath(); c.arc(Math.cos(a) * s * 0.55, Math.sin(a) * s * 0.55, s * 0.08, 0, 7); c.fill(); } }
    c.fillStyle = "rgba(255,255,255,.55)";
    c.beginPath(); c.ellipse(-s * 0.33, -s * 0.38, s * 0.2, s * 0.11, -0.6, 0, 7); c.fill();
    c.restore();
    shape(c, k, s); c.strokeStyle = lo; c.lineWidth = s * 0.08; c.stroke();
    if (blast) {
      c.strokeStyle = "#fff"; c.lineWidth = s * 0.17; c.lineCap = "round";
      c.shadowColor = "#fff6c0"; c.shadowBlur = s * 0.5;
      c.beginPath(); c.moveTo(-s * 0.45, 0); c.lineTo(s * 0.45, 0); c.moveTo(0, -s * 0.45); c.lineTo(0, s * 0.45); c.stroke();
    }
    c.restore();
  }

  // Otto the lighthouse otter. Origin at his feet, `u` is his height. mood: calm|worried|panic|happy|sad
  function otto(c, u, t, mood) {
    const panic = mood === "panic", happy = mood === "happy", worried = mood === "worried", sad = mood === "sad";
    const bob = Math.sin(t * (panic ? 16 : happy ? 9 : 3)) * u * (panic ? 0.008 : happy ? 0.03 : 0.008);
    const fur = "#a9683d", dark = "#7d4727", cream = "#f6ddb8", coat = "#ffc931", coatD = "#e79a12";
    const blob = (x, y, rx, ry, rot, fill, line = true) => {
      c.beginPath(); c.ellipse(x * u, y * u, rx * u, ry * u, rot, 0, 7); c.fillStyle = fill; c.fill();
      if (line) c.stroke();
    };
    c.save();
    c.lineWidth = u * 0.018; c.strokeStyle = INK; c.lineJoin = c.lineCap = "round";
    c.fillStyle = "rgba(10,15,40,.3)"; c.beginPath(); c.ellipse(0, 0, u * 0.3, u * 0.05, 0, 0, 7); c.fill();
    // tail
    c.beginPath(); c.moveTo(u * 0.12, -u * 0.12);
    c.quadraticCurveTo(u * 0.42, -u * 0.02, u * (0.45 + Math.sin(t * 5) * 0.03), -u * 0.24);
    c.quadraticCurveTo(u * 0.32, -u * 0.12, u * 0.16, -u * 0.24); c.closePath(); c.fillStyle = dark; c.fill(); c.stroke();
    blob(-0.12, -0.03, 0.1, 0.045, 0, dark); blob(0.12, -0.03, 0.1, 0.045, 0, dark);
    c.translate(0, -Math.abs(happy ? bob * 2 : 0));
    // coat
    c.beginPath(); c.moveTo(-u * 0.16, -u * 0.46);
    c.bezierCurveTo(-u * 0.25, -u * 0.3, -u * 0.27, -u * 0.16, -u * 0.25, -u * 0.07);
    c.quadraticCurveTo(0, -u * 0.02, u * 0.25, -u * 0.07);
    c.bezierCurveTo(u * 0.27, -u * 0.16, u * 0.25, -u * 0.3, u * 0.16, -u * 0.46); c.closePath();
    const cg = c.createLinearGradient(-u * 0.2, 0, u * 0.25, 0); cg.addColorStop(0, coat); cg.addColorStop(1, coatD);
    c.fillStyle = cg; c.fill(); c.stroke();
    c.beginPath(); c.moveTo(0, -u * 0.44); c.lineTo(0, -u * 0.045); c.stroke();
    for (const y of [0.3, 0.2, 0.11]) { blob(0.05, -y, 0.017, 0.017, 0, INK, false); }
    // arms
    const arm = (sx) => {
      const up = panic || happy;
      const wave = Math.sin(t * (panic ? 18 : 9) + sx) * 0.05;
      const hx = up ? sx * (0.36 + wave) : worried ? sx * 0.1 : sx * 0.29, hy = up ? -0.66 - wave : worried ? -0.36 : -0.2;
      c.beginPath(); c.moveTo(sx * u * 0.16, -u * 0.39);
      c.quadraticCurveTo(sx * u * 0.36, -u * (up ? 0.42 : 0.3), hx * u, hy * u);
      c.lineWidth = u * 0.115; c.strokeStyle = INK; c.stroke();
      c.lineWidth = u * 0.085; c.strokeStyle = sx < 0 ? coat : coatD; c.stroke();
      c.lineWidth = u * 0.018; c.strokeStyle = INK;
      blob(hx, hy, 0.052, 0.052, 0, fur);
    };
    if (!worried) { arm(-1); arm(1); }
    // head
    c.save(); c.translate(0, -u * 0.6 + bob); c.rotate(panic ? Math.sin(t * 22) * 0.05 : sad ? 0.12 : Math.sin(t * 2) * 0.03);
    blob(-0.2, -0.02, 0.055, 0.055, 0, dark); blob(0.2, -0.02, 0.055, 0.055, 0, dark);
    blob(0, 0, 0.235, 0.2, 0, fur);
    blob(0, 0.075, 0.15, 0.105, 0, cream, false);
    const ey = -0.015, wide = panic ? 1.35 : worried ? 1.15 : 1;
    for (const s of [-1, 1]) {
      if (happy) { c.beginPath(); c.arc(s * u * 0.09, u * (ey + 0.012), u * 0.035, Math.PI, 0); c.lineWidth = u * 0.022; c.stroke(); c.lineWidth = u * 0.018; continue; }
      blob(s * 0.09, ey, 0.044 * wide, 0.05 * wide, 0, "#fff");
      blob(s * 0.09 + (panic ? Math.sin(t * 7) * 0.012 : 0), ey + (sad ? 0.018 : 0.005), panic ? 0.016 : 0.028, panic ? 0.016 : 0.03, 0, INK, false);
      blob(s * 0.09 + 0.01, ey - 0.008, 0.009, 0.009, 0, "#fff", false);
      if (panic || worried || sad) { c.beginPath(); c.moveTo(s * u * 0.045, -u * 0.105); c.lineTo(s * u * 0.13, -u * 0.075); c.lineWidth = u * 0.024; c.stroke(); c.lineWidth = u * 0.018; }
    }
    blob(0, 0.045, 0.034, 0.024, 0, INK, false);
    c.beginPath();
    if (panic) { c.ellipse(0, u * 0.125, u * 0.055, u * 0.048, 0, 0, 7); c.fillStyle = "#7c1f2b"; c.fill(); c.stroke(); blob(0, 0.15, 0.032, 0.018, 0, "#ff7d8c", false); }
    else if (happy) { c.arc(0, u * 0.09, u * 0.07, 0.1, Math.PI - 0.1); c.closePath(); c.fillStyle = "#7c1f2b"; c.fill(); c.stroke(); }
    else if (worried || sad) { c.arc(0, u * 0.15, u * 0.045, Math.PI + 0.4, -0.4); c.stroke(); }
    else { c.arc(-u * 0.03, u * 0.08, u * 0.03, 0.2, Math.PI); c.moveTo(u * 0.06, u * 0.085); c.arc(u * 0.03, u * 0.08, u * 0.03, 0, Math.PI - 0.2); c.stroke(); }
    c.lineWidth = u * 0.008;
    for (const s of [-1, 1]) for (const d of [-0.02, 0.02]) { c.beginPath(); c.moveTo(s * u * 0.11, u * (0.08 + d)); c.lineTo(s * u * 0.25, u * (0.07 + d * 2.4)); c.stroke(); }
    // sou'wester hat
    c.lineWidth = u * 0.018;
    c.beginPath(); c.moveTo(-u * 0.19, -u * 0.11); c.bezierCurveTo(-u * 0.19, -u * 0.34, u * 0.19, -u * 0.34, u * 0.19, -u * 0.11); c.closePath(); c.fillStyle = coat; c.fill(); c.stroke();
    c.beginPath(); c.moveTo(-u * 0.27, -u * 0.07); c.quadraticCurveTo(0, -u * 0.2, u * 0.27, -u * 0.07); c.quadraticCurveTo(0, -u * 0.12, -u * 0.27, -u * 0.07); c.closePath(); c.fillStyle = coatD; c.fill(); c.stroke();
    if (panic || sad) { blob(-0.25, -0.03 + ((t * 1.5) % 0.12), 0.014, 0.022, 0.3, "#9fe4ff", false); blob(0.26, -0.05 + ((t * 1.5 + 0.06) % 0.12), 0.014, 0.022, -0.3, "#9fe4ff", false); }
    c.restore();
    if (worried) { arm(-1); arm(1); }
    c.restore();
  }

  // Stand-in backdrop used when a creative has no generated image.
  function backdrop(c, w, h, p, t) {
    const g = c.createLinearGradient(0, 0, 0, h);
    g.addColorStop(0, p.sky_top); g.addColorStop(1, p.sky_bottom);
    c.fillStyle = g; c.fillRect(0, 0, w, h);
    c.fillStyle = "rgba(255,255,255,.12)";
    for (let i = 0; i < 5; i++) { const x = ((i * 0.27 + t * 0.008) % 1.2) * w - w * 0.1, y = h * (0.12 + (i % 3) * 0.1); c.beginPath(); for (const [a, b, r] of [[0, 0, 0.07], [0.06, -0.02, 0.06], [0.12, 0, 0.05]]) { c.moveTo(x + a * w + r * w, y + b * h); c.arc(x + a * w, y + b * h, r * w, 0, 7); } c.fill(); }
    c.fillStyle = p.accent; c.globalAlpha = 0.35;
    c.beginPath(); c.moveTo(0, h); c.lineTo(0, h * 0.62); c.quadraticCurveTo(w * 0.25, h * 0.46, w * 0.5, h * 0.66); c.quadraticCurveTo(w * 0.78, h * 0.5, w, h * 0.6); c.lineTo(w, h); c.fill();
    c.globalAlpha = 1;
  }
  function crate(c, w, h) {
    c.save(); c.lineWidth = w * 0.025; c.strokeStyle = INK; c.lineJoin = "round";
    c.fillStyle = "#b9793f"; c.beginPath(); c.roundRect(-w / 2, 0, w, h, w * 0.04); c.fill(); c.stroke();
    c.fillStyle = "#d99a58"; c.beginPath(); c.roundRect(-w * 0.54, -h * 0.02, w * 1.08, h * 0.2, w * 0.03); c.fill(); c.stroke();
    c.lineWidth = w * 0.015; c.beginPath(); for (const x of [-0.25, 0, 0.25]) { c.moveTo(w * x, h * 0.2); c.lineTo(w * x, h); } c.stroke();
    c.restore();
  }
  window.PLArt = { tile, otto, backdrop, crate, TILES, INK };
})();
