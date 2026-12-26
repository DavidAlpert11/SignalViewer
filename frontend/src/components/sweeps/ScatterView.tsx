/* Any two columns as points (a point per set, or per run), coloured like the lines and with the
   same filters: a chart kind of the Charts tab (S05, MF02). */
import { drawn, marked } from "../../i18n/drawn";
import { goFlow } from "../../sweeps/goFlow";
import { useEffect, useMemo, useRef, useState } from "react";
import { useRunCharts } from "../../sweeps/runCharts";
import { useApp } from "../../store";
import type { Col, Filter } from "../../sweeps/model";
import { useT } from "../../i18n";
import { category, FAILS, FLAG_COLS, HOLDS, PLAIN, rampOf } from "../../sweeps/colors";
import { modeKeep } from "../../sweeps/tabs";
import { makeScale } from "../../sweeps/scales";
import { useSweeps, type Study } from "../../sweeps/state";
import { setSaid } from "../../sweeps/conclusion";
import { axisChoices, colLabel, colourOf, groupRows, scaleOf, scopedColumns, styleOf } from "../../sweeps/view";
import { limitsOn } from "../../sweeps/limits";

// room for the ticks and the axes' titles (S11)
const W0 = 560, H0 = 380, L = 72, B = 52, T = 12, R = 16;
/** R48-A4: the plot is as wide as its card (its text stays the same size) - as tall as that width keeps the
 *  proportion, within these */
const H_MIN = 260, H_MAX = 460;
/** TR13 (owner, 2026-12-06: "the chart is hard to see"): the points kept off the axes - 4 % of the plot on each side */
const PAD = 0.04, inner = (f: number) => PAD + f * (1 - 2 * PAD), outer = (u: number) => (u - PAD) / (1 - 2 * PAD);
/** two columns; `size`: a third as the points' size (a bubble chart, MF02) */
type Pair = { x: string; y: string; size?: string };

