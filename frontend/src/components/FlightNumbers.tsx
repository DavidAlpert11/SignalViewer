/* FD-1 (owner, 2026-12-26: "as Tacview shows them"): the flight's numbers under the data box of the map, opened by a press. What the
   recording has itself is shown as it is; what is worked out has a ≈, and its tooltip says from what. The list is the server's
   (svcore/flightdata.py QUANTITIES): a quantity added there is a row here, with its word fd_<key>. */
import { useEffect, useState } from "react";
import { api, type FlightData } from "../api";
import { fmtNum, useT, type TKey } from "../i18n";
import { trackRequest } from "../mapObjects";
import { valueAt } from "../flightNumbers";
import { actions, useApp, type MapObject, type Plot } from "../store";

const DIGITS: Record<string, number> = { fpa: 1, turn: 1, radius: 0, alpha: 1, beta: 1, mach: 2, qbar: 0, nz: 2, energy: 0 };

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
  // what is worked out from a quaternion, or from the motion alone, has no three angles to make a signal of
  const angles = [object.roll, object.pitch, object.yaw].filter((x): x is string => !!x);
  const canPlot = (r: FlightData["rows"][number]) => !!r.from || (!!object.alt && (angles.length === 3 || (!object.qw && !["alpha", "beta"].includes(r.key))));
  const plotIt = async (r: FlightData["rows"][number]) => {
    try {
      let id = `${object.lat.slice(0, object.lat.indexOf("/"))}/${r.from}`;
      if (!r.from) {
        const got = await api.createDerived("flightdata", [object.lat, object.lon, object.alt!, ...(angles.length === 3 ? angles : [])],
          { out: r.key, kind, ...(angles.length === 3 && d!.rad ? { rad: true } : {}) }, `${object.name}.${r.key}${r.unit ? ` [${r.unit}]` : ""}`);
        useApp.setState({ runs: got.runs });
        id = got.id;
      }
      actions.addSignalsToNewPlots([id]);
    } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
  };
  const noisy = d ? Object.entries(d.why).filter(([, w]) => w === "noise").map(([k]) => word(k)) : [];
  return (
    <div className="fd-more">
      <button type="button" className="linklike fd-toggle" aria-expanded={open} title={t("fdMoreHint")} onClick={() => actions.updatePlot(plot.id, { flightData: open ? undefined : true })}>{open ? "▾" : "▸"} {t("fdMore")}</button>
      {d && (d.rows.length ? <dl className="fd-rows">{d.rows.map((r) => {
        const v = valueAt(d, r.v, at);
        return <div key={r.key} data-fd={r.key} className={`fd-${r.group}`} title={r.from ? t("fdFrom", { name: r.from }) : t("fdWorked", { s: d.window ?? 1, how: ["alpha", "beta", "nz"].includes(r.key) ? t("fdWorkedHow") : "" })}>
          <dt>{canPlot(r) ? <button type="button" className="linklike fd-plot" title={t("fdPlot", { name: word(r.key) })} onClick={() => void plotIt(r)}>{word(r.key)}</button> : word(r.key)}</dt>
          <dd><bdi dir="ltr" className="num">{Number.isFinite(v) ? `${r.from ? "" : "≈ "}${fmtNum(Number(v.toFixed(DIGITS[r.key] ?? 2)) + 0, lang)}${r.unit === "deg" ? "°" : r.unit === "deg/s" ? "°/s" : r.unit ? ` ${r.unit}` : ""}` : "–"}</bdi></dd>
        </div>;
      })}</dl> : <small className="hint">{t("fdNone")}</small>)}
      {noisy.length > 0 && d!.rows.length > 0 && <small className="hint fd-noisy">{t("fdNoisy", { list: noisy.join(", ") })}</small>}
    </div>
  );
}
