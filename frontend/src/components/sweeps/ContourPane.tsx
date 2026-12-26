/* TB4 / WP-D2: the Sweeps contour chart - Recordings' drawing (ContourCanvas: filled bands, the colour scale, the value
   under the mouse, the Bands control) of any three columns as X, Y and Z, with what only Sweeps knows: the other
   parameters held at the best set (or chosen values, or every set) and said above the chart, the best set starred and
   the conditions' boundary dashed. No point is left out: the grid is the server's from every run of the slice that the
   brush keeps - those on the page (/api/grid), or the whole table when the page has only some of them (M35,
   /api/sweep/run-charts). */
import { noStar } from "../../sweeps/coverage";
import { useEffect, useMemo, useState } from "react";
import { useRunCharts } from "../../sweeps/runCharts";
import { api, decode, type ContourGrid } from "../../api";
import ContourCanvas from "../ContourCanvas";
import { useApp } from "../../store";
import { useT } from "../../i18n";
import type { DeskPane } from "../../sweeps/model";
import type { Study } from "../../sweeps/state";
import { colLabel, setColumns } from "../../sweeps/view";
import { contourHold, heldMask, holdNote, paramValues } from "../../sweeps/contour";
import { useRows } from "../../sweeps/deskRows";

type Wire = { x0: number; x1: number; y0: number; y1: number; nx: number; ny: number; z: string; zlo: number; zhi: number; points: number; cells: number; method: string };
const grid = (g: Wire): ContourGrid => ({ ...g, z: decode(g.z, Float32Array) } as ContourGrid);

/** Others ▾ in the pane's head: the parameters not on the axes held at the best set (each one's value can be chosen),
 *  or every set. */
export function ContourOthers({ study, pane, onChange }: { study: Study; pane: DeskPane; onChange: (p: Partial<DeskPane>) => void }) {
  const t = useT();
  const h = contourHold(study, pane);
  if (!h.others.length) return null;
  const sets = setColumns(study);
  const bestText = (n: string) => {
    const c = sets.get(n);
    if (!c || h.best < 0) return "";
    const v = c.values[h.best];
    return paramValues(study, n).find((x) => x.value === v)?.text ?? "";
  };
  const every = pane.rest === "all";
  return (
    <details className="sw-matrix-cols sw-contour-others" title={t("swContourOthersHint")}>
      <summary>{t("swContourOthers")}: {every ? t("swContourEvery") : t("swContourAtBest")}</summary>
      <div className="sw-matrix-cols-list">
        <label className="acheck"><input type="radio" name={`rest-${pane.x}-${pane.y}`} checked={!every} onChange={() => onChange({ rest: "best" })} />{t("swContourAtBest")}</label>
        <label className="acheck"><input type="radio" name={`rest-${pane.x}-${pane.y}`} checked={every} onChange={() => onChange({ rest: "all" })} />{t("swContourEvery")}</label>
        {!every && h.others.map((n) => {
          const vals = paramValues(study, n), cat = sets.get(n)?.kind === "cat";
          const cur = pane.at?.[n];
          return (
            <label key={n} className="sw-contour-held" data-param={n}>{n}{" "}
              <select value={cur === undefined ? "" : String(cur)} aria-label={n} onChange={(e) => {
                const at = { ...(pane.at ?? {}) };
                if (e.target.value === "") delete at[n];
                else at[n] = cat ? e.target.value : Number(e.target.value);
                onChange({ at });
              }}>
                <option value="">{t("swContourBestOf", { v: bestText(n) || "–" })}</option>
                {vals.map((v) => <option key={v.value} value={cat ? v.text : String(v.value)}>{v.text}</option>)}
              </select>
            </label>
          );
        })}
      </div>
    </details>
  );
}