export function ScatterPanel({ study, pair, onChange, onRemove, group, objectivesOnly }: { study: Study; pair: Pair; onChange: (p: Partial<Pair>) => void; onRemove?: () => void;
  /** the Pareto chart: only the objectives (their worst case per set) on the axes */
  objectivesOnly?: boolean;
  /** MF02: only this group's sets (a desk pane's group) */
  group?: string }) {
  const t = useT();
  const cv = useRef<HTMLCanvasElement>(null);
  const boxEl = useRef<HTMLDivElement>(null);
  const [[W, H], setSize] = useState<[number, number]>([W0, H0]);
  useEffect(() => {
    const el = boxEl.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => {
      const w = Math.max(320, Math.round(el.clientWidth));
      const h = Math.round(Math.max(H_MIN, Math.min(H_MAX, (w * H0) / W0)));
      setSize((s) => (s[0] === w && s[1] === h ? s : [w, h]));
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const { cols, n, index } = useMemo(() => scopedColumns(study), [study]);
  const choices = axisChoices(study).filter((c) => !objectivesOnly || c === "#goal" || /^#obj\d+$/.test(c));
  const v = study.view, by = colourOf(study);
  const xName = pair.x, yName = pair.y;          // checked by scatterList
  const inGroup = useMemo(() => groupRows(study, group, cols, n, index), [cols, n, study, group, index]);
  const kept = useMemo(() => {
    const k = modeKeep(study, cols, n, index), g = inGroup;
    if (g) for (let r = 0; r < n; r++) k[r] &= g[r];
    return k;
  }, [cols, n, study, index, inGroup]);
  // not every run on the page (All runs above the cap): every run from the server - counted per cell, the sparse
  // cells' runs as points (FT6; CLAUDE.md: no point left out of a picture)
  const srv = useRunCharts(study, group, { scatter: { x: xName, y: yName, xScale: scaleOf(study, xName, cols.get(xName)),
    yScale: scaleOf(study, yName, cols.get(yName)), size: pair.size || undefined,
    colourValue: by && cols.get(by)?.kind === "num" && !FLAG_COLS.has(by) ? by : undefined } });
  const many = srv.data?.scatter;
  // an axis spans the pane's own sets (its group), not every set: a set the pane does not draw (one that fails, in a
  // pane of those that hold) no longer stretches it. Every point drawn is a point of the group, so none is left out.
  // A number column of the page's own (not every run from the server: its cells are cut on the whole table's range).
  const scaleFor = (c: Col) => {
    const kind = scaleOf(study, c.name, c);
    if (!inGroup || srv.partial || c.kind !== "num") return makeScale(c, kind);
    const vals: number[] = [];
    for (let r = 0; r < n; r++) if (inGroup[r]) vals.push(c.values[r]);
    return vals.length ? makeScale({ ...c, values: Float32Array.from(vals), domain: undefined }, kind) : makeScale(c, kind);
  };
  // a rectangle dragged on the plot keeps what is in it (S19): the lines' filters on its two columns
  const [drag, setDrag] = useState<{ x0: number; y0: number; x1: number; y1: number } | null>(null);
  const at = (e: React.PointerEvent) => {
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect(), k = W / r.width;
    return { x: (e.clientX - r.left) * k, y: (e.clientY - r.top) * k };
  };
  const finish = () => {
    if (!drag) return;
    setDrag(null);
    const xc = cols.get(xName), yc = cols.get(yName);
    if (!xc || !yc) return;
    const w = Math.abs(drag.x1 - drag.x0), h = Math.abs(drag.y1 - drag.y0);
    const st = useSweeps.getState();
    if (w < 4 && h < 4) {                                  // a click: the rectangle's filters go
      if (v.filters[xName] || v.filters[yName]) { st.setFilter(xName, null); st.setFilter(yName, null); }
      return;
    }
    const tx = (X: number) => outer((X - L) / (W - L - R)), ty = (Y: number) => outer((H - B - Y) / (H - B - T));
    const range = (c: typeof xc, a: number, b: number): Filter | null => {
      const s = scaleFor(c);
      const lo = Math.max(0, Math.min(a, b)), hi = Math.min(1, Math.max(a, b));
      if (c.kind === "cat") {
        const codes = (c.labels ?? []).map((_, i) => i).filter((i) => { const f = s.norm(i); return f >= lo && f <= hi; });
        return codes.length ? { kind: "values", values: codes } : null;
      }
      const u = s.inv(lo), w2 = s.inv(hi);
      return { kind: "ranges", ranges: [[Math.min(u, w2), Math.max(u, w2)]] };
    };
    const fx = range(xc, tx(drag.x0), tx(drag.x1)), fy = range(yc, ty(drag.y0), ty(drag.y1));
    if (fx) st.setFilter(xName, fx);
    if (fy) st.setFilter(yName, fy);
    useApp.getState().toast({ kind: "info", text: t("swPointsKept"), ms: 7000,
      action: { label: t("swShowLines"), run: () => goFlow("data") } });
  };
  useEffect(() => {
    const c = cv.current, xc = cols.get(xName ?? ""), yc = cols.get(yName ?? "");
    if (!c || !xc || !yc) return;
    const style = styleOf(study), ramp = rampOf(style.cmap);
    const dpr = Math.max(2, window.devicePixelRatio || 1);       // sharp on screen and in a PNG
    c.width = W * dpr; c.height = H * dpr;
    const ctx = c.getContext("2d")!;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    const css = getComputedStyle(c), muted = css.getPropertyValue("--muted").trim() || "#888";
    const line = css.getPropertyValue("--line").trim() || "#ccc";
    const sel = css.getPropertyValue("--select").trim() || "#888";        // B7: the balanced choice in the selection ink, not amber
    const sx = scaleFor(xc), sy = scaleFor(yc);
    const gx = (f: number) => L + inner(f) * (W - L - R), gy = (f: number) => H - B - inner(f) * (H - B - T);
    const px = (val: number) => gx(sx.norm(val)), py = (val: number) => gy(sy.norm(val));
    // the grid: at the ticks, and (minor) half way between them
    if (style.grid) {
      const at = (ts: { t: number }[], minor: boolean) => {
        const out = ts.map((x) => x.t);
        if (!minor) return out;
        const mid: number[] = [];
        for (let k = 0; k + 1 < out.length; k++) mid.push((out[k] + out[k + 1]) / 2);
        return mid;
      };
      for (const [minor, alpha] of [[false, 0.9], ...(style.minor ? [[true, 0.4]] : [])] as [boolean, number][]) {
        ctx.strokeStyle = line; ctx.globalAlpha = alpha; ctx.lineWidth = minor ? 0.5 : 1; ctx.beginPath();
        for (const f of at(sx.ticks, minor)) { ctx.moveTo(gx(f), T); ctx.lineTo(gx(f), H - B); }
        for (const f of at(sy.ticks, minor)) { ctx.moveTo(L, gy(f)); ctx.lineTo(W - R, gy(f)); }
        ctx.stroke();
      }
      ctx.globalAlpha = 1; ctx.lineWidth = 1;
    }
    ctx.strokeStyle = muted; ctx.beginPath(); ctx.moveTo(L, T); ctx.lineTo(L, H - B); ctx.lineTo(W - R, H - B); ctx.stroke();
    ctx.fillStyle = muted; ctx.font = "11px 'IBM Plex Sans', sans-serif"; ctx.textAlign = "center";
    ctx.beginPath();
    for (const tk of sx.ticks) { ctx.moveTo(gx(tk.t), H - B); ctx.lineTo(gx(tk.t), H - B + 4); }
    for (const tk of sy.ticks) { ctx.moveTo(L - 4, gy(tk.t)); ctx.lineTo(L, gy(tk.t)); }
    ctx.stroke();
    for (const tk of sx.ticks) ctx.fillText(tk.label, gx(tk.t), H - B + 16);
    ctx.textAlign = "right";
    for (const tk of sy.ticks) ctx.fillText(tk.label, L - 7, gy(tk.t) + 4);
    // the axes' titles (S11)
    ctx.font = "12px 'IBM Plex Sans', sans-serif"; ctx.textAlign = "center";
    ctx.fillText(drawn(colLabel(t, study, xc.name)), (L + W - R) / 2, H - 8);
    ctx.save(); ctx.translate(14, (T + H - B) / 2); ctx.rotate(-Math.PI / 2); ctx.fillText(drawn(colLabel(t, study, yc.name)), 0, 0); ctx.restore();
    const cc = by ? cols.get(by) : undefined;
    const cs = cc && cc.kind === "num" ? makeScale(cc, "linear") : null;
    const colour = (r: number) => !cc ? PLAIN : FLAG_COLS.has(by ?? "") ? (cc.values[r] === 1 ? HOLDS : FAILS)
      : cc.kind === "cat" ? category(cc.values[r]) : ramp(cs!.norm(cc.values[r]));
    const sz = style.size;
    // bubble (MF02): the size column, its range to 1..4 x the point size (by area)
    const zc = pair.size ? cols.get(pair.size) : undefined;
    const zs = zc && zc.kind === "num" ? makeScale(zc, "linear") : null;
    const radius = (r: number) => (zs ? (sz / 2) * Math.sqrt(1 + 15 * Math.max(0, Math.min(1, zs.norm(zc!.values[r]) || 0))) : sz / 2);
    const jitter = (s: typeof sx) => (s.places ? (Math.random() - 0.5) * 6 : 0);
    if (many) {
      // every run: each cell a square, darker the more runs; the runs of the sparse cells as points
      const cw = (W - L - R) / Math.max(1, many.cells[0] - 1), chh = (H - B - T) / Math.max(1, many.cells[1] - 1);
      const lm = Math.log1p(Math.max(1, ...many.n));
      const serColour = (s: number) => (!cc || cc.kind === "num" ? PLAIN : FLAG_COLS.has(by ?? "") ? (s === 1 ? HOLDS : FAILS)
        : s < (cc.labels?.length ?? 0) ? category(s) : FAILS);
      many.n.forEach((k, q) => {
        const cxv = many.cx[many.x[q]], cyv = many.cy[many.y[q]];
        if (cxv === undefined || cyv === undefined) return;                    // the "no value" cell: not on the plot
        const X = px(cxv), Y = py(cyv);
        if (!Number.isFinite(X) || !Number.isFinite(Y)) return;
        ctx.globalAlpha = 0.25 + 0.65 * (Math.log1p(k) / lm);        // a cell of one run is still seen
        ctx.fillStyle = serColour(many.s[q]); ctx.fillRect(X - cw / 2, Y - chh / 2, Math.max(1, cw), Math.max(1, chh));
      });
      const P = many.points;
      ctx.globalAlpha = style.opacity ?? 0.85;
      P.x.forEach((xv, q) => {
        const X = px(xv) + jitter(sx), Y = py(P.y[q]) + jitter(sy);
        if (!Number.isFinite(X) || !Number.isFinite(Y)) return;
        const cv2 = P.c?.[q];
        ctx.fillStyle = cs && cv2 !== null && cv2 !== undefined ? ramp(cs.norm(cv2)) : serColour(P.s[q]);
        const z = P.size?.[q];
        const rad = zs && z !== null && z !== undefined ? (sz / 2) * Math.sqrt(1 + 15 * Math.max(0, Math.min(1, zs.norm(z) || 0))) : sz / 2;
        ctx.beginPath(); ctx.arc(X, Y, rad, 0, Math.PI * 2); ctx.fill();
      });
    } else {
      // bubbles (owner, 2026-12-07: nothing hidden): see-through, ringed, the largest drawn first so a small one is on top
      ctx.globalAlpha = style.opacity ?? (zc ? 0.55 : n > 20000 ? 0.35 : n > 2000 ? 0.6 : 0.9);
      const ring = n <= 2000 || !!zc;                      // few points: a thin light ring, two close ones both seen
      ctx.strokeStyle = "rgba(255,255,255,0.85)"; ctx.lineWidth = 0.8;
      const order = Array.from({ length: n }, (_, r) => r);
      if (zc) order.sort((a, b) => radius(b) - radius(a));
      for (const r of order) {
        if (!kept[r]) continue;
        const X = px(xc.values[r]) + jitter(sx), Y = py(yc.values[r]) + jitter(sy);
        if (!Number.isFinite(X) || !Number.isFinite(Y)) continue;
        ctx.fillStyle = colour(r); ctx.beginPath(); ctx.arc(X, Y, radius(r), 0, Math.PI * 2); ctx.fill();
        if (ring) ctx.stroke();
      }
    }
    ctx.globalAlpha = 1;
    // R48-A4: the goal's limits on either axis - a dashed line in the verdicts' red, its comparison beside it
    const bad = css.getPropertyValue("--danger").trim() || "#d33";
    ctx.save(); ctx.strokeStyle = bad; ctx.fillStyle = bad; ctx.setLineDash([5, 4]); ctx.lineWidth = 1.5;
    ctx.font = "11px 'IBM Plex Sans', sans-serif";
    const mark = (l: { op: string; value: number }) => `${l.op.replace("<=", "≤").replace(">=", "≥")} ${l.value}`;
    for (const l of xc.kind === "num" ? limitsOn(study.question.conditions, xc.name, xc) : []) {
      const X = Math.max(L, Math.min(W - R, px(l.value)));
      if (!Number.isFinite(X)) continue;
      ctx.beginPath(); ctx.moveTo(X, T); ctx.lineTo(X, H - B); ctx.stroke();
      ctx.textAlign = X > W - R - 60 ? "right" : "left"; ctx.fillText(mark(l), X + (X > W - R - 60 ? -4 : 4), T + 10);
    }
    for (const l of yc.kind === "num" ? limitsOn(study.question.conditions, yc.name, yc) : []) {
      const Y = Math.max(T, Math.min(H - B, py(l.value)));
      if (!Number.isFinite(Y)) continue;
      ctx.beginPath(); ctx.moveTo(L, Y); ctx.lineTo(W - R, Y); ctx.stroke();
      ctx.textAlign = "right"; ctx.fillText(mark(l), W - R - 4, Y - 4);
    }
    ctx.restore();
    // two objectives against each other: the Pareto front's sets ringed and joined (S19)
    const front = cols.get("#pareto");
    const isObj = (name: string) => name === "#goal" || /^#obj\d+$/.test(name);
    if (front && isObj(xc.name) && isObj(yc.name)) {
      // measured in different scenarios: a front for each of them, by the server's groups - a calm wind is no better than a strong one
      const apart = cols.get("#apart"), fronts = new Map<number, [number, number][]>();
      for (let r = 0; r < n; r++) if (front.values[r] === 1 && kept[r]) { const k = apart ? apart.values[r] : 0; fronts.set(k, [...(fronts.get(k) ?? []), [px(xc.values[r]), py(yc.values[r])]]); }
      fronts.forEach((p) => p.sort((a, b) => a[0] - b[0]));
      const pts = [...fronts.values()].flat();
      ctx.strokeStyle = HOLDS; ctx.lineWidth = 1.5;
      // the front joined only with two objectives: with more, a set on the front can look dominated
      // in any one pair (it is better on a third) - ringed, not joined
      if (!cols.has("#obj2")) {
        ctx.beginPath();
        fronts.forEach((p) => p.forEach(([X, Y], k) => (k ? ctx.lineTo(X, Y) : ctx.moveTo(X, Y))));
        ctx.stroke();
      }
      for (const [X, Y] of pts) { ctx.beginPath(); ctx.arc(X, Y, sz / 2 + 3, 0, Math.PI * 2); ctx.stroke(); }
      ctx.lineWidth = 1;
      // ★ is always and only the best (W1), by the goals' weights - of each front, where they were measured in different scenarios. The
      // balanced one (no goal favoured) is another idea only where the weights favour one: a diamond with its word
      const ahead = cols.get("#first");
      const knee = cols.get("#knee"), paper = css.getPropertyValue("--panel").trim() || "#fff", ink = css.getPropertyValue("--ink").trim() || "#222";
      const said = (text: string, x: number, y: number) => {          // a name over the points, read on any of them
        ctx.font = "600 12px 'IBM Plex Sans', sans-serif"; ctx.textAlign = "left"; ctx.lineWidth = 4; ctx.strokeStyle = paper; ctx.lineJoin = "round";
        ctx.strokeText(drawn(text), x, y); ctx.fillStyle = ink; ctx.fillText(drawn(text), x, y);
      };
      for (let r = 0; knee && r < n; r++) {
        if (knee.values[r] !== 1 || ahead?.values[r] === 1) continue;
        const X = px(xc.values[r]), Y = py(yc.values[r]);
        if (!Number.isFinite(X) || !Number.isFinite(Y)) continue;
        ctx.fillStyle = sel; ctx.beginPath();
        ctx.moveTo(X, Y - 8); ctx.lineTo(X + 8, Y); ctx.lineTo(X, Y + 8); ctx.lineTo(X - 8, Y); ctx.closePath(); ctx.fill();
        said(t("swKnee"), X + 12, Y - 8);
      }
      const best = study.view.mode === "sets" ? study.answer?.counts.star ?? -1 : -1;
      for (let r = 0; r < n; r++) {
        if (apart ? ahead?.values[r] !== 1 : (index ? index[r] : r) !== best) continue;
        const X = px(xc.values[r]), Y = py(yc.values[r]);
        if (!Number.isFinite(X) || !Number.isFinite(Y)) continue;
        ctx.fillStyle = HOLDS; ctx.beginPath();
        for (let k = 0; k < 10; k++) {
          const a = -Math.PI / 2 + (k * Math.PI) / 5, rr = k % 2 ? 4 : 10;
          (k ? ctx.lineTo : ctx.moveTo).call(ctx, X + rr * Math.cos(a), Y + rr * Math.sin(a));
        }
        ctx.closePath(); ctx.lineWidth = 3; ctx.strokeStyle = paper; ctx.stroke(); ctx.fill();
        const at = apart?.at?.[apart.values[r]];                        // (three near each other: one above the other)
        said(at ? setSaid(Object.fromEntries(Object.entries(at).map(([c, v]) => [c, v.join(", ")]))) : t("swParetoBest"), X + 12, at ? Y - 8 - 15 * apart!.values[r] : Y + 16);
      }
    }
  }, [cols, n, kept, xName, yName, pair.size, by, study, t, many, W, H, index]);
  const apartOf = cols.get("#apart")?.at?.length ? cols.get("#apart") : undefined, isGoal = (c?: string) => c === "#goal" || /^#obj\d+$/.test(c ?? "");
  const sel = (key: "x" | "y" | "size", val: string | undefined) => (
    <select value={val ?? ""} onChange={(e) => onChange({ [key]: e.target.value })}>
      {choices.map((c) => <option key={c} value={c}>{colLabel(t, study, c)}</option>)}
    </select>
  );
  return (
    <div className="sw-scatter sw-map">
      <div className="sw-row sw-map-head sw-pane-fields"><label>{t("swMapX")} {sel("x", xName)}</label><label>{t("swMapY")} {sel("y", yName)}</label>
        {pair.size !== undefined && <label>{t("swBubbleSize")} {sel("size", pair.size)}</label>}
        {onRemove && <button className="iconbtn" aria-label={t("swRemoveScatter")} title={t("swRemoveScatter")} onClick={onRemove}>×</button>}</div>
      {apartOf && isGoal(xName) && isGoal(yName) && <p className="hint" data-apart={apartOf.at!.length}>{t("swParetoApart", { h: marked`\u2068${Object.keys(apartOf.at![0]).join(" + ")}\u2069` })}</p>}
      <div className="sw-scatter-box" ref={boxEl}
        onPointerDown={(e) => { const p = at(e); (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId); setDrag({ x0: p.x, y0: p.y, x1: p.x, y1: p.y }); }}
        onPointerMove={(e) => { if (drag) { const p = at(e); setDrag({ ...drag, x1: p.x, y1: p.y }); } }}
        onPointerUp={finish} title={t("swPointsDrag")}>
        <canvas ref={cv} style={{ width: "100%", aspectRatio: `${W} / ${H}`, display: "block", direction: "ltr" }} role="img" aria-label={`${xName} / ${yName}`} />
        {drag && <div className="sw-brush" style={{ left: `${(Math.min(drag.x0, drag.x1) / W) * 100}%`, top: `${(Math.min(drag.y0, drag.y1) / H) * 100}%`,
          width: `${(Math.abs(drag.x1 - drag.x0) / W) * 100}%`, height: `${(Math.abs(drag.y1 - drag.y0) / H) * 100}%` }} />}
      </div>
    </div>
  );
}
