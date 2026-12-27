/* FD-1 (owner, 2026-12-26: "as Tacview shows them"): the flight's numbers under the data box of the map, opened by a press. What the
   recording has itself is shown as it is; what is worked out has a ≈, and its tooltip says from what (../flightNumbers.ts). */
import type { FlightData } from "../api";
import { fdText, plotter, useFlightData, valueAt } from "../flightNumbers";
import { useT, type TKey } from "../i18n";
import { actions, useApp, type MapObject, type Plot } from "../store";

/** Where a number comes from, how its unit was known, and whether the track says something else. */
export function useFdSource() {
  const t = useT(), lang = useApp((s) => s.lang);
  return (r: FlightData["rows"][number], window: number | null) => [
    r.from ? t("fdFrom", { name: r.from }) : t("fdWorked", { s: window ?? 1, how: ["alpha", "beta", "nz"].includes(r.key) ? t("fdWorkedHow") : "" }),
    r.from && r.unitBy && r.unitBy !== "written" ? t(`fdUnit_${r.unitBy}` as TKey, { unit: r.unit }) : "",
    r.apart != null ? t("fdApart", { d: fdText(r.key, r.unit, r.apart, lang) }) : ""].filter(Boolean).join("\n");
}

export default function FlightNumbers({ plot, object, kind, t: at }: { plot: Plot; object: MapObject | undefined; kind: string; t: number | null }) {
  const t = useT(), lang = useApp((s) => s.lang), open = !!plot.flightData, source = useFdSource();
  const d = useFlightData(plot, object, kind, open);
  if (!object) return null;
  const word = (k: string) => t(`fd_${k}` as TKey), { canPlot, plotIt } = plotter(object, kind, d);
  const noisy = d ? Object.entries(d.why).filter(([, w]) => w === "noise").map(([k]) => word(k)) : [];
  return (
    <div className="fd-more">
      <button type="button" className="linklike fd-toggle" aria-expanded={open} title={t("fdMoreHint")} onClick={() => actions.updatePlot(plot.id, { flightData: open ? undefined : true })}>{open ? "▾" : "▸"} {t("fdMore")}</button>
      {d && (d.rows.length ? <dl className="fd-rows">{d.rows.map((r) => (
        <div key={r.key} data-fd={r.key} className={`fd-${r.group}`} title={source(r, d.window)}>
          <dt>{canPlot(r) ? <button type="button" className="linklike fd-plot" title={t("fdPlot", { name: word(r.key) })} onClick={() => void plotIt(r)}>{word(r.key)}</button> : word(r.key)}</dt>
          <dd><bdi dir="ltr" className="num">{r.from ? "" : "≈ "}{fdText(r.key, r.unit, valueAt(d, r.v, at), lang)}{r.unitBy === "guess" ? " ?" : ""}{r.apart != null && <b className="fd-apart"> ≠</b>}</bdi></dd>
        </div>))}</dl> : <small className="hint">{t("fdNone")}</small>)}
      {noisy.length > 0 && d!.rows.length > 0 && <small className="hint fd-noisy">{t("fdNoisy", { list: noisy.join(", ") })}</small>}
    </div>
  );
}
