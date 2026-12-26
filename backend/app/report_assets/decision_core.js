/* TR14: the decision page's rules - the same as backend/svcore/sweep/decision.py, written again so a saved page
   answers a what-if without the server (a test runs both on the same what-ifs and compares them: node).
   Pure: no DOM. The input is transfer()'s grid; `settings` as decision.py's (limits, on, offCases, offLevels, order,
   tol, plan, scope, goal {column, direction, stat}), plus `offScen` (a scenario value left out - only the page: it
   rebuilds the grid from the runs it carries, gridFromRuns). */
(function (root) {
  "use strict";
  const LOWER_WORSE = op => op === ">=" || op === ">";
  const EPS = 1e-12;
  const cmp = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

  function key(v) {
    if (typeof v === "boolean") return v ? "true" : "false";
    if (typeof v === "number") return String(v);
    return v == null ? "" : String(v);
  }

  function niceUp(x, op) {
    if (x == null || !isFinite(x) || x === 0) return x;
    const st = Math.pow(10, Math.floor(Math.log10(Math.abs(x))) - 2);
    const v = LOWER_WORSE(op) ? Math.floor(x / st + 1e-9) * st : Math.ceil(x / st - 1e-9) * st;
    return +v.toPrecision(6);
  }

  function passOp(op, x, lim) {
    return op === "<=" ? x <= lim : op === "<" ? x < lim : op === ">=" ? x >= lim : x > lim;
  }

  function defaults(grid, order) {
    return {
      limits: grid.conditions.map(c => c.limit), on: grid.conditions.map(() => true), offCases: [], offLevels: {},
      offScen: {}, order: order || null, tol: 5, plan: "likely", scope: "solvable",
      goal: { column: grid.goal.column, direction: grid.goal.direction, stat: (grid.goal.judge === "p90" || grid.goal.judge === "mean") ? grid.goal.judge : "worst" }
    };
  }

  /* The grid with a scenario value left out: each cell's numbers again from the runs it carries (as transfer.py's
     _stats: the finite values; P90 by nearest rank), and "every scenario ran" against the case's kept combinations. */
  function gridFromRuns(grid, offScen) {
    const scols = grid.scenarioColumns || [];
    const off = scols.map(c => new Set(((offScen || {})[c] || []).map(key)));
    const cases = grid.cases.map(cs => {
      const R = cs.runs;
      if (!R) return cs;
      const keepScen = R.scenarios.map(vals => vals.every((v, j) => !off[j] || !off[j].has(key(v))));
      const n = cs.set.length, at = new Map(cs.set.map((i, j) => [i, j]));
      const rows = Array.from({ length: n }, () => []), seen = Array.from({ length: n }, () => new Set());
      const all = new Set();
      R.set.forEach((i, r) => { if (!keepScen[R.scen[r]]) return; const j = at.get(i); rows[j].push(r); seen[j].add(R.scen[r]); all.add(R.scen[r]); });
      const stats = {};
      for (const col of grid.columns) {
        const vals = R.values[col], o = { lo: [], hi: [], mean: [], p90hi: [], p90lo: [], nan: [] };
        for (let j = 0; j < n; j++) {
          const xs = [];
          let bad = 0;
          for (const r of rows[j]) { const x = vals[r]; if (x == null || !isFinite(x)) bad++; else xs.push(x); }
          xs.sort((a, b) => a - b);
          const m = xs.length, k = Math.max(Math.ceil(0.9 * m) - 1, 0);
          o.lo.push(m ? xs[0] : null); o.hi.push(m ? xs[m - 1] : null);
          o.mean.push(m ? xs.reduce((a, b) => a + b, 0) / m : null);
          o.p90hi.push(m ? xs[Math.min(k, m - 1)] : null); o.p90lo.push(m ? xs[Math.max(m - 1 - k, 0)] : null);
          o.nan.push(bad);
        }
        stats[col] = o;
      }
      // (a run with no value is no result: nothing is known of its set there)
      const read = [grid.goal.column, ...grid.conditions.filter(c => c.editable).map(c => c.column)].filter(c => stats[c]);
      // (as transfer.py: a ready table is judged where it was measured, unless some of it was measured everywhere)
      const whole = s => s.size === all.size && s.size > 0, some = !grid.ready || seen.some(whole);
      const complete = seen.map((s, j) => ((some ? whole(s) : s.size > 0) && !read.some(c => stats[c].nan[j] > 0) ? 1 : 0));
      return Object.assign({}, cs, { stats, complete, scenarios: all.size });
    });
    return Object.assign({}, grid, { cases });
  }

  function Decision(grid, settings, columns) {
    const S = Object.assign(defaults(grid), settings || {});
    const self = this;
    this.g = grid; this.S = S; this.columns = columns || [];
    const conds = this.conds = grid.conditions;
    const lims = this.lims = S.limits.map(x => (x == null ? null : +x));
    const on = this.on = S.on.map(Boolean);
    const dirMin = this.dirMin = (S.goal.direction || "min") === "min";
    const gcol = this.gcol = S.goal.column, stat = S.goal.stat || "worst";
    const T = this.T = (+S.tol) / 100;
    const cases = grid.cases;
    let all = cases.map((_, w) => w);
    if (S.order && this.columns.length) {
      const places = this.columns.map(c => { const m = new Map(); (S.order[c] || []).forEach((x, i) => m.set(key(x), i)); return m; });
      const rank = w => places.map((pl, j) => { const p = pl.get(key(cases[w].combo[j])); return p == null ? pl.size : p; });
      all = all.map(w => [w, rank(w)]).sort((a, b) => {
        const sa = a[1].reduce((x, y) => x + y, 0), sb = b[1].reduce((x, y) => x + y, 0);
        if (sa !== sb) return sa - sb;
        for (let j = 0; j < a[1].length; j++) if (a[1][j] !== b[1][j]) return a[1][j] - b[1][j];
        return 0;
      }).map(x => x[0]);
    }
    this.all = all;
    const offC = new Set((S.offCases || []).map(key));
    const W = this.W = all.filter(w => !offC.has(key(cases[w].value)));
    const offL = {};
    for (const [p, v] of Object.entries(S.offLevels || {})) offL[p] = new Set(v.map(key));
    const cand = this.cand = [];
    grid.sets.forEach((s, i) => { if (!grid.params.some((p, j) => offL[p] && offL[p].has(key(s[j])))) cand.push(i); });
    const pos = this.pos = cases.map(c => { const m = new Map(); c.set.forEach((i, j) => m.set(i, j)); return m; });
    const fixedAt = [];
    let nf = 0;
    for (const c of conds) { fixedAt.push(c.editable ? null : nf); if (!c.editable) nf++; }
    const memo = new Map();
    const which = { worst: dirMin ? "hi" : "lo", p90: dirMin ? "p90hi" : "p90lo", mean: "mean" }[stat];
    const st = (w, j, col, a) => { const s = cases[w].stats[col]; return s ? s[a][j] : null; };

    const cell = this.cell = (i, w) => {
      const mk = i * 4096 + w;
      if (memo.has(mk)) return memo.get(mk);
      const j = pos[w].get(i);
      if (j == null) { memo.set(mk, null); return null; }
      const cs = cases[w], g = st(w, j, gcol, which), complete = !!cs.complete[j];
      const worst = [], nan = [], pass = [], margin = [];
      let holds = complete, lm = Infinity, lim = -1;
      conds.forEach((c, k) => {
        if (!c.editable) {
          const ok = !!cs.fixed[fixedAt[k]][j];
          worst.push(null); nan.push(0); pass.push(ok); margin.push(null); holds = holds && ok;
          return;
        }
        const x = st(w, j, c.column, LOWER_WORSE(c.op) ? "lo" : "hi"), nn = st(w, j, c.column, "nan") || 0, L = lims[k];
        worst.push(x); nan.push(nn);
        let m;
        if (x == null || nn > 0) m = -Infinity;
        else { const s = Math.abs(L) || 1; m = LOWER_WORSE(c.op) ? (x - L) / s : (L - x) / s; }
        margin.push(m);
        if (!on[k]) { pass.push(true); return; }
        const p = x != null && nn === 0 && passOp(c.op, x, L);
        pass.push(p); holds = holds && p;
        if (m < lm) { lm = m; lim = k; }
      });
      const out = { i, w, j, g, c: g == null ? null : (dirMin ? g : -g), complete, holds, ok: holds && g != null, worst, nan, pass, margin, lm, lim };
      memo.set(mk, out);
      return out;
    };
    const cost = this.cost = (i, w) => { const x = cell(i, w); return x && x.c != null ? x.c : Infinity; };
    const ok = this.ok = (i, w) => { const x = cell(i, w); return !!(x && x.ok); };

    // ---- the rules (decision.py _solve)
    const best = this.best = {}, holding = this.holding = {};
    for (const w of W) {
      let b = -1, n = 0;
      for (const i of cand) {
        const x = cell(i, w);
        if (!x) continue;
        if (x.holds) n++;
        if (x.ok && (b < 0 || x.c < cost(b, w) || (x.c === cost(b, w) && x.j < pos[w].get(b)))) b = i;
      }
      best[w] = b; holding[w] = n;
    }
    const solv = this.solv = W.filter(w => best[w] >= 0);
    const D = this.D = S.scope === "all" ? W.slice() : solv.slice();
    const pm = S.plan || "likely";
    this.planKnown = pm !== "unknown";
    let plan = W.length ? W[0] : null;
    if (pm === "unknown") {
      let bw = null;
      for (const w of solv) if (bw == null || cost(best[w], w) < cost(best[bw], bw)) bw = w;
      if (bw != null) plan = bw;
    } else if (pm !== "likely") {
      for (const w of W) if (key(cases[w].value) === key(pm)) plan = w;
    }
    this.plan = plan;
    const rel = this.rel = (i, w) => {
      const b = best[w] == null ? -1 : best[w];
      const x = cell(i, w);
      if (b < 0 || !x || x.c == null) return null;
      return (cost(i, w) - cost(b, w)) / (Math.abs(cell(b, w).g) || 1);
    };
    const good = this.good = (i, w) => { const r = rel(i, w); return ok(i, w) && r != null && r <= T + EPS; };
    const maxRel = this.maxRel = i => { let m = 0; for (const w of D) if (ok(i, w)) { const r = rel(i, w); if (r != null && r > m) m = r; } return m; };
    this.greedy = plan != null && best[plan] >= 0 ? best[plan] : null;
    const planC = i => (plan != null && ok(i, plan) ? cost(i, plan) : Infinity);
    const prof = this.profile = {};
    for (const i of cand) prof[i] = { held: D.filter(w => ok(i, w)).length, good: D.filter(w => good(i, w)).length, maxRel: maxRel(i), planC: planC(i) };
    const order4 = D.includes(plan) ? [plan, ...D.filter(w => w !== plan)] : D.slice();
    const pool = this.planKnown && this.greedy != null ? cand.filter(i => ok(i, plan)) : cand.slice();
    const sb = pool.slice().sort((a, b) => {
      const d = prof[b].good - prof[a].good;
      if (d) return d;
      if (self.planKnown) for (const w of order4) { const x = good(a, w), y = good(b, w); if (x !== y) return (y ? 1 : 0) - (x ? 1 : 0); }
      return cmp(prof[a].maxRel, prof[b].maxRel) || (prof[b].held - prof[a].held) || cmp(prof[a].planC, prof[b].planC);
    });
    this.balanced = sb.length ? sb[0] : null;
    const adm = cand.filter(i => D.length && prof[i].held === D.length);
    const ss = adm.slice().sort((a, b) => cmp(prof[a].maxRel, prof[b].maxRel) || cmp(prof[a].planC, prof[b].planC));
    this.safest = ss.length ? ss[0] : null;
    const opts = this.options = W.filter(w => best[w] >= 0).map(w => ({ key: "w:" + key(cases[w].value), kind: "case", case: w, set: best[w] }));
    if (this.safest != null) opts.push({ key: "safe", kind: "safe", case: null, set: this.safest });
    // TR23: the trade-off first - its best trade (★) is the recommendation when there is one
    // what is known of the sets over the whole scope (decision.py: everywhere, open, apart)
    const jd = this.D;
    this.everywhere = this.cand.filter(i => jd.every(w => this.judged(i, w))).length;
    this.open = this.cand.filter(i => !jd.every(w => this.judged(i, w)) && jd.every(w => this.ok(i, w) || !this.judged(i, w))).length;
    this.apart = jd.length > 1 && !this.everywhere;
    this.trade = this._tradeoff(+(S.tradeTop || 3));
    const knee = this.trade ? this.trade.knee : null;
    const comp = this.compromise = this.apart ? null : knee != null ? knee : this.balanced, how = knee == null ? "bal" : "knee";     // the one compromise, on every part
    if (comp != null && !opts.some(o => o.set === comp)) opts.push({ key: how, kind: how, case: null, set: comp });
    const planOpt = opts.find(o => o.case === plan) || null, safeOpt = opts.find(o => o.kind === "safe") || null;
    const RANK = { safe: 0, knee: 1, case: 2, bal: 3 };
    if (knee != null) this.rec = opts.filter(o => o.set === knee).sort((a, b) => RANK[a.kind] - RANK[b.kind])[0];
    else if (safeOpt && (!(best[plan] >= 0) || (rel(this.safest, plan) || 0) <= T + EPS)) this.rec = safeOpt;
    else this.rec = planOpt || opts[0] || null;
    this.alone = {};
    for (const w of W) if (best[w] < 0) this.alone[w] = this.aloneOf(w);
    this.relax = D.length ? this.relaxList(D, 6) : [];
    this.hardest = this._hardest();
    this.proposals = this._proposals();
    this.decision = this._decision();
  }

  /** It has a result in every scenario of the case: else that it breaks a limit there is not known. */
  Decision.prototype.judged = function (i, w) { const x = this.cell(i, w); return !!(x && x.complete); };

  // TR23: greedy / compromise / safe (decision.py _proposals - the same rule)
  Decision.prototype._proposals = function () {
    const others = this.D.filter(w => w !== this.plan), out = [];
    for (const [kind, i] of [["greedy", this.greedy], ...(this.apart ? [] : [["compromise", this.compromise]]), ["safe", this.safest]]) {
      if (i == null) { out.push({ kind, set: null }); continue; }
      const ys = others.filter(w => this.ok(i, w)).map(w => this.rel(i, w)).filter(y => y != null);
      const same = (out.find(p => p.set === i) || {}).kind || null;
      out.push({ kind, set: i, same, x: this.plan != null && this.ok(i, this.plan) ? this.rel(i, this.plan) : null,
        y: ys.length ? Math.max(...ys) : null, fails: this.D.filter(w => !this.ok(i, w)).length, open: this.D.filter(w => !this.judged(i, w)).length });
    }
    return out;
  };

  // TR22: the trade-off between the planned case and the others (decision.py _tradeoff - the same rule)
  Decision.prototype._tradeoff = function (n) {
    const plan = this.plan, D = this.D;
    if (plan == null || !(this.best[plan] >= 0) || D.length < 2 || this.apart) return null;
    const others = D.filter(w => w !== plan);
    const seen = new Set();
    for (const w of D) {
      const ranked = this.cand.filter(i => this.ok(i, w)).sort((a, b) => cmp(this.cost(a, w), this.cost(b, w)) || this.pos[w].get(a) - this.pos[w].get(b));
      ranked.slice(0, n).forEach(i => seen.add(i));
    }
    for (const i of [this.safest, this.balanced]) if (i != null) seen.add(i);
    const place = new Map(this.W.map((w, p) => [w, p]));
    const pts = [...seen].sort((a, b) => a - b).map(i => {
      const held = D.filter(w => this.ok(i, w));
      const x = this.ok(i, plan) ? this.rel(i, plan) : null;
      const ys = others.filter(w => this.ok(i, w)).map(w => this.rel(i, w)).filter(y => y != null);
      const wsum = held.reduce((a, w) => a + this.W.length - place.get(w), 0);
      const exp = wsum ? held.reduce((a, w) => a + (this.W.length - place.get(w)) * (this.rel(i, w) || 0), 0) / wsum : null;
      return { set: i, x, y: ys.length ? Math.max(...ys) : 0, fails: others.length - others.filter(w => this.ok(i, w)).length, open: others.filter(w => !this.judged(i, w)).length, exp };
    });
    const whole = pts.filter(p => p.x != null && p.fails === 0);
    const front = whole.filter(p => !whole.some(q => q !== p && q.x <= p.x + EPS && q.y <= p.y + EPS && (q.x < p.x - EPS || q.y < p.y - EPS))).map(p => p.set);
    const on = whole.filter(p => front.includes(p.set));
    const knee = on.length ? on.slice().sort((a, b) => cmp(a.x + a.y, b.x + b.y) || cmp(a.x, b.x) || a.set - b.set)[0].set : null;
    let rank = null;
    if (knee != null) {
      const kc = this.cost(knee, plan), kp = this.pos[plan].get(knee);
      rank = 1 + this.cand.filter(i => this.ok(i, plan) && (this.cost(i, plan) < kc || (this.cost(i, plan) === kc && this.pos[plan].get(i) < kp))).length;
    }
    return { plan, greedy: this.greedy, points: pts, front, knee, kneeRank: rank };
  };

  Decision.prototype.broken = function (i, w) {
    const x = this.cell(i, w);
    if (!x) return [];
    const out = [];
    this.conds.forEach((c, k) => {
      if (!c.editable) { if (!x.pass[k]) out.push({ k, past: null }); }
      else if (this.on[k] && !x.pass[k]) {
        const v = x.worst[k], L = this.lims[k];                  // (one run of it lacks the value: another can break the limit all the same)
        out.push({ k, past: v != null && !passOp(c.op, v, L) ? Math.abs(v - L) / (Math.abs(L) || 1) : null });
      }
    });
    return out;
  };

  Decision.prototype.aloneOf = function (w) {
    const out = [];
    this.conds.forEach((c, k) => {
      if (!c.editable || !this.on[k]) return;
      let need = null, who = -1;
      for (const i of this.cand) {
        const x = this.cell(i, w);
        if (!x || !x.complete || x.g == null || x.nan[k] || x.worst[k] == null) continue;
        if (!this.conds.every((_, j) => j === k || x.pass[j])) continue;
        const v = x.worst[k];
        if (need == null || (LOWER_WORSE(c.op) ? v > need : v < need)) { need = v; who = i; }
      }
      const lim = this.lims[k];
      if (need == null) out.push({ k, none: true, stretch: Infinity });
      else out.push({ k, need, nice: niceUp(need, c.op), set: who, stretch: Math.abs(need - lim) / (Math.abs(lim) || 1) });
    });
    return out.sort((a, b) => cmp(a.stretch, b.stretch));
  };

  Decision.prototype.needed = function (i, ws) {
    const cells = ws.map(w => this.cell(i, w));
    if (cells.some(x => !x || !x.complete || x.g == null)) return null;
    const out = [];
    for (let k = 0; k < this.conds.length; k++) {
      const c = this.conds[k];
      if (!c.editable) { if (!cells.every(x => x.pass[k])) return null; out.push(null); continue; }
      if (!this.on[k]) { out.push(null); continue; }
      const xs = cells.map(x => x.worst[k]);
      if (xs.some(v => v == null) || cells.some(x => x.nan[k])) return null;
      const nd = LOWER_WORSE(c.op) ? Math.min(...xs) : Math.max(...xs);
      const lim = this.lims[k], s = Math.abs(lim) || 1;
      out.push({ k, need: nd, nice: niceUp(nd, c.op), stretch: Math.max(0, LOWER_WORSE(c.op) ? (lim - nd) / s : (nd - lim) / s) });
    }
    return out;
  };

  Decision.prototype.relaxList = function (ws, n) {
    const rows = [];
    for (const i of this.cand) {
      const nd = this.needed(i, ws);
      if (!nd) continue;
      const st = Math.max(0, ...nd.filter(Boolean).map(x => x.stretch));
      rows.push({ set: i, needs: nd.filter(x => x && x.stretch > 0), stretch: st, worst: Math.max(...ws.map(w => this.cost(i, w))) });
    }
    rows.sort((a, b) => cmp(a.stretch, b.stretch) || cmp(a.worst, b.worst));
    return rows.slice(0, n);
  };

  Decision.prototype._hardest = function () {
    const D = this.D;
    if (D.length < 2) return null;
    const cnt = new Map();
    let n = 0;
    for (const i of this.cand) {
      const xs = D.filter(w => { const x = this.cell(i, w); return x && x.c != null; }).map(w => [this.cost(i, w), w]);
      if (xs.length < D.length) continue;
      n++;
      let h = xs[0];
      for (const x of xs.slice(1)) if (x[0] > h[0]) h = x;
      cnt.set(h[1], (cnt.get(h[1]) || 0) + 1);
    }
    if (!n || !cnt.size) return null;
    const [w, k] = [...cnt.entries()].sort((a, b) => b[1] - a[1] || a[0] - b[0])[0];
    return k >= 0.9 * n ? { case: w, count: k, of: n } : null;
  };

  Decision.prototype.critical = function (i) {
    const WS = this.D.length ? this.D : this.W, out = [];
    this.conds.forEach((c, k) => {
      if (!c.editable || !this.on[k]) return;
      const fin = WS.filter(w => this.cell(i, w)).map(w => this.cell(i, w).margin[k]).filter(m => m != null && isFinite(m));
      out.push({ k, margin: fin.length ? Math.min(...fin) : Infinity, brokenIn: WS.filter(w => this.cell(i, w) && !this.cell(i, w).pass[k]) });
    });
    return out.sort((a, b) => cmp(a.margin, b.margin));
  };

  Decision.prototype._decision = function () {
    const out = [], rec = this.rec;
    if (!rec) return this.W.map(w => ({ kind: "unsolvable", case: w, alone: (this.alone[w] || [null])[0] }));
    const r = rec.set;
    if (rec.kind === "safe" || rec.kind === "knee" || (this.trade && this.trade.knee === r)) {
      out.push({ kind: "use", set: r, cost: this.plan != null ? this.rel(r, this.plan) : null });
      const g = this.greedy;
      if (g != null && g !== r) {
        const br = this.D.filter(w => !this.ok(g, w)).map(w => ({ case: w, broken: this.broken(g, w), complete: !!(this.cell(g, w) && this.cell(g, w).complete) }));
        const ys = this.D.filter(w => w !== this.plan && this.ok(g, w)).map(w => this.rel(g, w)).filter(y => y != null);
        out.push({ kind: "greedy", set: g, breaks: br, loss: ys.length ? Math.max(...ys) : null });
      }
      if (this.safest != null && this.safest !== r) out.push({ kind: "safest", set: this.safest, cost: this.rel(this.safest, this.plan) });
    } else {
      const br = this.D.filter(w => !this.ok(r, w)).map(w => ({ case: w, broken: this.broken(r, w), complete: !!(this.cell(r, w) && this.cell(r, w).complete) }));
      out.push({ kind: "accept", set: r, case: rec.case, breaks: br });
      if (this.safest != null) out.push({ kind: "safest", set: this.safest, cost: this.rel(this.safest, this.plan) });
      else if (this.relax.length && br.length) out.push({ kind: "loosen", set: this.relax[0].set, needs: this.relax[0].needs, cases: this.D.slice() });
    }
    for (const w of this.W) if (this.best[w] < 0 && !this.D.includes(w)) out.push({ kind: "unsolvable", case: w, alone: (this.alone[w] || []).find(a => !a.none) || null });
    return out;
  };

  Decision.prototype.summary = function () {
    const fin = x => (x == null || (typeof x === "number" && !isFinite(x)) ? null : x);
    return {
      cases: this.W.slice(), plan: this.plan, solvable: this.solv.slice(), scope: this.D.slice(),
      best: this.W.map(w => this.best[w]), holding: this.W.map(w => this.holding[w]),
      bestGoal: this.W.map(w => (this.best[w] >= 0 ? this.cell(this.best[w], w).g : null)),
      everywhere: this.everywhere, open: this.open, apart: this.apart,
      greedy: this.greedy, balanced: this.balanced, compromise: this.compromise, safest: this.safest,
      options: this.options.map(o => ({ key: o.key, set: o.set })),
      recommended: this.rec ? this.rec.key : null,
      relax: this.relax.map(x => ({ set: x.set, stretch: x.stretch, needs: x.needs.map(y => ({ k: y.k, nice: y.nice })) })),
      alone: this.W.filter(w => w in this.alone).map(w => [w, this.alone[w].map(a => ({ k: a.k, nice: a.nice == null ? null : a.nice, stretch: fin(a.stretch) }))]),
      hardest: this.hardest,
      critical: this.rec ? this.critical(this.rec.set).map(c => ({ k: c.k, margin: fin(c.margin), brokenIn: c.brokenIn })) : [],
      decision: this.decision.map(d => d.kind),
      proposals: this.proposals.map(p => (p.set == null ? { kind: p.kind, set: null } : { kind: p.kind, set: p.set, same: p.same, x: fin(p.x), y: fin(p.y), fails: p.fails, open: p.open })),
      trade: this.trade == null ? null : Object.assign({}, this.trade, { points: this.trade.points.map(p => ({ set: p.set, x: fin(p.x), y: fin(p.y), fails: p.fails, open: p.open, exp: fin(p.exp) })) })
    };
  };

  const api = { Decision, defaults, gridFromRuns, niceUp, key, LOWER_WORSE, passOp };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.SVDecision = api;
})(this);
