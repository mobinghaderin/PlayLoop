function drawHazard(ctx, w, h, t, danger) {
  const reach = h * (0.1 + danger * 0.52);
  const cols = [["rgba(214,40,20,.75)", 1], ["rgba(255,132,24,.8)", 0.72], ["rgba(255,222,84,.85)", 0.42]];
  for (const [col, k] of cols) {
    ctx.beginPath(); ctx.moveTo(0, h);
    const n = 9;
    for (let i = 0; i < n; i++) {
      const x0 = (i / n) * w, x1 = ((i + 1) / n) * w, m = (x0 + x1) / 2;
      const side = 0.55 + 0.45 * Math.abs((m / w) * 2 - 1);
      const y = h - reach * k * side * (1.1 + 0.22 * Math.sin(t * 7 + i * 2.3) + 0.1 * Math.sin(t * 13 + i));
      ctx.quadraticCurveTo(x0 + w * 0.01, h - reach * k * 0.35, m + Math.sin(t * 6 + i) * w * 0.02, y);
      ctx.quadraticCurveTo(x1 - w * 0.01, h - reach * k * 0.35, x1, h - reach * k * 0.22);
    }
    ctx.lineTo(w, h); ctx.closePath(); ctx.fillStyle = col; ctx.fill();
  }
  for (let i = 0; i < 16; i++) {
    const p = (t * 0.5 + i * 0.211) % 1;
    ctx.fillStyle = "rgba(255,190,70," + (1 - p) * 0.9 + ")";
    ctx.beginPath(); ctx.arc(((i * 0.618) % 1) * w + Math.sin(t * 3 + i) * w * 0.03, h - p * h * (0.4 + danger * 0.5), h * 0.007, 0, 7); ctx.fill();
  }
}
