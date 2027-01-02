import { useEffect, useMemo, useRef, useState } from "react";
import "cesium/Build/Cesium/Widgets/CesiumWidget/CesiumWidget.css";
import { mapTool } from "../globeBridge";
import { camHintSeen } from "../hints";
import { useT } from "../i18n";
import { fmtAway } from "../mapDefaults";
import { boundsOf } from "../mapLayers";
import { angleUnitOf, derivedAttitude, fallOffers, fmtDistance, recordingOf, shownObjects, trackKey } from "../mapObjects";
import { countRender } from "../perf";
import { modelFields, useMeshVersion } from "../placeModel";
import { shownPlaces } from "../places";
import { pairOf } from "../relation";
import { goToFinding } from "../quality";
import { loadRunModes } from "../runModes";
import { poleOf, sceneOf } from "../sceneSize";
import { actions, activeTab, useApp, type MapObject, type Plot } from "../store";
import { nearestTown } from "./geoMap";
import { useCameraKeys, useFit, useFlights, useMeeting } from "./globe/camera";
import { useComesDown } from "./globe/comesDown";
import { useLighter } from "./globe/ease";
import { useErrorSurface } from "./globe/errorSurface";
import { useEventMarks } from "./globe/eventMarks";
import { useChangeOfCamera, useFollow } from "./globe/follow";
import { useGround, useGroundLook } from "./globe/ground";
import { curtainByItself, useHeights, useHeightWords } from "./globe/heights";
import { gapLine, gapParts, gapText, useGaps } from "./globe/gap";
import { underSaid } from "./globe/hidden";
import { useTrackLines } from "./globe/lines";
import { MeasureBox, RingTipBox } from "./globe/MapBoxes";
import MapDocks from "./globe/MapDocks";
import MapNotes from "./globe/MapNotes";
import type { Note } from "./globe/notes";
import { MapExtras, MapNow, type ToolsState } from "./globe/MapTools";
import { useMeasured } from "./globe/measure";
import { useModels } from "./globe/models";
import { placeMoment } from "./globe/moment";
import { useNear } from "./globe/near";
import { useOutcomes } from "./globe/outcomes";
import { useOwnPlaying, useOwnTime } from "./globe/ownTime";
import OwnTimeBar from "./globe/OwnTimeBar";
import { usePicture } from "./globe/picture";
import { usePlacesDrawn } from "./globe/places";
import { usePointer } from "./globe/pointer";
import { useRelief } from "./globe/relief";
import { useRunMark } from "./globe/runMark";
import { useScenery } from "./globe/scenery";
import { referenceOf, useKinds, useTrackColors, useTracks } from "./globe/tracks";
import { useVectorArrows } from "./globe/vectors";
import { type ChipAt, type GlobeParts, type GlobeView, type Live, newLive, noParts } from "./globe/view";
import { onlyLight, useGlobeWidget } from "./globe/widget";
import { heightAt, type Readout } from "./globe3dParts";
import HeightProfile from "./HeightProfile";
import MapBar from "./MapBar";
import MapLayers from "./MapLayers";
import MiniMap from "./MiniMap";
import { useSmallPane } from "./useSmallPane";

/* The 3D view: the earth with the app's own terrain (bundled elevation) and map tiles (offline or
   online, as the map plot), the plot's objects as 3D models at the timeline's time - position,
   heading, pitch and roll - with their tracks and names, and a camera that can follow one.
   CesiumJS is loaded only when a 3D plot is shown, and nothing is fetched from the internet: no
   Cesium ion, its workers and data files come with the app (/cesium/).
   Each part of it is a file in globe/ (view.ts: what they share); here they are put together, in the order they draw. */

interface Props { plot: Plot; index: number; onLoading: (b: boolean) => void; emptyText: string; onFailed?: (reason: string) => void }

/** The 3D view, made again in the light mode when Cesium's render fails in the full mode (a shader the graphics
 *  driver cannot compile, a lost context); a failure in the light mode shows the still picture instead (onFailed). */
export default function Globe3D(props: Props) {
  const [gen, setGen] = useState(0);
  return <Globe3DView key={gen} {...props} onRenderFailed={() => { onlyLight(); setGen((g) => g + 1); }} />;
}

