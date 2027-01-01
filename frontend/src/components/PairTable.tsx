/* PAIR-1 (owner, 2026-12-27, after Tacview's two boxes): the reference and the compared object side by side with the difference between them,
   inside the relation box - the reference's own data box gives way to it. A press on a row's name plots it for both. */
import type { FlightData } from "../api";
import { fdText, plotter, useFdSource, useFlightData, valueAt } from "../flightNumbers";
import { useT, type TKey } from "../i18n";
import { fmtHud } from "../mapDefaults";
import { actions, useApp, type MapObject, type Plot } from "../store";
import { saidHeights } from "./globe/heights";
import type { ObjState } from "./globe3dParts";

export interface PairStates { p: ObjState; s: ObjState; kindP: string; kindS: string; /** the moment shown (null: the end) */ t: number | null }

const turn = (d: number) => ((((d + 180) % 360) + 360) % 360) - 180;

export default function PairTable({ plot, P, S, now }: { plot: Plot; P: MapObject; S: MapObject; now: PairStates }) {
  const t = useT(), lang = useApp((s) => s.lang), open = !!plot.flightData, source = useFdSource();
  const dp = useFlightData(plot, P, now.kindP, open), ds = useFlightData(plot, S, now.kindS, open);
  const plotBoth = (a?: string | null, b?: string | null) => (a && b ? () => actions.addSignalsToOneNewPlot([a, b]) : undefined);
  const name = (text: string, go?: () => void) => (go ? <button type="button" className="linklike fd-plot" title={t("fdPlot", { name: text })} onClick={go}>{text}</button> : text);
  // (the difference without its unit: the two beside it have it, and the box stays narrow)
  const signed = (v: number, unit: "height" | "speed" | "angle") => { const x = fmtHud(v, unit, lang).match(/[-\u2212]?[\d.,]+/)?.[0] ?? "–"; return `${Number(v.toFixed(1)) > 0 ? "+" : ""}${x}`; };
  const compass = (h: number | null) => (h === null ? null : ((h % 360) + 360) % 360);
  const [hp, hs] = saidHeights(now.p, now.s);              // (above one thing: the number of the plot, where the two are of the same start)
  const base: [TKey, "height" | "speed" | "angle", number | null, number | null, (() => void) | undefined][] = [
    ["globeAlt", "height", hp.v, hs.v, plotBoth(P.alt, S.alt)], ["g3Gs", "speed", now.p.gs, now.s.gs, undefined], ["g3Vs", "speed", now.p.vs, now.s.vs, undefined],
    ["g3Hdg", "angle", compass(now.p.hdg), compass(now.s.hdg), plotBoth(P.yaw, S.yaw)], ["g3Pitch", "angle", now.p.pitch, now.s.pitch, plotBoth(P.pitch, S.pitch)], ["g3Roll", "angle", now.p.roll, now.s.roll, plotBoth(P.roll, S.roll)]];
  const keys = [...new Set([...(dp?.rows ?? []), ...(ds?.rows ?? [])].map((r) => r.key))];
  const row = (d: FlightData | null, k: string) => d?.rows.find((r) => r.key === k);
  const cell = (d: FlightData | null, k: string) => { const r = row(d, k); return r && d ? <td title={source(r, d.window)}><bdi dir="ltr">{r.from ? "" : "≈ "}{fdText(k, r.unit, valueAt(d, r.v, now.t), lang)}{r.unitBy === "guess" ? " ?" : ""}{r.apart != null && <b className="fd-apart"> ≠</b>}</bdi></td> : <td>–</td>; };
  const both = async (k: string) => {
    const a = row(dp, k), b = row(ds, k);
    try {
      const ids = [...(a ? await plotter(P, now.kindP, dp).idsOf(a) : []), ...(b ? await plotter(S, now.kindS, ds).idsOf(b) : [])];
      actions.addSignalsToOneNewPlot(ids);
    } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
  };
  return (
    <div className="pair-table">
      <table>
        <thead><tr><th /><th><i style={{ background: P.color }} />{P.name}</th><th title={t("pairDiffHint", { a: S.name, b: P.name })}>Δ</th><th><i style={{ background: S.color }} />{S.name}</th></tr></thead>
        <tbody>
          {base.filter(([, , a, b]) => a !== null || b !== null).map(([k, unit, a, b, go]) => (
            <tr key={k} data-pair={k}><th scope="row">{name(t(k), go)}{k === "globeAlt" && plot.ground !== "grid" && <small className="pair-ref"> {t(`hOver_${hp.ref}`)}</small>}</th>
              <td><bdi dir="ltr">{a === null ? "–" : fmtHud(a, unit, lang)}</bdi></td>
              <td className="pair-d"><bdi dir="ltr">{a === null || b === null ? "–" : signed(k === "g3Hdg" || k === "g3Roll" ? turn(b - a) : b - a, unit)}</bdi></td>
              <td><bdi dir="ltr">{b === null ? "–" : fmtHud(b, unit, lang)}</bdi></td></tr>))}
          {open && keys.map((k) => {
            const a = row(dp, k), b = row(ds, k), va = a && dp ? valueAt(dp, a.v, now.t) : NaN, vb = b && ds ? valueAt(ds, b.v, now.t) : NaN;
            const can = (!a || plotter(P, now.kindP, dp).canPlot(a)) && (!b || plotter(S, now.kindS, ds).canPlot(b));
            return <tr key={k} data-pair={k}><th scope="row">{name(t(`fd_${k}` as TKey), can ? () => void both(k) : undefined)}</th>{cell(dp, k)}
              <td className="pair-d"><bdi dir="ltr">{Number.isFinite(va) && Number.isFinite(vb) ? `${a!.from && b!.from ? "" : "≈ "}${fdText(k, "", vb - va, lang, true)}` : "–"}</bdi></td>{cell(ds, k)}</tr>;
          })}
        </tbody>
      </table>
      <button type="button" className="linklike fd-toggle" aria-expanded={open} title={t("fdMoreHint")} onClick={() => actions.updatePlot(plot.id, { flightData: open ? undefined : true })}>{open ? "▾" : "▸"} {t("pairNumbers")}</button>
    </div>
  );
}
