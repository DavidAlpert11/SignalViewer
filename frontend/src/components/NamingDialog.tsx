import { useEffect, useRef, useState } from "react";
import { pickPath, useApp } from "../store";
import { useT, type TKey } from "../i18n";
import { Icon } from "../icons";
import { useEscape } from "./Overlays";
import { copyText } from "../errorReport";
import { api } from "../api";
import { openExample } from "./Welcome";
import { SETPOINT_WORDS } from "../desired";
import { CLASS_WORDS } from "../objectDetect";
import { openPaths } from "../files";
import { namingGuideFile } from "../namingGuide";
import { DEFAULT_PARTS, END_TO_END, namingHeader, type NamingPart, type NamingPosition } from "../naming";
import NAMES from "../../../backend/svcore/object_names.json";

/* AU4 (owner, 2026-11-26: "suggest to the user what to record, so he knows it is worth producing such variables"):
   Help -> Name your signals (and every *Why?* of the Found line) - each automatic find, the names it recognises (read
   from the same tables the finders use, so the page cannot drift from them), an example, a CSV header that unlocks
   all of them and the example recording named that way (the end-to-end example, Help ▸ Examples). */
const ROWS: { id: NamingPart; rule: TKey; ex: string }[] = [
  { id: "guidance", rule: "nmGuidanceRule", ex: "gdn.wp, gdn.dist_wp, gdn.course_cmd / gdn.course · mission.target_alt" },
  { id: "pairs", rule: "nmPairsRule", ex: "ctrl.roll_cmd / ctrl.roll · DesRoll / Roll · alt.target / alt" },
  { id: "objects", rule: "nmObjectsRule", ex: "uav.lat, uav.lon, uav.alt, uav.att.roll" },
  { id: "aim", rule: "nmAimRule", ex: "wp.lat, wp.lon · target.lat, target.lon · impact.lat · nav.lat_cmd, nav.lon_cmd" },
  { id: "truthnav", rule: "nmTruthNavRule", ex: "6dof.lat / ins.lat · physics.lat / nav.lat · uav1.truth.lat / uav1.nav.lat" },
  { id: "imu", rule: "nmImuRule", ex: "imu.acc_x, imu.acc_y, imu.acc_z, imu.gyro_x … · IMU.AccX, IMU.GyrX" },
  { id: "angles", rule: "nmAnglesRule", ex: "ahrs.qw, ahrs.qx, ahrs.qy, ahrs.qz · vehicle_attitude.q[0] … q[3]" },
  { id: "states", rule: "nmStatesRule", ex: "mode = TAKEOFF, CLIMB, CRUISE" },
  { id: "copies", rule: "nmCopiesRule", ex: "imu[0].ax / imu[1].ax · baro1.alt / baro2.alt" },
  { id: "effort", rule: "nmEffortRule", ex: "act.servo_elevator, act.throttle, motor1_pwm" },
  { id: "bytes", rule: "nmBytesRule", ex: "byte_0, byte_1, … byte_7" },
  { id: "envelope", rule: "nmEnvelopeRule", ex: "run_001.csv, run_002.csv, run_003.csv" },
  // N16: the chain end to end - each stage checked on its own
  { id: "sixdof", rule: "nmSixdofRule", ex: "6dof.alpha, 6dof.beta, 6dof.nz, 6dof.p / q / r, 6dof.mass, 6dof.thrust, 6dof.Ixx / Iyy / Izz, 6dof.cg_x" },
  { id: "sensors", rule: "nmSensorsRule", ex: "gps.lat / lon / alt · baro.alt · mag.heading · airspeed.ias · radalt.agl" },
  { id: "loops", rule: "nmLoopsRule", ex: "gdn.acc_y_cmd / gdn.acc_y · gdn.alt_cmd / gdn.alt · gdn.speed_cmd / gdn.speed · gdn.spd_weight" },
  { id: "rates", rule: "nmRatesRule", ex: "ctrl.roll_cmd / ctrl.roll · ctrl.p_cmd / ctrl.p · RATE.RDes / RATE.R" },
  { id: "servos", rule: "nmServosRule", ex: "act.aileron_l_cmd / act.aileron_l · servo.elevator_cmd / servo.elevator" },
  { id: "mixer", rule: "nmMixerRule", ex: "mix.roll, mix.pitch, mix.yaw, mix.thrust → act.*_cmd, act.motor" },
];
/* MT4 (owner, 2026-12-08: "wherever the app finds things by itself, a place that offers the user to build such a
   recording"): each row a tick - what my recording should have - and the objects' position as lat / lon / alt or
   posx / posy / posz; the header follows the ticks (Copy), *Make this recording* writes it with made-up data in the
   app's folder and opens it, so every find can be tried before recording anything. */
