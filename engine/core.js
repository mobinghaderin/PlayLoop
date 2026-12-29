// Pure match-3 rules and the danger model. No DOM, so the same code runs in the ad,
// in the QA bot and in the difficulty simulator.
(function (root) {
  "use strict";
  function rng(seed) {
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  class Board {
    constructor(cols, rows, kinds, seed, goal) {
      Object.assign(this, { cols, rows, kinds, rand: rng(seed), nextId: 1 });
      do {
        this.g = [];
        for (let r = 0; r < rows; r++) {
          this.g.push([]);
          for (let c = 0; c < cols; c++) {
            let k;
            do k = this.kind();
            while (
              (c > 1 && this.g[r][c - 1].k === k && this.g[r][c - 2].k === k) ||
              (r > 1 && this.g[r - 1][c].k === k && this.g[r - 2][c].k === k)
            );
            this.g[r].push(this.cell(k));
          }
        }
      } while (!this.opens(goal));
    }
    // The first board always offers a goal match, so the opening hint teaches the right move.
    opens(goal) {
      const m = this.moves();
      return m.length >= 3 && (goal === undefined || m.some((x) => x.kinds.includes(goal)));
    }
    kind() { return Math.floor(this.rand() * this.kinds); }
    cell(k) { return { id: this.nextId++, k, blast: false }; }
    swap(a, b) {
      const t = this.g[a[0]][a[1]];
      this.g[a[0]][a[1]] = this.g[b[0]][b[1]];
      this.g[b[0]][b[1]] = t;
    }
    runs() {
      const out = [], { g, rows, cols } = this;
      const scan = (n, m, at) => {
        for (let i = 0; i < n; i++)
          for (let j = 0; j < m; ) {
            const p = at(i, j), k = g[p[0]][p[1]].k;
            let e = j + 1;
            while (e < m && g[at(i, e)[0]][at(i, e)[1]].k === k) e++;
            if (e - j >= 3) out.push({ k, cells: Array.from({ length: e - j }, (_, x) => at(i, j + x)) });
            j = e;
          }
      };
      scan(rows, cols, (i, j) => [i, j]);
      scan(cols, rows, (i, j) => [j, i]);
      return out;
    }
    // Every legal swap, with the tile kinds it would match first.
    moves() {
      const out = [];
      for (let r = 0; r < this.rows; r++)
        for (let c = 0; c < this.cols; c++)
          for (const [dr, dc] of [[0, 1], [1, 0]]) {
            const b = [r + dr, c + dc];
            if (b[0] >= this.rows || b[1] >= this.cols) continue;
            this.swap([r, c], b);
            const m = this.runs();
            this.swap([r, c], b);
            if (m.length) out.push({ a: [r, c], b, kinds: m.map((x) => x.k), size: Math.max(...m.map((x) => x.cells.length)) });
          }
      return out;
    }
    // One cascade stage: clear runs, fire blast tiles, collapse, refill. null when stable.
    step(focus) {
      const runs = this.runs();
      if (!runs.length) return null;
      const hit = new Map(), made = [];
      const add = (r, c) => {
        const key = r * 100 + c;
        if (hit.has(key)) return;
        const t = this.g[r][c];
        hit.set(key, { r, c, k: t.k, id: t.id, blast: t.blast });
        if (t.blast) {
          for (let i = 0; i < this.cols; i++) add(r, i);
          for (let i = 0; i < this.rows; i++) add(i, c);
        }
      };
      for (const run of runs) run.cells.forEach(([r, c]) => add(r, c));
      for (const run of runs)
        if (run.cells.length >= 4) {
          const at = run.cells.find(([r, c]) => focus && focus.some((f) => f[0] === r && f[1] === c)) || run.cells[1];
          made.push({ r: at[0], c: at[1], k: run.k });
        }
      const cleared = [...hit.values()];
      for (const h of cleared) this.g[h.r][h.c] = null;
      for (const m of made) {
        this.g[m.r][m.c] = this.cell(m.k);
        this.g[m.r][m.c].blast = true;
      }
      for (let c = 0; c < this.cols; c++) {
        const col = [];
        for (let r = this.rows - 1; r >= 0; r--) if (this.g[r][c]) col.push(this.g[r][c]);
        let up = 1;
        for (let r = this.rows - 1; r >= 0; r--) {
          let t = col.shift();
          if (!t) { t = this.cell(this.kind()); t.from = -up++; }
          this.g[r][c] = t;
        }
      }
      return { cleared, made };
    }
    ensurePlayable() {
      let shuffled = false;
      while (!this.moves().length) {
        shuffled = true;
        for (const row of this.g) for (const t of row) t.k = this.kind();
        while (this.step()) { /* settle */ }
      }
      return shuffled;
    }
  }

  // The danger meter. It always rises; clearing goal tiles pushes it back.
  class Peril {
    constructor(level) {
      Object.assign(this, { level, danger: level.start_danger, got: 0, over: null });
    }
    tick(dt) {
      if (this.over) return;
      this.danger = Math.min(1, this.danger + (dt * (1 - this.level.start_danger)) / this.level.seconds);
      if (this.danger >= 1) this.over = "lose";
    }
    clear(kinds) {
      if (this.over) return 0;
      const n = kinds.filter((k) => k === this.level.goal_kind).length;
      this.got += n;
      this.danger = Math.max(0.05, this.danger - n * this.level.relief - (kinds.length - n) * this.level.relief * 0.15);
      if (this.got >= this.level.goal_count) this.over = "win";
      return n;
    }
  }

  // Plays `games` seeded games with a policy that spots a goal match with probability `skill`.
  function simulate(level, { games = 200, skill = 0.6, think = 1.5, seed = 1 } = {}) {
    let wins = 0, time = 0;
    for (let i = 0; i < games; i++) {
      const b = new Board(level.cols, level.rows, level.kinds, seed + i * 7919, level.goal_kind);
      const p = new Peril(level), rand = rng(seed + i);
      let t = 0;
      while (!p.over) {
        b.ensurePlayable();
        const all = b.moves(), goal = all.filter((m) => m.kinds.includes(level.goal_kind));
        const pool = goal.length && rand() < skill ? goal : all;
        const m = pool[Math.floor(rand() * pool.length)];
        const wait = think * (0.7 + rand() * 0.6);
        p.tick(wait); t += wait;
        if (p.over) break;
        b.swap(m.a, m.b);
        let s;
        while (!p.over && (s = b.step([m.a, m.b]))) { p.clear(s.cleared.map((x) => x.k)); p.tick(0.45); t += 0.45; }
      }
      wins += p.over === "win"; time += t;
    }
    return { win_rate: wins / games, mean_seconds: time / games };
  }

  root.PLCore = { Board, Peril, simulate, rng };
  if (typeof module !== "undefined") module.exports = root.PLCore;
})(typeof window !== "undefined" ? window : globalThis);
