/* TR14: the decision page - draws decision_core.js's answer (SVDecision) for the spec in #sv-decision: the question,
   the recommendation and the decision needed, Tune for… (the goal and each limit as violins, every run a dot), all
   options at a glance, and for engineers the limits, each case alone, side by side, the plan, greedy / balanced /
   safest, loosen the limits, every set and the decision record; Present shows it as 9 slides. Every word comes from
   SPEC.words (en or he, app/sweep_decision.py); offline, no library. */
(function () {
  "use strict";
  const SPEC = JSON.parse(document.getElementById("sv-decision").textContent);
  const C = window.SVDecision, G = SPEC.grid, Wd = SPEC.words || {};
  const $ = id => document.getElementById(id);
  const esc = v => String(v == null ? "" : v).replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
  const RTL = SPEC.lang === "he";
  // in a right-to-left page a number, a condition or a set of values keeps its own order: each is isolated (FSI..PDI)
  const iso = s => (RTL ? "\u2068" + s + "\u2069" : s);
  const ltr = s => (RTL ? "\u2066" + s + "\u2069" : s);       // a condition always reads left to right ("a <= 5", never "5 => a"), whatever its words
  const t = (k, o) => String(Wd[k] == null ? k : Wd[k]).replace(/\{(\w+)\}/g, (m, n) => (o && o[n] != null ? iso(o[n]) : m));
  const K = C.key, LW = C.LOWER_WORSE;
  // a value as every screen shows it: 4 significant digits (svcore/sweep/numbers.py: never fewer than its whole part) - and a limit whole: it is what was asked
  const fmt0 = x => { if (x == null || !isFinite(x)) return "–"; if (!x) return "0"; const a = Math.abs(x); if (Number.isInteger(x) && a < 1e9) return String(x); if (a >= 1e9 || a < 1e-3) { const [m, e] = x.toExponential(2).split("e"); return m + "e" + e; } const n = Math.max(4, Math.floor(Math.log10(a)) + 1); return String(+(n < 7 ? +x.toPrecision(7) * (1 + 1e-10) : x * (1 + 1e-14)).toPrecision(n)); };
  const lim0 = x => (x == null || !isFinite(x) ? "–" : String(+(+x).toPrecision(10)));
  const fmt = x => iso(fmt0(x));
  const pct = x => (x == null || !isFinite(x) ? "–" : iso((x >= 0 ? "+" : "−") + (Math.round(Math.abs(x) * 1000) / 10) + "%"));
  const pa = x => (x == null || !isFinite(x) ? "–" : iso((Math.round(Math.abs(x) * 1000) / 10) + "%"));
  if (RTL) { document.documentElement.lang = "he"; document.documentElement.dir = "rtl"; }
  if (SPEC.embedded) document.body.classList.add("embedded");          // a block of a report's page (TR16)
  if (SPEC.inApp) document.body.classList.add("inapp");                // the app's Decide tab (R48-B7)
  // R48-B1: a plain sweep - the study as asked, one case: its best set, its margins and the runners-up first
  const WHOLE = !!SPEC.whole;
  if (WHOLE) document.body.classList.add("whole");
  const P = G.params, AS = SPEC.columns, SC = G.scenarioColumns || [], NS = G.sets.length, NC = G.cases.length;
  const ops = G.conditions;
  const editable = k => ops[k].editable;
  const outputs = (G.outputs || []).filter(c => G.columns.includes(c));

  // ---------- names
  const caseVal = w => G.cases[w].value;
  const caseShort = w => (WHOLE ? t("allRuns") : ltr(String(AS.length === 1 ? fmtV(caseVal(w)) : caseVal(w))));
  const caseRaw = w => (WHOLE ? t("allRuns") : AS.length === 1 ? `${AS[0]} = ${fmtV(caseVal(w))}` : `${AS.join(" / ")} = ${caseVal(w)}`);
  const caseName = w => (WHOLE ? t("allRuns") : AS.length === 1 ? iso(caseRaw(w)) : caseShort(w));    // several: the question names the columns
  const caseLabel = w => (AS.length === 1 ? caseName(w) : caseShort(w));     // under a chart: short when several
  const fmtV = v => (typeof v === "number" ? (RTL && v < 0 ? "\u200e" : "") + String(+v) : String(v));          // (or a minus alone is drawn after its number)
  // ★ is what is recommended while nobody chose; once somebody did, ✓ marks the chosen one and nothing else is called the one to take
  // (★ is the study's own best, by its conclusion, and only while it is final: this page recommends nothing of its own)
  const HD = SPEC.head, SURE = !HD || HD.final, STAR = HD ? HD.star : null;
  const CH = SPEC.chosen, mark = i => (CH != null ? (i === CH ? "✓" : "") : i != null && i === STAR ? "★" : ""), badge = i => (mark(i) ? `<span class="recb">${mark(i)} ${esc(t(CH == null ? "theBest" : "chosenOne"))}</span>` : "");
  const headHTML = () => (!HD || SPEC.inApp ? "" : `<div class="hd"><div class="big">${esc(HD.title)}</div>${HD.lines.concat(HD.notes).map(x => `<div>${esc(x)}</div>`).join("")}</div>`);
  if (HD && HD.each) document.body.classList.add("noone");              // no one best over all: what is about one has no place
  const named = (i, say) => P.map((p, j) => (G.sets[i][j] == null ? "" : say(p, fmtV(G.sets[i][j])))).filter(Boolean);        // (an input of another design choice has no value: not named)
  const setName = i => iso(named(i, (p, v) => `${p} = ${v}`).join(", "));
  // R48-B6: a set always with its parameters' names, compact ("kp 1.4 · kd 0.12 · filter_hz 60") - never bare values
  const setShort = i => iso(named(i, (p, v) => `${p} ${v}`).join(" · "));
  const setNamed = setShort;
  const condName = k => ltr(editable(k) ? `${ops[k].column} ${ops[k].op} ${lim0(S.limits[k])}` : condLabel(k));
  const condLabel = k => ltr((SPEC.conditionLabels && SPEC.conditionLabels[k]) || `${ops[k].column} ${ops[k].op || ""} ${lim0(ops[k].limit)}`);
  const likely = (k, n) => (WHOLE ? "" : k === 0 ? t("mostLikely") : k === n - 1 && n > 1 ? t("leastLikely") : "");
  const levelsOf = c => { const out = [], seen = new Set(); for (const s of G.sets) { const v = s[P.indexOf(c)]; if (!seen.has(K(v))) { seen.add(K(v)); out.push(v); } } return out.sort((a, b) => (typeof a === "number" && typeof b === "number" ? a - b : String(a).localeCompare(String(b)))); };
  const scenLevels = j => { const seen = new Map(); for (const cs of G.cases) if (cs.runs) for (const v of cs.runs.scenarios) seen.set(K(v[j]), v[j]); return [...seen.values()].sort((a, b) => (typeof a === "number" && typeof b === "number" ? a - b : String(a).localeCompare(String(b)))); };
  const assumeLevels = j => { const seen = new Map(); for (const cs of G.cases) seen.set(K(cs.combo[j]), cs.combo[j]); return [...seen.values()]; };

  // ---------- the settings (everything the page lets you change); the core's plus what only the page shows
  function defaults() {
    const d = C.defaults(G, SPEC.order);
    return Object.assign(d, { offScen: {}, pick: null, tune: null, edit: false, topN: 3, closed: {} });
  }
  // the what-ifs kept per study as asked: another likelihood order or other limits in the study start afresh (TR23)
  const STORE = "sv-decision:" + (SPEC.title || "") + ":" + G.runs + ":" + NC + ":" + JSON.stringify([SPEC.order || null, ops.map(c => c.limit)]);
  let S = defaults();
  try { const s = JSON.parse(localStorage.getItem(STORE) || "null"); if (s && Array.isArray(s.limits) && s.limits.length === ops.length) S = Object.assign(defaults(), s); } catch (e) { /* storage off: the defaults */ }
  const save = () => { try { localStorage.setItem(STORE, JSON.stringify(S)); } catch (e) { /* not kept */ } };
  const anyOff = o => Object.values(o || {}).some(a => a && a.length);
  let gridMemo = { k: "", g: G };
  function gridNow() {
    if (!anyOff(S.offScen) || !G.carriesRuns) return G;
    const k = JSON.stringify(S.offScen);
    if (gridMemo.k !== k) gridMemo = { k, g: C.gridFromRuns(G, S.offScen) };
    return gridMemo.g;
  }
  const compute = () => new C.Decision(gridNow(), S, AS);
  const pristine = () => JSON.stringify([S.limits, S.on, S.offCases, S.offLevels, S.offScen, S.goal]) ===
    JSON.stringify((d => [d.limits, d.on, d.offCases, d.offLevels, d.offScen, d.goal])(defaults()));

  // ---------- the runs one by one (each case's runs by set), else the height steps the spec carries
  const runIdx = {};
  function runsOf(i, w, col) {
    const cs = G.cases[w], R = cs.runs;
    if (!R || !R.values[col]) return null;
    if (!runIdx[w]) { const m = new Map(); R.set.forEach((s, r) => { if (!m.has(s)) m.set(s, []); m.get(s).push(r); }); runIdx[w] = m; }
    const off = SC.map(c => new Set(((S.offScen || {})[c] || []).map(K)));
    return (runIdx[w].get(i) || []).filter(r => R.scenarios[R.scen[r]].every((v, j) => !off[j].size || !off[j].has(K(v))))
      .map(r => ({ y: R.values[col][r], s: R.scenarios[R.scen[r]] })).filter(x => x.y != null && isFinite(x.y));
  }
  const levelsAt = (i, w, which) => { const L = SPEC.levels && SPEC.levels[i + "|" + w]; return L ? (which == null ? L.goal : (L.conditions || [])[which]) : null; };

  // ---------- drawing helpers
  const pad = (a, b) => { const d = (b - a) || Math.abs(a) * 0.05 || 1; return [a - d * 0.08, b + d * 0.08]; };
  // R48-B7: round ticks (1, 2, 2.5, 5 x 10^k) - 84.7, 75.1, 65.49... read as noise
  const niceStep = r => { const e = Math.pow(10, Math.floor(Math.log10(r || 1))), f = (r || 1) / e; return e * (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10); };
  const ticksOf = (y0, y1, n) => {
    const st = niceStep((y1 - y0) / (n || 4)), out = [], dp = Math.max(0, -Math.floor(Math.log10(st)) + (st / Math.pow(10, Math.floor(Math.log10(st))) === 2.5 ? 1 : 0));
    for (let v = Math.ceil(y0 / st - 1e-9) * st; v <= y1 + st * 1e-9; v += st) out.push(+v.toFixed(Math.min(12, dp)));
    return out;
  };
  function axisY(y0, y1, py, X0, X1) {
    let h = "";
    for (const v of ticksOf(y0, y1, 4)) h += `<line class="grid" x1="${X0}" x2="${X1}" y1="${py(v)}" y2="${py(v)}"/><text class="tick" x="${X0 - 6}" y="${py(v) + 4}" text-anchor="end">${iso(String(v))}</text>`;
    return h;
  }
  function kde(ys) {
    if (ys.length < 2) return null;
    const n = ys.length, mu = ys.reduce((a, b) => a + b, 0) / n, sd = Math.sqrt(ys.reduce((a, b) => a + (b - mu) * (b - mu), 0) / (n - 1));
    let lo = Infinity, hi = -Infinity; for (const y of ys) { if (y < lo) lo = y; if (y > hi) hi = y; }
    const bw = 1.06 * (sd || ((hi - lo) || Math.abs(mu) * 0.01 || 1)) * Math.pow(n, -0.2);
    if (!(bw > 0) || hi === lo) return null;
    const out = [];
    for (let k = 0; k <= 40; k++) { const y = lo + (hi - lo) * k / 40; let f = 0; for (const x of ys) { const z = (y - x) / bw; f += Math.exp(-0.5 * z * z); } out.push([y, f]); }
    const mx = Math.max(...out.map(p => p[1]));
    return out.map(([y, f]) => [y, Math.max(0.05, f / mx)]);
  }
  const kdAt = (kd, y) => { let b = kd[0]; for (const p of kd) if (Math.abs(p[0] - y) < Math.abs(b[0] - y)) b = p; return b[1]; };
  const scenText = s => SC.map((c, j) => `${c} = ${fmtV(s[j])}`).join(", ");

  /* One chart: set i's `col` in every case as a violin. m: {col, k (a condition) or null (the goal)}. Every run is a
     dot (hover: its scenario); a cell with more runs than DOTS is drawn as its height steps, each with its count. */
  const DOTS = 1500;
  function vchart(A, i, m, W, H) {
    const n = A.W.length, many = n > 8;                         // many cases: a wider chart (scrolls), short labels
    if (many) { W = Math.max(W, 98 + 46 * n); H += 30; }
    const goal = m.k == null, X0 = 74, X1 = W - 24, Y1 = 26, Y0 = H - (goal ? 86 : 56) - (many ? 30 : 0);
    const per = A.W.map(w => {
      const x = A.cell(i, w);
      const runs = runsOf(i, w, m.col), lv = runs ? null : levelsAt(i, w, m.k);
      return { w, x, runs, lv };
    });
    const vals = [];
    for (const p of per) {
      if (p.runs) for (const r of p.runs) vals.push(r.y);
      else if (p.lv) vals.push(...p.lv[0]);
      if (p.x) { const v = goal ? p.x.g : p.x.worst[m.k]; if (v != null) vals.push(v); }
      if (goal && A.best[p.w] >= 0) vals.push(A.cell(A.best[p.w], p.w).g);
    }
    if (!goal) vals.push(A.lims[m.k]);
    const fv = vals.filter(v => v != null && isFinite(v));
    const [y0, y1] = fv.length ? pad(Math.min(...fv), Math.max(...fv)) : [0, 1];
    const bw = (X1 - X0) / Math.max(1, per.length), px = k => X0 + bw * (k + 0.5), py = y => Y0 - (y - y0) / ((y1 - y0) || 1) * (Y0 - Y1);
    let h = axisY(y0, y1, py, X0, X1) + `<text class="yname" transform="rotate(-90)" x="${-(Y0 + Y1) / 2}" y="14" text-anchor="middle">${esc(m.col)}</text>`
      + `<text class="tick" x="${X1}" y="${Y1 - 10}" text-anchor="end">${goal ? esc(t(A.dirMin ? "lowerBetter" : "higherBetter")) : esc(t("limitIs", { v: `${ops[m.k].op} ${fmt0(A.lims[m.k])}` }))}</text>`;
    if (!goal) {
      const L = A.lims[m.k], up = !LW(ops[m.k].op), yl = py(L);
      h += `<rect class="past" x="${X0}" y="${up ? Y1 : yl}" width="${X1 - X0}" height="${Math.max(0, up ? yl - Y1 : Y0 - yl)}"/>`
        + `<line class="limit" x1="${X0}" x2="${X1}" y1="${yl}" y2="${yl}"/><text class="limtext" x="${X0 + 4}" y="${yl - 4}">${esc(t("limit"))} ${fmt(L)}</text>`;
    }
    per.forEach((p, k) => {
      const cx = px(k), half = Math.min(goal ? 70 : 46, bw * 0.32), x = p.x;
      if (!x) { h += `<text class="tick" x="${cx}" y="${(Y0 + Y1) / 2}" text-anchor="middle">${esc(t("notRun"))}</text>`; }
      const bad = !x ? true : goal ? !x.ok : !x.pass[m.k];
      const cls = bad ? "bad" : "acc";
      if (p.runs && p.runs.length > DOTS) {                      // density per pixel: every run counted, none drawn twice
        const cnt = new Map();
        for (const r of p.runs) { const yy = Math.round(py(r.y)); cnt.set(yy, (cnt.get(yy) || 0) + 1); }
        const mx = Math.max(...cnt.values());
        for (const [yy, n] of cnt) h += `<rect class="step ${cls}" x="${cx - half * n / mx}" y="${yy - 0.5}" width="${2 * half * n / mx}" height="1.2"><title>${n} ${esc(t("runs"))}</title></rect>`;
      } else if (p.runs) {
        const ys = p.runs.map(r => r.y), kd = kde(ys);
        if (kd) {
          let d = ""; kd.forEach(([y, f], q) => (d += (q ? "L" : "M") + (cx + f * half).toFixed(1) + "," + py(y).toFixed(1)));
          [...kd].reverse().forEach(([y, f]) => (d += "L" + (cx - f * half).toFixed(1) + "," + py(y).toFixed(1)));
          h += `<path class="violin ${cls}" d="${d}Z"/>`;
        }
        p.runs.forEach((r, q) => {
          const past = !goal && !C.passOp(ops[m.k].op, r.y, A.lims[m.k]);
          const jx = cx + ((q * 0.6180339887) % 1 - 0.5) * 2 * half * (kd ? kdAt(kd, r.y) : 0.5) * 0.8;
          h += `<circle class="dot ${past || (goal && bad) ? "bad" : "acc"}" cx="${jx.toFixed(1)}" cy="${py(r.y).toFixed(1)}" r="2.4"><title>${esc(scenText(r.s))}: ${fmt(r.y)}</title></circle>`;
        });
      } else if (p.lv) {                                          // past the runs carried: the height steps sent
        const [ys, ns] = p.lv, mx = Math.max(...ns);
        ys.forEach((y, q) => (h += `<rect class="step ${cls}" x="${cx - half * ns[q] / mx}" y="${py(y) - 0.6}" width="${2 * half * ns[q] / mx}" height="1.2"><title>${ns[q]} ${esc(t("runs"))}: ${fmt(y)}</title></rect>`));
      } else if (x) {                                             // a set picked by hand past the cap: its numbers only
        const st = G.cases[p.w].stats[m.col];
        if (st) { const lo = st.lo[x.j], hi = st.hi[x.j]; if (lo != null) h += `<rect class="range ${cls}" x="${cx - 4}" y="${py(hi)}" width="8" height="${Math.max(2, py(lo) - py(hi))}"><title>${esc(t("numbersOnly"))}</title></rect>`; }
      }
      const wv = !x ? null : goal ? x.g : x.worst[m.k];
      if (wv != null) h += `<line class="worst" x1="${cx - half * 0.9}" x2="${cx + half * 0.9}" y1="${py(wv)}" y2="${py(wv)}"><title>${fmt0(wv)}</title></line>` + (many ? "" : `<text class="val" x="${cx + half * 0.95}" y="${py(wv) + 4}">${fmt(wv)}</text>`);
      if (goal && A.best[p.w] >= 0 && A.best[p.w] !== i) { const b = A.cell(A.best[p.w], p.w).g; h += `<line class="bestline" x1="${cx - half}" x2="${cx + half}" y1="${py(b)}" y2="${py(b)}"><title>${esc(t("bestHere", { v: fmt(b) }))}</title></line>`; }
      if (many) {                                                // the case's name slanted, its verdict as one mark
        const s = goal ? status(A, i, p.w) : null, mg = x && !goal ? x.margin[m.k] : null;
        const mark = goal ? (s.cls === "ok" ? "✓" : "✗") : !x ? "–" : bad ? "✗" : "✓";
        h += `<text class="status ${goal ? s.cls : bad ? "bad" : mg < 0.05 ? "warn" : "ok"}" x="${cx}" y="${Y0 + 16}" text-anchor="middle"><title>${esc(goal ? s.t : bad ? t("over", { p: pa(-mg) }) : t("margin", { p: pa(mg) }))}</title>${mark}</text>`
          + `<text class="tick" transform="translate(${cx + 4},${Y0 + 26}) rotate(40)">${esc(caseShort(p.w))}</text>`;
        return;
      }
      h += `<text class="cname" x="${cx}" y="${Y0 + 17}" text-anchor="middle">${esc(WHOLE ? t("allRuns") : t("ifCase", { c: caseLabel(p.w) }))}</text>`;
      if (goal) {
        h += `<text class="tick" x="${cx}" y="${Y0 + 31}" text-anchor="middle">${esc(likely(k, per.length))}</text>`;
        const s = status(A, i, p.w);
        s.t.split(" · ").forEach((line, j) => (h += `<text class="status ${s.cls}${j ? " sub" : ""}" x="${cx}" y="${Y0 + 49 + j * 14}" text-anchor="middle">${esc(line)}</text>`));
      } else if (x) {
        const mg = x.margin[m.k];
        h += `<text class="status ${bad ? "bad" : mg < 0.05 ? "warn" : "ok"}" x="${cx}" y="${Y0 + 32}" text-anchor="middle">${esc(bad ? (mg == null || !isFinite(mg) ? t("emptyRun") : t("over", { p: pa(-mg) })) : mg < 0.001 ? t("atLimit") : t("margin", { p: pa(mg) }))}</text>`;
      }
    });
    const svg = `<svg class="chart" viewBox="0 0 ${W} ${H}" ${many ? `style="min-width:${W}px"` : ""} role="img" aria-label="${esc(m.col)}">${h}</svg>`;
    return many ? `<div class="scroll">${svg}</div>` : svg;
  }

  // ---------- words about a cell
  /** What it breaks for sure: with a result missing, only what a value that did come breaks. */
  const surely = (A, i, w) => { const x = A.cell(i, w), b = A.broken(i, w); return !x || x.complete ? b : b.filter(z => z.past != null); };
  function status(A, i, w) {
    const x = A.cell(i, w);
    if (A.best[w] < 0) return { cls: "bad", t: t("noSettingHere") };
    if (!x) return { cls: "bad", t: t("notRun") };
    const b = surely(A, i, w);
    if (!x.complete && !b.length) return { cls: "mut", t: t("notEveryScenario") };
    if (b.length) return { cls: "bad", t: b.map(z => brokenText(z)).join(", ") };
    const l = A.rel(i, w);
    return { cls: "ok", t: l <= 1e-12 ? t("metBest") : t("metLoss", { p: pct(l) }) };
  }
  const brokenText = z => (z.past == null ? t("brokenFixed", { c: editable(z.k) ? ops[z.k].column : condLabel(z.k) }) : t("brokenBy", { c: ops[z.k].column, p: pa(z.past) }));
  /* many cases (owner: the page must stay readable for a manager): the limits broken grouped by condition - how many
     cases, the largest breach and where */
  const MANY = 4;
  function breaksText(br) {
    if (br.length <= 3) return br.map(b => t("dBreakIn", { x: b.complete ? b.broken.map(brokenText).join(", ") : t("notEveryScenario"), c: caseName(b.case) })).join("; ");
    const by = new Map(), inc = [];
    for (const b of br) {
      if (!b.complete) { inc.push(b.case); continue; }
      for (const z of b.broken) { const g = by.get(z.k) || { n: 0, past: -Infinity, w: null }; g.n++; if (z.past != null && z.past > g.past) { g.past = z.past; g.w = b.case; } by.set(z.k, g); }
    }
    const out = [...by.entries()].map(([k, g]) => t("brokenInN", { c: editable(k) ? ops[k].column : condLabel(k), n: g.n, p: g.w == null ? "–" : pa(g.past), w: g.w == null ? "–" : caseName(g.w) }));
    if (inc.length) out.push(t("incompleteInN", { n: inc.length }));
    return out.join("; ");
  }
  const casesText = ws => (ws.length > MANY ? t("casesN", { n: ws.length }) : ws.map(caseShort).join(", "));
  const cexpr = (k, v) => `${ops[k].column} ${ops[k].op} ${fmt0(v)}`;
  const needsText = (needs) => needs.map(y => t("loosenTo", { c: cexpr(y.k, S.limits[y.k]), b: fmt(y.nice), p: pct(y.stretch) })).join(", ");
  const aloneText = a => (a && !a.none ? t("needsAlone", { c: cexpr(a.k, a.nice), p: pct(a.stretch) }) : t("needsSeveral"));
  const optLabel = (A, o) => (o.kind === "case" ? t("tuneFor", { c: caseName(o.case) }) : o.kind === "safe" ? t(A.solv.length < A.W.length && S.scope === "solvable" ? "worksSolvable" : "worksEvery") : t("propCompromise"));
  // "every case" only where every one can be solved: the others are out of the scope, and that is said
  const everyOf = A => ({ every: t(A.solv.length < A.W.length && S.scope === "solvable" ? "everySolvable" : "everyCase") });
  const optSub = (A, o) => (o.kind === "case" ? likely(A.W.indexOf(o.case), A.W.length) : o.kind === "safe" ? t("safest") : o.kind === "knee" ? t("propCompromiseSub") : t("balancedSub"));

  // ---------- render
  let A = null;
  function shownSet(A) {
    if (S.pick != null && A.cand.includes(S.pick)) return S.pick;
    return A.rec ? A.rec.set : A.compromise != null ? A.compromise : A.greedy;
  }
  function render() {
    A = compute();
    const top = shownSet(A), recO = A.rec;
    const selKey = S.pick != null ? ((A.options.find(o => o.key === S.tune && o.set === S.pick) || A.options.find(o => o.set === S.pick) || {}).key) : recO && recO.key;
    const statLab = t("stat_" + (S.goal.stat || "worst"));
    document.title = SPEC.title;
    $("hdrTitle").textContent = SPEC.title;
    $("hdrSub").textContent = SPEC.source || "";
    $("hdrQ").innerHTML = t(WHOLE ? "headerLineWhole" : "headerLine", { goal: `<b>${esc(t(A.dirMin ? "min" : "max"))} ${esc(S.goal.column)}</b>`, stat: esc(statLab), sets: NS, cases: NC, runs: G.runs });
    // the self-check against the app's own answer (only with the settings as sent)
    if (SPEC.check && SPEC.check.length) {
      let el;
      if (!pristine()) el = `<span class="mut">${esc(t("whatIf"))}</span>`;
      else {
        const bad = [];
        SPEC.check.forEach((ch, w) => { if (!A.W.includes(w)) return; const b = A.best[w], g = b >= 0 ? A.cell(b, w).g : null;
          if (A.holding[w] !== ch.holding || (g == null) !== (ch.best == null) || (g != null && Math.abs(g - ch.best) > 1e-9 * Math.max(1, Math.abs(ch.best)))) bad.push(caseName(w)); });
        el = bad.length ? `<span class="bad">${esc(t("checkBad", { c: bad.join(", ") }))}</span>` : `<span class="ok">✓ ${esc(t("checkOk"))}</span>`;
      }
      $("check").innerHTML = el;
    }
    renderQuestion(A, statLab);
    renderRec(A, top);
    renderTrade(A, top);
    renderTune(A, top, selKey);
    renderAll(A, selKey);
    renderEng(A, top, statLab);
    $("all").hidden = WHOLE;
    $("steps").innerHTML = [["rec", "navRec"], ["trade", "navTrade"], ["tune", "navTune"], ["all", "navAll"], ["eng", "navEng"]].filter(([h]) => !$(h).hidden).map(([h, k]) => `<a href="#${h}" data-act="nav" data-to="${h}">${esc(t(k))}</a>`).join("");
    // R48-B8: the same rule as the cards - no case can be solved (scope empty): judged on every case, never "holds"
    const scope = A.D.length ? A.D : A.W, not = top == null ? [] : scope.filter(w => !A.ok(top, w)), fails = not.length, known = not.filter(w => A.judged(top, w)).length;
    const whyW = w => { const x = A.cell(top, w); return !x ? t("notRun") : !x.complete ? t("notEveryScenario") : A.broken(top, w).map(brokenText).join(", ") || t("wholeBreaks"); };
    $("verdict").innerHTML = top == null ? `<span class="bad">${esc(t("noneSolvable"))}</span>`
      : WHOLE ? `${esc(t("showing"))} <b>${esc(setNamed(top))}</b> · ${fails ? `<span class="bad">✗ ${esc(whyW(A.W[0]))}</span>` : `<span class="ok">${esc(t("wholeHolds"))}</span>`}`
      : `${esc(t("showing"))} <b>${esc(setShort(top))}</b> · ${known ? `<span class="bad">${esc(t("breaksIn", { n: known, of: scope.length }))}</span>` : fails ? `<span class="mut">${esc(t("openIn", { n: fails }))}</span>` : `<span class="ok">${esc(t("holdsAll", { n: scope.length }))}</span>`}`;
    save();
    remember();
  }

  // ---------- Undo / Redo (owner, 2026-12-10: "a solution that changes the limits - no way back"): every change of the
  // settings is kept, whatever made it (a limit typed, a proposal tried, Reset); a slider's drag is one step
  const H = { undo: [], redo: [], now: null, quiet: false, merge: false, at: 0 };
  const snap = () => JSON.stringify(S, (k, v) => (k === "edit" ? undefined : v));
  function remember() {
    if (P0) return;                              // Present walks the settings itself and gives them back
    const cur = snap();
    if (H.now === null || H.quiet) { H.now = cur; H.quiet = false; }
    else if (cur !== H.now) {
      if (!(H.merge && Date.now() - H.at < 800 && H.undo.length)) { H.undo.push(H.now); if (H.undo.length > 200) H.undo.shift(); }
      H.redo = []; H.now = cur; H.at = Date.now();
    }
    H.merge = false;
    $("undoBtn").disabled = !H.undo.length; $("redoBtn").disabled = !H.redo.length;
    $("undoBtn").title = t(H.undo.length ? "undoTip" : "nothing"); $("redoBtn").title = t("redoTip");
    $("undoBtn").setAttribute("aria-label", t("undoName")); $("redoBtn").setAttribute("aria-label", t("redoName"));
  }
  function travel(from, to) {
    if (P0 || !from.length) return;
    to.push(H.now);
    const edit = S.edit;
    S = Object.assign(defaults(), JSON.parse(from.pop()), { edit });
    H.quiet = true;
    render();
  }
  const undo = () => travel(H.undo, H.redo), redo = () => travel(H.redo, H.undo);

  function renderQuestion(A, statLab) {
    const on = ops.map((c, k) => k).filter(k => S.on[k]);
    const nScen = A.W.length ? G.cases[A.W[0]].scenarios : 0;
    const changed = !pristine();
    $("qSum").innerHTML = t(WHOLE ? "questionWhole" : "question", {
      params: `<b>${ltr(esc(P.join(", ")))}</b>`, n: A.cand.length,
      goal: `<b>${esc(t(A.dirMin ? "minimise" : "maximise"))} ${esc(S.goal.column)}</b>`, stat: esc(statLab),
      conds: on.length ? `<b>${esc(on.map(condName).join(", "))}</b>` : esc(t("noLimits")),
      scen: SC.length ? ltr(esc(SC.join(" × ")) + ` (${nScen})`) : esc(t("noScenarios")),
      assume: `<b>${ltr(esc(AS.join(" / ")))}</b>`,
      // C1: the chain, its values and the scenarios left to right in Hebrew too ("0 / 12 / 3", "(× wind_mps … (6)" before)
      order: ltr(A.W.length > 8 ? `${esc(caseShort(A.W[0]))} → … → ${esc(caseShort(A.W[A.W.length - 1]))} (${A.W.length})` : A.W.map(w => esc(caseShort(w))).join(" → "))
    }) + (SPEC.left || []).map(x => `<div class="sm" data-left>${esc(changed ? x.plain : x.now)}</div>`).join("") + (changed ? ` <span class="pill warn">${esc(t("changed"))}</span>` : "");
    $("edit").hidden = !S.edit;
    $("editBtn").textContent = t(S.edit ? "done" : SPEC.embedded ? "tryQuestion" : "editQuestion");     // (a reader of a saved report tries values: the report stays as it is)
    $("dParams").innerHTML = P.map(p => `<div class="row"><span class="b lab">${esc(p)}</span>${levelsOf(p).map(v => `<button class="chip ${(S.offLevels[p] || []).includes(K(v)) ? "off" : "on"}" data-act="lev" data-p="${esc(p)}" data-v="${esc(K(v))}">${esc(fmtV(v))}</button>`).join("")}</div>`).join("")
      + `<div class="mut sm">${esc(t("candidates", { n: A.cand.length, of: NS }))}</div>`;
    $("dScen").closest(".card").hidden = !SC.length;
    $("dScen").innerHTML = !SC.length ? `<span class="mut">${esc(t("noScenarios"))}</span>` : !G.carriesRuns ? `<span class="mut sm">${esc(t("scenNoRuns"))}</span>`
      : SC.map((c, j) => `<div class="row"><span class="b lab">${esc(c)}</span>${scenLevels(j).map(v => `<button class="chip ${((S.offScen || {})[c] || []).includes(K(v)) ? "off" : "on"}" data-act="scen" data-c="${esc(c)}" data-v="${esc(K(v))}">${esc(fmtV(v))}</button>`).join("")}</div>`).join("")
        + `<div class="mut sm">${esc(t("scenHint"))}</div>`;
    const ord = S.order || {};
    $("dAssume").closest(".card").hidden = WHOLE;
    $("dAssume").innerHTML = AS.map((c, j) => {
      const vs = (ord[c] && ord[c].length ? ord[c] : assumeLevels(j));
      return `<div class="row"><span class="b lab">${esc(c)}</span>${vs.map((v, k) => `<span class="chip on"><small class="rank">#${k + 1}</small> <b>${esc(fmtV(v))}</b> <button class="mini" data-act="up" data-c="${esc(c)}" data-k="${k}" ${k ? "" : "disabled"} aria-label="${esc(t("moreLikely"))}">↑</button><button class="mini" data-act="dn" data-c="${esc(c)}" data-k="${k}" ${k < vs.length - 1 ? "" : "disabled"} aria-label="${esc(t("lessLikely"))}">↓</button></span>`).join(" ")}</div>`;
    }).join("") + `<div class="mut sm">${esc(t("casesHint"))}</div><div>${A.all.map(w => `<button class="chip ${(S.offCases || []).map(K).includes(K(caseVal(w))) ? "off" : "on"}" data-act="case" data-v="${esc(K(caseVal(w)))}">${esc(caseShort(w))}</button>`).join("")}</div>`;
    $("dGoal").innerHTML = `<div class="row"><select id="gDir" aria-label="${esc(t("direction"))}"><option value="min">${esc(t("minimise"))}</option><option value="max">${esc(t("maximise"))}</option></select>`
      + `<select id="gCol" aria-label="${esc(t("goalColumn"))}">${G.columns.map(c => `<option>${esc(c)}</option>`).join("")}</select>`
      + `<select id="gStat" aria-label="${esc(t("statistic"))}"${SPEC.one ? " hidden" : ""}>${["worst", "p90", "mean"].map(s => `<option value="${s}">${esc(t("stat_" + s))}</option>`).join("")}</select><span class="mut">${esc(t("overScenarios"))}</span></div>`;
    $("gDir").value = S.goal.direction; $("gCol").value = S.goal.column; $("gStat").value = S.goal.stat || "worst";
  }

  function renderRec(A, top) {
    const recO = A.rec;
    let h;
    if (!recO) {
      h = `<div class="rec bad"><div class="kicker">${esc(t("recommendation"))}</div><div class="big">${esc(t("noSettingAny"))}</div><ul>${A.W.map(w => `<li>${esc(t("caseNeeds", { c: caseName(w), x: aloneText((A.alone[w] || [])[0]) }))}</li>`).join("")}</ul></div>`;
    } else {
      const ri = recO.set, fw = A.D.filter(w => !A.ok(ri, w));
      const lines = A.W.length > 8 ? manyLines(A, ri) : A.W.map((w, k) => {
        const tag = k === 0 ? ` (${t("mostLikely")})` : "";
        if (A.best[w] < 0) return `<li>${esc(t("ifCase", { c: caseName(w) }))}${esc(tag)}: <span class="bad">${esc(t("noSettingHere"))}</span> <span class="mut">(${esc(t("wouldNeed", { x: aloneText(((A.alone[w] || []).find(a => !a.none)) || null) }))})</span>.</li>`;
        const x = A.cell(ri, w), st = status(A, ri, w);
        return `<li>${esc(t("ifCase", { c: caseName(w) }))}${esc(tag)}: <b>${fmt(x && x.g)}</b> ${esc(S.goal.column)}, <span class="${st.cls}">${esc(st.t)}</span>.</li>`;
      }).join("");
      const head = recO.kind === "safe" ? t("recSafe", everyOf(A)) : optLabel(A, recO);
      h = `<div class="rec ${fw.length ? "warn" : "ok"}"><div class="kicker">${esc(t("recommendation"))} ${mark(ri)}</div><div class="big">${esc(head)}: ${esc(setName(ri))}</div><details class="cases"><summary>${esc(t("caseByCase"))}</summary><ul>${lines}</ul></details></div>`;
    }
    if (WHOLE) { $("props").innerHTML = wholeHTML(A); $("mVerdict").innerHTML = ""; $("mDecide").innerHTML = ""; return; }
    $("props").innerHTML = headHTML() + propsHTML(A);
    // not final, or decided: what to take is not this page's to say
    $("mVerdict").innerHTML = SURE && CH == null ? h : "";
    $("mDecide").innerHTML = SURE || CH != null ? decisionHTML(A) : "";
  }

  // TR23 (owner, 2026-12-07: "one greedy offer with a good result and sometimes a risk, one really safe with lower
  // performance, and a compromise in between"): three cards side by side - each its setting and what it means in the
  // planned case and in the others; ★ the recommended one; Show puts it in Tune for…
  const noSafe = A => (A.apart ? t("propSafeApart") : A.open ? t("propSafeOpen", { n: A.everywhere, k: A.open }) : t("propNoSafe"));
  function propsHTML(A) {
    if (HD && HD.each) return eachHTML();
    const plan = A.plan, cn = plan == null ? "" : caseName(plan);
    const keyOf = i => ((A.options.find(o => o.set === i) || {}).key || "");
    // one card per setting: an offer that is the same setting as an earlier one joins its card (Compromise = Safest)
    // R48-B4: an offer that does not exist is one line under the cards - the real offers take the room
    const none = A.proposals.filter(p => !p.same && p.set == null)
      .map(p => `<p class="pnone mut sm" data-kind="${p.kind}"><b>${esc(t("prop_" + p.kind))}:</b> ${esc(p.kind === "safe" ? noSafe(A) : t("noSettingAny"))}</p>`).join("");
    return A.proposals.filter(p => !p.same && p.set != null).map(p => {
      const kinds = [p.kind, ...A.proposals.filter(q => q.same === p.kind).map(q => q.kind)];
      const title = kinds.map(k => esc(t("prop_" + k))).join(" = ");
      const rec = A.rec && A.rec.set === p.set, c = plan == null ? null : A.cell(p.set, plan);
      const inPlan = c && c.ok ? `<b>${fmt(c.g)}</b> ${esc(S.goal.column)} ${esc(t("propIfPlan", { c: cn }))} · ${esc(p.x != null && p.x <= 1e-12 ? t("propBest") : t("propGivesUp", { p: pa(p.x) }))}`
        : `<span class="bad">${esc(t("propBreaksPlan", { c: cn }))}</span>`;
      const open = p.open - (c && c.complete ? 0 : 1), fails = p.fails - (c && c.ok ? 0 : 1) - open;
      const rest = fails > 0 || open > 0 ? [fails > 0 ? `<span class="bad">${esc(t("tradeGreedyBreaks", { n: fails }))}</span>` : "", open > 0 ? `<span class="mut">${esc(t("openIn", { n: open }))}</span>` : ""].filter(Boolean).join(" · ")
        : p.y == null ? esc(t("propHoldsAll", everyOf(A))) : `${esc(t("propHoldsAll", everyOf(A)))} · ${esc(t("propLosesUpTo", { p: pa(p.y) }))}`;
      // R48-B3: one colour meaning - green holds every limit in scope, red breaks one, amber the recommended one that
      // breaks one (its risk taken knowingly); the recommendation is marked by the accent badge, not by a colour
      const tone = !p.fails ? "t-ok" : rec ? "t-warn" : "t-bad";
      return `<div class="prop ${tone}${rec ? " rec" : ""}${p.fails ? " risk" : ""}" data-kind="${p.kind}" data-set="${p.set}">`
        + (rec || p.set === CH ? badge(p.set) : "") + `<div class="kicker">${title}</div>${kinds.length > 1 ? "" : `<div class="mut sm">${esc(t("prop_" + kinds[0] + "Sub", { c: cn, ...everyOf(A) }))}</div>`}`
        + `<div class="pset">${esc(setShort(p.set))}</div>`
        + `<div class="sm">${inPlan}</div><div class="sm">${rest}</div>`
        + `<button class="sm" data-act="pick" data-i="${p.set}" data-tune="${esc(keyOf(p.set))}">${esc(t("showIt"))}</button></div>`;
    }).join("") + none;
  }

  // R48-B1: the study as asked (one case) - the best set by name, its goal, its margin to each limit; the runners-up and
  // what each gives up (a click shows it below)
  // measured in some scenarios only: the best in each, and none over all of them
  const eachHTML = () => { const sc = Object.keys((HD.each[0] || {}).values || {}).join(" + "); return `<div class="prop runbox"><div class="kicker">${esc(t("eachBest", { h: sc }))}</div><table class="runners"><tr><th class="l">${esc(sc)}</th><th class="l">${esc(t("set"))}</th><th>${esc(S.goal.column)}</th>${ops.length ? `<th class="l">${esc(t("eachMeet"))}</th>` : ""}</tr>`
      + HD.each.map(x => `<tr><td class="l">${esc(x.at)}</td><td class="l">${esc(iso(x.set) || "–")}</td><td>${x.goal == null ? "–" : `★ ${fmt(x.goal)}`}</td>${ops.length ? `<td class="l">${ltr(`${x.holding} / ${x.sets}`)}</td>` : ""}</tr>`).join("") + `</table></div>`; };
  function wholeHTML(A) {
    if (HD && HD.each) return headHTML() + eachHTML();
    const w = A.W[0], first = w == null ? -1 : A.best[w], b = CH != null && w != null && A.cell(CH, w) ? CH : first;
    if (b < 0) return headHTML() + `<div class="prop t-bad" data-kind="whole"><div class="b bad">${esc(t("wholeNone"))}</div></div>`;
    const x = A.cell(b, w), on = ops.map((c, k) => k).filter(k => S.on[k]), good = A.ok(b, w);
    const marg = on.map(k => {
      if (!editable(k)) return `<li><span class="${x.pass[k] ? "ok" : "bad"}">${x.pass[k] ? "✓" : "✗"}</span> ${esc(condLabel(k))}</li>`;
      const m = x.margin[k], ok = x.pass[k];
      return `<li><span class="${!ok ? "bad" : m < 0.05 ? "warn" : "ok"}">${ok ? "✓" : "✗"}</span> ${esc(condName(k))}: ${esc(t(ok ? "wholeMargin" : "wholePast", { x: fmt0(x.worst[k]), p: pa(m) }))}</li>`;
    }).join("");
    const L = A.cand.filter(i => A.ok(i, w)).sort((p, q) => A.cost(p, w) - A.cost(q, w) || A.cell(p, w).j - A.cell(q, w).j);
    const N = Math.max(3, Math.min(10, S.topN || 3)), top = S.pick != null ? S.pick : b;
    const tight = i => { const c = A.cell(i, w); return c.lim >= 0 ? `${ops[c.lim].column} ${pa(c.lm)}` : "–"; };
    // a number is Results' own: "2" another good place - the others of the ranking have none, or "2" would be two combinations - or, with no
    // places to tell, the ranking's
    const NO = new Map(HD && HD.places ? HD.places : L.map((i, r) => [i, r + 1]).slice(0, N + 1)), others = L.filter(i => i !== b), rest = others.filter((i, r) => r < N || NO.has(i));
    const LA = SPEC.leftAt;                                                // what is not taken into account, and where each was measured
    const runners = rest.length ? `<table class="runners"><tr><th class="l">#</th><th class="l">${esc(t("set"))}</th>${LA ? LA.columns.map(c => `<th class="l">${esc(c)}</th>`).join("") : ""}<th>${esc(S.goal.column)}</th><th>${esc(t("givesUp"))}</th><th class="l">${esc(t("tightestCol"))}</th></tr>`
      + rest.map(i => `<tr class="clk ${top === i ? "pick" : ""}" data-act="pick" data-i="${i}"><td class="l">${i === STAR ? "★" : NO.has(i) ? NO.get(i) : "·"}</td><td class="l">${esc(setNamed(i))}</td>${LA ? LA.of[i].map(v => `<td class="l">${esc(iso(v) || "–")}</td>`).join("") : ""}<td>${fmt(A.cell(i, w).g)}</td><td class="warn">${esc(pa(A.rel(i, w)))}</td><td class="l">${esc(tight(i))}</td></tr>`).join("") + `</table>`
      : `<p class="mut sm">${esc(t("wholeNoRunners"))}</p>`;
    const sign = mark(b) || (SURE ? "" : "○");
    return headHTML() + `<div class="prop${mark(b) ? " rec" : ""} ${!good ? "t-bad" : SURE ? "t-ok" : ""}" data-kind="whole" data-set="${b}">`
      + `<div class="pset" data-mark="${sign}">${esc(setNamed(b))}</div><div><b>${fmt(x.g)}</b> ${esc(S.goal.column)}${!SPEC.one ? ` <span class="mut sm">(${esc(t("stat_" + (S.goal.stat || "worst")))})</span>` : ""}</div>`
      + (marg ? `<div class="sm mut">${esc(t("wholeMargins"))}</div><ul class="marg">${marg}</ul>` : "")
      + (top !== b ? `<button class="sm" data-act="pick" data-i="${b}">${esc(t("showIt"))}</button>` : "") + `</div>`
      + `<div class="prop runbox"><div class="kicker">${esc(t("wholeRunners"))}</div><div class="mut sm">${esc(t("wholeHold", { n: A.holding[w], of: A.cand.length }))}${HD && HD.unknown && ops.length ? " " + esc(t("wholeUnknown", { n: HD.unknown })) : ""}</div>${runners}</div>`;
  }

  function manyLines(A, ri) {
    const ok = A.W.filter(w => A.ok(ri, w)), bestN = ok.filter(w => (A.rel(ri, w) || 0) <= 1e-12).length;
    const br = A.W.filter(w => A.best[w] >= 0 && !A.ok(ri, w)).map(w => ({ case: w, broken: A.broken(ri, w), complete: !!(A.cell(ri, w) && A.cell(ri, w).complete) }));
    const uns = A.W.filter(w => A.best[w] < 0);
    return `<li class="ok">${esc(t("metInN", { n: ok.length, of: A.W.length, b: bestN }))}</li>`
      + (br.length ? `<li class="bad">${esc(breaksText(br))}.</li>` : "")
      + (uns.length ? `<li class="bad">${esc(t("noSettingIn", { c: uns.map(caseName).join(", ") }))}</li>` : "");
  }

  function decisionHTML(A) {
    if (CH != null) return `<div class="decide made"><div class="kicker">${esc(t("decisionMade"))}</div><b>✓ ${esc(setShort(CH))}</b></div>`;
    const items = A.decision.map(d => {
      if (d.kind === "use") return `<li>${t("dUse", { ...everyOf(A), s: `<b>${esc(setShort(d.set))}</b>`, p: esc(d.cost == null ? "–" : pct(d.cost)), c: esc(caseName(A.plan)) })}</li>`;
      if (d.kind === "accept") {
        const br = breaksText(d.breaks);
        return `<li>${t(br ? "dAccept" : "dAcceptClean", { o: `<b>${esc(optLabel(A, A.rec))}</b>`, x: esc(br) })}</li>`;
      }
      if (d.kind === "greedy") {
        const x = d.breaks.length ? breaksText(d.breaks) : t("propLosesUpTo", { p: pa(d.loss) });
        return `<li>${t("dGreedy", { c: esc(caseName(A.plan)), s: `<b>${esc(setShort(d.set))}</b>`, x: esc(x) })} <button data-act="pick" data-i="${d.set}" data-tune="${esc((A.options.find(o => o.set === d.set) || {}).key || "")}">${esc(t("showIt"))}</button></li>`;
      }
      if (d.kind === "safest") return `<li>${t("dSafest", { ...everyOf(A), s: `<b>${esc(setShort(d.set))}</b>`, p: esc(d.cost == null ? "–" : pct(d.cost)), c: esc(caseName(A.plan)) })} <button data-act="pick" data-i="${d.set}" data-tune="safe">${esc(t("showIt"))}</button></li>`;
      // R48-B5: said once - the limits' moves, their bars and Apply are in What it would take; here a link to it
      if (d.kind === "loosen") return `<li>${t("dLoosenLink", { s: `<b>${esc(setShort(d.set))}</b>`, c: esc(casesText(d.cases)), w: `<a href="#trade" data-act="nav" data-to="trade">${esc(t("needsTitle"))}</a>` })}</li>`;
      if (d.kind === "unsolvable") return `<li>${t("dUnsolvable", { c: esc(caseName(d.case)), x: esc(aloneText(d.alone)) })}</li>`;
      return "";
    }).join("");
    return `<div class="decide"><div class="kicker">${esc(t("decisionNeeded"))}</div><ol>${items}</ol></div>`;
  }

  // TR22 (owner, 2026-12-07: "the 2nd or 3rd best in one assumption may fall less in the other and be better overall -
  // a visual chart to decide"): every candidate a point - what it gives up in the planned case (across) against the
  // most it loses in the others (up); the front, the best trade (★); a click shows the setting in Tune for…
  function renderTrade(A, top) {
    const tr = A.trade;
    // TR23: one main picture - the trade-off when a setting holds in every case, else what it would take
    const needs = !tr || !tr.front.length ? needsHTML(A) : "";
    $("trade").hidden = !tr && !needs;
    $("tradeTitle").textContent = t(needs ? "needsTitle" : "tradeTitle");
    $("tradeHint").textContent = needs ? "" : t("tradeHint");
    if (needs) { $("tradeSay").innerHTML = esc(t(A.open ? "needsSayRun" : "needsSay")); $("tradeChart").innerHTML = needs; return; }
    if (!tr) { $("tradeSay").innerHTML = ""; $("tradeChart").innerHTML = ""; return; }
    const P_ = i => tr.points.find(p => p.set === i), g = P_(tr.greedy), k = tr.knee == null ? null : P_(tr.knee);
    const cn = esc(caseName(tr.plan));
    let say;
    if (!tr.front.length) say = esc(t(A.open ? "tradeNoFrontRun" : "tradeNoFront"));
    else if (k && k.set === tr.greedy) say = t("tradeIsBest", { c: cn });
    else {
      const gw = g && g.fails > g.open ? t("tradeGreedyBreaks", { n: g.fails - g.open }) : g && g.open ? t("openIn", { n: g.open }) : t("tradeGreedyLoses", { y: esc(pa(g ? g.y : null)) });
      say = t("tradeKnee", { n: tr.kneeRank, c: cn, x: `<b>${esc(pa(k.x))}</b>`, y: `<b>${esc(pa(k.y))}</b>`, g: gw, s: `<b>${esc(setShort(k.set))}</b>` });
    }
    $("tradeSay").innerHTML = say;
    $("tradeChart").innerHTML = tradeChart(A, top);
  }
  // TR23: no setting holds in every case - how far each limit must move for one setting to fit them (Apply), and the
  // cases no setting can meet, each limit alone
  function needsHTML(A) {
    const R = A.relax[0], uns = A.W.filter(w => A.best[w] < 0);
    if (!R && !uns.length) return "";
    const top = Math.max(1e-9, ...(R ? R.needs.map(y => y.stretch) : []));
    let h = "";
    if (R && R.needs.length) {
      h += `<div class="needs">${R.needs.map(y => `<div class="nrow"><span class="nlab">${esc(cexpr(y.k, S.limits[y.k]))} → <b>${fmt(y.nice)}</b></span>`
        + `<span class="nbar"><i style="width:${Math.max(4, Math.round(100 * y.stretch / top))}%"></i></span><span class="nval">${esc(pct(y.stretch))}</span></div>`).join("")}</div>`
        + `<p class="sm">${t("needsThen", { s: `<b>${esc(setShort(R.set))}</b>`, c: esc(casesText(A.D)) })} <button class="pri" data-act="apply">${esc(t("apply"))}</button></p>`;
    }
    if (uns.length) h += `<ul class="sm">${uns.map(w => `<li>${esc(t("caseNeeds", { c: caseName(w), x: aloneText(((A.alone[w] || []).find(a => !a.none)) || null) }))}</li>`).join("")}</ul>`;
    return h;
  }
  function tradeChart(A, top) {
    // a setting that breaks a limit in the plan: a column of its own (right); one that breaks one elsewhere: a band of
    // its own (top) - never on the axes, where its loss would read as "nothing lost"
    const tr = A.trade, W = 920, H = 390, X0 = 74, X1 = W - 150, Y0 = H - 56, Y1 = 76, XF = W - 70, YF = 42;
    const pts = tr.points, inPlan = pts.filter(p => p.x != null), held = pts.filter(p => !p.fails);
    const mx0 = Math.max(0.01, ...inPlan.map(p => p.x)), my0 = Math.max(0.01, ...held.map(p => p.y));
    // R48-B7: the axes end on a round percentage, their ticks round
    const xt = ticksOf(0, mx0 * 1.08, 4), yt = ticksOf(0, my0 * 1.12, 4);
    const sx = xt[xt.length - 1] < mx0 * 1.08 ? xt[xt.length - 1] + niceStep(mx0 * 1.08 / 4) : xt[xt.length - 1];
    const sy = yt[yt.length - 1] < my0 * 1.12 ? yt[yt.length - 1] + niceStep(my0 * 1.12 / 4) : yt[yt.length - 1];
    if (xt[xt.length - 1] < sx) xt.push(+sx.toPrecision(6));
    if (yt[yt.length - 1] < sy) yt.push(+sy.toPrecision(6));
    const px = x => X0 + x / sx * (X1 - X0), py = y => Y0 - y / sy * (Y0 - Y1);
    const me = Math.max(1e-9, ...pts.map(p => p.exp || 0)), rad = p => 5 + 7 * Math.sqrt((p.exp || 0) / me);
    let h = `<svg class="chart trade" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(t("tradeTitle"))}">`;
    for (const y of yt) h += `<line class="grid" x1="${X0}" x2="${X1}" y1="${py(y)}" y2="${py(y)}"/><text class="tick" x="${X0 - 6}" y="${py(y) + 4}" text-anchor="end">${esc(pa(y))}</text>`;
    for (const x of xt) h += `<text class="tick" x="${px(x)}" y="${Y0 + 16}" text-anchor="middle">${esc(pa(x))}</text>`;
    h += `<text class="yname lbl" x="${(X0 + X1) / 2}" y="${H - 18}" text-anchor="middle">${esc(t("tradeX", { c: caseRaw(tr.plan) }))}</text>`;
    h += `<text class="yname lbl" transform="translate(16,${(Y0 + Y1) / 2}) rotate(-90)" text-anchor="middle">${esc(t("tradeY"))}</text>`;
    // the settings that break a limit in the planned case: a column of their own, at their loss elsewhere
    if (pts.some(p => p.x == null)) h += `<line class="grid" x1="${XF - 30}" x2="${XF - 30}" y1="${YF - 14}" y2="${Y0}"/><text class="tick bad lbl" x="${XF}" y="${Y0 + 16}" text-anchor="middle">${esc(t("tradeFailsPlan"))}</text>`;
    if (pts.some(p => p.fails)) h += `<line class="grid" x1="${X0}" x2="${X1}" y1="${(YF + Y1) / 2}" y2="${(YF + Y1) / 2}"/><text class="tick bad lbl" x="${X0}" y="${YF - 22}" text-anchor="${RTL ? "end" : "start"}">${esc(t("tradeFailsElse"))}</text>`;
    const front = pts.filter(p => tr.front.includes(p.set)).sort((a, b) => a.x - b.x);
    if (front.length > 1) h += `<polyline class="front" points="${front.map(p => `${px(p.x).toFixed(1)},${py(p.y).toFixed(1)}`).join(" ")}"/>`;
    const spot = new Map();                     // settings on one spot (the column, the band): side by side
    for (const p of pts.slice().sort((a, b) => (b.exp || 0) - (a.exp || 0))) {
      let x = p.x == null ? XF : px(p.x);
      const y = p.fails ? YF : py(p.y), bad = p.x == null || p.fails > 0, r = rad(p);
      const k = `${Math.round(x)}|${Math.round(y)}`, n = spot.get(k) || 0;
      spot.set(k, n + 1);
      x += n ? (n % 2 ? 1 : -1) * Math.ceil(n / 2) * 22 : 0;
      const tip = `${setName(p.set)} — ${p.x == null ? t("tradeFailsPlan") : t("tradeX", { c: caseRaw(tr.plan) }) + " " + pa(p.x)}; ${t("tradeY")} ${pa(p.y)}${p.fails ? "; " + t("tradeGreedyBreaks", { n: p.fails }) : ""}; ${t("tradeExp")} ${pa(p.exp)}`;
      h += `<g class="tpt ${bad ? "bad" : tr.front.includes(p.set) ? "front" : ""} ${p.set === top ? "shown" : ""}" data-act="pick" data-i="${p.set}" data-set="${p.set}" style="cursor:pointer">`
        + `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${r.toFixed(1)}"/>`
        + (p.fails && p.x != null ? `<text class="tick bad" x="${(x + r + 3).toFixed(1)}" y="${(y + 4).toFixed(1)}">✗${p.fails}</text>` : "")
        + (p.set === tr.knee && p.set !== tr.greedy ? `<text class="star" x="${x.toFixed(1)}" y="${(y - r - 4).toFixed(1)}" text-anchor="middle">★</text>` : "")
        + (p.set === tr.greedy ? `<text class="tick lbl" x="${x.toFixed(1)}" y="${(p.fails ? y + r + 13 : y - r - 5).toFixed(1)}" text-anchor="middle">${esc(t("tradeGreedy", { c: caseShort(tr.plan) }))}</text>` : "")
        + `<title>${esc(tip)}</title></g>`;
    }
    return h + `</svg>`;
  }

  function renderTune(A, top, selKey) {
    $("tuneBtns").innerHTML = WHOLE ? "" : A.options.map(o => `<button class="tb ${o.key === selKey ? "pri" : ""}" data-act="pick" data-i="${o.set}" data-tune="${esc(o.key)}">${esc(optLabel(A, o))}${A.rec && o.key === A.rec.key || o.set === CH ? " " + mark(o.set) : ""}<small>${esc([optSub(A, o), setShort(o.set)].filter(Boolean).join(" · "))}</small></button>`).join("")
      + A.W.filter(w => A.best[w] < 0).map(w => `<button class="tb" disabled>${esc(t("tuneFor", { c: caseName(w) }))}<small>${esc(t("noSettingHere"))}</small></button>`).join("");
    if (top == null) { $("mTitle").textContent = ""; $("mViolin").innerHTML = ""; $("mCrit").innerHTML = ""; $("mConds").innerHTML = ""; return; }
    const so = A.options.find(o => o.key === selKey);
    $("mTitle").textContent = WHOLE ? t("wholeGet", { s: setName(top) }) : t("whatYouGet", { o: so ? optLabel(A, so) : t("selected"), s: setName(top) });
    $("mViolin").innerHTML = vchart(A, top, { col: S.goal.column, k: null }, 920, 370);
    const cs = A.critical(top), unsW = A.W.filter(w => !(A.D.length ? A.D : A.W).includes(w)), crit = cs[0];
    let ct;
    if (!crit) ct = t("noLimitsSet");
    else if (crit.brokenIn.length > MANY) { const wst = crit.brokenIn.reduce((a, b) => (A.cell(top, b).margin[crit.k] < A.cell(top, a).margin[crit.k] ? b : a)); ct = t("critBrokenN", { c: `<b>${esc(ops[crit.k].column)}</b>`, n: crit.brokenIn.length, p: esc(isFinite(crit.margin) ? pa(-crit.margin) : "–"), l: fmt(A.lims[crit.k]), w: esc(caseName(wst)) }); }
    else if (crit.margin < 0 || crit.brokenIn.length) ct = t("critBroken", { c: `<b>${esc(ops[crit.k].column)}</b>`, w: esc(crit.brokenIn.map(caseName).join(", ")), p: esc(isFinite(crit.margin) ? pa(-crit.margin) : "–"), l: fmt(A.lims[crit.k]) });
    else ct = t(crit.margin < 0.001 ? "critTight" : "critOk", { c: `<b>${esc(ops[crit.k].column)}</b>`, p: esc(pa(crit.margin)) });
    $("mCrit").className = "take " + (!crit ? "ok" : crit.margin < 0 || crit.brokenIn.length ? "bad" : crit.margin < 0.05 ? "warn" : "ok");
    $("mCrit").innerHTML = ct + (unsW.length ? ` <span class="mut sm">${esc(t("notCounted", { c: unsW.map(caseName).join(", ") }))}</span>` : "");
    const fixed = ops.map((c, k) => k).filter(k => !editable(k));
    const card = (x, n) => `<div class="card ${n === 0 && (x.margin < 0.05 || x.brokenIn.length) ? (x.margin < 0 || x.brokenIn.length ? "bad" : "warn") : ""}"><div class="row spread"><b>${esc(condName(x.k))}</b>${n === 0 ? `<span class="pill ${x.margin < 0 || x.brokenIn.length ? "bad" : x.margin < 0.05 ? "warn" : "ok"}">${esc(t("critical"))}</span>` : `<span class="sm mut">${esc(t("tightest", { p: pct(x.margin) }))}</span>`}</div>${n === 0 ? vchart(A, top, { col: ops[x.k].column, k: x.k }, 920, 300) : vchart(A, top, { col: ops[x.k].column, k: x.k }, 560, 260)}</div>`;
    $("mConds").innerHTML = (cs.length ? card(cs[0], 0) : "") + (cs.length > 1 ? `<details class="more"><summary>${esc(t("everyLimit", { n: cs.length - 1 }))}</summary><div class="grid two">${cs.slice(1).map((x, n) => card(x, n + 1)).join("")}</div></details>` : "")
      + (fixed.length ? `<div class="card"><b>${esc(t("fixedTitle"))}</b><ul>${fixed.map(k => `<li>${esc(condLabel(k))}: ${A.W.map(w => { const c = A.cell(top, w); return `${esc(caseShort(w))} ${c && c.pass[k] ? "<span class=ok>✓</span>" : "<span class=bad>✗</span>"}`; }).join(" · ")}</li>`).join("")}</ul></div>` : "");
  }

  function renderAll(A, selKey) {
    let h = `<tr><th class="l">${esc(t("option"))}</th>${A.W.map((w, k) => `<th class="l">${esc(t("ifCase", { c: caseShort(w) }))}<br><span class="mut sm">${esc(likely(k, A.W.length))}</span></th>`).join("")}<th class="l">${esc(t("worksIn"))}</th></tr>`;
    for (const o of A.options) {
      const n = A.W.filter(w => A.ok(o.set, w)).length;
      h += `<tr class="clk ${o.key === selKey ? "pick" : ""}" data-act="pick" data-i="${o.set}" data-tune="${esc(o.key)}"><td class="l"><b>${esc(optLabel(A, o))}</b>${A.rec && o.key === A.rec.key || o.set === CH ? " " + badge(o.set) : ""}<br><span class="mut sm">${esc(setShort(o.set))}</span></td>`
        + A.W.map(w => {
          const x = A.cell(o.set, w);
          if (x && x.ok) { const l = A.rel(o.set, w); return `<td class="l"><span class="cell ok">✓ ${fmt(x.g)}</span> <span class="sm ${l <= T() ? "ok" : "warn"}">${esc(l <= 1e-12 ? t("best") : pct(l))}</span></td>`; }
          const b = surely(A, o.set, w), sure = x && (x.complete || b.length > 0);
          return `<td class="l"><span class="cell ${sure ? "bad" : "mut"}">${sure ? "✗ " : ""}${esc(!x ? t("notRun") : !sure ? t("notEveryScenario") : b.length ? b.map(z => z.past == null ? condLabel(z.k) : `${ops[z.k].column} ${pct(z.past)}`).join(", ") : t("fails"))}</span></td>`;
        }).join("") + `<td class="l ${n === A.W.length ? "ok" : n ? "warn" : "bad"}">${esc(t("nOf", { n, of: A.W.length }))}</td></tr>`;
    }
    $("score").innerHTML = h;
  }
  const T = () => A.T;

  function renderEng(A, top, statLab) {
    // limits
    $("dConds").innerHTML = `<table><tr><th class="l">${esc(t("on"))}</th><th class="l">${esc(t("condition"))}</th><th>${esc(t("limit"))}</th><th>${esc(t("asSent"))}</th></tr>`
      + ops.map((c, k) => editable(k)
        ? `<tr><td class="l"><input type="checkbox" data-act="on" data-k="${k}" ${S.on[k] ? "checked" : ""} aria-label="${esc(c.column)}"></td><td class="l">${esc(ltr(c.column + " " + c.op))}</td><td><input type="number" step="any" data-act="lim" data-k="${k}" value="${S.limits[k]}" aria-label="${esc(t("limit"))} ${esc(c.column)}"></td><td class="mut">${fmt(c.limit)}${S.limits[k] !== c.limit ? ` <span class="warn">${pct((S.limits[k] - c.limit) / (Math.abs(c.limit) || 1))}</span>` : ""}</td></tr>`
        : `<tr><td class="l">✓</td><td class="l">${esc(condLabel(k))}</td><td colspan="2" class="mut">${esc(t("fixed"))}</td></tr>`).join("") + `</table>`;
    // stage 1: each case alone
    const N = Math.max(1, Math.min(10, S.topN || 3));
    $("topN").value = N;
    const nUns = A.W.length - A.solv.length;
    $("t1").className = "take " + (nUns ? "bad" : "ok");
    $("t1").innerHTML = esc(t("solvableN", { n: A.solv.length, of: A.W.length })) + (nUns ? " " + esc(t("unsolvableList", { c: A.W.filter(w => A.best[w] < 0).map(caseName).join(", ") })) : "");
    $("panels").innerHTML = A.W.map((w, k) => {
      const head = `<div class="row spread"><b>${esc(caseName(w))}</b><span class="sm mut">${esc(likely(k, A.W.length))} ${A.best[w] >= 0 ? `<span class="pill ok">${esc(t("setsHold", { n: A.holding[w], of: A.cand.length }))}</span>` : `<span class="pill bad">${esc(t("noSetHolds"))}</span>`}</span></div>`;
      if (A.best[w] >= 0) {
        const L = A.cand.filter(i => A.ok(i, w)).sort((p, q) => A.cost(p, w) - A.cost(q, w) || A.cell(p, w).j - A.cell(q, w).j).slice(0, N);
        const b0 = A.cell(L[0], w);
        return `<div class="card">${head}<table class="mini">${L.map((i, r) => { const x = A.cell(i, w), l = A.rel(i, w); return `<tr class="clk ${top === i ? "pick" : ""}" data-act="pick" data-i="${i}"><td class="l">${esc(mark(i))} ${esc(setShort(i))}</td><td><b>${fmt(x.g)}</b></td><td class="mut">${esc(r ? (l < 1e-12 ? t("same") : pct(l)) : t("best"))}</td><td class="mut sm">${x.lim >= 0 ? esc(t("closest", { c: ops[x.lim].column, p: pct(x.lm) })) : ""}</td></tr>`; }).join("")}</table>${A.holding[w] > N ? `<div class="mut sm">${esc(t("moreHold", { n: A.holding[w] - N }))}</div>` : ""}${b0 ? "" : ""}</div>`;
      }
      const al = A.alone[w] || [], first = al.find(a => !a.none);
      return `<div class="card bad">${head}<ul>${al.map(a => `<li>${a.none ? esc(t("aloneNone", { c: ops[a.k].column })) : esc(t("aloneRow", { c: cexpr(a.k, S.limits[a.k]), b: fmt(a.nice), p: pct(a.stretch) }))}</li>`).join("")}</ul>`
        + (first ? `<div class="sm">${t("aloneTry", { c: `<b>${esc(ops[first.k].column)}</b>`, v: fmt(first.nice), s: `<b>${esc(setShort(first.set))}</b>` })} <button data-act="tryk" data-k="${first.k}" data-v="${first.nice}">${esc(t("try"))}</button></div>` : "") + `</div>`;
    }).join("");
    // stage 2: side by side
    $("side").innerHTML = sideChart(A, top, N, statLab);
    const bs = A.solv.map(w => [w, A.cell(A.best[w], w)]);
    let t2 = nUns ? esc(t("t2Uns", { n: nUns, of: A.W.length })) + " " : esc(t("t2All")) + " ";
    if (bs.length > 1) {
      const bb = bs.reduce((a, b) => (b[1].c < a[1].c ? b : a)), wo = bs.reduce((a, b) => (b[1].c > a[1].c ? b : a));
      t2 += esc(t("t2Range", { g: S.goal.column, a: fmt(bb[1].g), ca: caseShort(bb[0]), b: fmt(wo[1].g), cb: caseShort(wo[0]), p: pct((wo[1].c - bb[1].c) / (Math.abs(bb[1].g) || 1)) })) + " ";
    }
    if (A.hardest) t2 += `<b>${esc(caseShort(A.hardest.case))}</b> ` + esc(t("t2Hard", { g: S.goal.column, n: A.hardest.count, of: A.hardest.of }));
    $("t2").className = "take " + (nUns ? "bad" : "ok"); $("t2").innerHTML = t2;
    // stage 3: the plan and the scope
    const pm = S.plan || "likely";
    $("planBtns").innerHTML = `<button data-act="plan" data-v="likely" class="${pm === "likely" ? "pri" : ""}">${esc(t("planLikely", { c: A.W.length ? caseShort(A.W[0]) : "–" }))}</button>`
      + A.W.map(w => `<button data-act="plan" data-v="${esc(K(caseVal(w)))}" class="${pm !== "likely" && pm !== "unknown" && K(pm) === K(caseVal(w)) ? "pri" : ""}">${esc(caseShort(w))}</button>`).join("")
      + `<button data-act="plan" data-v="unknown" class="${pm === "unknown" ? "pri" : ""}">${esc(t("planUnknown"))}</button>`;
    $("t3p").innerHTML = A.plan == null ? "" : esc(t(A.planKnown ? "planKnownText" : "planUnknownText", { c: caseName(A.plan), g: S.goal.column }));
    $("scopeBtns").innerHTML = [["solvable", t("scopeSolvable", { n: nUns })], ["all", t("scopeAll")]].map(([k, l]) => `<button data-act="scope" data-v="${k}" class="${S.scope === k ? "pri" : ""}">${esc(l)}</button>`).join(" ");
    // stage 4: greedy, balanced, safest
    $("tol").value = Math.round(A.T * 100); $("tolV").textContent = Math.round(A.T * 100) + "%";
    const seen = {};
    const card = (i, name, how, none) => {
      if (i == null) return `<div class="card"><b>${esc(name)}</b><div class="mut sm">${esc(how)}</div><div class="${none ? "sm" : "big"} bad">${esc(none || t("noneHere"))}</div></div>`;
      const same = seen[i]; seen[i] = seen[i] || name;
      const pc = A.plan != null && A.ok(i, A.plan) ? A.cell(i, A.plan).g : null, vs = A.plan != null ? A.rel(i, A.plan) : null;
      const oth = A.D.filter(w => w !== A.plan), not = oth.filter(w => !A.ok(i, w)), brk = not.filter(w => A.judged(i, w));
      return `<div class="card rule ${top === i ? "sel" : ""}" data-act="pick" data-i="${i}" tabindex="0" role="button"><b>${esc(name)}</b><div class="mut sm">${esc(how)}</div><div class="big">${esc(setName(i))}</div>`
        + (same ? `<div class="mut sm">${esc(t("sameAs", { x: same }))}</div>` : `<div class="kv"><span class="mut">${esc(t("underPlan", { c: A.plan == null ? "–" : caseShort(A.plan) }))}</span><span>${pc == null ? `<span class="bad">${esc(t("fails"))}</span>` : fmt(pc) + ` <span class="${vs <= A.T + 1e-12 ? "ok" : "warn"}">${esc(vs <= 1e-12 ? t("best") : pct(vs))}</span>`}</span></div>`
          + `<div class="kv"><span class="mut">${esc(t("goodUnder", { t: Math.round(A.T * 100) }))}</span><span>${ltr(`${A.profile[i].good} / ${A.D.length}`)}</span></div>`
          + `<div class="kv"><span class="mut">${esc(t("ifWrong"))}</span><span>${!oth.length ? "–" : brk.length ? `<span class="bad">${esc(t("breaksIn", { n: brk.length, of: oth.length }))}</span>` : not.length ? `<span class="mut">${esc(t("openIn", { n: not.length }))}</span>` : `<span class="ok">${esc(t("lossUpTo", { p: pct(A.profile[i].maxRel) }))}</span>`}</span></div>`) + `</div>`;
    };
    $("rules").innerHTML = !A.D.length ? `<p class="bad">${esc(t("noneSolvable"))}</p>` : `<div class="grid cards">${card(A.greedy, t("prop_greedy"), t("greedyHow", { c: A.plan == null ? "–" : caseName(A.plan) }))}${A.apart ? "" : card(A.compromise, t("propCompromise"), t(A.trade && A.trade.knee != null ? "kneeHow" : "balancedHow", everyOf(A)))}${card(A.safest, t("safestName"), t("safestHow", everyOf(A)), noSafe(A))}</div>` + expectTable(A, top);
    $("hard").innerHTML = hardBox(A);
    $("relax").innerHTML = A.relax.length ? `<tr><th class="l">${esc(t("set"))}</th><th class="l">${esc(t("limitsNeeded"))}</th><th>${esc(t("largest"))}</th><th>${esc(t("worstGoal", { g: S.goal.column }))}</th><th></th></tr>`
      + A.relax.map(r => `<tr><td class="l">${esc(setShort(r.set))}</td><td class="l">${r.needs.length ? esc(needsText(r.needs)) : `<span class="ok">${esc(t("noChange"))}</span>`}</td><td class="${r.stretch > 0 ? "warn" : "ok"}">${r.stretch > 0 ? pct(r.stretch) : "0"}</td><td>${fmt(A.dirMin ? r.worst : -r.worst)}</td><td>${r.stretch > 0 ? `<button data-act="try" data-i="${r.set}">${esc(t("try"))}</button>` : ""}</td></tr>`).join("")
      : `<tr><td class="mut">${esc(t("noRelax"))}</td></tr>`;
    // every set
    const list = A.cand.slice().sort((a, b) => (A.D.length - A.profile[a].held) - (A.D.length - A.profile[b].held) || A.profile[a].maxRel - A.profile[b].maxRel || a - b);
    $("allSets").innerHTML = `<tr><th class="l">${esc(t("set"))}</th><th class="l">${esc(t("holdsCases"))}</th><th>${esc(t("inPlan"))}</th><th>${esc(t("largestLoss"))}</th></tr>`
      + list.map(i => `<tr class="clk ${top === i ? "pick" : ""}" data-act="pick" data-i="${i}"><td class="l">${esc(setShort(i))}</td><td class="l">${A.W.map(w => `<span class="hc ${A.ok(i, w) ? "ok" : "bad"}" title="${esc(caseName(w))}"></span>`).join("")}</td><td>${A.plan != null && A.ok(i, A.plan) ? fmt(A.cell(i, A.plan).g) : "✗"}</td><td>${A.profile[i].held ? pct(A.profile[i].maxRel) : "–"}</td></tr>`).join("");
    // the decision record
    const rec = top == null ? null : {
      chosen: Object.fromEntries(P.map((p, j) => [p, G.sets[top][j]])), recommended: A.rec ? optLabel(A, A.rec).replace(/[\u2068\u2069]/g, "") : null,
      holdsIn: A.W.filter(w => A.ok(top, w)).map(caseRaw), failsIn: A.D.filter(w => !A.ok(top, w)).map(caseRaw),
      goal: { column: S.goal.column, direction: S.goal.direction, statistic: S.goal.stat },
      conditions: ops.map((c, k) => (editable(k) ? { column: c.column, op: c.op, limit: S.limits[k], asSent: c.limit, on: S.on[k] } : { condition: condLabel(k), fixed: true })),
      cases: A.W.map(caseRaw), plan: A.plan == null ? null : caseRaw(A.plan), scope: S.scope, tolerancePct: Math.round(A.T * 100),
      leftOut: { parameterValues: S.offLevels, scenarioValues: S.offScen, cases: S.offCases }, source: SPEC.source || null
    };
    $("record").value = JSON.stringify(rec, null, 1);
  }

  function sideChart(A, top, N, statLab) {
    const many = A.W.length > 8, WW = many ? Math.max(900, 120 + 46 * A.W.length) : 900;
    const X0 = 72, X1 = WW - 20, Y0 = 262, Y1 = 40, vals = [];
    A.solv.forEach(w => A.cand.forEach(i => { if (A.ok(i, w)) vals.push(A.cell(i, w).g); }));
    const [y0, y1] = vals.length ? pad(Math.min(...vals), Math.max(...vals)) : [0, 1];
    const cw = (X1 - X0) / Math.max(1, A.W.length), px = k => X0 + cw * (k + 0.5), py = y => Y0 - (y - y0) / ((y1 - y0) || 1) * (Y0 - Y1);
    const bw = A.solv.length ? A.solv.reduce((a, b) => (A.cost(A.best[b], b) < A.cost(A.best[a], a) ? b : a)) : null;
    const bb = bw != null ? A.cell(A.best[bw], bw) : null;
    let h = axisY(y0, y1, py, X0, X1) + `<text class="yname" transform="rotate(-90)" x="${-(Y0 + Y1) / 2}" y="14" text-anchor="middle">${esc(S.goal.column)}</text><text class="tick" x="${X1}" y="${Y1 - 22}" text-anchor="end">${esc(statLab)} · ${esc(t(A.dirMin ? "lowerBetter" : "higherBetter"))}</text>`;
    A.W.forEach((w, k) => {
      const x = px(k);
      h += many ? `<text class="tick" transform="translate(${x + 4},${Y0 + 12}) rotate(40)">${esc(caseShort(w))}</text>`
        : `<text class="cname" x="${x}" y="${Y0 + 16}" text-anchor="middle">${esc(caseShort(w))}</text><text class="tick" x="${x}" y="${Y0 + 30}" text-anchor="middle">${esc(likely(k, A.W.length))}</text>`;
      if (A.best[w] < 0) {
        const a = (A.alone[w] || []).find(z => !z.none);
        h += `<rect class="nohold" x="${x - cw * 0.38}" y="${Y1 - 6}" width="${cw * 0.76}" height="${Y0 - Y1 + 6}" rx="6"><title>${esc(t("noSetHolds"))}</title></rect>`
          + (many ? "" : `<text class="status bad" x="${x}" y="${(Y0 + Y1) / 2 - 10}" text-anchor="middle">${esc(t("noSetHolds"))}</text>`)
          + (a && !many ? `<text class="status bad sub" x="${x}" y="${(Y0 + Y1) / 2 + 8}" text-anchor="middle">${esc(`${ops[a.k].column} ${ops[a.k].op} ${fmt(a.nice)} (${pct(a.stretch)})`)}</text>` : "");
        return;
      }
      const L = A.cand.filter(i => A.ok(i, w)).sort((p, q) => A.cost(p, w) - A.cost(q, w));
      const gs = L.map(i => A.cell(i, w).g), lo = Math.min(...gs), hi = Math.max(...gs);
      h += `<rect class="range" x="${x - 9}" y="${py(hi)}" width="18" height="${Math.max(3, py(lo) - py(hi))}" rx="4"><title>${esc(t("setsHold", { n: gs.length, of: A.cand.length }))}: ${fmt(lo)} – ${fmt(hi)}</title></rect>`;
      L.slice(1, N).forEach(i => (h += `<circle class="dot acc" cx="${x}" cy="${py(A.cell(i, w).g)}" r="4"><title>${esc(setName(i))}: ${fmt(A.cell(i, w).g)}</title></circle>`));
      const b = A.cell(A.best[w], w), gap = bb ? (b.c - bb.c) / (Math.abs(bb.g) || 1) : 0;
      h += `<circle class="bestdot" cx="${x}" cy="${py(b.g)}" r="${many ? 5.5 : 7.5}"><title>${esc(setName(A.best[w]))}: ${fmt0(b.g)} (${esc(w === bw ? t("best") : pct(gap))})</title></circle>`
        + (many ? "" : `<text class="val" x="${x + 14}" y="${py(b.g) + 4}">${fmt(b.g)}</text><text class="tick" x="${x + 14}" y="${py(b.g) + 17}">${esc(w === bw ? t("best") : pct(gap))}</text>`);
      if (top != null) { const c = A.cell(top, w); if (c && c.g != null) h += c.ok ? `<circle class="ring" cx="${x}" cy="${py(c.g)}" r="11"><title>${esc(t("selected"))}: ${esc(setName(top))}</title></circle>` : `<text class="status bad" x="${x - 24}" y="${Math.max(Y1, Math.min(Y0, py(c.g))) + 5}" text-anchor="middle">✗</text>`; }
      if (A.hardest && A.hardest.case === w && !many) h += `<text class="status warn" x="${x}" y="${Y1 - 6}" text-anchor="middle">${esc(t("harder"))}</text>`;
    });
    const svg = `<svg class="chart" viewBox="0 0 ${WW} ${many ? 330 : 300}" ${many ? `style="min-width:${WW}px"` : ""} role="img" aria-label="${esc(t("s2Title"))}">${h}</svg>`;
    return many ? `<div class="scroll">${svg}</div>` : svg;
  }

  function expectTable(A, top) {
    const cols = [];
    for (const [n, i] of [[t("prop_greedy"), A.greedy], [t("propCompromise"), A.compromise], [t("safestName"), A.safest]]) { if (i == null) continue; const c = cols.find(c => c.i === i); if (c) c.n += " = " + n; else cols.push({ n, i }); }
    if (top != null && !cols.some(c => c.i === top)) cols.push({ n: t("selected"), i: top });
    const cell = (i, w) => {
      const x = A.cell(i, w); if (!x) return `<td class="l bad">${esc(t("notRun"))}</td>`;
      const b = A.broken(i, w), l = A.rel(i, w), okL = x.ok && l != null;
      return `<td class="l ${!x.ok ? "badbg" : okL && l <= A.T + 1e-12 ? "okbg" : ""}"><b>${fmt(x.g)}</b> <span class="sm ${!okL ? "mut" : l <= A.T + 1e-12 ? "ok" : "warn"}">${esc(!okL ? (A.best[w] < 0 ? t("noSetHolds") : "") : l <= 1e-12 ? t("best") : pct(l))}</span><br><span class="sm">${!x.complete ? `<span class="bad">${esc(t("notEveryScenario"))}</span>` : b.length ? `<span class="bad">✗ ${esc(b.map(brokenText).join(", "))}</span>` : `<span class="ok">✓ ${esc(t("limitsHold"))}</span>`}</span></td>`;
    };
    return `<h3>${esc(t("expectTitle"))}</h3><div class="scroll"><table class="expect"><tr><th class="l">${esc(t("ifReality"))}</th>${cols.map(c => `<th class="l">${esc(c.n)}<br><span class="mut sm">${esc(setShort(c.i))}</span></th>`).join("")}</tr>`
      + A.W.map((w, k) => `<tr><td class="l">${esc(caseName(w))}${w === A.plan ? ` <span class="pill ok">${esc(t(A.planKnown ? "planned" : "theBet"))}</span>` : ""}<br><span class="mut sm">${esc(likely(k, A.W.length))}</span></td>${cols.map(c => cell(c.i, w)).join("")}</tr>`).join("") + `</table></div>`;
  }

  function hardBox(A) {
    const hd = A.hardest;
    if (!hd || A.D.length < 2) return "";
    const H = hd.case, Wc = A.planKnown && A.plan !== H && A.D.includes(A.plan) ? A.plan : A.D.find(w => w !== H);
    const bH = A.best[H], bW = A.best[Wc];
    if (!(bH >= 0 && bW >= 0) || bH === bW) return "";
    const cellT = (i, w) => { const x = A.cell(i, w), b = A.broken(i, w), l = A.rel(i, w); return `<td>${fmt(x && x.g)} <span class="sm ${!x || !x.ok ? "bad" : l <= A.T + 1e-12 ? "ok" : "warn"}">${esc(!x || !x.ok ? "✗ " + (b.map(brokenText).join(", ") || t("fails")) : l <= 1e-12 ? t("best") : pct(l))}</span></td>`; };
    const atH = A.cell(bW, H), lH = A.rel(bW, H), atW = A.cell(bH, Wc), lW = A.rel(bH, Wc);
    let v;
    if (!A.broken(bW, H).length && !(atH && atH.ok)) v = `<span class="mut">${esc(`${t("ifCase", { c: caseName(H) })}: ${t(atH ? "notEveryScenario" : "notRun")}`)}</span>`;
    else if (!atH.ok) v = `<span class="bad">${esc(t("hardBreaks", { w: caseName(Wc), x: A.broken(bW, H).map(z => (z.past == null ? t("hardBreaksOne", { c: ops[z.k].column }) : t("hardBreaksBy", { c: ops[z.k].column, p: pa(z.past) }))).join(", "), h: caseName(H) }))}</span>`;
    else if (lH <= A.T + 1e-12) v = `<span class="ok">${esc(t("hardCheap", { w: caseName(Wc), h: caseName(H), p: pct(lH) }))}</span>` + (atW && atW.ok ? " " + esc(t("hardOther", { h: caseName(H), w: caseName(Wc), p: pct(lW) })) : "");
    else v = esc(t("hardCost", { w: caseName(Wc), h: caseName(H), p: pct(lH) }));
    return `<div class="card warn"><b>${esc(t("hardTitle", { c: caseName(H), n: hd.count, of: hd.of }))}</b><div class="scroll"><table><tr><th class="l">${esc(t("tunedFor"))}</th><th>${esc(t("ifCase", { c: caseShort(H) }))}</th><th>${esc(t("ifCase", { c: caseShort(Wc) }))}</th></tr>`
      + `<tr><td class="l">${esc(caseShort(H))} <span class="mut sm">${esc(setShort(bH))}</span></td>${cellT(bH, H)}${cellT(bH, Wc)}</tr><tr><td class="l">${esc(caseShort(Wc))} <span class="mut sm">${esc(setShort(bW))}</span></td>${cellT(bW, H)}${cellT(bW, Wc)}</tr></table></div><p class="sm">${v}</p></div>`;
  }

  // ---------- actions
  function applyRelax(i, ws) {
    const nd = A.needed(i, ws);
    if (!nd) return;
    nd.forEach(x => { if (x && x.stretch > 0) S.limits[x.k] = x.nice; });
    S.pick = null; S.tune = null;
  }
  function act(el) {
    const d = el.dataset, a = d.act;
    if (a === "nav") { const to = $(d.to); if (d.to === "eng") $("engD").open = true;  if (to) to.scrollIntoView({ behavior: "smooth" }); return false; }
    if (a === "pick") { S.pick = +d.i; S.tune = d.tune || null; }
    else if (a === "apply") { if (A.relax[0]) applyRelax(A.relax[0].set, A.D); }
    else if (a === "try") { applyRelax(+d.i, A.D); }
    else if (a === "tryk") { S.limits[+d.k] = +(+d.v).toPrecision(6); S.pick = null; S.scope = "all"; }
    else if (a === "lev") { const o = S.offLevels[d.p] || (S.offLevels[d.p] = []), k = o.indexOf(d.v); if (k >= 0) o.splice(k, 1); else if (o.length < levelsOf(d.p).length - 1) o.push(d.v); S.pick = null; }
    else if (a === "scen") { S.offScen = S.offScen || {}; const o = S.offScen[d.c] || (S.offScen[d.c] = []), k = o.indexOf(d.v); if (k >= 0) o.splice(k, 1); else if (o.length < scenLevels(SC.indexOf(d.c)).length - 1) o.push(d.v); }
    else if (a === "case") { const o = S.offCases || (S.offCases = []), k = o.map(K).indexOf(d.v); if (k >= 0) o.splice(k, 1); else if (o.length < NC - 1) o.push(d.v); S.pick = null; }
    else if (a === "up" || a === "dn") {
      const j = AS.indexOf(d.c); S.order = S.order || {};
      const o = (S.order[d.c] && S.order[d.c].length ? S.order[d.c] : assumeLevels(j)).slice(), k = +d.k, m = a === "up" ? k - 1 : k + 1;
      [o[k], o[m]] = [o[m], o[k]]; S.order = Object.assign({}, S.order, { [d.c]: o }); S.pick = null;
    }
    else if (a === "plan") { S.plan = d.v === "likely" || d.v === "unknown" ? d.v : (G.cases.find(c => K(c.value) === d.v) || {}).value; S.pick = null; }
    else if (a === "scope") S.scope = d.v;
    else return false;
    render();
    return true;
  }
  document.addEventListener("click", e => { const el = e.target.closest("[data-act]"); if (!el || el.closest("#present")) return; if (el.dataset.act === "nav") e.preventDefault(); act(el); });
  document.addEventListener("keydown", e => { const el = e.target.closest && e.target.closest(".rule[data-act]"); if (el && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); act(el); } });
  document.addEventListener("change", e => {
    const el = e.target, d = el.dataset;
    if (d.act === "lim") { const x = parseFloat(el.value); if (isFinite(x)) S.limits[+d.k] = x; S.pick = null; }
    else if (d.act === "on") { S.on[+d.k] = el.checked; S.pick = null; }
    else if (el.id === "gDir") S.goal = Object.assign({}, S.goal, { direction: el.value });
    else if (el.id === "gCol") S.goal = Object.assign({}, S.goal, { column: el.value });
    else if (el.id === "gStat") S.goal = Object.assign({}, S.goal, { stat: el.value });
    else if (el.id === "topN") { const n = parseInt(el.value, 10); if (n >= 1) S.topN = Math.min(10, n); }
    else return;
    render();
  });
  $("tol").addEventListener("input", e => { S.tol = +e.target.value; H.merge = true; render(); });
  $("undoBtn").onclick = undo; $("redoBtn").onclick = redo;
  document.addEventListener("keydown", e => {
    if (P0 || !(e.ctrlKey || e.metaKey) || e.altKey) return;
    const tg = e.target, typing = tg && (tg.tagName === "TEXTAREA" || (tg.tagName === "INPUT" && /^(text|number|search)$/.test(tg.type)));
    if (typing) return;                          // a field being typed in keeps its own undo
    const k = e.key.toLowerCase();
    if (k === "z" && !e.shiftKey) { e.preventDefault(); undo(); }
    else if (k === "y" || (k === "z" && e.shiftKey)) { e.preventDefault(); redo(); }
  });
  $("editBtn").onclick = () => { S.edit = !S.edit; render(); };
  $("resetAll").onclick = () => { S = defaults(); render(); };
  $("copyRec").onclick = () => { const el = $("record"); el.select(); const ok = () => ($("copyMsg").textContent = t("copied")); try { navigator.clipboard.writeText(el.value).then(ok, () => { document.execCommand("copy"); ok(); }); } catch (e) { document.execCommand("copy"); ok(); } };
  window.addEventListener("beforeprint", () => document.querySelectorAll("details").forEach(x => (x.open = true)));

  // ---------- Present: the page as 9 slides (HANDOFF "Presentation flow"); the settings come back when it ends
  let P0 = null, slide = 0;
  // TR23: the question, the three offers and the decision, the main picture, then the recommended setting's detail
  const SLIDES = [
    { title: "p1", run: () => box("qSum") },
    { title: "pProps", run: () => `<div class="props">${$("props").innerHTML}</div>` + $("mDecide").innerHTML },
    { title: "pTrade", multi: true, say: () => (A.trade && A.trade.front.length ? "pTradeSay" : "needsSlideSay"), name: () => (A.trade && A.trade.front.length ? "pTrade" : "needsTitle"),
      run: () => ($("trade").hidden ? `<div class="take">${esc(t("tradeNoPlan"))}</div>` : `<div class="take">${$("tradeSay").innerHTML}</div>` + $("tradeChart").innerHTML) },
    { title: "p4", run: () => `<h3>${esc($("mTitle").textContent)}</h3>` + $("mViolin").innerHTML },
    { title: "p5", run: () => `<div class="take">${$("mCrit").innerHTML}</div><div class="grid two">${$("mConds").innerHTML}</div>` },
    { title: "p6", multi: true, run: () => { const o = A.options.find(o => !A.rec || o.set !== A.rec.set); if (o) { S.pick = o.set; S.tune = o.key; render(); } return `<h3>${esc($("mTitle").textContent)}</h3>` + $("mViolin").innerHTML; } },
    { title: "p7", multi: true, run: () => { return `<table class="score">${$("score").innerHTML}</table>`; } },
    { title: "p8", multi: true, run: () => { const before = decisionHTML(A); if (A.relax[0] && A.rec && A.D.some(w => !A.ok(A.rec.set, w))) { applyRelax(A.relax[0].set, A.D); render(); } return before + $("mVerdict").innerHTML + `<h3>${esc($("mTitle").textContent)}</h3>` + $("mViolin").innerHTML; } },
    { title: "p9", run: () => `<pre class="record">${esc($("record").value)}</pre>` }
  ].filter(s => !(WHOLE && s.multi));      // R48-B1: one case - no trade-off, no other case to show
  const box = id => `<div class="take">${$(id).innerHTML}</div>`;
  function showSlide(n) {
    slide = Math.max(0, Math.min(SLIDES.length - 1, n));
    const s = SLIDES[slide];
    S = Object.assign(JSON.parse(P0), { pick: null, tune: null });   // each slide from the settings the talk began with
    render();
    $("pBody").innerHTML = s.run();
    $("pTitle").textContent = t(s.name ? s.name() : s.title);
    $("pSay").textContent = t(s.say ? s.say() : s.title + "Say");
    $("pNum").textContent = `${slide + 1} / ${SLIDES.length}`;
    $("pBody").querySelectorAll("[data-act]").forEach(x => x.removeAttribute("data-act"));
  }
  // in a report's page (embedded) the block asks its page to give it the whole window while the talk lasts
  const tellPage = on => { if (SPEC.embedded) try { parent.postMessage({ svPresent: on }, "*"); } catch (e) { /* alone */ } };
  function present(on) {
    tellPage(!!on);
    if (on && !P0) {
      P0 = JSON.stringify(S);
      document.body.classList.add("presenting"); $("present").hidden = false;
      try { if (document.documentElement.requestFullscreen) document.documentElement.requestFullscreen().catch(() => {}); } catch (e) { /* a window then */ }
      showSlide(0);
    } else if (!on && P0) {
      S = JSON.parse(P0); P0 = null;
      document.body.classList.remove("presenting"); $("present").hidden = true;
      try { if (document.fullscreenElement) document.exitFullscreen(); } catch (e) { /* not full screen */ }
      if (location.hash.includes("present")) history.replaceState(null, "", location.pathname + location.search);
      render();
    }
  }
  $("presentBtn").onclick = () => present(true);
  $("pPrev").onclick = () => showSlide(slide - 1);
  $("pNext").onclick = () => showSlide(slide + 1);
  $("pEnd").onclick = () => present(false);
  document.addEventListener("keydown", e => {
    if (!P0) return;
    const fwd = RTL ? "ArrowLeft" : "ArrowRight", back = RTL ? "ArrowRight" : "ArrowLeft";
    if (e.key === fwd || e.key === " " || e.key === "PageDown") { e.preventDefault(); showSlide(slide + 1); }
    else if (e.key === back || e.key === "PageUp") { e.preventDefault(); showSlide(slide - 1); }
    else if (e.key === "Escape") { e.preventDefault(); present(false); }
  });
  window.__svDecision = { state: () => S, answer: () => A, present, slide: () => slide, undo, redo, history: () => ({ undo: H.undo.length, redo: H.redo.length }) };
  render();
  if (/present=1/.test(location.hash)) present(true);
})();
