import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { actions, posToTail, recordingExtent, TAIL_STEPS, tailToPos, useApp, type MapObject, type Plot } from "../store";
import { useT, type TKey } from "../i18n";
import { pairOf } from "../relation";
import { RelationToggle } from "./RelationPanel";
import MapStory from "./MapStory";

/* M6: a small picture of what each camera does - drawn in the text colour, no hard-coded colours */
function CamIcon({ m }: { m: "free" | "object" }) {
  const d = m === "free" ? "M8 2v12M2 8h12M8 2l-2 2M8 2l2 2M8 14l-2-2M8 14l2-2M2 8l2-2M2 8l2 2M14 8l-2-2M14 8l-2 2"
    : "M8 8m-1.6 0a1.6 1.6 0 1 0 3.2 0a1.6 1.6 0 1 0 -3.2 0M2.5 8a5.5 5.5 0 0 1 11 0M13.5 8l-1.5-1.2M13.5 8l1-1.6";
  return <svg className="cam-ico" viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" strokeWidth="1.4"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={d} /></svg>;
}

/* 1.26: one bar for the map seen in 2D and in 3D (owner, 2026-11-11: "the buttons in 3D and 2D should be the
   same") - the camera (Free · On the object) on the object chosen beside it (the reference by default),
   + / − / fit, the relation box shown or hidden; each view's own extras after them (2D: north / track up,
   back to the object; 3D: a third object, data, events, measure, its own time). The same
   saved fields in both views (followObject, camera), so a switch between 2D and 3D keeps the camera.
   The offline pages (report_assets/relation.js svToolbar) have the same bar.
   RV9 (review §4.6): the camera, + − fit and Story stay on the bar; the rest (profile, relation, each view's
   `extras`) is under one ⋯ - the bar no longer wraps to a second row over the map with the Inspector open.
   `children` stay on the bar: what applies only now (2D: north / track up, back to the object). */
export default function MapBar({ plot, objects, onZoom, onFit, className, objectHint, children, extras, small }: {
  plot: Plot; objects: MapObject[]; onZoom: (dir: 1 | -1) => void; onFit: () => void; className: string; objectHint: TKey;
  children?: ReactNode; extras?: ReactNode;
  /** R48-H2: a small pane (useSmallPane) - one compact row, the words of the buttons in their titles */
  small?: boolean;
}) {
  const t = useT();
  const [more, setMore] = useState(false);
  const moreRef = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    if (!more) return;
    const away = (e: MouseEvent) => { if (!moreRef.current?.contains(e.target as Node)) setMore(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setMore(false); };
    document.addEventListener("mousedown", away);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", away); document.removeEventListener("keydown", esc); };
  }, [more]);
  // the data box sits under the bar, however many rows the bar takes (Hebrew, a narrow plot: three) - it
  // was at a fixed 84 px and covered the bar's last row
  const barRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = barRef.current, host = el?.offsetParent as HTMLElement | null;
    if (!el || !host) return;
    const put = () => host.style.setProperty("--mapbar-bottom", `${el.offsetTop + el.offsetHeight}px`);
    put();
    const ro = new ResizeObserver(put);
    ro.observe(el);
    return () => ro.disconnect();
  }, [objects.length]);
  if (!objects.length) return null;
  const on = plot.followObject && objects.some((o) => o.id === plot.followObject) ? plot.followObject : null;
  const target = on ?? pairOf(plot).primary ?? objects[0].id;
  // two cameras (owner, 2026-11-16): Free, or On the object - turn around it, nearer / further down to it
  const mode = on ? "object" : "free";
  const set = (m: "free" | "object", id = target) => actions.setMapCamera(plot.id, m === "free" ? null : id);
  const cam: ["free" | "object", TKey, TKey][] = [["free", "g3CamFree", "g3CamFreeHint"], ["object", "g3CamObject", objectHint]];
  return (
    <div ref={barRef} className={`map-bar ${className}${small ? " map-bar-small" : ""}`} role="toolbar" aria-label={t("g3Bar")} onMouseDown={(e) => e.stopPropagation()} onDoubleClick={(e) => e.stopPropagation()}>
      <span className="g3-seg" role="radiogroup" aria-label={t("g3Camera")}>
        <span className="g3-seg-label">{t("g3Camera")}</span>
        {cam.map(([m, label, hint]) => (
          <button key={m} role="radio" aria-checked={mode === m} className={`g3-cam-${m}${mode === m ? " on" : ""}`} title={t(hint)} aria-label={t(label)} onClick={() => set(m)}>
            <CamIcon m={m} /><span className="cam-txt">{t(label)}</span></button>
        ))}
      </span>
      {on && <select className="geo-follow" value={target} title={t("objFollow")} aria-label={t("objFollow")}
        onChange={(e) => set("object", e.target.value)}>
        {objects.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
      </select>}
      <span className="map-zoom">
        <button className="geo-zoom-in" onClick={() => onZoom(1)} title={`${t("mapZoomIn")} (+)`} aria-label={t("mapZoomIn")}>+</button>
        <button className="geo-zoom-out" onClick={() => onZoom(-1)} title={`${t("mapZoomOut")} (−)`} aria-label={t("mapZoomOut")}>−</button>
        <button className="geo-fit" onClick={onFit} title={`${t("mapFitAll")} (0)`} aria-label={t("mapFitAll")}>
          <svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true"><path d="M2 6V2h4M10 2h4v4M14 10v4h-4M6 14H2v-4" /></svg></button>
      </span>
      <TailSlider plot={plot} />
      <MapStory plot={plot} objects={objects} />
      {children}
      <span ref={moreRef} className="map-more">
        <button className="g3-toggle map-more-btn" aria-expanded={more} aria-haspopup="true" title={t("mapMore")} aria-label={t("mapMore")}
          onClick={() => setMore(!more)}>
          <svg viewBox="0 0 16 16" width="14" height="14" fill="currentColor" aria-hidden="true"><circle cx="3" cy="8" r="1.4" /><circle cx="8" cy="8" r="1.4" /><circle cx="13" cy="8" r="1.4" /></svg></button>
        {more && (
          <div className="map-more-pop" role="group" aria-label={t("mapMore")}>
            {/* F5: the height profile under the map, of the primary object */}
            <button className={`g3-toggle map-profile${plot.showProfile ? " on" : ""}`} aria-pressed={!!plot.showProfile} title={t("hpToggleHint")}
              onClick={() => actions.updatePlot(plot.id, { showProfile: !plot.showProfile })}>{t("hpToggle")}</button>
            <RelationToggle plot={plot} objects={objects} />
            <TailControl plot={plot} />
            {extras}
          </div>
        )}
      </span>
    </div>
  );
}