/** The plot's objects, and the keys that say what of them changed. */
function useObjects(plot: Plot) {
  // P6: `objects` are the ones drawn (and fitted); `allObjs` every one, for lookups (a borrowed attitude)
  const allObjs: MapObject[] = useMemo(() => plot.objects ?? [], [plot.objects]);
  const objects: MapObject[] = useMemo(() => shownObjects(plot), [plot.objects]);   // eslint-disable-line react-hooks/exhaustive-deps
  const objKey = objects.map((o) => trackKey(o, allObjs)).join("|");
  /* what the models, lines and labels are built from: they are rebuilt only when this changes - not
     for every change of the plot (time of its own, camera, primary object...), which gives a new
     objects array each time and made the models vanish while they loaded again */
  const kindKey = objects.map((o) => `${o.kind}${o.kindSet ? "!" : ""}`).join("|");
  const objLook = objects.map((o) => [o.id, o.kind, o.kindSet ? 1 : 0, o.color, o.name, o.size, o.trail, o.altRef, angleUnitOf(o, allObjs), o.track, derivedAttitude(o, allObjs), o.model ? JSON.stringify(modelFields(o.model)) : ""].join(":")).join("|");
  return { allObjs, objects, objKey, kindKey, objLook };
}

/** P7: the places drawn on this Map (the session's and My places, shown ones) */
function usePlaces(live: Live) {
  useApp((s) => s.ws.places);
  useApp((s) => s.myPlaces);
  const places = shownPlaces();
  const placesKey = JSON.stringify(places.map((p) => [p.id, p.kind, p.lat, p.lon, p.alt, p.top, p.icon, p.color, p.name, p.points, p.model]));
  const meshVer = useMeshVersion();                       // a model's triangles arrived (or failed): draw again
  live.places = places;
  return { places, placesKey, meshVer };
}

/** The modes of the reference's recording: the log's, the run's check's, or its phase signal's; and what of the events is shown. */
function useModes({ plot, objects }: Pick<GlobeView, "plot" | "objects">, refId: string | null | undefined) {
  const logs = useApp((s) => s.logs);
  // WA-7: a recording that is no flight log has its modes from the run's check (chain_answer.py `modes`)
  const refRun = recordingOf(objects.find((x) => x.id === refId)?.lat, useApp.getState().runs) ?? "";
  const chainModes = useApp((s) => (plot.relief ? s.chainOf[refRun]?.res.answer?.modes : undefined));
  // ... and on a map a person made, once its Events are asked for, from its phase signal (runModes.ts)
  const ownModes = useApp((s) => s.runModes[refRun]), refInfo = useApp((s) => s.runs.find((r) => r.id === refRun));
  const askedEvents = plot.showEvents === true || plot.showEvents === "dots";
  const wantModes = askedEvents && !logs[refRun] && !!refInfo, refVersion = refInfo?.version ?? "";
  useEffect(() => { if (wantModes) void loadRunModes(refRun, refVersion); }, [wantModes, refRun, refVersion]);
  const checkModes = chainModes?.length ? chainModes : wantModes && ownModes?.version === refVersion ? ownModes.at : undefined;
  const hasEvents = objects.some((o) => (logs[o.lat.slice(0, o.lat.indexOf("/"))]?.events.length ?? 0) > 0);
  const eventsShown = plot.showEvents === false ? "off" : plot.showEvents === true ? "names" : plot.showEvents === "dots" || hasEvents || !!chainModes?.length ? "dots" : "off";
  const canEvents = hasEvents || !!chainModes?.length || !!refInfo?.signals.some((s) => s.labels);      // (a state with names: its changes)
  return { logs, checkModes, events: canEvents ? eventsShown : null } as const;
}

