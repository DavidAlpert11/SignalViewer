import { useState } from "react";
import { useApp } from "../store";
import { useT, type TKey } from "../i18n";
import { Icon } from "../icons";
import { useEscape } from "./Overlays";
import { copyText } from "../errorReport";
import { api } from "../api";
import { openExample } from "./Welcome";
import { SETPOINT_WORDS } from "../desired";
import { CLASS_WORDS } from "../objectDetect";
import { openPaths } from "../files";
import NAMES from "../../../backend/svcore/object_names.json";

/* AU4 (owner, 2026-11-26: "suggest to the user what to record, so he knows it is worth producing such variables"):
   Help -> Name your signals (and every *Why?* of the Found line) - each automatic find, the names it recognises (read
   from the same tables the finders use, so the page cannot drift from them), an example, a CSV header that unlocks
   all of them and the example recording made that way (examples/automations). */
const ROWS: { id: NamingPart; rule: TKey; ex: string }[] = [
  { id: "pairs", rule: "nmPairsRule", ex: "ctrl.roll_cmd / ctrl.roll · DesRoll / Roll · alt.target / alt" },
  { id: "objects", rule: "nmObjectsRule", ex: "uav.lat, uav.lon, uav.alt, uav.att.roll" },
  { id: "truthnav", rule: "nmTruthNavRule", ex: "6dof.lat / ins.lat · physics.lat / nav.lat · uav1.truth.lat / uav1.nav.lat" },
  { id: "states", rule: "nmStatesRule", ex: "mode = TAKEOFF, CLIMB, CRUISE" },
  { id: "copies", rule: "nmCopiesRule", ex: "imu[0].ax / imu[1].ax · baro1.alt / baro2.alt" },
  { id: "effort", rule: "nmEffortRule", ex: "act.servo_elevator, act.throttle, motor1_pwm" },
  { id: "bytes", rule: "nmBytesRule", ex: "byte_0, byte_1, … byte_7" },
  { id: "envelope", rule: "nmEnvelopeRule", ex: "run_001.csv, run_002.csv, run_003.csv" },
];
/** MT4: the finds a recording can be made with (svcore/example_data/make_automations_example.py PARTS) and its default
 *  (the example recording). "envelope" makes three runs of it. */
export type NamingPart = "pairs" | "objects" | "truthnav" | "states" | "copies" | "effort" | "bytes" | "envelope";
export const DEFAULT_PARTS: NamingPart[] = ["states", "objects", "truthnav", "pairs", "copies", "effort"];
/** The header of such a recording - the same columns, in the same order, as Python's columns() (test_naming_recording,
 *  found.test.ts). position: lat / lon / alt, or posx / posy / posz in metres (NED) with an origin group. */
export function namingHeader(parts: NamingPart[], position: "lla" | "xyz" = "lla"): string {
  const p = new Set(parts);
  if (p.has("truthnav")) p.add("objects");
  const cols = ["time"];
  if (p.has("states")) cols.push("mode");
  const obj = (x: string) => [...(position === "lla" ? ["lat", "lon", "alt"] : ["posx", "posy", "posz"]), "att.roll", "att.pitch", "att.yaw",
    ...(p.has("truthnav") ? ["vel.n", "vel.e", "vel.d"] : [])].map((f) => `${x}.${f}`);
  if (p.has("objects")) {
    cols.push(...obj("6dof"));
    if (p.has("truthnav")) cols.push(...obj("ins"));
    if (position === "xyz") cols.push("origin.lat", "origin.lon", "origin.alt");
  }
  if (p.has("pairs")) cols.push("ctrl.roll_cmd", "ctrl.roll", "ctrl.alt_cmd", "ctrl.alt", "ctrl.speed_cmd", "ctrl.speed");
  if (p.has("copies")) cols.push("imu[0].ax", "imu[0].ay", "imu[0].az", "imu[1].ax", "imu[1].ay", "imu[1].az");
  if (p.has("effort")) cols.push("act.servo_elevator", "act.throttle");
  if (p.has("bytes")) for (let i = 0; i < 8; i++) cols.push(`byte_${i}`);
  return cols.join(",");
}
/** The example recording's header (svcore/example_data/make_automations_example.py) - every find at once. */
export const NAMING_HEADER = namingHeader(DEFAULT_PARTS);

