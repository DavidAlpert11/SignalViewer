import { useEffect, useMemo, useRef, useState } from "react";
import { momentText } from "../moment";
import { call } from "../api";
import { useApp, type MapObject } from "../store";
import { useT } from "../i18n";
import { fmtDistance } from "../mapObjects";
import { isCoarse, stepWords } from "./globe3dParts";

/* F5: the height profile - the chosen object's height and the ground under it along the distance it travelled, for
   any recording with positions (backend app/heightprofile.py). A strip under the map (LM-1: the map shrinks to make
   room - map.css; before it lay over the map's lower half): the ground filled, the height
   a line in the object's colour, the cursor's moment a mark (amber, as every cursor); the pointer reads distance,
   height, ground and the height above it; a click moves the cursor there. Where the ground is coarse or missing it
   says why and what to do. */

interface Profile { t: number[]; d: number[]; alt: (number | null)[] | null; ground: (number | null)[] | null; agl: (number | null)[] | null;
  length_m: number; step_m: number | null; why: string }

const W = 1000, H = 100;                                     // the drawing's own units (the SVG scales to the strip)

export default function HeightProfile({ obj, plain = false }: { obj: MapObject; /** its place is not known: no ground under it is */ plain?: boolean }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const cursor = useApp((s) => s.cursor);
  const [p, setP] = useState<Profile | null>(null);
  const [err, setErr] = useState("");
  const [hover, setHover] = useState<number | null>(null);
  const svgRef = useRef<SVGSVGElement>(null);
  const key = [obj.lat, obj.lon, obj.alt ?? "", obj.altRef ?? "msl"].join("|");
  useEffect(() => {
    let live = true;
    setErr("");
    call<Profile>("/api/profile", { lat: obj.lat, lon: obj.lon, alt: obj.alt ?? null, altRef: obj.altRef ?? "msl" })
      .then((r) => { if (live) setP(plain ? { ...r, ground: null, agl: null, step_m: null, why: "" } : r); }).catch((e: Error) => { if (live) { setP(null); setErr(e.message); } });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  const geo = useMemo(() => {
    if (!p) return null;
    const vals = [...(p.alt ?? []), ...(p.ground ?? [])].filter((v): v is number => v !== null);
    if (!vals.length) return { lo: 0, hi: 1, X: (d: number) => (d / (p.length_m || 1)) * W, Y: () => H / 2, ground: "", alt: "" };
    let lo = Math.min(...vals), hi = Math.max(...vals);
    const pad = Math.max(5, (hi - lo) * 0.08); lo -= pad; hi += pad;
    const X = (d: number) => (d / (p.length_m || 1)) * W, Y = (v: number) => H - ((v - lo) / (hi - lo)) * H;
    const path = (ys: (number | null)[] | null) => {
      if (!ys) return "";
      let s = "", pen = false;
      ys.forEach((v, i) => { if (v === null) { pen = false; return; } s += `${pen ? "L" : "M"}${X(p.d[i]).toFixed(1)},${Y(v).toFixed(1)}`; if (!pen && ys[i + 1] == null) s += "h0"; pen = true; });      // (h0: alone between two gaps - the round cap draws a dot)
      return s;
    };
    // the ground: an area for each stretch that is known, none where the track was not measured
    let ground = "", from = -1;
    const known = p.ground ?? [];
    known.forEach((v, i) => {
      if (v === null) { from = -1; return; }
      if (from < 0) { from = i; ground += `M${X(p.d[i]).toFixed(1)},${H}`; }
      ground += `L${X(p.d[i]).toFixed(1)},${Y(v).toFixed(1)}`;
      if (i === known.length - 1 || known[i + 1] === null) ground += `L${X(p.d[i]).toFixed(1)},${H}Z`;
    });
    return { lo, hi, X, Y, ground, alt: path(p.alt) };
  }, [p]);

  if (err) return <div className="hprof hprof-empty" role="status">{err}</div>;
  if (!p || !geo) return <div className="hprof hprof-empty" role="status">{t("hpLoading")}</div>;
  // inside a hole of the track: its empty row (nothing to read), not the sample after it
  const empty = (i: number) => p.alt?.[i] == null && p.ground?.[i] == null;
  const placed = (i: number, before: boolean) => (before && i > 0 && empty(i - 1) ? i - 1 : i);
  // the cursor's moment, as a place along the distance
  const at = (time: number | null) => {
    if (time === null || !p.t.length) return null;
    let i = p.t.findIndex((x) => x >= time);
    if (i < 0) i = p.t.length - 1;
    return placed(i, p.t[i] > time);
  };
  const ci = cursor.on ? at(cursor.t1) : null;
  const hi = hover;
  const read = (i: number) => {
    const v = (a: (number | null)[] | null) => (a && a[i] !== null ? fmtDistance(a[i] as number, lang) : "–");
    return { d: fmtDistance(p.d[i], lang), alt: v(p.alt), ground: v(p.ground), agl: v(p.agl), t: momentText(p.t[i], lang) };
  };
  const shown = hi ?? ci, coarse = isCoarse(p.step_m);
  const r = shown !== null ? read(shown) : null;
  const pick = (clientX: number) => {
    const b = svgRef.current?.getBoundingClientRect();
    if (!b || !p.d.length) return null;
    const d = ((clientX - b.left) / b.width) * p.length_m;
    let i = p.d.findIndex((x) => x >= d);
    if (i < 0) i = p.d.length - 1;
    return placed(i, p.d[i] > d);
  };
  return (
    <div className="hprof" role="figure" aria-label={t("hpTitle")} data-points={p.d.length} onMouseDown={(e) => e.stopPropagation()}
      onDoubleClick={(e) => e.stopPropagation()}>
      <div className="hprof-head">
        <b>{t("hpTitle")}</b><span className="hprof-name" style={{ color: obj.color }}>{obj.name}</span>
        <bdi dir="ltr" className="num">{fmtDistance(p.length_m, lang)}</bdi>
        {r && <span className="hprof-read num">
          <bdi dir="ltr">{r.d}</bdi> · {t("hpAlt")} <bdi dir="ltr">{r.alt}</bdi> · {t("hpGround")} {coarse && "≈ "}<bdi dir="ltr">{r.ground}</bdi>
          {p.agl && <> · {coarse ? <>≈ <bdi dir="ltr">{r.agl}</bdi> {t("terrainOver", { d: stepWords(p.step_m!, lang) })}</> : <>{t("hpAgl")} <bdi dir="ltr">{r.agl}</bdi></>}</>}</span>}
      </div>
      {p.why && <div className="hprof-why" role="note" title={p.why}>{p.why}</div>}
      {!p.alt && <div className="hprof-why" role="note" title={t("hpNoAlt")}>{t("hpNoAlt")}</div>}
      {/* LM-1: the heights on the vertical side (top and bottom of the drawing), the distance along the bottom */}
      <div className="hprof-plot" dir="ltr">
      <div className="hprof-y num" aria-hidden="true"><span>{fmtDistance(geo.hi, lang)}</span><span>{fmtDistance(geo.lo, lang)}</span></div>
      <svg ref={svgRef} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" className="hprof-svg"
        onMouseMove={(e) => setHover(pick(e.clientX))} onMouseLeave={() => setHover(null)}
        onClick={(e) => { const i = pick(e.clientX); if (i !== null) useApp.setState({ cursor: { ...useApp.getState().cursor, on: true, t1: p.t[i], active: 1 } }); }}>
        {geo.ground && <path className="hprof-ground" d={geo.ground} />}
        {geo.alt && <path className="hprof-alt" d={geo.alt} style={{ stroke: obj.color }} strokeLinecap="round" vectorEffect="non-scaling-stroke" />}
        {ci !== null && <line className="hprof-cursor" x1={geo.X(p.d[ci])} x2={geo.X(p.d[ci])} y1={0} y2={H} vectorEffect="non-scaling-stroke" />}
        {hi !== null && <line className="hprof-hover" x1={geo.X(p.d[hi])} x2={geo.X(p.d[hi])} y1={0} y2={H} vectorEffect="non-scaling-stroke" />}
      </svg>
      <span />
      <div className="hprof-axis num" dir="ltr"><span>{fmtDistance(0, lang)}</span><span>{fmtDistance(p.length_m, lang)}</span></div>
      </div>
    </div>
  );
}