/** What must be said on the picture itself: a drawn ground, vehicles larger than they are, the town it is near when none is in it; in the order of their worth. */
function useNote({ objects, tracks }: GlobeView, look: ReturnType<typeof useGroundLook>, notToScale: boolean): Note[] {
  const t = useT(), lang = useApp((s) => s.lang), { plain, unnamed, mapPlaces, drawnGround } = look;
  const near = useMemo(() => {
    const tr = plain || !unnamed || !mapPlaces ? undefined : objects.map((o) => tracks[o.id]).find((x) => x?.t.length);
    const i = tr ? tr.t.length >> 1 : 0, got = tr && Number.isFinite(tr.lat[i]) ? nearestTown(mapPlaces!, tr.lat[i], tr.lon[i]) : null;
    return got ? t("nearTown", { town: lang === "he" && got.place.h ? got.place.h : got.place.n, d: fmtAway(got.m, lang) }) : "";
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tracks, unnamed, mapPlaces, lang, plain]);
  const guessed = objects.some((o) => o.altGuess && !o.aim);
  return [{ key: "drawn", text: drawnGround ? t("drawnGround") : "", brief: t("drawnShort"), keep: true }, { key: "guess", text: guessed ? t("hGuessNote") : "" }, { key: "size", text: notToScale ? t("notToScale") : "" }, { key: "near", text: near }].filter((n) => n.text);
}

/** N7: an object made the primary (or the secondary) - shared with the tab's map. */
function pickObject(plot: Plot, objects: MapObject[], setChosen: (c: string[]) => void, id: string, second: boolean) {
  if (!objects.some((o) => o.id === id)) return;
  const cur = pairOf(plot);
  setChosen(second && cur.primary ? [cur.primary, id] : [id]);
  if (second) { if (id !== cur.primary) actions.setObjectPair(plot.id, cur.primary, id); }
  else if (id !== cur.primary) actions.setObjectPair(plot.id, id, id === cur.secondary ? cur.primary : cur.secondary);
}

/** M1: the map's background - one place, top-end */
function Background({ view: { cz, widgetRef, plot, tracks } }: { view: GlobeView }) {
  return (
    <MapLayers plain={plot.ground === "grid"} where={() => {
      const c = widgetRef.current?.camera.positionCartographic;
      if (!cz || !c) return null;
      return { lat: cz.Math.toDegrees(c.latitude), lon: cz.Math.toDegrees(c.longitude), z: Math.log2(4e7 / Math.max(50, c.height)) };
    }} areaOf={(k) => {
      if (k === "tracks") return boundsOf(Object.values(tracks));
      const r = widgetRef.current?.camera.computeViewRectangle();
      if (!cz || !r) return null;
      const d = (v: number) => cz.Math.toDegrees(v);
      return [Math.max(-85, d(r.south)), d(r.west), Math.min(85, d(r.north)), d(r.east)];
    }} />
  );
}

/** What a drag does as the camera is now; keyed by its text: a camera change shows it again (it fades after a few seconds - map.css) */
function CameraHint({ centred, above }: { centred: boolean; above: boolean }) {
  const t = useT(), hint = t(centred ? (above ? "g3HintObjectAbove" : "g3HintObject") : "g3HintFree");
  return <div key={hint} className={`g3-cam-hint${camHintSeen(hint) ? " seen" : ""}`} role="note">{hint}</div>;
}