/* MT4 (owner, 2026-12-08: "wherever the app finds things by itself, a place that offers the user to build such a
   recording"): each row a tick - what my recording should have - and the objects' position as lat / lon / alt or
   posx / posy / posz; the header follows the ticks (Copy), *Make this recording* writes it with made-up data in the
   app's folder and opens it, so every find can be tried before recording anything. */
export default function NamingDialog() {
  const t = useT();
  const close = () => useApp.setState({ namingOpen: false });
  useEscape(close, true);
  const [copied, setCopied] = useState(false);
  const [parts, setParts] = useState<NamingPart[]>(DEFAULT_PARTS);
  const [position, setPosition] = useState<"lla" | "xyz">("lla");
  const [busy, setBusy] = useState(false);
  const header = namingHeader(parts.filter((x) => x !== "envelope"), position);
  const columnsOnly = header === "time";
  const vars: Record<string, string> = {
    words: SETPOINT_WORDS.join(", "), lat: NAMES.aliases.lat.join(", "), lon: NAMES.aliases.lon.join(", "),
    truth: CLASS_WORDS.truth.join(", "), nav: CLASS_WORDS.navigation.join(", "),
  };
  const toggle = (id: NamingPart) => { setParts((ps) => (ps.includes(id) ? ps.filter((x) => x !== id) : [...ps, id])); setCopied(false); };
  const example = async () => {
    try {
      const ex = (await api.examples()).find((x) => x.id === "automations");
      if (ex) { close(); openExample(ex); }
    } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
  };
  const make = async () => {
    setBusy(true);
    try {
      const r = await api.namingRecording(parts, position);
      close();
      await openPaths(r.paths);
      useApp.getState().toast({ kind: "info", text: t("nmMade", { n: r.paths.length, path: r.paths[0] }) });
    } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); } finally { setBusy(false); }
  };
  return (
    <div className="scrim" onMouseDown={close}>
      <div className="dialog naming" role="dialog" aria-modal="true" aria-label={t("nmTitle")} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t("nmTitle")}</h2>
          <button className="iconbtn" autoFocus onClick={close} aria-label={t("close")}><Icon.X /></button></div>
        <div className="dialog-body naming-body">
          <p className="naming-intro">{t("nmIntro").replace(/\*/g, "")}</p>
          <table className="naming-table">
            <thead><tr><th>{t("nmInMine")}</th><th>{t("nmFind")}</th><th>{t("nmRule")}</th><th>{t("nmExample")}</th></tr></thead>
            <tbody>
              {ROWS.map((r) => (
                <tr key={r.id} className={`naming-row naming-${r.id}`}>
                  <td><input type="checkbox" className="naming-pick" checked={parts.includes(r.id)} onChange={() => toggle(r.id)}
                    aria-label={`${t("nmInMine")}: ${t(`nmName_${r.id}`)}`} /></td>
                  <td>{t(`nmName_${r.id}`)}
                    {r.id === "objects" && <label className="naming-pos"><span>{t("nmPosition")}</span>
                      <select className="naming-position" value={position} onChange={(e) => { setPosition(e.target.value as "lla" | "xyz"); setCopied(false); }}>
                        <option value="lla">lat / lon / alt</option><option value="xyz">posx / posy / posz (+ origin)</option>
                      </select></label>}</td>
                  <td>{t(r.rule, vars)}</td>
                  <td><code dir="ltr">{r.id === "objects" && position === "xyz" ? "uav.posx, uav.posy, uav.posz, origin.lat, origin.lon, origin.alt" : r.ex}</code></td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="naming-head-label">{t(parts.includes("envelope") ? "nmHeaderRuns" : "nmHeader")}</p>
          <pre className="naming-header" dir="ltr">{header.replace(/,/g, ", ")}</pre>
        </div>
        <div className="dialog-foot">
          <button className="linklike naming-example" onClick={() => void example()}>{t("nmOpenExample")}</button>
          <span className="spacer" />
          <button className="btn naming-copy" onClick={async () => { if (await copyText(header)) setCopied(true); }}>{copied ? t("nmCopied") : t("nmCopy")}</button>
          <button className="btn primary naming-make" disabled={busy || (columnsOnly && !parts.includes("envelope"))} title={t("nmMakeHint")}
            onClick={() => void make()}>{t("nmMake")}</button>
        </div>
      </div>
    </div>
  );
}