export default function NamingDialog() {
  const t = useT();
  const close = () => useApp.setState({ namingOpen: false });
  useEscape(close, true);
  // LK-1: the dialog itself takes the focus when it opens (the close button did, with a focus box around it)
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => { box.current?.focus(); }, []);
  const [copied, setCopied] = useState(false);
  const [parts, setParts] = useState<NamingPart[]>(DEFAULT_PARTS);
  const [position, setPosition] = useState<NamingPosition>("lla");
  const [busy, setBusy] = useState(false);
  const header = namingHeader(parts.filter((x) => x !== "envelope"), position);
  const columnsOnly = header === "time";
  const vars: Record<string, string> = {
    words: SETPOINT_WORDS.join(", "), lat: NAMES.aliases.lat.join(", "), lon: NAMES.aliases.lon.join(", "),
    truth: CLASS_WORDS.truth.join(", "), nav: CLASS_WORDS.navigation.join(", "),
    aim: Object.values(NAMES.aim_words).flat().join(", "),
    quat: ["qw", "qx", "qy", "qz"].map((r) => (NAMES.aliases as Record<string, string[]>)[r].join(" / ")).join(", "),
  };
  const toggle = (id: NamingPart) => { setParts((ps) => (ps.includes(id) ? ps.filter((x) => x !== id) : [...ps, id])); setCopied(false); };
  const example = async () => {
    try {
      const ex = (await api.examples()).find((x) => x.id === "gncEndToEnd");
      if (ex) { close(); openExample(ex); }
    } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
  };
  const lang = useApp((s) => s.lang);
  // N2: the whole guide - how to build the log, every name the app recognises - as a file to hand to whoever writes the logs
  const saveGuide = async () => {
    const path = await pickPath({ mode: "save", title: t("nmSaveGuide"), exts: [".md"], defaultName: lang === "he" ? "signal_names_guide_he.md" : "signal_names_guide.md" });
    if (!path) return;
    try {
      const r = await api.saveText(path, namingGuideFile(lang), ".md", false);
      useApp.getState().toast({ kind: "info", text: t("nmGuideSaved", { path: r.path }) });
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
      <div className="dialog naming" role="dialog" aria-modal="true" aria-label={t("nmTitle")} tabIndex={-1} ref={box} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t("nmTitle")}</h2>
          <button className="iconbtn" onClick={close} aria-label={t("close")}><Icon.X /></button></div>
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
                      <select className="naming-position" value={position} onChange={(e) => { setPosition(e.target.value as NamingPosition); setCopied(false); }}>
                        <option value="lla">lat / lon / alt</option><option value="xyz">posx / posy / posz (+ origin)</option><option value="ecef">posx / posy / posz (ECEF)</option>
                      </select></label>}</td>
                  <td>{r.id === "guidance" ? t(r.rule, vars).replace(/\*/g, "") : t(r.rule, vars)}</td>
                  <td><code dir="ltr">{r.id === "objects" && position !== "lla" ? `uav.posx, uav.posy, uav.posz${position === "xyz" ? ", origin.lat, origin.lon, origin.alt" : ""}` : r.ex}</code></td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="naming-presets">
            <button className="linklike naming-end-to-end" title={t("nmEndToEndHint")} onClick={() => { setParts(END_TO_END); setCopied(false); }}>{t("nmEndToEnd")}</button>
            {" · "}<button className="linklike naming-all" onClick={() => { setParts(ROWS.map((r) => r.id)); setCopied(false); }}>{t("nmAllParts")}</button>
            {" · "}<button className="linklike naming-none" onClick={() => { setParts([]); setCopied(false); }}>{t("nmNoParts")}</button>
          </p>
          <p className="naming-head-label">{t(parts.includes("envelope") ? "nmHeaderRuns" : "nmHeader")}</p>
          <pre className="naming-header" dir="ltr">{header.replace(/,/g, ", ")}</pre>
        </div>
        <div className="dialog-foot">
          <button className="linklike naming-example" onClick={() => void example()}>{t("nmOpenExample")}</button>
          <button className="linklike naming-guide" title={t("nmSaveGuideHint")} onClick={() => void saveGuide()}>{t("nmSaveGuide")}</button>
          <span className="spacer" />
          <button className="btn naming-copy" onClick={async () => { if (await copyText(header)) setCopied(true); }}>{copied ? t("nmCopied") : t("nmCopy")}</button>
          <button className="btn primary naming-make" disabled={busy || (columnsOnly && !parts.includes("envelope"))} title={t("nmMakeHint")}
            onClick={() => void make()}>{t("nmMake")}</button>
        </div>
      </div>
    </div>
  );
}
