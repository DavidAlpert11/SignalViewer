import { useMemo, useState } from "react";
import { createInsGroup, insGroupName, suggestIns, type Frame } from "../frames";
import { detectObjects } from "../objectDetect";
import { addable, candidateObject, candidateSource, isAdded } from "../objectAdd";
import { actions, activeTab, nextColor, uid, useApp, type MapObject, type ObjectKind } from "../store";
import { useT, type TKey } from "../i18n";
import { OBJECT_KINDS } from "./mapIcons";
import SignalField from "./SignalField";

/* IMU navigation (svcore/ins.py, op "ins"): position and velocity from three accelerometers and the attitude
   (logged angles, a quaternion or the gyros), alone or aided by a GPS - in a frame of the user's choice, and
   put on a map as an object. The initial conditions are fields of their own: an integration is only as good
   as where it starts (owner, 2026-12-01). Each output is one group of three derived signals, so it updates
   with its files and is kept in sessions like any made signal. */

type Att = "euler" | "quat" | "gyro";
type Axes = "frd" | "flu" | "ned" | "enu";       // body axes, or already the navigation frame (a simulation's output)
type AccKind = "auto" | "specific" | "kinematic";
type Aid = "none" | "gps" | "gpsvel";
const POS: (Frame | "none")[] = ["ned", "enu", "ecef", "lla", "none"];
const VEL: (Frame | "none")[] = ["none", "ned", "enu", "body", "ecef"];
const FRAME_KEYS: Record<Frame, TKey> = { ned: "frameNed", enu: "frameEnu", body: "frameBody", ecef: "frameEcef", lla: "frameLla" };
const ACC_KEYS: TKey[] = ["insAccX", "insAccY", "insAccZ"];
const GYRO_KEYS: TKey[] = ["insGyroX", "insGyroY", "insGyroZ"];
const EULER_KEYS: TKey[] = ["objRole_roll", "objRole_pitch", "objRole_yaw"];
const QUAT_KEYS = ["w", "x", "y", "z"];
const LLA_KEYS: TKey[] = ["objRole_lat", "objRole_lon", "objRole_alt"];
const VEL_KEYS: TKey[] = ["insVelN", "insVelE", "insVelD"];

const num = (s: string) => s.trim() !== "" && Number.isFinite(Number(s));
const set3 = (arr: string[], set: (a: string[]) => void, i: number) => (v: string | null) => set(arr.map((x, j) => (j === i ? v ?? "" : x)));

