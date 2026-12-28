/* What the map's bar holds beside the camera: what is on now (each a press to take off), and everything else under Tools */
import { drawFall } from "../../drawFall";
import { toggleComesDown } from "../../fallToGround";
import { useT } from "../../i18n";
import { fallOffers, isFoldedFall } from "../../mapObjects";
import { pairOf } from "../../relation";
import { actions } from "../../store";
import type { GlobeView } from "./view";

export interface ToolsState { trackUp: boolean; above: boolean; level: boolean; along: boolean; canAlong: boolean; curtain: boolean; namesOn: boolean; showBox: boolean; dispOn: boolean;
  measuring: boolean; measure: (on: boolean) => void; dragged: boolean; backToFollow: () => void; detached: boolean; toggleOwn: () => void;
  /** null: nothing happened that could be shown */ events: "off" | "dots" | "names" | null; falls: ReturnType<typeof fallOffers> }

export function MapNow({ view: { plot, clean }, s }: { view: GlobeView; s: ToolsState }) {
  const t = useT(), { trackUp, above, level, along, canAlong, curtain, measuring, dragged } = s, centred = !!plot.followObject;
  return <>
      {(trackUp || centred || above) && <button className={`g3-toggle geo-up${trackUp ? " on" : ""}`} aria-pressed={trackUp} title={t(trackUp ? "mapTrackUpOnHint" : "mapTrackUpHint")}
        aria-label={t("mapTrackUp")} onClick={() => actions.updatePlot(plot.id, { mapUp: trackUp ? undefined : "track" })}>↑<span className="cam-txt"> {t("mapTrackUp")}</span></button>}
      {clean && <button className="g3-toggle map-clean on" aria-pressed title={t("mapCleanOffHint")} onClick={() => actions.updatePlot(plot.id, { clean: undefined })}>{t("mapClean")} ×</button>}
      {along && canAlong && <button className="g3-toggle map-along on" aria-pressed title={t("mapAlongHint")} onClick={() => actions.updatePlot(plot.id, { attitudeTrack: undefined })}>{t("mapAlong")} ×</button>}
      {curtain && !level && <button className="g3-toggle map-curtain on" aria-pressed title={t("mapCurtainHint")} onClick={() => actions.updatePlot(plot.id, { curtain: undefined })}>{t("mapCurtain")} ×</button>}
    {plot.comesDown && !clean && <button className="g3-toggle map-down on" aria-pressed title={t("downHint")} onClick={() => actions.updatePlot(plot.id, { comesDown: undefined })}>{t("downTitle")} ×</button>}
    {measuring && <button className="g3-toggle map-measure on" aria-pressed title={t("g3MeasureHint")} onClick={() => s.measure(false)}>{t("g3Measure")} ×</button>}
    {dragged && centred && <button className="g3-toggle geo-back" onClick={s.backToFollow}>{t("mapBackToFollow")}</button>}
  </>;
}

