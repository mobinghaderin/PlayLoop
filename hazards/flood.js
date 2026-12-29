function drawHazard(ctx, w, h, t, danger) {
  const top = h * (0.97 - danger * 0.54);
  for (let layer = 0; layer < 2; layer++) {
    const y0 = top + layer * h * 0.035, amp = h * (0.012 + danger * 0.012);
    ctx.beginPath(); ctx.moveTo(-w * 0.02, h * 1.02);
    for (let x = -w * 0.02; x <= w * 1.04; x += w / 40) ctx.lineTo(x, y0 + Math.sin(x / w * 12 + t * (3 + layer) + layer * 2) * amp);
    ctx.lineTo(w * 1.04, h * 1.02); ctx.closePath();
    const g = ctx.createLinearGradient(0, y0, 0, h);
    g.addColorStop(0, layer ? "rgba(40,140,235,.55)" : "rgba(130,220,255,.65)"); g.addColorStop(1, "rgba(12,50,140,.8)");
    ctx.fillStyle = g; ctx.fill();
    ctx.strokeStyle = "rgba(255,255,255,.75)"; ctx.lineWidth = h * 0.008; ctx.stroke();
  }
  ctx.fillStyle = "rgba(255,255,255,.5)";
  for (let i = 0; i < 10; i++) {
    const p = (t * 0.25 + i * 0.137) % 1, x = ((i * 0.618) % 1) * w;
    ctx.beginPath(); ctx.arc(x + Math.sin(t * 2 + i) * w * 0.01, h - p * (h - top), h * (0.005 + (i % 3) * 0.003), 0, 7); ctx.fill();
  }
}
