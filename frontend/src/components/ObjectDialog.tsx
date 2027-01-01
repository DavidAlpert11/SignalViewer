import { useEffect, useMemo, useState } from "react";
import { newObjectLook } from "../mapDefaults";
import { actions, fileLabel, nextColor, uid, useApp, type MapObject, type ObjectKind } from "../store";
import { ltr, useT, type TKey } from "../i18n";
import { OBJECT_KINDS } from "./mapIcons";
import { kindPicture } from "./mapPics";
import { recordingOf, guessRoles, hasOwnAttitude, QUAT_ROLES, ROLES, suggestVectors, trackOfClass, type Role } from "../mapObjects";
import { useEscape } from "./Overlays";
import { isCoarse, stepWords } from "./globe3dParts";
import SignalField from "./SignalField";
import { VehicleModelFields } from "./ModelFields";
import { candidateWithQuat } from "../quatDefs";
import { pickModelFile, placeStart } from "../placeModel";
import MovesOrStands from "./MovesOrStands";
import { newVehicleModel } from "../ownVehicle";
import { AXES, createFrameGroup, createSmoothGroup, frameGroupName } from "../frames";
import { shownKind } from "../movingParts";
import { api, type SignalInfo } from "../api";
import { detectAll, detectObjects, VEC_ROLES, type Candidate } from "../objectDetect";
import { insCandidates } from "../objectIns";
import { addable, asAim, byPosition, candidateObject, heldAims, resolveFrames, isAdded, linkAttitudes, NAMING_EXAMPLE, objectColors, objectSources, positionCounts, positionNote, whyLines, type PositionCounts } from "../objectAdd";
import { canBePlain, isNoHeight, isUnplaced, noHeight, onPlainGround } from "../flatGround";
import { copyText } from "../errorReport";
import NAMES from "../../../backend/svcore/object_names.json";

/* Q101 / Q102: the position may come in ECEF, NED or ENU (m) instead of latitude / longitude, and
   may be smoothed over a window in seconds. Both are derived signals ("frame" position -> LLA, then
   "vecsmooth"), made when the object is saved; the object points at their lat / lon / alt, so
   sessions, live mode and the rest of the app need nothing new. Editing reads the chain back. */
type PosFrame = "lla" | "ecef" | "ned" | "enu";
/** refMode "none": on a plain ground in metres (XY-1) */
interface PosSetup { frame: PosFrame; vec: string[]; refMode: "signals" | "manual" | "none"; refSigs: string[]; refLla: string[];
  lat: string; lon: string; alt: string | null; smooth: number }

/** How an object's lat / lon / alt were made (L4: the one chain walk, objectSources). */
function readSetup(o: MapObject, derived: SignalInfo[], plain: boolean): PosSetup {
  const ch = objectSources(o, derived);
  const out: PosSetup = { frame: "lla", vec: ["", "", ""], refMode: "signals", refSigs: ["", "", ""], refLla: ["", "", ""],
    lat: ch.lat, lon: ch.lon, alt: ch.alt, smooth: ch.smooth };
  if (ch.frame) {
    const p = ch.frame.params;
    out.frame = ch.frame.src as PosFrame;
    out.vec = ch.frame.sources.slice(0, 3).map((id, i) => (i === 2 && isNoHeight(derived.find((s) => s.id === id)) ? "" : id));
    if (plain) out.refMode = "none";
    else if (p.ref === "manual") { out.refMode = "manual"; out.refLla = [p.ref_lat, p.ref_lon, p.ref_alt].map((v) => String(v ?? "")); }
    else out.refSigs = ch.frame.sources.slice(3, 6).concat(["", "", ""]).slice(0, 3);
  }
  return out;
}
const setupKey = (p: PosSetup) => JSON.stringify(p.frame === "lla" ? [p.frame, p.lat, p.lon, p.alt, p.smooth]
  : [p.frame, p.vec, p.frame === "ecef" || p.refMode === "none" ? null : p.refMode === "manual" ? p.refLla.map(Number) : p.refSigs, p.smooth]);

/* Adding / editing a map object: what it is (aircraft, ship...), its colour, and which signals give
   its position and attitude - each from any open file. Picking a file fills in the signals by their
   names (GPS.Lat / Lng / Alt together, angles from the attitude group). */