/* MT1 (owner, 2026-12-08: "control the length of the drawn track's tail - always only up to where the objects are at
   the time; the question is how far back in time"): the map's / 3D view's own trail - as the timeline's Playback
   (absent, as before), the whole way up to now, or the last N seconds; the rest of the track faint if wanted.
   Saved with the plot (one Undo each). */
export function TailControl({ plot }: { plot: Plot }) {
  const t = useT();
  const mode = plot.tail === undefined || plot.tail === null ? "playback" : plot.tail > 0 ? "last" : plot.tail < 0 ? "none" : "all";
  const [sec, setSec] = useState(plot.tail && plot.tail > 0 ? plot.tail : 30);
  const set = (patch: Partial<Plot>) => actions.updatePlot(plot.id, patch);
  return (
    <span className="map-tail" role="group" aria-label={t("mapTail")} title={t("mapTailHint")}>
      <label><span>{t("mapTail")}</span>
        <select className="map-tail-mode" value={mode} aria-label={t("mapTail")} onChange={(e) => {
          const m = e.target.value;
          set(m === "playback" ? { tail: undefined, tailGhost: undefined } : { tail: m === "all" ? 0 : m === "none" ? -1 : sec });
        }}>
          <option value="playback">{t("mapTailPlayback")}</option>
          <option value="all">{t("mapTailAll")}</option>
          <option value="last">{t("mapTailLast")}</option>
          <option value="none">{t("mapTailNone")}</option>
        </select></label>
      {mode === "last" && <label className="map-tail-sec-wrap">
        <input type="number" className="map-tail-sec" min={0.1} step="any" value={sec} aria-label={t("mapTailSec")}
          onChange={(e) => setSec(+e.target.value)} onBlur={() => { if (sec > 0 && sec !== plot.tail) set({ tail: sec }); }}
          onKeyDown={(e) => { if (e.key === "Enter" && sec > 0) set({ tail: sec }); }} />
        <span>{t("mapTailSec")}</span></label>}
      {mode !== "playback" && <label className="check map-tail-ghost" title={t("mapTailGhostHint")}>
        <input type="checkbox" checked={!!plot.tailGhost} onChange={(e) => set({ tailGhost: e.target.checked || undefined })} />{t("mapTailGhost")}</label>}
    </span>
  );
}

/* N5 (owner, 2026-12-08: "Tacview has a marker you drag for the trail's length - from the start to the object, or only
   the object, no trail"): one slider on the bar - left end no trail, right end the whole way, between the last seconds
   on a log scale (1 s .. the recording's length). Dragging redraws at once (tailPreview, UI only); letting go saves the
   length with the map (one Undo). Its exact value, Playback and the faint rest are under ⋯ ▸ Trail. */
function TailSlider({ plot }: { plot: Plot }) {
  const t = useT();
  const runs = useApp((s) => s.runs);
  const playMode = useApp((s) => s.playMode);
  const windowSec = useApp((s) => s.windowSec);
  const preview = useApp((s) => (s.tailPreview?.plotId === plot.id ? s.tailPreview.tail : null));
  const len = useMemo(() => { const e = recordingExtent(runs); return e ? e[1] - e[0] : 600; }, [runs]);
  const own = plot.tail ?? (playMode === "window" ? windowSec : 0);
  const cur = preview ?? own;
  const secs = (v: number) => `${v < 10 ? v.toFixed(1) : Math.round(v)} s`;
  const label = preview === null && (plot.tail === undefined || plot.tail === null) ? t("mapTailPlaybackShort")
    : cur < 0 ? t("mapTailNone") : cur === 0 ? t("mapTailAllShort") : secs(cur);
  const done = () => {
    const pv = useApp.getState().tailPreview;
    if (pv?.plotId !== plot.id) return;
    useApp.setState({ tailPreview: null });
    if (pv.tail !== plot.tail) actions.updatePlot(plot.id, { tail: pv.tail });
  };
  return (
    <span className="map-tail-slide" title={t("mapTailSlideHint")}>
      <span className="map-tail-word">{t("mapTail")}</span>
      <input type="range" className="map-tail-range" min={0} max={TAIL_STEPS} step={1} value={tailToPos(cur, len)}
        aria-label={t("mapTail")} aria-valuetext={label}
        onChange={(e) => useApp.setState({ tailPreview: { plotId: plot.id, tail: posToTail(+e.target.value, len) } })}
        onPointerUp={done} onKeyUp={done} onBlur={done} />
      <output className="map-tail-out">{label}</output>
    </span>
  );
}
