import { useEffect, useState } from "react";
import { actions, pickPath, PLACE_ICONS, useApp, type Place, type PlaceIcon } from "../store";
import { useT, type TKey } from "../i18n";
import { api } from "../api";
import { allPlaces, parsePlace, placeIconSvg, PLACE_COLOR } from "../places";
import { mapFly } from "../globeBridge";
import { useEscape } from "./Overlays";
import { atMetres, metresFrom, MODEL_EXTS, modelFields, modelFileName, modelRange, originOnMap } from "../placeModel";

/* P7: a new place (from a right-click on the Map - its position filled in -, from *Add a place…* typed, from
   *Mark this spot*) or an existing one: name, icon, colour, position (decimal degrees or
   degrees-minutes-seconds, the backend's one parser), height (empty: the ground there), note, and which list
   keeps it. */
export default function PlaceDialog() {
  const t = useT();
  const req = useApp((s) => s.placeEdit)!;
  const editing = !!req.id;
  const close = () => useApp.setState({ placeEdit: null });
  useEscape(close, true);
  const p0 = req.place;
  const fmt = (v?: number) => (v === undefined || v === null || !Number.isFinite(v) ? "" : String(Math.round(v * 1e7) / 1e7));
  const [name, setName] = useState(p0.name ?? t("plDefaultName", { n: allPlaces().length + 1 }));
  const [icon, setIcon] = useState<PlaceIcon>(p0.icon ?? "pin");
  const [color, setColor] = useState(p0.color ?? PLACE_COLOR);
  const [pos, setPos] = useState(p0.lat !== undefined && p0.lon !== undefined ? `${fmt(p0.lat)}, ${fmt(p0.lon)}` : "");
  const [alt, setAlt] = useState(fmt(p0.alt));
  const [top, setTop] = useState(fmt(p0.top));
  // a 3D model (OBJ / STL) standing at the point: its file, heading, scale and up axis
  const [modelFile, setModelFile] = useState(p0.model?.file ?? "");
  const mf = modelFields({ file: modelFile, ...p0.model });
  const [heading, setHeading] = useState(String(mf.heading));
  const [scale, setScale] = useState(String(mf.scale));
  const [up, setUp] = useState<"z" | "y">(mf.up);
  // a structure to keep away from: judged as a site file's model. One that comes from a site file is judged by that file
  const fromFile = !!req.id?.startsWith("site-");
  const [solid, setSolid] = useState(!!p0.model?.site);
  const [keep, setKeep] = useState(p0.model?.clearance ? String(p0.model.clearance) : "");
  const [note, setNote] = useState(p0.note ?? "");
  const [where, setWhere] = useState<"session" | "mine">(req.where ?? "session");
  const [at, setAt] = useState<{ lat: number; lon: number } | null>(p0.lat !== undefined && p0.lon !== undefined ? { lat: p0.lat, lon: p0.lon } : null);
  const point = (p0.kind ?? "point") === "point";
  const area = p0.kind === "area";
  const hasModel = point && !!modelFile;
  // INS-L: how large the file comes out at this scale - a file in millimetres is seen at once; a file that cannot be read is said here
  const [file1, setFile1] = useState<{ size: number[] } | { error: string } | null>(null);
  useEffect(() => {
    if (!hasModel) return;
    let live = true;
    api.mesh({ file: modelFile, heading: 0, scale: 1, up }, 0, 0, 0).then((m) => { if (live) setFile1({ size: m.bounds.max.map((v, k) => v - m.bounds.min[k]) }); },
      (e: unknown) => { if (live) setFile1({ error: String((e as Error).message ?? e) }); });
    return () => { live = false; };
  }, [hasModel, modelFile, up]);
  const byScale = Number(scale) > 0 ? Number(scale) : 1;
  // in a map of local metres: the place in the same metres, from the same origin
  const [origin] = useState(() => (point ? originOnMap(req.plotId ?? undefined) : null));
  const cm = (v: number) => String(Math.round(v * 100) / 100 + 0);
  const metres = (): string[] => {
    const [e, n] = at && origin ? metresFrom(origin.at, at.lat, at.lon) : [NaN, NaN], h = alt.trim() === "" ? NaN : Number(alt) - (origin?.at[2] ?? 0);
    return [e, n, h].map((v) => (Number.isFinite(v) ? cm(v) : ""));
  };
  const [typed, setTyped] = useState<string[] | null>(null);          // east, north, up while they are typed; else from the position
  const setMetres = (k: number, v: string) => {
    const next = (typed ?? metres()).map((x, i) => (i === k ? v : x)), [e, n, h] = next.map((x) => (x.trim() === "" ? NaN : Number(x)));
    setTyped(next);
    if (!origin) return;
    if (k === 2) setAlt(Number.isFinite(h) ? cm(origin.at[2] + h) : "");
    else if (Number.isFinite(e) && Number.isFinite(n)) { const q = atMetres(origin.at, e, n); setAt(q); setPos(`${fmt(q.lat)}, ${fmt(q.lon)}`); }
  };
  const chooseFile = async () => {
    const path = await pickPath({ mode: "open", title: t("plModelPick"), exts: MODEL_EXTS });
    if (path) setModelFile(path);
  };
  // the position as typed, read by the backend's parser (a short pause after typing)
  useEffect(() => {
    if (!point) return;
    const h = window.setTimeout(() => { void parsePlace(pos).then(setAt); }, 200);
    return () => window.clearTimeout(h);
  }, [pos, point]);
  const save = async () => {
    if (!at) return;
    let height: number | undefined = alt.trim() === "" ? undefined : Number(alt);
    if (height !== undefined && !Number.isFinite(height)) height = undefined;
    if (height === undefined && point) {
      try { height = (await api.groundAt(at.lat, at.lon)).ground ?? undefined; } catch { /* no elevation here: on the sea */ }
    }
    const topH = area && top.trim() !== "" && Number.isFinite(Number(top)) ? Number(top) : undefined;    // IN2: a body
    const num = (v: string, d: number) => (v.trim() !== "" && Number.isFinite(Number(v)) ? Number(v) : d);
    const sc = num(scale, 1);
    const model = hasModel ? { file: modelFile, heading: num(heading, 0), scale: sc > 0 ? sc : 1, up,
      ...(solid ? { site: true, ...(Number(keep) > 0 ? { clearance: Number(keep) } : {}) } : {}) } : undefined;
    const body: Partial<Place> = { model,
       name: name.trim() || t("plDefaultName", { n: allPlaces().length + 1 }), lat: at.lat, lon: at.lon, alt: height, top: topH,
      ...(point ? { icon } : {}), color, note: note.trim() || undefined };
    if (editing) {
      actions.updatePlace(req.id!, body);
      const mine = useApp.getState().myPlaces.some((x) => x.id === req.id);
      if ((where === "mine") !== mine) actions.movePlace(req.id!, where);
    } else {
      actions.addPlace({ kind: p0.kind ?? "point", ...p0, ...body } as Place, where);
      if (req.plotId) useApp.setState({ placesPanel: req.plotId });     // the list shows where it went
      if (req.plotId && !p0.lat) mapFly.get(req.plotId)?.({ lat: at.lat, lon: at.lon, alt: height });   // typed: go there
    }
    if (model && req.plotId && (!editing || JSON.stringify(modelFields(model)) !== JSON.stringify(p0.model && modelFields(p0.model)))) {
      // a model is looked at where it was put (a file that cannot be read was said by the dialog and by the map)
      try { mapFly.get(req.plotId)?.({ lat: at.lat, lon: at.lon, alt: height, range: modelRange(await api.mesh(model, at.lat, at.lon, height)) }); } catch { /* said */ }
    }
    close();
  };
  return (
    <div className="scrim" onMouseDown={close}>
      <div className="dialog place-dialog" role="dialog" aria-modal="true" aria-label={t(editing ? "plDialogEdit" : "plDialogNew")} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t(editing ? "plDialogEdit" : "plDialogNew")}</h2></div>
        <div className="dialog-body place-form">
          <label><span>{t("plName")}</span><input className="place-name" value={name} autoFocus onChange={(e) => setName(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter" && at) void save(); }} /></label>
          {point && (
            <div className="place-icons" role="radiogroup" aria-label={t("plIcon")}>
              {PLACE_ICONS.map((k) => (
                <button key={k} role="radio" aria-checked={icon === k} className={`place-icon${icon === k ? " on" : ""}`} title={t(`plIcon_${k}` as TKey)}
                  aria-label={t(`plIcon_${k}` as TKey)} onClick={() => setIcon(k)}><img src={placeIconSvg(k, color, 22)} alt="" width={22} height={22} /></button>
              ))}
              <label className="place-color" title={t("plColor")}><input type="color" value={color} aria-label={t("plColor")} onChange={(e) => setColor(e.target.value)} /></label>
            </div>
          )}
          {hasModel && <>
            <label><span>{t("plModelFile")}</span>
              <div className="place-model-file"><bdi dir="ltr" className="place-model-name" title={modelFile}>{modelFileName(modelFile)}</bdi>
                <button type="button" className="btn sm place-model-choose" onClick={() => void chooseFile()}>{t("plModelChoose")}</button></div></label>
            <label><span>{t("plHeading")}</span>
              <input className="place-heading" dir="ltr" inputMode="decimal" value={heading} title={t("plHeadingHint")} onChange={(e) => setHeading(e.target.value)} /></label>
            <label><span>{t("plScale")}</span>
              <input className="place-scale" dir="ltr" inputMode="decimal" value={scale} title={t("plScaleHint")} onChange={(e) => setScale(e.target.value)} /></label>
            <p className="hint">{t("plScaleHint")}</p>
            {file1 && ("error" in file1 ? <p className="hint warn place-model-bad" role="alert">{file1.error}</p>
              : <p className="hint place-model-size">{t("plModelSize", { size: `\u2066${file1.size.map((v) => Number((v * byScale).toPrecision(3)).toLocaleString("en")).join(" × ")}\u2069` })}</p>)}
            <div className="seg place-up" role="radiogroup" aria-label={t("plUp")} title={t("plUpHint")}>
              <span className="seg-label">{t("plUp")}</span>
              {(["z", "y"] as const).map((k) => <button key={k} role="radio" aria-checked={up === k} className={up === k ? "on" : ""} onClick={() => setUp(k)}>{k.toUpperCase()}</button>)}
            </div>
          </>}
          {point && <label><span>{t(hasModel ? "plModelOrigin" : "plPosition")}</span>
            <input className="place-pos" dir="ltr" value={pos} placeholder="32.687, 35.39" title={t("plPositionHint")} aria-invalid={!!pos && !at}
              onChange={(e) => { setPos(e.target.value); setAt(null); setTyped(null); }} /></label>}
          {origin && <div className="place-metres" title={t("plMetresHint", { via: origin.via })}>
            <span>{t("plMetres")}</span>
            {(["plEast", "plNorth", "plUpM"] as const).map((k, i) => (
              <label key={k}><span>{t(k)}</span><input className={`place-m${i}`} dir="ltr" inputMode="decimal" value={(typed ?? metres())[i]} onChange={(e) => setMetres(i, e.target.value)} /></label>))}
          </div>}
          {hasModel && <p className="hint">{t("plModelOriginHint")}</p>}
          {point && pos && !at && <p className="hint warn" role="alert">{t("plPositionBad")}</p>}
          {point && !pos.trim() && <p className="hint place-need">{t("plPositionNeed")}</p>}
          {point && <label><span>{t(hasModel ? "plModelAlt" : "plAlt")}</span>
            <input className="place-alt" dir="ltr" inputMode="decimal" value={alt} placeholder={t("plAltHint")} onChange={(e) => { setAlt(e.target.value); setTyped(null); }} /></label>}
          {hasModel && <>
            <label className="check place-solid" title={t(fromFile ? "plSolidFile" : "plSolidHint")}>
              <input type="checkbox" checked={solid} disabled={fromFile} onChange={(e) => setSolid(e.target.checked)} /><span>{t("plSolid")}</span></label>
            {solid && <label><span>{t("plKeep")}</span>
              <input className="place-keep" dir="ltr" inputMode="decimal" value={keep} disabled={fromFile} placeholder="3" onChange={(e) => setKeep(e.target.value)} /></label>}
            <p className="hint">{t(fromFile ? "plSolidFile" : "plSolidHint")}</p>
          </>}
          {area && <label><span>{t("plBase")}</span>
            <input className="place-base" dir="ltr" inputMode="decimal" value={alt} placeholder={t("plBaseHint")} onChange={(e) => setAlt(e.target.value)} /></label>}
          {area && <label><span>{t("plTop")}</span>
            <input className="place-top" dir="ltr" inputMode="decimal" value={top} placeholder={t("plTopHint")} title={t("plBodyHint")} onChange={(e) => setTop(e.target.value)} /></label>}
          {area && <p className="hint">{t("plBodyHint")}</p>}
          <label><span>{t("plNote")}</span><input value={note} onChange={(e) => setNote(e.target.value)} /></label>
          <div className="seg place-where" role="radiogroup" aria-label={t("plWhere")}>
            <span className="seg-label">{t("plWhere")}</span>
            <button role="radio" aria-checked={where === "session"} className={where === "session" ? "on" : ""} title={t("plSessionHint")} onClick={() => setWhere("session")}>{t("plSession")}</button>
            <button role="radio" aria-checked={where === "mine"} className={where === "mine" ? "on" : ""} title={t("plMineHint")} onClick={() => setWhere("mine")}>{t("plMine")}</button>
          </div>
        </div>
        <div className="dialog-foot">
          {editing && <button className="btn danger" onClick={() => { actions.removePlace(req.id!); close(); }}>{t("plDelete")}</button>}
          <span className="spacer" />
          <button className="btn" onClick={close}>{t("cancel")}</button>
          <button className="btn primary place-save" disabled={!at} onClick={() => void save()}>{t("plSave")}</button>
        </div>
      </div>
    </div>
  );
}
