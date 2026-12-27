/* FD-1: an object's flight numbers - asked for, read at the cursor, written, plotted. Drawn under the data box (FlightNumbers.tsx) and, for two
   objects, beside each other (PairTable.tsx). The list is the server's (svcore/flightdata.py QUANTITIES). */
import { useEffect, useState } from "react";
import { api, type FlightData } from "./api";
import { fmtNum, useT, type Lang, type TKey } from "./i18n";
import { trackRequest } from "./mapObjects";
import { actions, useApp, type MapObject, type Plot } from "./store";

type Row = FlightData["rows"][number];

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

/** A value with its unit; `sign`: a difference. */
export const fdText = (key: string, unit: string, v: number, lang: Lang, sign = false) => {
  if (!Number.isFinite(v)) return "–";
  const x = Number(v.toFixed(DIGITS[key] ?? 2)) + 0;
  return `${sign && x > 0 ? "+" : ""}${fmtNum(x, lang)}${unit === "deg" ? "°" : unit === "deg/s" ? "°/s" : unit ? ` ${unit}` : ""}`;
};
const DIGITS: Record<string, number> = { fpa: 1, turn: 1, radius: 0, alpha: 1, beta: 1, mach: 2, qbar: 0, nz: 2, energy: 0 };

/** An object's numbers, asked for only while they are shown. */
export function useFlightData(plot: Plot, object: MapObject | undefined, kind: string, open: boolean): FlightData | null {
  const version = useApp((s) => s.dataVersion);
  const [got, setGot] = useState<{ id: string; d: FlightData } | null>(null);
  const ask = open && object ? JSON.stringify({ ...trackRequest(object, plot.objects ?? []), kind }) : "";
  useEffect(() => {
    if (!ask || !object) return;
    let live = true;
    api.flightData(JSON.parse(ask) as Record<string, unknown>).then((d) => { if (live) setGot({ id: object.id, d }); }).catch(() => { if (live) setGot(null); });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ask, version]);
  return open && object && got?.id === object.id ? got.d : null;
}

/** A number over time: the recorded signal, or one made for it; both where they part. */
export function plotter(object: MapObject, kind: string, d: FlightData | null) {
  // what is worked out from a quaternion, or from the motion alone, has no three angles to make a signal of
  const angles = [object.roll, object.pitch, object.yaw].filter((x): x is string => !!x);
  const canPlot = (r: Row) => !!r.from || (!!object.alt && (angles.length === 3 || (!object.qw && !["alpha", "beta"].includes(r.key))));
  const idsOf = async (r: Row): Promise<string[]> => {
    const own = r.from ? [`${object.lat.slice(0, object.lat.indexOf("/"))}/${r.from}`] : [];
    if (own.length && (r.apart == null || !object.alt)) return own;
    const got = await api.createDerived("flightdata", [object.lat, object.lon, object.alt!, ...(angles.length === 3 ? angles : [])],
      { out: r.key, kind, ...(angles.length === 3 && d!.rad ? { rad: true } : {}) }, `${object.name}.${r.key}${r.unit ? ` [${r.unit}]` : ""}`);
    useApp.setState({ runs: got.runs });
    return [...own, got.id];
  };
  const plotIt = async (r: Row) => {
    try { actions.addSignalsToOneNewPlot(await idsOf(r)); } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
  };
  return { canPlot, plotIt, idsOf };
}

/** Where a number comes from, how its unit was known, and whether the track says something else. */
export function useFdSource() {
  const t = useT(), lang = useApp((s) => s.lang);
  return (r: Row, window: number | null) => [
    r.from ? t("fdFrom", { name: r.from }) : t("fdWorked", { s: window ?? 1, how: ["alpha", "beta", "nz"].includes(r.key) ? t("fdWorkedHow") : "" }),
    r.from && r.unitBy && r.unitBy !== "written" ? t(`fdUnit_${r.unitBy}` as TKey, { unit: r.unit }) : "",
    r.apart != null ? t("fdApart", { d: fdText(r.key, r.unit, r.apart, lang) }) : ""].filter(Boolean).join("\n");
}