/** a third object: a second dashed line from the reference (the compared one is chosen in the picker) */
function ThirdObject({ plot, objects }: Pick<GlobeView, "plot" | "objects">) {
  const t = useT(), { primary, secondary: sec } = pairOf(plot), primaryId = primary ?? "";
  return (
    <label title={t("g3ThirdHint")}><span>{t("g3Third")}</span>
      <select value={(plot.relatedObjects ?? [])[1] ?? ""} aria-label={t("g3Third")}
        onChange={(e) => actions.updatePlot(plot.id, { relatedObjects: [sec, e.target.value].filter((x, n, a): x is string => !!x && x !== primaryId && a.indexOf(x) === n) })}>
        <option value="">—</option>
        {objects.filter((o) => o.id !== primaryId && o.id !== sec).map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
      </select></label>
  );
}

export function MapExtras({ view, s }: { view: GlobeView; s: ToolsState }) {
  const t = useT(), { plot, objects, clean, live, scene3 } = view, { level, along, canAlong, curtain, namesOn, showBox, dispOn, measuring, detached, falls } = s;
  return <>
    {!clean && <button className="g3-toggle map-clean" aria-pressed={false} title={t("mapCleanHint")} onClick={() => actions.updatePlot(plot.id, { clean: true })}>{t("mapClean")}</button>}
    <button className={`g3-toggle map-names${namesOn ? " on" : ""}`} aria-pressed={namesOn} disabled={clean} title={t("mapNamesHint")} onClick={() => actions.updatePlot(plot.id, { showNames: !namesOn })}>{t("mapNames")}</button>
    <button className={`g3-toggle map-rings${!clean && plot.showRings !== false ? " on" : ""}`} aria-pressed={!clean && plot.showRings !== false} disabled={clean} title={t("mapRingsHint")}
      onClick={() => actions.updatePlot(plot.id, { showRings: plot.showRings === false ? undefined : false })}>{t("mapRings")}</button>
    <button className={`g3-toggle map-along${along && canAlong ? " on" : ""}`} aria-pressed={along && canAlong} disabled={clean || !canAlong} title={t(canAlong ? "mapAlongHint" : "mapAlongNone")} onClick={() => actions.updatePlot(plot.id, { attitudeTrack: along ? undefined : true })}>{t("mapAlong")}</button>
    <button className={`g3-toggle map-curtain${curtain ? " on" : ""}`} aria-pressed={curtain} disabled={clean} title={t("mapCurtainHint")} onClick={() => actions.updatePlot(plot.id, { curtain: !curtain === level ? undefined : !curtain })}>{t("mapCurtain")}</button>
    {([...live.moving].some(([id, mv]) => { const m = scene3.current.models.get(id), has = m && live.ownModels.get(m); return !has || mv.parts.some((q) => has.includes(q.node)); }) || plot.partsStill) && <button className={`g3-toggle map-parts${plot.partsStill ? "" : " on"}`} aria-pressed={!plot.partsStill} title={t("mapPartsHint")}
      onClick={() => actions.updatePlot(plot.id, { partsStill: plot.partsStill ? undefined : true })}>{t("mapParts")}</button>}
    {objects.filter((o) => !o.aim).length > 2 && <ThirdObject plot={plot} objects={objects} />}
    <button className={`g3-toggle${showBox ? " on" : ""}`} aria-pressed={showBox} title={t("g3DataHint")} onClick={() => actions.updatePlot(plot.id, { showReadout: !showBox })}>{t("g3Data")}</button>
    {/* P9: the flight display of the object the camera is on */}
    {!!plot.followObject && <button className={`g3-toggle g3-display${dispOn ? " on" : ""}`} aria-pressed={dispOn} title={t("g3DisplayHint")}
      onClick={() => actions.updatePlot(plot.id, { display: !dispOn })}>{t("g3Display")}</button>}
    {s.events && <label title={t("g3EventsHint")}><span>{t("g3Events")}</span>
      <select className="g3-events" value={clean ? "off" : s.events} disabled={clean} aria-label={t("g3Events")}
        onChange={(e) => actions.updatePlot(plot.id, { showEvents: e.target.value === "names" ? true : e.target.value === "dots" ? "dots" : false })}>
        <option value="off">{t("g3EventsOff")}</option><option value="dots">{t("g3EventsDots")}</option><option value="names">{t("g3EventsNames")}</option>
      </select></label>}
    <button className={`g3-toggle${measuring ? " on" : ""}`} aria-pressed={measuring} title={t("g3MeasureHint")} onClick={() => s.measure(!measuring)}>{t("g3Measure")}</button>
    <button className={`g3-toggle map-owntime${detached ? " on" : ""}`} aria-pressed={detached} title={t(detached ? "g3TimeSharedHint" : "g3TimeOwnHint")} onClick={s.toggleOwn}>{t("g3TimeOwn")}</button>
    <button className={`g3-toggle map-down${plot.comesDown ? " on" : ""}`} aria-pressed={!!plot.comesDown} disabled={clean} title={t("downHint")} onClick={() => toggleComesDown(plot.id)}>{t("downTitle")}</button>
    {/* the fall a check worked out waits here, off the map's row of objects, until it is asked for */}
    {(plot.objects ?? []).filter(isFoldedFall).map((o) => <button key={o.id} className="g3-toggle map-fall" aria-pressed={false} title={t("fallTip")} onClick={() => actions.toggleObjectHidden(plot.id, o.id, false)}>{t("mapFall", { name: o.name })}</button>)}
    {falls.map((x) => <button key={x.o.id} className="g3-toggle map-fall" aria-pressed={false} title={t("fallTip")} onClick={() => { void drawFall(plot.id, x); }}>{t("mapFall", { name: t("fallName", { name: x.o.name }) })}</button>)}
  </>;
}