function Globe3DView({ plot, onLoading, emptyText, onFailed, onRenderFailed }: Props & { onRenderFailed: () => void }) {
  countRender("Globe3D");
  const t = useT(), lang = useApp((s) => s.lang);
  // a recording whose place is not known is on no map: a plain ground, squared in metres (mapGrid.ts)
  const plain = plot.ground === "grid";
  const clean = !!plot.clean;                             // a picture for others: no names, rings, events, distances or boxes
  const [live] = useState(() => newLive(plot.mode === "geo" ? "above" : "angle"));
  // U6: the time under the pointer over a time plot of this tab - a faint point for each object there
  const pointerT = useApp((s) => (s.pointer && activeTab(s.ws).plots.some((p) => p.id === s.pointer!.plotId) ? s.pointer.t : null));
  live.pointerT = pointerT;
  const playMode = useApp((s) => s.playMode), windowSec = useApp((s) => s.windowSec), mapNames = useApp((s) => s.mapPrefs.names);
  useApp((s) => s.mapPrefs.coords);                         // the readout re-renders with it
  useApp((s) => s.mapPrefs.units);
  const hostRef = useRef<HTMLDivElement>(null), creditRef = useRef<HTMLDivElement>(null), rootRef = useRef<HTMLDivElement>(null);
  const widgetRef = useRef<import("cesium").CesiumWidget | null>(null), scene3 = useRef<GlobeParts>(noParts()), updateRef = useRef<() => void>(() => {});
  // the objects chosen by a press on the map (the compared one too, with Shift): only they and the followed one have a ring
  const [chosen, setChosen] = useState<string[]>([]);
  const [readout, setReadout] = useState<Readout | null>(null), [notToScale, setNotToScale] = useState(false);
  /* measuring a distance on the ground: on / off, and the points clicked */
  const [measuring, setMeasuring] = useState(false), [measurePts, setMeasurePts] = useState<import("cesium").Cartesian3[]>([]);
  live.measuring = measuring;
  live.onLarger = setNotToScale;
  // M5: the folded relation chip where the fit put it, out of the track's way (camera.ts); the same place again is no change
  const [chipAt, setChipAt] = useState<ChipAt | null>(null);
  live.onChip = (at) => setChipAt((was) => (JSON.stringify(was) === JSON.stringify(at) ? was : at));
  live.focus = () => rootRef.current?.focus({ preventScroll: true });
  const [above, setAbove] = useState(false), [level, setLevel] = useState(false);      // the camera looks straight down now, or level from the side (MapScale)

  const own = useOwnTime(plot, live), look = useGroundLook(plain);
  const { cz, failed, lightMode } = useGlobeWidget({ hostRef, creditRef, widgetRef, scene3, live, onLoading, onRenderFailed, clicks: { setChosen, setMeasurePts } });
  const { allObjs, objects, objKey, kindKey, objLook } = useObjects(plot), { places, placesKey, meshVer } = usePlaces(live);
  const chainOf = useApp((s) => s.chainOf), falls = useMemo(() => fallOffers(allObjs, chainOf), [allObjs, chainOf]);
  const { tracks, setTracks } = useTracks({ plot, live, objKey, kindKey, failed });
  // INS-L: how large the scene is - the poles and the models follow it (sceneSize.ts)
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const scene = useMemo(() => sceneOf(objects.flatMap((o) => (tracks[o.id] ? [tracks[o.id]] : [])), places), [tracks, objKey, placesKey]);
  const pole = poleOf(scene.size);
  live.scene = scene;
  const view: GlobeView = { cz, widgetRef, scene3, updateRef, live, plot, objects, allObjs, objKey, objLook, tracks, clean, lightMode };
  const { arrived, gridStep } = useGround(view, look, hostRef);
  const { setpoints, kindOf } = useKinds(view), objColors = useTrackColors(view), { refId, refObj, canAlong } = referenceOf(plot, objects);
  useVectorArrows(view);
  useModels(view, { kindOf, setpoints });
  const heights = useHeights(view, refId);
  const gaps = useGaps(view, arrived);
  useTrackLines(view, { colors: objColors, refId, under: heights.under, lost: gaps.lost, clean });
  useScenery(view, { on: arrived && look.drawnGround && !look.landPhoto, east: look.landEast, colors: objColors, placesKey });       // (a real photo has its own houses)
  /* WA-7 / M1: the reference's track in space: the curtain to the ground - by itself where a height is to be read (heights.ts) - and its
     attitude along the way, when asked; each a choice in Tools. A clean picture has neither */
  const curtainAuto = !!refObj && curtainByItself(kindOf(refObj), !!heights.aloft[refObj.id], level ? "side" : above ? "above" : "angle", !!plot.followObject);
  const curtain = !clean && (plot.curtain ?? curtainAuto), along = !clean && !!plot.attitudeTrack;
  useRelief(view, { curtain, along, canAlong, refObj });
  useHeightWords(view, heights, above);
  // what a person chose stays: off is off in every view, on is on
  const toggleCurtain = () => actions.updatePlot(plot.id, { curtain: !curtain });
  const { logs, checkModes, events } = useModes(view, refId);
  const placeOutcomes = useOutcomes(view, { refId }), eventsAt = useEventMarks(view, { logs, modes: checkModes, refId });
  const { place: placeDown, shown: down } = useComesDown(view);
  usePlacesDrawn(view, { placesKey, meshVer, pole, near: scene.near });
  const mark = useRunMark(view), flyTo = useFlights(view);
  const { measured, measureCoarse } = useMeasured(view, { measuring, setMeasuring, measurePts, setMeasurePts });
  const low = underSaid(objects, heights.under, t, lang), apart = clean ? [] : gapLine(gaps.gaps, objects, t, lang);      // (a picture for others has no distances)
  const toGap = ({ g }: (typeof apart)[number]) => {
    const at = g.go, o = objects.find((x) => x.id === g.id), tr = tracks[g.id], i = tr ? Math.max(0, tr.t.findIndex((x) => x >= at)) : 0;
    goToFinding(at, null);
    flyTo({ lat: g.lat, lon: g.lon, alt: o && tr ? heightAt(o, tr, i) : undefined, range: Math.max(150, Math.min(3000, 8 * Math.max(g.d, Math.abs(g.height?.max ?? 0)))), pitch: -50 });
  };
  // the gap first, then where a track does not fit the ground, then what the ground itself is
  const notes: Note[] = [...apart.flatMap((x) => x.parts.map((text, i) => ({ key: `gap ${x.g.id} ${i}`, text, more: i > 0, strong: i === 0, ...(x === apart[0] && !i ? { title: t("gapHint"), go: () => toGap(x) } : x !== apart[0] && !i ? { title: gapParts(x.g, (id) => objects.find((o) => o.id === id)?.name ?? id, t, lang)[0] } : {}) }))),
    ...(low ? [{ key: "low", text: low.text, title: t("underHint", { k: fmtDistance(low.u.doubt, lang) }), go: () => flyTo({ lat: low.u.lat, lon: low.u.lon, alt: low.u.h, range: 1200, pitch: -35 }) }] : []), ...useNote(view, look, notToScale)];
  usePicture(view, [gapText(apart), ...notes.filter((n) => !n.key.startsWith("gap ")).map((n) => n.text)].filter(Boolean).join(" · "));
  const { errPrim, errInfo } = useErrorSurface(view);
  // a track is never cut by the ground it lies on: from above nothing is behind the terrain, and a track with no height of its
  // own is drawn on it (2 m over heights finer than the ground's own triangles: pieces of it went under)
  const onGround = objects.length > 0 && !objects.some((o) => o.alt);
  useEffect(() => {
    const w = widgetRef.current;
    if (cz && w) { w.scene.globe.depthTestAgainstTerrain = !above && !onGround; w.scene.requestRender(); }
  }, [cz, above, onGround]);
  const fitView = useFit(view, placesKey);
  useMeeting(view, { mark, refId, kindOf, fitView });
  const namesOn = !clean && (plot.showNames ?? mapNames !== "hidden");      // this map's Tools, else Settings (P8)
  updateRef.current = () => placeMoment({ ...view, t, chosen, namesOn, level, placeOutcomes, placeDown, errPrim, setReadout, setEast: look.setEast, setWhere: look.setWhere });
  live.redraw = () => updateRef.current();
  useLighter(view);
  live.pick = (id, second) => pickObject(plot, objects, setChosen, id, second);
  const small = useSmallPane(rootRef);
  useChangeOfCamera(live, plot.followObject);
  const pointer = usePointer(view, { hostRef, eventsAt }), { eventTip, ringTip } = pointer;
  const { trackUp, dragged, backToFollow, sitting } = useFollow(view, { hostRef, above });
  // N6: the time moves the scene without a React render (playback re-rendered this 2-3 times a frame)
  useEffect(() => useApp.subscribe((s, p) => { if (s.cursor !== p.cursor || s.tailPreview !== p.tailPreview) updateRef.current(); }), []);
  useEffect(() => { updateRef.current(); }, [cz, tracks, playMode, windowSec, plot.tail, plot.tailGhost, plot.followObject, plot.primaryObject, plot.relatedObjects, objects, lang, own.ownT, pointerT, namesOn, clean, chosen, plot.showRings, level]);
  const { ownExt, toggleOwn } = useOwnPlaying(plot, tracks, own), { detached } = own;
  const measure = (on: boolean) => { setMeasuring(on); setMeasurePts([]); };
  // what lives in this view alone, for Ctrl+K
  useEffect(() => { mapTool.set(plot.id, { ownTime: toggleOwn, measure: () => measure(!measuring), curtain: toggleCurtain }); return () => { mapTool.delete(plot.id); }; });
  // LM-1: Cesium writes its credit link in English ("Data attribution") - in the UI's language, on one line
  useEffect(() => { const a = creditRef.current?.querySelector(".cesium-credit-expand-link"); if (a && a.textContent !== t("mapCreditLink")) a.textContent = t("mapCreditLink"); });
  const { fitFree, zoom3d, onKey } = useCameraKeys(view, { above, level, setChosen, refit: () => { scene3.current.fitted = false; setTracks((x) => ({ ...x })); } });
  const primaryId = pairOf(plot).primary, profiled = objects.find((x) => x.id === primaryId) ?? objects[0], { close, dispOn, dispSrc, dispState, miniTracks, camNow } = useNear(view, { sitting, errInfo });
  // P4: 3D cannot draw here (no WebGL, the context lost): the plot shows the still picture (MapStill)
  useEffect(() => { if (failed) onFailed?.(failed); }, [failed]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (failed) return null;
  const tools: ToolsState = { trackUp, above, level, along, canAlong, curtain, curtainAuto, toggleCurtain, namesOn, showBox: plot.showReadout !== false, dispOn, measuring, measure, dragged, backToFollow, detached, toggleOwn, events, falls };
  return (
    <div ref={rootRef} className={`globe3d${plain && !plot.relief ? " plain" : ""}${detached ? " own-time" : ""}${lightMode ? " light-mode" : ""}`} onDoubleClick={() => { const id = live.dblObj; live.dblObj = null;
        if (id && objects.some((o) => o.id === id)) actions.setMapCamera(plot.id, id); else fitFree(); }} tabIndex={-1} onKeyDown={onKey}
      onPointerDownCapture={(e) => { if (!(e.target as HTMLElement).closest("button, select, input, a")) rootRef.current?.focus({ preventScroll: true }); }}>
      <div ref={hostRef} className={`globe3d-host${arrived ? "" : " arriving"}`} />
      <div ref={creditRef} className="globe3d-credits" />
      {!cz && <div className="plot-empty">{t("globeLoading")}</div>}
      {cz && !objects.length && !places.length && <div className="plot-empty">{emptyText}</div>}
      {/* the camera, the primary object and the related ones, the data box */}
      {cz && objects.length > 0 && (
        <MapBar plot={plot} objects={objects} small={small} className="globe3d-bar" objectHint="g3CamObjectHint" onZoom={zoom3d}
          onFit={() => fitFree()} seen={above ? "above" : level ? "side" : "angle"} onView={fitFree}
          now={<MapNow view={view} s={tools} />} extras={<MapExtras view={view} s={tools} />} />
      )}
      {cz && objects.length > 0 && !measuring && !detached && !clean && <CameraHint centred={!!plot.followObject} above={above} />}
      {measuring && <MeasureBox points={measurePts.length} measured={measured} measureCoarse={measureCoarse} />}
      {detached && ownExt && <OwnTimeBar plot={plot} own={own} ownExt={ownExt} />}
      <MapNotes notes={notes} told={{ text: gapText(apart), of: `${lang} ${apart.map((x) => `${x.g.id} ${x.g.of}`).join(" ")}` }} />
      {eventTip && <div className="ring-tip ev-tip" role="tooltip" style={{ left: eventTip.x + 14, top: eventTip.y + 14 }}><b>{eventTip.text}</b></div>}
      {ringTip && !clean && <RingTipBox ringTip={ringTip} />}
      {close && !clean && miniTracks.length > 0 && <div className="g3-mini"><MiniMap tracks={miniTracks} camera={camNow}
        focus={dispSrc ? { lat: dispSrc.lat, lon: dispSrc.lon, hdg: dispSrc.hdg, color: dispSrc.color } : null}
        onPick={(lat, lon) => flyTo({ lat, lon, range: 1500, pitch: -40 })} /></div>}
      {cz && <Background view={view} />}
      {plot.showProfile && profiled && <HeightProfile key={profiled.id} obj={profiled} plain={plain} />}
      <MapDocks view={view} small={small} chipAt={chipAt} readout={readout} colors={objColors} kindOf={kindOf} arrived={arrived} gridStep={plain ? gridStep : 0} pointer={pointer} dispState={dispState} down={down} places={places.length}
        onAbove={(down, flat) => { setAbove(down); setLevel(flat); }} />
    </div>
  );
}