/** The chart: z over x and y as filled contours of the slice's runs that the brush keeps. */
export function ContourPane({ study, pane, x, y, z, group }: { study: Study; pane: DeskPane; x: string; y: string; z: string; group?: string }) {
  const t = useT();
  const theme = useApp((s) => s.theme);
  const lang = useApp((s) => s.lang);
  const { cols, n, kept } = useRows(study, group);
  const hold = useMemo(() => contourHold(study, { ...pane, x, y }), [study, pane, x, y]);
  const wireHold = hold.held ? Object.fromEntries(hold.held.map((h) => [h.name, h.wire])) : undefined;
  const srv = useRunCharts(study, group, { contour: { x, y, z, edge: true, ...(wireHold ? { hold: wireHold } : {}) } });
  const [got, setGot] = useState<{ grid: ContourGrid; edge: ContourGrid | null } | null>(null);
  const [err, setErr] = useState("");
  const cx = cols.get(x), cy = cols.get(y), cz = cols.get(z), ch = cols.get("#holds");
  const local = !srv.partial && !!cx && !!cy && !!cz;
  // the rows on the page in the slice that the brush keeps, gridded by the server (svcore/plotgrid.py)
  const inSlice = useMemo(() => {
    const m = heldMask(cols, n, hold.held), k = new Uint8Array(n);
    for (let r = 0; r < n; r++) k[r] = kept[r] && (!m || m[r]) ? 1 : 0;
    return k;
  }, [cols, n, hold.held, kept]);
  const keptKey = useMemo(() => inSlice.reduce((a, v, i) => (v ? (a * 31 + i) % 1e9 : a), 7), [inSlice]);
  const key = local ? `${x}|${y}|${z}|${n}|${keptKey}` : "";
  useEffect(() => {
    if (!local) return;
    const xs: number[] = [], ys: number[] = [], zs: number[] = [], hs: number[] = [];
    for (let r = 0; r < n; r++) if (inSlice[r]) { xs.push(cx!.values[r]); ys.push(cy!.values[r]); zs.push(cz!.values[r]); if (ch) hs.push(ch.values[r]); }
    const X = Float64Array.from(xs), Y = Float64Array.from(ys);
    // the conditions' boundary only where some sets hold and some do not
    const mixed = ch && hs.some((v) => v === 1) && hs.some((v) => v === 0);
    let off = false;
    Promise.all([api.grid(X, Y, Float64Array.from(zs)), mixed ? api.grid(X, Y, Float64Array.from(hs)).catch(() => null) : Promise.resolve(null)])
      .then(([g, e]) => { if (!off) { setGot({ grid: g, edge: e }); setErr(""); } }, (e: Error) => { if (!off) { setGot(null); setErr(e.message); } });
    return () => { off = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  const sc = srv.partial ? srv.data?.contour : undefined;
  const shown = srv.partial ? (sc && !("error" in sc) ? { grid: grid(sc), edge: sc.edge ? grid(sc.edge) : null } : null) : got;
  const why = srv.partial ? (sc && "error" in sc ? sc.error : "") : err;
  // the best set starred when it is in the slice
  const marks = useMemo(() => {
    const sets = setColumns(study), bx = sets.get(x), by = sets.get(y);
    if (hold.best < 0 || noStar(study) || !bx || !by || bx.kind === "cat" || by.kind === "cat") return undefined;
    const inSlice = !hold.held || hold.held.every((h) => sets.get(h.name)?.values[hold.best] === h.value);
    return inSlice ? [{ x: bx.values[hold.best], y: by.values[hold.best], label: t("swContourBest") }] : undefined;
  }, [study, x, y, hold, t]);
  if (!cx || !cy || !cz) return <p className="empty-note">{t("swNoAxes")}</p>;
  if (cx.kind === "cat" || cy.kind === "cat" || cz.kind === "cat") return <p className="empty-note">{t("swContourNumbers")}</p>;
  if (why) return <p className="empty-note" role="alert">{why}{hold.held ? ` ${t("swContourFew")}` : ""}</p>;
  if (!shown) return <p className="empty-note">{t("swReading")}</p>;
  // nothing to paint (the runs of the slice are too few, too far apart): said, not an empty frame
  if (!shown.grid.z.some((v) => Number.isFinite(v))) return <p className="empty-note" data-empty="1">{t(hold.held ? "swContourFew" : "swContourLine")}</p>;
  return (
    <div className="sw-contour" data-points={shown.grid.points} data-held={hold.held ? hold.held.map((h) => `${h.name}=${h.text}`).join(",") : "all"}
      data-edge={shown.edge ? "1" : "0"} data-best={marks ? "1" : "0"}>
      <ContourCanvas grid={shown.grid} labels={[colLabel(t, study, x), colLabel(t, study, y), colLabel(t, study, z)]} levels={pane.levels ?? 10}
        theme={theme} lang={lang} note={holdNote(t, hold)} marks={marks} edge={shown.edge} edgeLabel={t("swContourEdge")} />
    </div>
  );
}
