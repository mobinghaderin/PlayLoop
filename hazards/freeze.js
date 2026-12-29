function drawHazard(ctx, w, h, t, danger) {
  const reach = 0.08 + danger * 0.34;
  for (let i = 0; i < 40; i++) {
    const p = (t * (0.12 + (i % 4) * 0.05) + i * 0.317) % 1, x = (((i * 0.618) % 1) + Math.sin(t + i) * 0.03 + 1) % 1;
    ctx.fillStyle = "rgba(255,255,255,.8)"; ctx.beginPath(); ctx.arc(x * w, p * h, h * (0.006 + (i % 3) * 0.004), 0, 7); ctx.fill();
  }
  const shard = (x, y, ang, len, wid) => {
    ctx.save(); ctx.translate(x, y); ctx.rotate(ang);
    const g = ctx.createLinearGradient(0, 0, 0, -len); g.addColorStop(0, "rgba(96,176,240,.9)"); g.addColorStop(1, "rgba(235,250,255,.92)");
    ctx.fillStyle = g; ctx.strokeStyle = "rgba(255,255,255,.95)"; ctx.lineWidth = h * 0.005;
    ctx.beginPath(); ctx.moveTo(-wid, 0); ctx.lineTo(-wid * 0.6, -len * 0.7); ctx.lineTo(0, -len); ctx.lineTo(wid * 0.8, -len * 0.55); ctx.lineTo(wid, 0); ctx.closePath(); ctx.fill(); ctx.stroke(); ctx.restore();
  };
  for (let i = 0; i < 9; i++) {
    const k = 0.7 + 0.3 * Math.sin(i * 2.7) + 0.1 * Math.sin(t * 2.5 + i * 1.7);
    shard(w * (i + 0.5) / 9, h * 1.01, Math.sin(i * 1.9) * 0.2, h * reach * 1.25 * k, w * 0.06);
    shard(-w * 0.01, h * (0.25 + i * 0.09), Math.PI / 2 + Math.sin(i) * 0.3, w * reach * k * 0.8, h * 0.05);
    shard(w * 1.01, h * (0.25 + i * 0.09), -Math.PI / 2 + Math.sin(i * 2) * 0.3, w * reach * (1.3 - k) * 1.1, h * 0.05);
  }
}