export default function InsSection() {
  const t = useT();
  const ws = useApp((s) => s.ws);
  const runs = useApp((s) => s.runs);
  const tab = activeTab(ws);
  // the file of the active plot's first signal, else the first file: where the names are read from
  const run = useMemo(() => {
    const data = runs.filter((r) => r.format !== "derived");
    const first = tab.plots[tab.active]?.signals[0]?.sig;
    return data.find((r) => first?.startsWith(r.id + "/")) ?? data[0];
  }, [runs, tab]);
  const sug = useMemo(() => suggestIns(run), [run]);

  const [acc, setAcc] = useState<string[]>(sug.acc ?? ["", "", ""]);
  const [accUnit, setAccUnit] = useState(sug.accUnit);
  const [axes, setAxes] = useState<Axes>("frd");
  const [accKind, setAccKind] = useState<AccKind>("auto");
  const [zupt, setZupt] = useState(false);
  const [offFrom, setOffFrom] = useState("");
  const [offTo, setOffTo] = useState("");
  const [att, setAtt] = useState<Att>(sug.att ? sug.att.kind : sug.gyro ? "gyro" : "euler");
  const [attSigs, setAttSigs] = useState<string[]>(sug.att?.sigs ?? ["", "", "", ""]);
  const [unit, setUnit] = useState<"deg" | "rad">(sug.att?.unit ?? "deg");
  const [gyro, setGyro] = useState<string[]>(sug.gyro ?? ["", "", ""]);
  const [gyroUnit, setGyroUnit] = useState(sug.gyroUnit);
  const [aid, setAid] = useState<Aid>(sug.gps ? (sug.gpsVel ? "gpsvel" : "gps") : "none");
  const [gps, setGps] = useState<string[]>(sug.gps ?? ["", "", ""]);
  const [gpsVel, setGpsVel] = useState<string[]>(sug.gpsVel ?? ["", "", ""]);
  // initial conditions
  const [tStart, setTStart] = useState("");
  const [still, setStill] = useState("0");
  const [startAt, setStartAt] = useState<"none" | "manual" | "gps">(sug.gps ? "gps" : "none");
  const [ref, setRef] = useState(["", "", ""]);
  const [v0, setV0] = useState(["0", "0", "0"]);
  const [roll0, setRoll0] = useState("");
  const [pitch0, setPitch0] = useState("");
  const [yaw0, setYaw0] = useState("");
  const [smooth, setSmooth] = useState(true);
  const [kfStates, setKfStates] = useState<"15" | "9">("15");
  const [kfv, setKfv] = useState<Record<string, string>>({});       // the Kalman filter's P0 / Q / R (empty: automatic)
  const [solName, setSolName] = useState("");
  const [stepDt, setStepDt] = useState("");                         // integration step (s): empty = the IMU's own
  const [kfEvery, setKfEvery] = useState("");                       // Kalman update interval (s): empty = every GPS sample
  const [addRef, setAddRef] = useState(true);
  // outputs
  const [posFrame, setPosFrame] = useState<Frame | "none">("ned");
  const [velFrame, setVelFrame] = useState<Frame | "none">("none");
  const [attOut, setAttOut] = useState(true);          // 6DOF: the integrated attitude as signals
  const maps = tab.plots.map((p, i) => ({ p, i })).filter(({ p }) => p.mode === "geo" || p.mode === "3d");
  const [onMap, setOnMap] = useState(true);
  const [target, setTarget] = useState<string>(maps[0]?.p.id ?? "new-geo");
  const [kind, setKind] = useState<ObjectKind>("uav");
  const [busy, setBusy] = useState(false);

  const aided = aid !== "none";
  const body = axes === "frd" || axes === "flu";
  const placed = aided || startAt !== "none";                 // a place on Earth: LLA / ECEF / a map
  const sixDof = body && att === "gyro";
  const startGps = !aided && startAt === "gps";
  // one name per solution: what it was made with, so the runs to compare read apart
  const autoName = `ins_${!aided ? "imu_only" : `gps${aid === "gpsvel" ? "vel" : ""}`}${aided && sixDof ? `_${kfStates}st` : ""}${aided && !smooth ? "_filter" : ""}${num(stepDt) ? `_dt${stepDt}` : ""}${aided && num(kfEvery) ? `_kf${kfEvery}s` : ""}`;
  const name = (solName.trim() || autoName).replace(/[/\s]+/g, "_");
  // your own solution in the file (the vehicle's navigation, a simulation's truth): the reference to compare with
  const refCand = useMemo(() => {
    if (!run) return undefined;
    const order = ["truth", "navigation", "receiver", "other"];
    return detectObjects(run).candidates.filter(addable).sort((a, b) => order.indexOf(a.cls) - order.indexOf(b.cls))[0];
  }, [run]);
  const attRows = !body ? [] : att === "gyro" ? gyro : att === "quat" ? attSigs.slice(0, 4) : attSigs.slice(0, 3);
  const sources = [...acc, ...attRows, ...(aided || startGps ? gps : []), ...(aid === "gpsvel" ? gpsVel : [])];
  const icOk = (!tStart || num(tStart)) && num(still || "0") && v0.every(num)
    && (startAt !== "manual" || aided || (ref.every(num) && Math.abs(Number(ref[0])) <= 90))
    && [roll0, pitch0, yaw0].every((x) => !x || num(x))
    && (!aided || (!offFrom && !offTo) || (num(offFrom) && num(offTo) && Number(offTo) > Number(offFrom)));
  const wants = posFrame !== "none" || velFrame !== "none" || (onMap && placed) || (sixDof && attOut);
  const kfOk = [...Object.values(kfv), stepDt, aided ? kfEvery : ""].every((x) => !x || (num(x) && Number(x) > 0));
  const needsPlace = (!placed && (posFrame === "lla" || posFrame === "ecef" || velFrame === "ecef")) || (!body && velFrame === "body");
  const ok = sources.every((x) => !!x) && icOk && wants && !needsPlace && kfOk;

  const params = (): Record<string, unknown> => {
    const p: Record<string, unknown> = { att: body ? att : "none", aid, acc_unit: accUnit, acc_kind: accKind,
      axes: body ? axes : "frd", acc_frame: body ? "body" : axes, still: Number(still || 0), smooth };
    if (body && att === "euler") p.unit = unit;
    if (!aided && zupt) p.zupt = true;
    if (aided && offFrom && offTo) p.gps_off = [Number(offFrom), Number(offTo)];
    if (body && att === "gyro") {
      p.gyro_unit = gyroUnit;
      if (roll0) p.roll0 = Number(roll0);
      if (pitch0) p.pitch0 = Number(pitch0);
      p.yaw0 = yaw0 ? Number(yaw0) : aided ? "auto" : 0;
    }
    if (tStart) p.t_start = Number(tStart);
    // with a GPS velocity its first sample is the start; else the typed one (at rest by default)
    if (aid !== "gpsvel") p.v0 = v0.map(Number);
    if (!aided && startAt === "manual") Object.assign(p, { ref: "manual", ref_lat: Number(ref[0]), ref_lon: Number(ref[1]), ref_alt: Number(ref[2]) });
    if (startGps) p.ref = "signals";
    if (stepDt) p.dt = Number(stepDt);
    if (aided && kfEvery) p.kf_every = Number(kfEvery);
    if (aided) {
      if (sixDof) p.kf_states = kfStates;
      for (const [k, x] of Object.entries(kfv)) if (x) p[k] = Number(x);
    }
    return p;
  };

  const create = async () => {
    if (!ok) return;
    setBusy(true);
    try {
      const p = params();
      const made: string[] = [];
      let lla: string[] | null = null;
      let velNed: string[] | null = null;
      if (posFrame !== "none") {
        const ids = await createInsGroup(sources, { ...p, out: "pos", frame: posFrame }, insGroupName(name, "pos", posFrame));
        made.push(...ids);
        if (posFrame === "lla") lla = ids;
      }
      if (velFrame !== "none") {
        const ids = await createInsGroup(sources, { ...p, out: "vel", frame: velFrame }, insGroupName(name, "vel", velFrame));
        made.push(...ids);
        if (velFrame === "ned") velNed = ids;
      }
      // 6DOF: the attitude from the gyros - asked for, or for the object's orientation on the map
      const attIds = sixDof && (attOut || (onMap && placed))
        ? await createInsGroup(sources, { ...p, out: "att", frame: "euler" }, insGroupName(name, "att")) : null;
      if (attIds && attOut) made.push(...attIds);
      let mapId: string | null = null;
      if (onMap && placed) {
        lla ??= await createInsGroup(sources, { ...p, out: "pos", frame: "lla" }, insGroupName(name, "pos", "lla"));
        // the velocity in NED too, so Compare objects compares positions, velocities and angles
        velNed ??= await createInsGroup(sources, { ...p, out: "vel", frame: "ned" }, insGroupName(name, "vel", "ned"));
        const o: MapObject = { id: uid("o"), name, kind, color: nextColor(useApp.getState().ws), cls: "navigation", track: "dash", lat: lla[0], lon: lla[1], alt: lla[2],
          altRef: "msl", angleUnit: "auto", trail: true, vel: [velNed[0], velNed[1], velNed[2]] };
        if (attIds) Object.assign(o, { roll: attIds[0], pitch: attIds[1], yaw: attIds[2], angleUnit: "deg" });
        else if (body && att !== "gyro" && attSigs[0]) Object.assign(o, att === "quat"
          ? { qw: attSigs[0], qx: attSigs[1], qy: attSigs[2], qz: attSigs[3] }
          : { roll: attSigs[0], pitch: attSigs[1], yaw: attSigs[2] });
        const objs = [o];
        const tplot = useApp.getState().ws.tabs.flatMap((x) => x.plots).find((x) => x.id === target);
        const derived = useApp.getState().runs.find((r) => r.format === "derived")?.signals ?? [];
        const refNew = addRef && refCand && !isAdded(refCand, tplot, derived) ? await candidateObject(refCand, nextColor(useApp.getState().ws)) : null;
        if (refNew) objs.unshift(refNew);
        if (target === "new-geo" || target === "new-3d") actions.addObjectsToNewPlot(target === "new-geo" ? "geo" : "3d", objs);
        else for (const x of objs) actions.addObject(target, x);
        const mp = useApp.getState().ws.tabs.flatMap((x) => x.plots).find((x) => (x.objects ?? []).some((y) => y.id === o.id));
        mapId = mp?.id ?? null;
        // the file's own solution is the reference of the comparison, the new solution compared with it
        const refId = refNew?.id ?? (refCand ? mp?.objects?.find((y) => y.lat === candidateSource(refCand))?.id : undefined);
        if (mapId && addRef && refId) actions.setObjectPair(mapId, refId, o.id);
      }
      if (made.length && !(onMap && placed)) actions.addSignalsToNewPlots(made.slice(0, 3));
      // what the solver found (the derived signal's report): stops, the drift over a GPS outage
      const q = useApp.getState().runs.find((r) => r.format === "derived")?.signals.find((x) => x.id === (lla ?? made)[0])?.quality as
        { ins?: { acc_kind?: string; stops?: { count: number }; outage_drift_m?: number } } | undefined;
      const said = [t(q?.ins?.acc_kind === "kinematic" ? "insSaidKinematic" : "insSaidSpecific"),
        ...(q?.ins?.stops ? [t("insSaidStops", { n: q.ins.stops.count })] : []),
        ...(q?.ins?.outage_drift_m != null ? [t("insSaidDrift", { m: q.ins.outage_drift_m })] : [])];
      const nObj = mapId ? useApp.getState().ws.tabs.flatMap((x) => x.plots).find((x) => x.id === mapId)?.objects?.length ?? 0 : 0;
      useApp.getState().toast({ kind: "info", text: `${t("insDone")} · ${said.join(" · ")}`,
        // two or more tracks on the map: compare them (positions, velocities, angles) against the reference
        ...(mapId && nObj >= 2 ? { action: { label: t("insCompare"), run: () => useApp.setState({ compareDialog: { plotId: mapId! } }) } } : {}) });
    } catch (e) {
      useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
    } finally { setBusy(false); }
  };

  const field = (value: string, set: (v: string | null) => void, label: string) => (
    <div className="afield" key={label}><span>{label}</span>
      <SignalField value={value || null} onChange={set} ariaLabel={label} placeholder={t("objChoose")} prefer={run?.id} /></div>
  );
  const numField = (value: string, set: (v: string) => void, label: string, placeholder = "") => (
    <label className="afield" key={label}><span>{label}</span>
      <input type="number" step="any" aria-label={label} value={value} placeholder={placeholder} onChange={(e) => set(e.target.value)} /></label>
  );

  return (
    <div className="ins-section">
      <p className="hint">{t("insIntro")}</p>

      <h3 className="alist-head">{t("insAcc")}</h3>
      {(body ? ACC_KEYS : axes === "ned" ? VEL_KEYS : [VEL_KEYS[1], VEL_KEYS[0], "insUp" as TKey]).map((k, i) => field(acc[i], set3(acc, setAcc, i), t(k)))}
      <div className="arow wrap">
        <label className="afield"><span>{t("insAccUnit")}</span>
          <select value={accUnit} onChange={(e) => setAccUnit(e.target.value as "mps2" | "g")}>
            <option value="mps2">m/s²</option><option value="g">g</option>
          </select></label>
        <label className="afield"><span>{t("insAxes")}</span>
          <select value={axes} onChange={(e) => setAxes(e.target.value as Axes)}>
            <option value="frd">{t("insAxesFrd")}</option><option value="flu">{t("insAxesFlu")}</option>
            <option value="ned">{t("frameNed")}</option><option value="enu">{t("frameEnu")}</option>
          </select></label>
      </div>
      <label className="afield"><span>{t("insAccKind")}</span>
        <select aria-label={t("insAccKind")} value={accKind} onChange={(e) => setAccKind(e.target.value as AccKind)}>
          <option value="auto">{t("insKindAuto")}</option>
          <option value="specific">{t("insKindSpecific")}</option>
          <option value="kinematic">{t("insKindKinematic")}</option>
        </select></label>

      {!body && <>
      <h3 className="alist-head">{t("frameAttitude")}</h3>
      <p className="hint ins-no-att" style={{ fontSize: "var(--fs-s)", margin: "0 0 8px" }}>{t("insNoAttNav")}{" "}
        <button className="linklike ins-to-body" onClick={() => { setAxes("frd"); setAtt("gyro"); }}>{t("insUseGyros")}</button></p>
      </>}
      {body && <>
      <h3 className="alist-head">{t("frameAttitude")}</h3>
      {/* TB7: the file has gyros but its logged angles were chosen - said, with the click that takes the gyros */}
      {att !== "gyro" && !!sug.gyro && <p className="hint ins-has-gyros" style={{ fontSize: "var(--fs-s)", margin: "0 0 6px" }}>
        {t("insHasGyros")} <button className="linklike" onClick={() => setAtt("gyro")}>{t("insUseGyros")}</button></p>}
      <div className="seg wide small ins-att-kind" role="group" aria-label={t("frameAttitude")}>
        <button className={att === "euler" ? "on" : ""} onClick={() => setAtt("euler")}>{t("attEuler")}</button>
        <button className={att === "quat" ? "on" : ""} onClick={() => setAtt("quat")}>{t("insQuat")}</button>
        <button className={att === "gyro" ? "on" : ""} onClick={() => setAtt("gyro")}>{t("insGyros")}</button>
      </div>
      {att === "euler" && <>
        {EULER_KEYS.map((k, i) => field(attSigs[i], set3(attSigs, setAttSigs, i), t(k)))}
        <label className="afield"><span>{t("angleUnit")}</span>
          <select value={unit} onChange={(e) => setUnit(e.target.value as "deg" | "rad")}>
            <option value="deg">{t("unitDeg")}</option><option value="rad">{t("unitRad")}</option>
          </select></label>
      </>}
      {att === "quat" && QUAT_KEYS.map((k, i) => field(attSigs[i], set3(attSigs, setAttSigs, i), k))}
      {att === "gyro" && <>
        <p className="hint" style={{ fontSize: "var(--fs-s)", margin: "0 0 8px" }}>{t("insSixDofHint")}</p>
        {GYRO_KEYS.map((k, i) => field(gyro[i], set3(gyro, setGyro, i), t(k)))}
        <label className="afield"><span>{t("insGyroUnit")}</span>
          <select value={gyroUnit} onChange={(e) => setGyroUnit(e.target.value as "rad" | "deg")}>
            <option value="rad">rad/s</option><option value="deg">°/s</option>
          </select></label>
      </>}
      </>}

      <h3 className="alist-head">{t("insAid")}</h3>
      <label className="afield"><span>{t("insAidWith")}</span>
        <select aria-label={t("insAid")} value={aid} onChange={(e) => setAid(e.target.value as Aid)}>
          <option value="none">{t("insAidNone")}</option>
          <option value="gps">{t("insAidGps")}</option>
          <option value="gpsvel">{t("insAidGpsVel")}</option>
        </select></label>
      {aided && LLA_KEYS.map((k, i) => field(gps[i], set3(gps, setGps, i), t(k)))}
      {aid === "gpsvel" && VEL_KEYS.map((k, i) => field(gpsVel[i], set3(gpsVel, setGpsVel, i), t(k)))}
      {aided && sixDof && <label className="afield"><span>{t("insKf")}</span>
        <select aria-label={t("insKf")} value={kfStates} onChange={(e) => setKfStates(e.target.value as "15" | "9")}>
          <option value="15">{t("insKf15")}</option><option value="9">{t("insKf9")}</option>
        </select></label>}
      {aided && <label className="acheck"><input type="checkbox" checked={smooth} onChange={(e) => setSmooth(e.target.checked)} />{t("insSmooth")}</label>}
      <div className="arow wrap">
        {numField(stepDt, setStepDt, t("insDt"), t("insDtAuto"))}
        {aided && numField(kfEvery, setKfEvery, t("insKfEvery"), t("insKfEveryAuto"))}
      </div>
      <p className="hint" style={{ fontSize: "var(--fs-s)", margin: "0 0 8px" }}>{t("insDtHint")}</p>
      {aided && <details className="ins-kf">
        <summary>{t("insKfSettings")}</summary>
        <p className="hint" style={{ fontSize: "var(--fs-s)", margin: "0 0 8px" }}>{t("insKfHint")}</p>
        {([["kf_p0_pos", "insP0Pos"], ["kf_p0_vel", "insP0Vel"], ...(sixDof && kfStates === "15" ? [["kf_p0_att", "insP0Att"], ["kf_p0_yaw", "insP0Yaw"]] : []),
          ["kf_p0_ba", "insP0Ba"], ...(sixDof && kfStates === "15" ? [["kf_p0_bg", "insP0Bg"]] : []),
          ["sigma_acc", "insQAcc"], ["sigma_bias", "insQBa"], ...(sixDof && kfStates === "15" ? [["sigma_gyro", "insQGyro"], ["sigma_gbias", "insQBg"]] : []),
          ["sigma_gps", "insRGps"], ...(aid === "gpsvel" ? [["sigma_gpsvel", "insRGpsVel"]] : [])] as [string, TKey][]).map(([k, lbl]) =>
          numField(kfv[k] ?? "", (x) => setKfv({ ...kfv, [k]: x }), t(lbl), t("auto")))}
      </details>}
      {aided && <div className="arow wrap">
        {numField(offFrom, setOffFrom, t("insOffFrom"))}
        {numField(offTo, setOffTo, t("insOffTo"))}
      </div>}
      {aided && (offFrom || offTo) && <p className="hint" style={{ fontSize: "var(--fs-s)", margin: "0 0 8px" }}>{t("insOffHint")}</p>}
      {!aided && <label className="acheck"><input type="checkbox" className="ins-zupt" checked={zupt} onChange={(e) => setZupt(e.target.checked)} />{t("insZupt")}</label>}
      <p className="hint" style={{ fontSize: "var(--fs-s)", margin: "0 0 8px" }}>{t(aided ? "insAidHint" : "insDriftHint")}</p>

      <h3 className="alist-head">{t("insInit")}</h3>
      {numField(tStart, setTStart, t("insTStart"), t("insTStartAuto"))}
      {numField(still, setStill, t("insStill"))}
      <p className="hint" style={{ fontSize: "var(--fs-s)", margin: "0 0 8px" }}>{t("insStillHint")}</p>
      {!aided && <>
        <label className="afield"><span>{t("insStartAt")}</span>
          <select value={startAt} onChange={(e) => setStartAt(e.target.value as "none" | "manual" | "gps")}>
            <option value="none">{t("insStartLocal")}</option><option value="manual">{t("insStartManual")}</option>
            <option value="gps">{t("insStartFromGps")}</option>
          </select></label>
        {startGps && LLA_KEYS.map((k, i) => field(gps[i], set3(gps, setGps, i), t(k)))}
        {startAt === "manual" && LLA_KEYS.map((k, i) => numField(ref[i], (v) => setRef(ref.map((x, j) => (j === i ? v : x))), `${t(k)}${i < 2 ? " (°)" : " (m)"}`))}
      </>}
      {aided && <p className="hint" style={{ fontSize: "var(--fs-s)", margin: "0 0 8px" }}>{t("insStartGps")}</p>}
      {aid !== "gpsvel" && VEL_KEYS.map((k, i) => numField(v0[i], (v) => setV0(v0.map((x, j) => (j === i ? v : x))), `${t("insV0")} ${t(k)} (m/s)`))}
      {body && att === "gyro" && <>
        {numField(roll0, setRoll0, `${t("insRoll0")} (°)`, t("insLevelled"))}
        {numField(pitch0, setPitch0, `${t("insPitch0")} (°)`, t("insLevelled"))}
        {numField(yaw0, setYaw0, `${t("insYaw0")} (°)`, aided ? t("insYawAuto") : "0")}
      </>}

      <h3 className="alist-head">{t("insOutputs")}</h3>
      <label className="afield"><span>{t("insName")}</span>
        <input aria-label={t("insName")} value={solName} placeholder={autoName} onChange={(e) => setSolName(e.target.value)} /></label>
      <label className="afield"><span>{t("insPos")}</span>
        <select value={posFrame} onChange={(e) => setPosFrame(e.target.value as Frame | "none")}>
          {POS.map((f) => <option key={f} value={f}>{f === "none" ? t("insFrameNone") : t(FRAME_KEYS[f])}</option>)}
        </select></label>
      <label className="afield"><span>{t("insVel")}</span>
        <select value={velFrame} onChange={(e) => setVelFrame(e.target.value as Frame | "none")}>
          {VEL.map((f) => <option key={f} value={f}>{f === "none" ? t("insFrameNone") : t(FRAME_KEYS[f])}</option>)}
        </select></label>
      {body && att === "gyro" && <label className="acheck"><input type="checkbox" className="ins-att-out" checked={attOut} onChange={(e) => setAttOut(e.target.checked)} />{t("insAttOut")}</label>}
      <label className="acheck"><input type="checkbox" checked={onMap && placed} disabled={!placed} onChange={(e) => setOnMap(e.target.checked)} />{t("insOnMap")}</label>
      {!placed && <p className="hint" style={{ fontSize: "var(--fs-s)", margin: "0 0 8px" }}>{t("insNoPlace")}</p>}
      {onMap && placed && <div className="arow wrap">
        <label className="afield"><span>{t("placeTarget")}</span>
          <select value={target} onChange={(e) => setTarget(e.target.value)}>
            {maps.map(({ p, i }) => <option key={p.id} value={p.id}>{p.title || t("plotTitle", { n: i + 1 })} ({t(p.mode === "3d" ? "mode3d" : "modeGeo")})</option>)}
            <option value="new-geo">{t("placeNewMap")}</option>
            <option value="new-3d">{t("placeNew3d")}</option>
          </select></label>
        <label className="afield"><span>{t("objKind")}</span>
          <select value={kind} onChange={(e) => setKind(e.target.value as ObjectKind)}>
            {OBJECT_KINDS.map((k) => <option key={k} value={k}>{t(`obj_${k}` as TKey)}</option>)}
          </select></label>
      </div>}
      {onMap && placed && refCand && <label className="acheck"><input type="checkbox" className="ins-ref" checked={addRef} onChange={(e) => setAddRef(e.target.checked)} />{t("insAddRef", { name: refCand.name })}</label>}
      {needsPlace && <p className="hint warn" style={{ fontSize: "var(--fs-s)", margin: "0 0 8px" }}>{t("insNeedsPlace")}</p>}
      <div className="arow" style={{ marginTop: 4 }}>
        <button className="btn primary ins-create" disabled={!ok || busy} onClick={create}>{busy ? t("loading") : t("insCreate")}</button>
      </div>
    </div>
  );
}