export default function ObjectDialog() {
  const req = useApp((s) => s.objectDialog);
  const runs = useApp((s) => s.runs);
  const ws = useApp((s) => s.ws);
  // N5: adding starts from the objects found in the open files; "Advanced…" (or by hand) is the form below
  const [form, setForm] = useState<{ preset: Candidate | null } | null>(null);
  useEffect(() => setForm(null), [req]);
  const plot = useMemo(() => ws.tabs.flatMap((tb) => tb.plots).find((p) => p.id === req?.plotId), [ws, req]);
  // the objects found in the files, then (TB8) the IMU -> track solutions made here
  const cands = useMemo(() => {
    const dr = runs.find((r) => r.format === "derived");
    return [...detectAll(runs.filter((r) => r.format !== "derived")).map((c) => candidateWithQuat(c, runs)), ...insCandidates(dr?.id, dr?.signals ?? [])];
    // (defs: a quaternion defined meanwhile is an attitude)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runs, ws.attDefs]);
  if (!req || !plot) return null;
  const derived = runs.find((r) => r.format === "derived")?.signals ?? [];
  const fresh = cands.filter((c) => !isAdded(c, plot, derived));
  if (req.objectId || form || (!fresh.length && !req.why && !cands.length)) {
    return <ObjectForm key={form?.preset?.key ?? "form"} preset={form?.preset ?? null} onBack={form && cands.length ? () => setForm(null) : undefined} />;
  }
  return <FoundObjects plotId={plot.id} cands={cands} why={!!req.why} onForm={(preset) => setForm({ preset })} />;
}

/** N5: "Objects found in this recording" - one row per candidate of every open file, Add all / Add
 *  selected (one Undo), *Why?* in plain words, the naming convention, Advanced… for the full form. */
function FoundObjects({ plotId, cands: found, why, onForm }: { plotId: string; cands: Candidate[]; why: boolean; onForm: (c: Candidate | null) => void }) {
  // N1: posx / posy / posz - the frame their values say (ECEF needs no origin), shown in the row and used to add
  const [framed, setFramed] = useState<{ of: Candidate[]; c: Candidate[] } | null>(null);
  useEffect(() => {
    let live = true;
    void resolveFrames(found).then((c) => { if (live) setFramed({ of: found, c }); });
    return () => { live = false; };
  }, [found]);
  const cands = framed?.of === found ? framed.c : found;
  const t = useT();
  const lang = useApp((s) => s.lang);
  const ws = useApp((s) => s.ws);
  const runs = useApp((s) => s.runs);
  const plot = ws.tabs.flatMap((tb) => tb.plots).find((p) => p.id === plotId);
  const derived = runs.find((r) => r.format === "derived")?.signals ?? [];
  const added0 = (c: Candidate) => isAdded(c, plot, derived);
  // XY-1: what has no place on the Earth can stand on a plain ground - unless what has one is here too (then it needs an origin)
  const plain = canBePlain(plot) && !(plot?.ground !== "grid" && cands.some((c) => addable(c) && !isUnplaced(c) && !added0(c)));
  const free = (c: Candidate) => plain && isUnplaced(c), can0 = (c: Candidate) => (plot?.ground === "grid" ? free(c) : (addable(c) && !isUnplaced(c)) || free(c));
  const [turned, setTurned] = useState<Record<string, boolean>>({});
  const close = () => useApp.setState({ objectDialog: null });
  useEscape(close, true);
  const [colors] = useState(() => { const next = objectColors(plot); return new Map(cands.map((c) => [c.key, next()])); });
  const [names, setNames] = useState<Record<string, string>>({});
  const [color, setColor] = useState<Record<string, string>>({});
  const [checked, setChecked] = useState<Record<string, boolean>>({});
  // a pair of x and y may be no place: ticked by itself only when there is nothing else to add
  const ticked = (c: Candidate) => checked[c.key] ?? (!c.flat || cands.every((x) => x.flat || !can0(x) || added0(x)));
  const [open, setOpen] = useState<Record<string, boolean>>(() => (why ? Object.fromEntries(cands.map((c) => [c.key, true])) : {}));
  const [busy, setBusy] = useState(false);
  // N5 (owner's decision 3): a row with no angles - "motion" (default) or the key of the row to borrow from
  const [attFrom, setAttFrom] = useState<Record<string, string>>({});
  // P2: how many samples of each row are positions - a row with none is not offered (asked once)
  const [counts, setCounts] = useState<PositionCounts>({});
  useEffect(() => {
    let live = true;
    void positionCounts(found).then((c) => { if (live) setCounts(c); });
    return () => { live = false; };
  }, [found]);
  const empty = (c: Candidate) => counts[c.key]?.valid === 0;
  const withAtt = cands.filter((c) => c.attitude !== "none");     // truth first: the list is sorted so
  // TB8: an IMU solution's source is the solver, not "Derived"
  const fileName = (c: Candidate) => (c.key.includes("|ins:") ? t("kindIns") : runs.find((r) => r.id === c.runId)?.name ?? "");
  const many = new Set(cands.map((c) => c.runId)).size > 1;
  // MT2: several files - each object named with its file by default (two files' "GPS" told apart)
  const nameOf = (c: Candidate) => names[c.key] ?? (many && !c.key.includes("|ins:") ? `${c.name} · ${fileLabel(runs, c.runId)}` : c.name);
  const can = cands.filter((c) => can0(c) && !added0(c) && !empty(c));
  const sel = can.filter(ticked), all = can.filter((c) => !c.flat || can.every((x) => x.flat));
  const add = async (list: Candidate[]) => {
    if (!list.length || busy) return;
    setBusy(true);
    try {
      const { keep, none, few } = byPosition(list, Object.keys(counts).length ? counts : await positionCounts(list));
      const note = positionNote(none, few, lang);
      if (note) useApp.getState().toast({ kind: "info", text: note });
      const pairs = [];
      const held = await heldAims(keep);                // N10: points aimed at, when their values hold
      for (const c0 of keep) {
        const on = free(c0), c = on ? await onPlainGround(c0, !!turned[c0.key]) : c0;
        const o0 = await candidateObject(c, color[c.key] ?? colors.get(c.key)!, (nameOf(c)).trim() || c.name);
        const o = asAim(on && c0.flat ? { ...o0, alt: null } : o0, c, held);
        pairs.push({ c, o, from: c.attitude === "none" && attFrom[c.key] && attFrom[c.key] !== "motion" ? attFrom[c.key] : undefined });
      }
      actions.addObjects(plotId, linkAttitudes(pairs, cands, plot, derived));   // one commit: one Undo
      if (keep.some(free) && pairs.length) useApp.getState().commit((w) => { const p = w.tabs.flatMap((x) => x.plots).find((q) => q.id === plotId); if (p) p.ground = "grid"; return w; }, { join: true });
      close();
    } catch (e) {
      useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
    } finally { setBusy(false); }
  };
  // L5: a position in metres says its frame and where it is placed: "NED · origin ORGN[0]", "ECEF", "NED · needs an origin"
  const frameLabel = (c: Candidate) => {
    const frame = !c.frameGuess ? c.pos.toUpperCase()                      // MT3 / N1: the frame not in the names
      : c.frameBy === "site" ? c.pos.toUpperCase()
      : t(c.frameBy ? "objFrameByValues" : "objFrameAssumed", { frame: c.pos.toUpperCase() });
    if (c.badUnit) return t("objRowBadUnit", { frame, unit: c.badUnit });
    if (c.pos === "ecef") return frame;
    if (free(c)) return c.flat ? t(((c.pos === "ned") !== !!turned[c.key]) ? "flatRowNorth" : "flatRowRight") : t("flatRow", { frame });
    return c.origin ? t("objRowOrigin", { frame, via: c.origin.via }) : t("objRowNeedsOrigin", { frame });
  };
  const chip = (id: string) => <span key={id} className="obj-chip-sig" title={id.slice(id.indexOf("/") + 1)}>{id.slice(id.indexOf("/") + 1)}</span>;
  return (
    <div className="scrim" onMouseDown={close}>
      <div className="dialog obj-found" role="dialog" aria-modal="true" aria-label={t("objFoundTitle")} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t("objAdd")}</h2></div>
        <div className="dialog-body">
          {onMap(plot) && <MovesOrStands on="moves" plotId={plotId} />}
          {cands.length > 0 && <h3 className="obj-found-title">{t("objFoundTitle")}</h3>}
          {!cands.length && <p className="hint">{t("objFoundNone")}</p>}
          {cands.length > 0 && (
            <ul className="obj-found-list">
              {cands.map((c) => {
                const added = added0(c);
                const col = color[c.key] ?? colors.get(c.key)!;
                return (
                  <li key={c.key} className={`obj-found-row${added ? " added" : ""}${empty(c) ? " no-position" : ""}`} data-key={c.key}>
                    <div className="obj-found-main">
                      <input type="checkbox" className="obj-found-check" aria-label={nameOf(c)}
                        checked={!added && !empty(c) && can0(c) && ticked(c)} disabled={added || !can0(c) || empty(c)}
                        onChange={(e) => setChecked({ ...checked, [c.key]: e.target.checked })} />
                      <img src={kindPicture(shownKind({ kind: "aircraft", name: nameOf(c), lat: c.picks.lat?.id ?? `${c.runId}/` }, runs), col)} alt="" width={28} height={28} />
                      <input className="obj-found-name" value={nameOf(c)} disabled={added} aria-label={t("objName")}
                        onChange={(e) => setNames({ ...names, [c.key]: e.target.value })} />
                      <span className={`obj-cls cls-${c.cls}`}>{t(`objCls_${c.cls}` as TKey)}</span>
                      <input type="color" value={col} disabled={added} aria-label={t("objColor")} onChange={(e) => setColor({ ...color, [c.key]: e.target.value })} />
                      {many && <span className="obj-found-file" title={fileName(c)}>{fileName(c)}</span>}
                      <span className="spacer" />
                      {added ? <span className="obj-found-added">✓ {t("objAdded")}</span>
                        : empty(c) ? <span className="obj-found-frame obj-found-origin obj-no-position">{t("objNoPositionRow")}</span>
                        : c.pos !== "lla" ? <span className={`obj-found-frame${can0(c) ? "" : " obj-found-origin"}`}>{frameLabel(c)}</span> : null}
                        {!added && c.flat && free(c) && <button className="linklike obj-turn" title={t("flatTurnHint")} aria-pressed={!!turned[c.key]} onClick={() => setTurned({ ...turned, [c.key]: !turned[c.key] })}>⇄ {t("flatTurn")}</button>}
                        {c.aim && <span className="obj-found-aim" title={t("objAimRowHint")}>{t(`aim_${c.aim}` as TKey)}</span>}
                      <button className="linklike obj-why" aria-expanded={!!open[c.key]} onClick={() => setOpen({ ...open, [c.key]: !open[c.key] })}>{t("objWhy")}</button>
                      {!added && <button className="linklike obj-adv" onClick={() => onForm(c)}>{t("objAdvanced")}</button>}
                    </div>
                    {!added && c.attitude === "none" && withAtt.length > 0 && (
                      <label className="obj-found-att" title={t("objAttSourceHint")}><span>{t("objAttSource")}</span>
                        <select value={attFrom[c.key] ?? "motion"} aria-label={`${t("objAttSource")}: ${nameOf(c)}`}
                          onChange={(e) => setAttFrom({ ...attFrom, [c.key]: e.target.value })}>
                          <option value="motion">{t("objAttMotion")}</option>
                          {withAtt.map((x) => <option key={x.key} value={x.key}>{t("objAttFrom", { name: names[x.key] ?? x.name })}</option>)}
                        </select></label>
                    )}
                    <div className="obj-found-sigs">{[...(c.pos === "lla" ? (["lat", "lon", "alt"] as const) : VEC_ROLES), "roll", "pitch", "yaw", "qw", "qx", "qy", "qz"]
                      .map((r) => c.picks[r as keyof Candidate["picks"]]?.id).filter((x): x is string => !!x).map(chip)}</div>
                    {open[c.key] && <ul className="obj-why-lines">{(c.flat ? [t("flatWhy", { x: c.picks.px!.name, y: c.picks.py!.name })] : whyLines(c, lang, attFrom[c.key] && attFrom[c.key] !== "motion" ? names[attFrom[c.key]] ?? cands.find((x) => x.key === attFrom[c.key])?.name : undefined)).concat(empty(c) ? [t("objNoPositionWhy")] : []).map((l, i) => <li key={i}>{l}</li>)}</ul>}
                  </li>
                );
              })}
            </ul>
          )}
          <div className="obj-naming">
            <b>{t("objNamingTitle")}</b>
            <p>{t("objNamingText")}</p>
            <pre dir="ltr">{NAMING_EXAMPLE}</pre>
            <div className="obj-naming-links">
              <button className="linklike" onClick={() => void copyText(NAMING_EXAMPLE)}>{t("objNamingCopy")}</button>
              <button className="linklike" onClick={() => useApp.setState({ guideOpen: true })}>{t("objNamingMore")}</button>
              {/* MT4: build a recording named this way (Help ▸ Name your signals) */}
              <button className="linklike obj-naming-build" onClick={() => useApp.setState({ objectDialog: null, namingOpen: true })}>{t("nmBuildLink")}</button>
            </div>
          </div>
        </div>
        <div className="dialog-foot">
          <button className="btn obj-byhand" onClick={() => onForm(null)}>{t("objByHand")}</button>
          <span className="spacer" />
          <button className="btn" onClick={close}>{t("cancel")}</button>
          {can.length >= 2 && <button className="btn obj-add-sel" disabled={!sel.length || busy} onClick={() => void add(sel)}>{t("objAddSelected")}</button>}
          {can.length >= 1 && <button className="btn primary obj-add-all" disabled={busy || (all.length < 2 && !sel.length)}
            onClick={() => void add(all.length >= 2 ? all : sel)}>{all.length >= 2 ? t("objAddAll", { n: all.length }) : t("objAddOne")}</button>}
        </div>
      </div>
    </div>
  );
}

const onMap = (p?: { mode?: string }) => p?.mode === "3d" || p?.mode === "geo";      // (the attitude view has no places)

function ObjectForm({ preset, onBack }: { preset: Candidate | null; onBack?: () => void }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const req = useApp((s) => s.objectDialog);
  const runs = useApp((s) => s.runs);
  const ws = useApp((s) => s.ws);
  const data = useMemo(() => runs.filter((r) => r.format !== "derived"), [runs]);
  const plot = useMemo(() => ws.tabs.flatMap((tb) => tb.plots).find((p) => p.id === req?.plotId), [ws, req]);
  const editing = plot?.objects?.find((o) => o.id === req?.objectId) ?? null;
  const close = () => useApp.setState({ objectDialog: null });
  useEscape(close, !!req);

  const [o, setO] = useState<MapObject>(() => {
    if (editing) return { ...editing };
    const run = data[0];
    // N5: from a found object (Advanced…), else the old guess from the first file
    const g: Partial<Record<Role, string>> = preset
      ? Object.fromEntries(Object.entries(preset.picks).filter(([r]) => !VEC_ROLES.includes(r as never)).map(([r, p]) => [r, p!.id]))
      : run ? guessRoles(run) : {};
    const n = (plot?.objects?.length ?? 0) + 1;
    const look = newObjectLook(preset?.cls);         // P8: the icon / size a new object of its class gets
    return { id: uid("o"), name: preset?.name ?? `${t(`obj_${look.kind}` as TKey)} ${n}`, ...look, color: nextColor(ws), lat: g.lat ?? "", lon: g.lon ?? "",
      alt: g.alt ?? null, yaw: g.yaw ?? null, pitch: g.pitch ?? null, roll: g.roll ?? null,
      qw: g.qw ?? null, qx: g.qx ?? null, qy: g.qy ?? null, qz: g.qz ?? null, angleUnit: "auto", trail: true,
      ...(preset ? { cls: preset.cls, ...(trackOfClass(preset.cls) ? { track: trackOfClass(preset.cls) } : {}) } : {}) };
  });
  // 26.A5: what "Automatic" takes the angles to be, and why - shown in the choice, so it can be checked
  const [guess, setGuess] = useState<{ unit: "deg" | "rad"; why: string } | null>(null);
  // heights counted from the ground (or from where it began) need the ground's own height: said where that is known only coarsely
  const onGround = !!o.alt && (o.altRef === "agl" || o.altRef === "home"), [groundAt, setGroundAt] = useState<{ of: string; step: number | null } | null>(null);
  const place = `${o.lat}|${o.lon}`;
  useEffect(() => {
    if (!onGround) return;
    const [lat, lon] = place.split("|");
    if (!lat || !lon) return;
    let live = true;
    void api.objectTrack({ lat, lon }).then((r) => { if (live) setGroundAt({ of: place, step: r.groundStep }); }).catch(() => { /* a signal that is no position yet */ });
    return () => { live = false; };
  }, [onGround, place]);
  const groundStep = onGround && groundAt?.of === place && isCoarse(groundAt.step) ? groundAt.step : null;
  useEffect(() => {
    if (!o.yaw && !o.pitch && !o.roll) { setGuess(null); return; }
    let gone = false;
    api.angleUnits({ yaw: o.yaw, pitch: o.pitch, roll: o.roll }).then((r) => {
      const all = Object.values(r.units);
      if (!gone) setGuess(all[0] ?? null);          // one rule for all the angles (or each by its name)
    }).catch(() => { if (!gone) setGuess(null); });
    return () => { gone = true; };
  }, [o.yaw, o.pitch, o.roll]);
  const runOf = (sig?: string | null) => (sig ? sig.slice(0, sig.indexOf("/")) : "");
  const [mainRun, setMainRun] = useState(preset?.runId || runOf(o.lat) || data[0]?.id || "");
  // the attitude: three angles, or a quaternion (four signals - e.g. a PX4 log has only that)
  const [quat, setQuat] = useState(!!o.qw);
  const derivedSigs = runs.find((r) => r.format === "derived")?.signals ?? [];
  const plainOk = canBePlain(plot) && onMap(plot), onGrid = plot?.ground === "grid";       // XY-1: with no place on the Earth, on a plain ground
  const [orig] = useState<PosSetup | null>(() => (editing ? readSetup(editing, derivedSigs, onGrid) : null));
  const [pos, setPos] = useState<PosSetup>(() => {
    if (orig) return { ...orig };
    if (preset && preset.pos !== "lla") {
      // L5: the found origin, else a suggestion - the same file's position in lat / lon / alt (a receiver
      // first: its first fix is the closest thing to an origin), else typed in by hand
      const v = VEC_ROLES.map((r) => preset.picks[r]?.id ?? "");
      const refSigs = preset.origin ? preset.origin.ids : suggestedOrigin(preset)?.ids;
      return { frame: preset.pos, vec: v, refMode: onGrid || (plainOk && !refSigs && !preset.origin) ? "none" : refSigs ? "signals" : "manual", refSigs: refSigs ? [...refSigs] : ["", "", ""], refLla: (preset.origin?.at?.map(String) ?? ["", "", ""]) as [string, string, string], lat: "", lon: "", alt: null, smooth: 0 };
    }
    const g = data[0] && !preset ? guessRoles(data[0]) : {};
    return { frame: "lla", vec: ["", "", ""], refMode: onGrid || (plainOk && !(g.lat && g.lon)) ? "none" : g.lat && g.lon && g.alt ? "signals" : "manual",
      refSigs: [g.lat ?? "", g.lon ?? "", g.alt ?? ""], refLla: ["", "", ""], lat: o.lat, lon: o.lon, alt: o.alt ?? null, smooth: 0 };
  });
  const [smoothText, setSmoothText] = useState(String(orig?.smooth ?? 0));
  const [vel, setVel] = useState<[string | null, string | null, string | null]>(() => (o.vel ? [...o.vel]
    : [preset?.picks.vn?.id ?? null, preset?.picks.ve?.id ?? null, preset?.picks.vd?.id ?? null]));
  const [keepInFile, setKeepInFile] = useState(false);       // REV-S3: kept in the recording's names file too
  const [busy, setBusy] = useState(false);
  if (!req || !plot) return null;

  // a number typed where a signal is asked, or *One fixed point*: it stands still - the place's window, with what is filled in here
  const typed = { ...(o.model ? { model: o.model } : {}), color: o.color, ...(OBJECT_KINDS.some((k) => o.name.startsWith(t(`obj_${k}` as TKey))) ? {} : { name: o.name }) };
  const asPlace = (at: { lat?: number; lon?: number; alt?: number } = {}) =>
    useApp.setState({ objectDialog: null, placeEdit: { plotId: plot.id, place: { kind: "point", ...(at.lat === undefined && at.lon === undefined ? placeStart(plot.id) : {}), ...at, ...typed } } });

  const fillFrom = (rid: string) => {
    setMainRun(rid);
    const run = data.find((r) => r.id === rid);
    if (!run) return;
    const g = guessRoles(run);
    setO((c) => ({ ...c, yaw: g.yaw ?? null, pitch: g.pitch ?? null, roll: g.roll ?? null,
      qw: g.qw ?? null, qx: g.qx ?? null, qy: g.qy ?? null, qz: g.qz ?? null }));
    setPos((c) => ({ ...c, lat: g.lat ?? "", lon: g.lon ?? "", alt: g.alt ?? null,
      refSigs: c.refSigs.every((x) => !x) ? [g.lat ?? "", g.lon ?? "", g.alt ?? ""] : c.refSigs }));
    setQuat(!!g.qw);
  };
  const setKind = (k: ObjectKind) => setO((c) => {
    // a default name follows the kind ("Aircraft 1" -> "Ship 1"); a name the user typed stays
    const def = OBJECT_KINDS.some((kk) => c.name.startsWith(t(`obj_${kk}` as TKey)));
    return { ...c, kind: k, kindSet: true, name: def ? c.name.replace(/^\S+(\s.*)?$/, `${t(`obj_${k}` as TKey)}$1`) : c.name };
  });
  const drawn = shownKind({ kind: o.kind, kindSet: o.kindSet, lat: (pos.frame === "lla" ? pos.lat : pos.vec[0]) || o.lat }, runs);      // (what it is drawn as until a kind is chosen here)
  const smooth = Number(smoothText);
  const smoothOk = smoothText.trim() !== "" && Number.isFinite(smooth) && smooth >= 0;
  const local = pos.frame === "ned" || pos.frame === "enu";
  const refOk = !local || pos.refMode === "none" || (pos.refMode === "signals" ? pos.refSigs.every((x) => !!x)
    : pos.refLla.every((x) => x.trim() !== "" && Number.isFinite(Number(x))) && Math.abs(Number(pos.refLla[0])) <= 90);
  const posOk = pos.frame === "lla" ? !!pos.lat && !!pos.lon && !onGrid : pos.vec.every((x, i) => !!x || (i === 2 && local)) && refOk && (local || !onGrid);
  const velOk = !!vel[0] === !!vel[1] && (!vel[2] || !!vel[0]);
  const ok = posOk && smoothOk && velOk && !!o.name.trim();
  // REV-S3: an object of one recording's own signals (a position in lat / lon, no smoothing) can be kept with it
  const keepRun = pos.frame === "lla" && smooth === 0 && pos.lat && runOf(pos.lat) === runOf(pos.lon)
    && runs.find((r) => r.id === runOf(pos.lat))?.format !== "derived" ? runOf(pos.lat) : "";
  const save = async () => {
    if (!ok || busy) return;
    const want: PosSetup = { ...pos, smooth }, flat = local && !want.vec[2];          // no height: on the ground
    let ids: [string, string, string | null];
    setBusy(true);
    try {
      if (orig && setupKey(orig) === setupKey(want)) {
        ids = [o.lat, o.lon, o.alt ?? null];                 // the same as before: no new signals
      } else {
        if (want.frame === "lla") ids = [want.lat, want.lon, want.alt];
        else {
          if (flat) want.vec = [want.vec[0], want.vec[1], await noHeight(want.vec[0], o.name.trim())];
          const ref = want.frame === "ecef" ? {} : want.refMode === "none" ? { ref: "manual", ref_lat: 0, ref_lon: 0, ref_alt: 0 } : want.refMode === "manual"
            ? { ref: "manual", ref_lat: Number(want.refLla[0]), ref_lon: Number(want.refLla[1]), ref_alt: Number(want.refLla[2]) }
            : { ref: "signals" };
          const src = [...want.vec, ...(local && want.refMode === "signals" ? want.refSigs : [])];
          const f = await createFrameGroup(src, { qty: "position", src: want.frame, dst: "lla", ...ref }, frameGroupName(want.frame, "lla", "position"));
          ids = [f[0], f[1], f[2]];
        }
        if (smooth > 0) {
          const s3 = await createSmoothGroup(ids.filter((x): x is string => !!x), smooth, "lla");
          ids = [s3[0], s3[1], s3[2] ?? null];
        }
      }
      const clean: MapObject = { ...o, name: o.name.trim(), lat: ids[0], lon: ids[1], alt: flat ? null : ids[2] };
      if (vel[0] && vel[1]) clean.vel = [vel[0], vel[1], vel[2]]; else delete clean.vel;
      if (!clean.aim) delete clean.aimFrom;
      // N5: an object with angles of its own has no other source; a new one without them is drawn by its motion
      if (hasOwnAttitude(clean)) { delete clean.attitudeSource; delete clean.minSpeed; }
      else if (!editing && !clean.attitudeSource) clean.attitudeSource = "motion";
      if (editing) actions.updateObject(plot.id, o.id, clean); else actions.addObject(plot.id, clean);
      if (local && want.refMode === "none" && !onGrid) useApp.getState().commit((w) => { const p = w.tabs.flatMap((x) => x.plots).find((q) => q.id === plot.id); if (p) p.ground = "grid"; return w; }, { join: true });
      if (keepInFile && keepRun) {
        const nm = (sid?: string | null) => (sid && sid.startsWith(`${keepRun}/`) ? sid.slice(keepRun.length + 1) : undefined);
        const r = await api.keepNamedObject(keepRun, { name: clean.name, cls: clean.cls, lat: nm(clean.lat)!, lon: nm(clean.lon)!, alt: nm(clean.alt),
          ...(hasOwnAttitude(clean) && !clean.qw ? { roll: nm(clean.roll), pitch: nm(clean.pitch), yaw: nm(clean.yaw) } : {}) });
        useApp.getState().toast({ kind: "info", text: t("objKeptInFile", { name: clean.name, file: (r.file ?? "").split(/[\\/]/).pop() ?? "" }) });
      }
      close();
    } catch (e) {
      useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
    } finally { setBusy(false); }
  };

  // each role: a signal typed by name, from any open file (the main file's first), with its unit
  // and ƒ to change it right here (angles in radians -> degrees)
  const roleRow = (role: Role) => {
    const required = role === "lat" || role === "lon";
    const isPos = role === "lat" || role === "lon" || role === "alt";
    if (isPos && pos.frame !== "lla") return null;
    const value = isPos ? pos[role] : o[role];
    return (
      <div key={role} className="obj-role">
        <span>{t(`objRole_${role}` as TKey)}{required ? " *" : ""}</span>
        <SignalField value={value || null} ariaLabel={t(`objRole_${role}` as TKey)} prefer={mainRun} suggest={roleWords(role)}
          onNumber={isPos && !editing && onMap(plot) ? { say: (v) => t("objNumberStands", { v, what: t(`objRole_${role}` as TKey) }), use: (v) => asPlace({ [role]: v }) } : undefined}
          placeholder={required ? t("objChoose") : t("objNone")} noneLabel={required ? undefined : t("objNone")}
          onChange={(id) => (isPos ? setPos((c) => ({ ...c, [role]: id ?? (required ? "" : null) }))
            : setO((c) => ({ ...c, [role]: id ?? (required ? "" : null) })))} />
      </div>
    );
  };
  const setVecAt = (i: number, id: string | null) => setPos((c) => ({ ...c, vec: c.vec.map((x, k) => (k === i ? id ?? "" : x)) }));
  const posRows = pos.frame === "lla" ? null : (
    <>
      <div className="obj-roles">
        {AXES[pos.frame].map((ax, i) => (
          <div key={ax} className="obj-role"><span>{ax} (m){i === 2 && local ? "" : " *"}</span>
            <SignalField value={pos.vec[i] || null} ariaLabel={`${pos.frame.toUpperCase()} ${ax}`} prefer={mainRun} suggest={axisWords(pos.frame, i)}
              placeholder={i === 2 && local ? t("flatNoHeight") : t("objChoose")} noneLabel={i === 2 && local ? t("flatNoHeight") : undefined} onChange={(id) => setVecAt(i, id)} /></div>
        ))}
      </div>
      {local && <>
        <div className="obj-row">
          <label><span>{t("placeOrigin")}</span>
            <select className="obj-ref" value={pos.refMode} onChange={(e) => setPos({ ...pos, refMode: e.target.value as PosSetup["refMode"] })}>
              {(plainOk || pos.refMode === "none") && <option value="none">{t("flatNone")}</option>}
              {!onGrid && <><option value="signals">{t("refSignals")}</option><option value="manual">{t("refManual")}</option></>}
            </select></label>
        </div>
        {pos.refMode !== "none" && <div className="obj-roles">
          {(["objRole_lat", "objRole_lon", "objRole_alt"] as TKey[]).map((k, i) => (pos.refMode === "signals" ? (
            <div key={k} className="obj-role"><span>{t(k)}</span>
              <SignalField value={pos.refSigs[i] || null} ariaLabel={`${t("placeOrigin")} ${t(k)}`} placeholder={t("objChoose")} prefer={mainRun}
                onNumber={{ say: (v) => t("objNumberUse", { v }), use: (v) => setPos((c) => ({ ...c, refMode: "manual", refLla: c.refLla.map((x, j) => (j === i ? String(v) : x)) })) }}
                onChange={(id) => setPos((c) => ({ ...c, refSigs: c.refSigs.map((x, j) => (j === i ? id ?? "" : x)) }))} /></div>
          ) : (
            <label key={k} className="obj-role"><span>{t(k)}{i < 2 ? " (°)" : " (m)"}</span>
              <input type="number" step="any" className={`obj-ref-${i}`} aria-label={`${t("placeOrigin")} ${t(k)}`} value={pos.refLla[i]}
                onChange={(e) => setPos((c) => ({ ...c, refLla: c.refLla.map((x, j) => (j === i ? e.target.value : x)) }))} /></label>
          )))}
        </div>}
        {preset && pos.refMode === "signals" && (() => {
          // L5: say where the origin came from while it is still the one we filled in
          const sug = preset.origin ? null : suggestedOrigin(preset);
          const same = (ids?: string[]) => !!ids && ids.every((x, i) => x === pos.refSigs[i]);
          return preset.origin && same(preset.origin.ids) ? <p className="hint obj-origin-why">{t("objOriginFound", { via: preset.origin.via })}</p>
            : sug && same(sug.ids) ? <p className="hint obj-origin-why">{t("objOriginSuggested", { name: sug.name })}</p> : null;
        })()}
        <p className="hint">{t(pos.refMode === "none" ? "flatNoneHint" : pos.refMode === "signals" ? "placeOriginSignalsHint" : "placeOriginManualHint")}</p>
      </>}
    </>
  );

  return (
    <div className="scrim" onMouseDown={close}>
      <div className="dialog obj-dialog" role="dialog" aria-modal="true" aria-label={editing ? t("objEdit") : t("objAdd")} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{editing ? t("objEdit") : t("objAdd")}</h2></div>
        <div className="dialog-body">
          {!editing && onMap(plot) && <MovesOrStands on="moves" plotId={plot.id} carry={() => typed} />}
          <div className="obj-kinds" role="radiogroup" aria-label={t("objKind")}>
            {OBJECT_KINDS.map((k) => (
              <button key={k} role="radio" aria-checked={drawn === k} className={`obj-kind${drawn === k ? " on" : ""}`} onClick={() => setKind(k)}>
                <img src={kindPicture(k, o.color)} alt="" width={48} height={48} /><span>{t(`obj_${k}` as TKey)}</span>
              </button>
            ))}
          </div>
          {o.model ? <VehicleModelFields value={o.model} onChange={(model) => setO((c) => ({ ...c, model }))} onRemove={() => setO(({ model: _gone, ...c }) => c)} color={o.color}
              run={recordingOf(o.lat || pos.lat || pos.vec[0], runs)} kindName={t(`obj_${drawn}` as TKey)} />
            : <button type="button" className="btn sm obj-own-add" title={t("objOwnHint")} onClick={() => void (async () => {
                const file = await pickModelFile();
                if (file) setO((c) => ({ ...c, model: newVehicleModel(file) }));
              })()}>{t("objOwn")}</button>}
          <div className="obj-row">
            <label className="obj-name"><span>{t("objName")}</span>
              <input value={o.name} onChange={(e) => setO({ ...o, name: e.target.value })} autoFocus /></label>
            <label className="obj-color"><span>{t("objColor")}</span>
              <input type="color" value={o.color} onChange={(e) => setO({ ...o, color: e.target.value })} /></label>
          </div>
          {data.length > 1 && (
            <label className="obj-main"><span>{t("objFillFrom")}</span>
              <select value={mainRun} onChange={(e) => fillFrom(e.target.value)}>
                {data.map((r) => <option key={r.id} value={r.id}>{ltr(r.name, lang)}</option>)}
              </select></label>
          )}
          <div className="obj-row">
            <label><span>{t("objPosFrom")}</span>
              <select className="obj-pos-frame" value={pos.frame} onChange={(e) => (e.target.value === "fixed" ? asPlace() : setPos({ ...pos, frame: e.target.value as PosFrame }))}>
                <option value="lla">{t("objPosLla")}</option><option value="ecef">{t("frameEcef")}</option>
                <option value="ned">{t("frameNed")}</option><option value="enu">{t("frameEnu")}</option>
                {!editing && onMap(plot) && <option value="fixed">{t("objPosFixed")}</option>}
              </select></label>
            <label title={t("objSmoothHint")}><span>{t("objSmooth")}</span>
              <input type="number" className="obj-smooth" min={0} step="any" value={smoothText} onChange={(e) => setSmoothText(e.target.value)} /></label>
          </div>
          {pos.frame !== "lla" && <p className="hint">{t("objPosFrameHint")}</p>}
          {posRows}
          <div className="obj-row">
            <label><span>{t("objAttitude")}</span>
              <select value={quat ? "quat" : "angles"} onChange={(e) => {
                const q = e.target.value === "quat";
                setQuat(q);
                // only one kind of attitude is kept
                setO((c) => (q ? { ...c, yaw: null, pitch: null, roll: null } : { ...c, qw: null, qx: null, qy: null, qz: null }));
              }}>
                <option value="angles">{t("objAttAngles")}</option><option value="quat">{t("objAttQuat")}</option>
              </select></label>
          </div>
          <div className="obj-roles">{(quat ? [...ROLES.slice(0, 3), ...QUAT_ROLES] : ROLES).map(roleRow)}</div>
          {!hasOwnAttitude(o) && (() => {
            // N5 (owner's decision 3): no angles of its own - from its motion, or another object's (the primary / truth first)
            const src = o.attitudeSource;
            const val = src && typeof src === "object" ? src.object : "motion";
            const others = (plot.objects ?? []).filter((x) => x.id !== o.id && hasOwnAttitude(x))
              .sort((a, b) => Number(b.id === plot.primaryObject) - Number(a.id === plot.primaryObject) || Number(b.cls === "truth") - Number(a.cls === "truth"));
            return (
              <div className="obj-row obj-attsrc">
                <label title={t("objAttSourceHint")}><span>{t("objAttSource")}</span>
                  <select className="obj-att-source" value={others.some((x) => x.id === val) ? val : "motion"}
                    onChange={(e) => setO({ ...o, attitudeSource: e.target.value === "motion" ? "motion" : { object: e.target.value } })}>
                    <option value="motion">{t("objAttMotion")}</option>
                    {others.map((x) => <option key={x.id} value={x.id}>{t("objAttFrom", { name: x.name })}</option>)}
                  </select></label>
                {val === "motion" && <label title={t("objMinSpeedHint")}><span>{t("objMinSpeed")}</span>
                  <input type="number" className="obj-min-speed" min={0} step="any" value={o.minSpeed ?? 1}
                    onChange={(e) => { const v = Number(e.target.value); setO({ ...o, minSpeed: Number.isFinite(v) && v >= 0 ? v : 1 }); }} /></label>}
              </div>
            );
          })()}
          <p className="hint">{t("objAttHint")}</p>
          <div className="obj-row">
            <label><span>{t("objAngleUnit")}</span>
              <select value={o.angleUnit ?? "auto"} onChange={(e) => setO({ ...o, angleUnit: e.target.value as MapObject["angleUnit"] })}>
                <option value="auto">{guess && !quat ? `${t("objUnitAuto")} - ${t(guess.unit === "deg" ? "objUnitDeg" : "objUnitRad")} (${t(("objUnitWhy_" + guess.why) as TKey)})` : t("objUnitAuto")}</option><option value="deg">{t("objUnitDeg")}</option><option value="rad">{t("objUnitRad")}</option>
              </select></label>
            {o.alt && <label><span>{t("objAltRef")}</span>
              <select value={o.altRef ?? "msl"} onChange={(e) => setO({ ...o, altRef: e.target.value as MapObject["altRef"], altGuess: undefined })}>
                <option value="msl">{t("objAltMsl")}</option><option value="home">{t("objAltHome")}</option><option value="agl">{t("objAltAgl")}</option>
              </select></label>}
            {groundStep !== null && <p className="hint obj-alt-coarse" role="note">{t("objAltCoarse", { d: stepWords(groundStep) })}</p>}
            <label className="check"><input type="checkbox" checked={o.trail !== false} onChange={(e) => setO({ ...o, trail: e.target.checked })} />{t("objTrail")}</label>
            {keepRun && <label className="check" title={t("objKeepInFileHint")}><input type="checkbox" data-testid="obj-keep-file" checked={keepInFile}
              onChange={(e) => setKeepInFile(e.target.checked)} />{t("objKeepInFile")}</label>}
            {/* N10: a track, or the points aimed at it holds (target, impact, waypoint, command) */}
            <label><span>{t("objDrawAs")}</span>
              <select className="obj-aim" value={o.aim ?? ""} title={t("objDrawAsHint")}
                onChange={(e) => setO({ ...o, aim: (e.target.value || undefined) as MapObject["aim"], ...(e.target.value ? { trail: false } : {}) })}>
                <option value="">{t("objDrawTrack")}</option>
                {(["target", "impact", "waypoint", "command"] as const).map((k) => <option key={k} value={k}>{t(`aim_${k}` as TKey)}</option>)}
              </select></label>
            {o.aim && (plot.objects ?? []).some((x) => x.id !== o.id && !x.aim) && <label title={t("objAimFromHint")}><span>{t("objAimFrom")}</span>
              <select className="obj-aim-from" value={o.aimFrom ?? ""} onChange={(e) => setO({ ...o, aimFrom: e.target.value || undefined })}>
                <option value="">{t("objAimFromRef")}</option>
                {(plot.objects ?? []).filter((x) => x.id !== o.id && !x.aim).map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
              </select></label>}
            {o.trail !== false && <label><span>{t("objTrackLook")}</span>
              <select className="obj-track-look" value={o.track ?? "line"} onChange={(e) => setO({ ...o, track: e.target.value === "line" ? undefined : e.target.value as MapObject["track"] })}>
                {(["line", "dash", "points"] as const).map((k) => <option key={k} value={k}>{t(`objTrack_${k}` as TKey)}</option>)}
              </select></label>}
          </div>
          {o.trail !== false && (
            <div className="obj-row obj-trackcolor">
              <label><span>{t("objTrackColor")}</span>
                <select value={o.trackColor ?? "object"} aria-label={t("objTrackColor")} onChange={(e) => {
                  const m = e.target.value as NonNullable<MapObject["trackColor"]>;
                  // a sensible first signal: the flight mode for "state", the altitude for "value"
                  const guess = m === "state" ? runs.find((r) => r.id === mainRun)?.signals.find((x) => x.labels && /mode/i.test(x.name) && !/num|rsn|reason/i.test(x.name))?.id
                    ?? runs.find((r) => r.id === mainRun)?.signals.find((x) => x.labels)?.id
                    : m === "value" ? o.alt ?? undefined : undefined;
                  setO({ ...o, trackColor: m === "object" ? undefined : m, colorSig: m === "object" ? null : (o.trackColor === m ? o.colorSig : guess ?? o.colorSig ?? null) });
                }}>
                  <option value="object">{t("objTrackOwn")}</option>
                  <option value="state">{t("objTrackState")}</option>
                  <option value="value">{t("objTrackValue")}</option>
                </select></label>
              {o.trackColor && o.trackColor !== "object" && (
                <div className="obj-role"><span>{t("objTrackBy")}</span>
                  <SignalField value={o.colorSig ?? null} ariaLabel={t("objTrackBy")} prefer={mainRun} placeholder={t("objChoose")}
                    onChange={(id) => setO({ ...o, colorSig: id })} /></div>
              )}
            </div>
          )}
          {/* N7: its velocity - compared between two objects; found by its names, or chosen here */}
          <div className="obj-row obj-velocity">
            <span className="obj-vec-title" title={t("objVelHint")}>{t("objVel")}</span>
            {(["objVecN", "objVecE", "objVelD"] as const).map((k, i) => (
              <div key={k} className="obj-vec-field"><span>{t(k)}</span>
                <SignalField value={vel[i]} ariaLabel={`${t("objVel")} ${t(k)}`} prefer={mainRun} placeholder={t("objNone")} noneLabel={t("objNone")}
                  onChange={(id) => setVel(vel.map((x, n) => (n === i ? id : x)) as typeof vel)} /></div>
            ))}
          </div>
          {!velOk && <p className="hint err">{t("objVelBoth")}</p>}
          {/* F6: two signals as arrows along the track (a wind, a velocity, a force); a log's wind offered by itself */}
          {(() => {
            const run = runs.find((r) => r.id === mainRun);
            const sug = run ? suggestVectors(run) : null;
            return (
              <div className="obj-row obj-vectors">
                <span className="obj-vec-title" title={t("objVecHint")}>{t("objVec")}</span>
                {(["vecN", "vecE"] as const).map((k) => (
                  <div key={k} className="obj-vec-field"><span>{t(k === "vecN" ? "objVecN" : "objVecE")}</span>
                    <SignalField value={o[k] ?? null} ariaLabel={`${t("objVec")} ${t(k === "vecN" ? "objVecN" : "objVecE")}`} prefer={mainRun}
                      placeholder={t("objNone")} noneLabel={t("objNone")} onChange={(id) => setO((c) => ({ ...c, [k]: id }))} /></div>
                ))}
                {sug && (o.vecN !== sug.n || o.vecE !== sug.e) && (
                  <button className="btn sm obj-vec-suggest" onClick={() => setO((c) => ({ ...c, vecN: sug.n, vecE: sug.e }))}>
                    {t(sug.kind === "wind" ? "objVecWind" : "objVecVel")}</button>
                )}
              </div>
            );
          })()}
          {!posOk && <p className="hint err">{t("objNeedsPosition")}</p>}
          {!smoothOk && <p className="hint err">{t("objSmoothBad")}</p>}
        </div>
        <div className="dialog-foot">
          {editing && <button className="btn danger" onClick={() => { actions.removeObject(plot.id, o.id); close(); }}>{t("remove")}</button>}
          {onBack && <button className="btn obj-back" onClick={onBack}>{t("objFoundTitle")}</button>}
          <span className="spacer" />
          <button className="btn" onClick={close}>{t("cancel")}</button>
          <button className="btn primary obj-save" disabled={!ok || busy} onClick={() => void save()}>{editing ? t("save") : t("objAddBtn")}</button>
        </div>
      </div>
    </div>
  );
}

/** L5: an origin to suggest for a local position that has none: a latitude / longitude / altitude object of
 *  the same file - a receiver first (its first fix), else any. Its first valid sample becomes the origin. */
function suggestedOrigin(c: Candidate): { ids: [string, string, string]; name: string } | undefined {
  const run = useApp.getState().runs.find((r) => r.id === c.runId);
  if (!run) return undefined;
  const lla = detectObjects(run).candidates.filter((x) => x.pos === "lla" && x.picks.lat && x.picks.lon && x.picks.alt);
  const s = lla.find((x) => x.cls === "receiver") ?? lla[0];
  return s ? { ids: [s.picks.lat!.id, s.picks.lon!.id, s.picks.alt!.id], name: s.name } : undefined;
}

/* MT5: the words each field of the form is about (the detection's own tables) - the names with one of them come first */
const roleWords = (role: Role): string[] => (NAMES.aliases as Record<string, string[]>)[role] ?? [role];
const AXIS_NAMES: Record<string, string[][]> = {
  ned: [["north", "n", "pn", "x"], ["east", "e", "pe", "y"], ["down", "d", "pd", "z"]],
  enu: [["east", "e", "x"], ["north", "n", "y"], ["up", "u", "z"]],
  ecef: [["x"], ["y"], ["z"]],
};
function axisWords(frame: string, i: number): string[] {
  const xyz = "xyz"[i];
  return [...(AXIS_NAMES[frame]?.[i] ?? [xyz]), ...NAMES.frameless_pos.map((w) => w + xyz), `${frame}${xyz}`];
}
