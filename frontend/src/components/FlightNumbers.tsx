/* FD-1 (owner, 2026-12-26: "as Tacview shows them"): the flight's numbers under the data box of the map, opened by a press. What the
   recording has itself is shown as it is; what is worked out has a ≈, and its tooltip says from what. The list is the server's
   (svcore/flightdata.py QUANTITIES): a quantity added there is a row here, with its word fd_<key>. */
import { useEffect, useState } from "react";
import { api, type FlightData } from "../api";
import { fmtNum, useT, type TKey } from "../i18n";
import { trackRequest } from "../mapObjects";
import { actions, useApp, type MapObject, type Plot } from "../store";

const DIGITS: Record<string, number> = { fpa: 1, turn: 1, radius: 0, alpha: 1, beta: 1, mach: 2, qbar: 0, nz: 2, energy: 0 };

/** The value at a moment, between its two samples; none where one of them is missing. `t` null: the last one. */
export function valueAt(d: Pick<FlightData, "t">, v: Float32Array, t: number | null): number {
  const n = d.t.length;
  if (t === null) { let i = n - 1; while (i > 0 && !Number.isFinite(v[i])) i--; return v[i]; }
  if (!n || t < d.t[0] || t > d.t[n - 1]) return NaN;
  let lo = 0, hi = n - 1;
  while (hi - lo > 1) { const k = (lo + hi) >> 1; if (d.t[k] <= t) lo = k; else hi = k; }
  const f = d.t[hi] > d.t[lo] ? (t - d.t[lo]) / (d.t[hi] - d.t[lo]) : 0;
  return f <= 0 ? v[lo] : f >= 1 ? v[hi] : v[lo] + f * (v[hi] - v[lo]);
}

export default function FlightNumbers({ plot, object, kind, t: at }: { plot: Plot; object: MapObject | undefined; kind: string; t: number | null }) {
  const t = useT(), lang = useApp((s) => s.lang), version = useApp((s) => s.dataVersion), open = !!plot.flightData;
  const [got, setGot] = useState<{ id: string; d: FlightData } | null>(null);
  const ask = open && object ? JSON.stringify({ ...trackRequest(object, plot.objects ?? []), kind }) : "";
  useEffect(() => {
    if (!ask || !object) return;
    let live = true;
    api.flightData(JSON.parse(ask) as Record<string, unknown>).then((d) => { if (live) setGot({ id: object.id, d }); }).catch(() => { if (live) setGot(null); });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ask, version]);
  if (!object) return null;
  const d = open && got?.id === object.id ? got.d : null, word = (k: string) => t(`fd_${k}` as TKey);
  const noisy = d ? Object.entries(d.why).filter(([, w]) => w === "noise").map(([k]) => word(k)) : [];
  return (
    <div className="fd-more">
      <button type="button" className="linklike fd-toggle" aria-expanded={open} title={t("fdMoreHint")} onClick={() => actions.updatePlot(plot.id, { flightData: open ? undefined : true })}>{open ? "▾" : "▸"} {t("fdMore")}</button>
      {d && (d.rows.length ? <dl className="fd-rows">{d.rows.map((r) => {
        const v = valueAt(d, r.v, at);
        return <div key={r.key} data-fd={r.key} className={`fd-${r.group}`} title={r.from ? t("fdFrom", { name: r.from }) : t("fdWorked", { s: d.window ?? 1, how: ["alpha", "beta", "nz"].includes(r.key) ? t("fdWorkedHow") : "" })}>
          <dt>{word(r.key)}</dt>
          <dd><bdi dir="ltr" className="num">{Number.isFinite(v) ? `${r.from ? "" : "≈ "}${fmtNum(Number(v.toFixed(DIGITS[r.key] ?? 2)) + 0, lang)}${r.unit === "deg" ? "°" : r.unit === "deg/s" ? "°/s" : r.unit ? ` ${r.unit}` : ""}` : "–"}</bdi></dd>
        </div>;
      })}</dl> : <small className="hint">{t("fdNone")}</small>)}
      {noisy.length > 0 && d!.rows.length > 0 && <small className="hint fd-noisy">{t("fdNoisy", { list: noisy.join(", ") })}</small>}
    </div>
  );
}
