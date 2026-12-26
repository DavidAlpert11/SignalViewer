import { useEffect, useRef, useState, type ReactNode } from "react";
import { actions, type MapObject, type Plot } from "../store";
import { useT, type TKey } from "../i18n";
import { pairOf } from "../relation";
import { RelationToggle } from "./RelationPanel";
import MapStory from "./MapStory";

/* M6: a small picture of what each camera does - drawn in the text colour, no hard-coded colours */
function CamIcon({ m }: { m: "free" | "object" | "above" | "side" }) {
  const d = m === "free" ? "M8 2v12M2 8h12M8 2l-2 2M8 2l2 2M8 14l-2-2M8 14l2-2M2 8l2-2M2 8l2 2M14 8l-2-2M14 8l-2 2"
    : m === "above" ? "M8 2v6.5M8 8.5l-2.4-2.4M8 8.5l2.4-2.4M2.5 11h11v3h-11z"
    : m === "side" ? "M2 13.5h12M3 9.5c3-6 6-4.5 10-3M3 9.5v4M6 6.2v7.3M9.5 5.6v7.9M13 6.5v7"
    : "M8 8m-1.6 0a1.6 1.6 0 1 0 3.2 0a1.6 1.6 0 1 0 -3.2 0M2.5 8a5.5 5.5 0 0 1 11 0M13.5 8l-1.5-1.2M13.5 8l1-1.6";
  return <svg className="cam-ico" viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" strokeWidth="1.4"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={d} /></svg>;
}

/* 1.26: the map's bar - the camera (Free · From above · From the side · On the object) on the object chosen beside it (the reference by
   default), + / − / fit, the relation box shown or hidden; then the view's `extras` (a third object, data, events,
   measure, its own time). From above and from the side are where the camera is, not a saved choice: turning the view leaves it.
   The offline pages (report_assets/relation.js svToolbar) have the same bar.
   RV9 (review §4.6): the camera, + − fit and Story stay on the bar; the rest (profile, relation, the
   `extras`) is under one ⋯ - the bar no longer wraps to a second row over the map with the Inspector open. */
const TINY_W = 480;

export default function MapBar({ plot, objects, onZoom, onFit, className, objectHint, extras, now, small, seen, onView }: {
  plot: Plot; objects: MapObject[]; onZoom: (dir: 1 | -1) => void; onFit: () => void; className: string; objectHint: TKey;
  extras?: ReactNode;
  /** what applies only now, on the bar itself (Track up, Back to following) */
  now?: ReactNode;
  /** how the camera looks now; `onView`: the whole track seen so */
  seen: "angle" | "above" | "side"; onView: (v: "angle" | "above" | "side") => void;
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
  // REV-S4 (a): a map under 480 px wide (a 2x2 layout on a laptop) is mostly its own controls - the bar folds into its
  // one "⋯" button, everything in it one click away
  const [tiny, setTiny] = useState(false);
  useEffect(() => {
    const host = barRef.current?.offsetParent as HTMLElement | null;
    if (!host) return;
    const put = () => setTiny(host.clientWidth < TINY_W);
    put();
    const ro = new ResizeObserver(put);
    ro.observe(host);
    return () => ro.disconnect();
  }, [objects.length]);
  if (!objects.length) return null;
  const on = plot.followObject && objects.some((o) => o.id === plot.followObject) ? plot.followObject : null;
  const target = on ?? pairOf(plot).primary ?? objects[0].id;
  // the cameras (owner, 2026-11-16): Free, or On the object - turn around it, nearer / further down to it; and From above
  // (2026-12-24: "every 3D map can be seen from above")
  type Cam = "free" | "above" | "side" | "object";
  const mode: Cam = on ? "object" : seen === "angle" ? "free" : seen;
  const set = (m: Cam, id = target) => { if (m === "object") actions.setMapCamera(plot.id, id); else if (m !== "free") onView(m); else if (seen !== "angle") onView("angle"); else actions.setMapCamera(plot.id, null); };
  const cam: [Cam, TKey, TKey][] = [["free", "g3CamFree", "g3CamFreeHint"], ["above", "g3CamAbove", "g3CamAboveHint"], ["side", "g3CamSide", "g3CamSideHint"], ["object", "g3CamObject", objectHint]];
  const main = <>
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
      <MapStory plot={plot} objects={objects} />
      {now}
  </>;
  return (
    <div ref={barRef} className={`map-bar ${className}${small ? " map-bar-small" : ""}${tiny ? " map-bar-tiny" : ""}`} role="toolbar" aria-label={t("g3Bar")} onMouseDown={(e) => e.stopPropagation()} onDoubleClick={(e) => e.stopPropagation()}>
      {!tiny && main}
      <span ref={moreRef} className="map-more">
        <button className="g3-toggle map-more-btn" aria-expanded={more} aria-haspopup="true" title={t("mapMore")} aria-label={t("mapMore")}
          onClick={() => setMore(!more)}>
          {/* LM-1: not a second "⋯" beside the plot's own - sliders, and the word where there is room */}
          <svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" aria-hidden="true">
            <path d="M2 4.5h5M11 4.5h3M2 11.5h3M9 11.5h5" /><circle cx="9" cy="4.5" r="1.8" /><circle cx="7" cy="11.5" r="1.8" /></svg>
          <span className="story-txt"> {t("mapTools")}</span></button>
        {more && (
          <div className={`map-more-pop${tiny ? " map-more-all" : ""}`} role="group" aria-label={t("mapMore")}>
            {tiny && main}
            {/* F5: the height profile under the map, of the primary object */}
            <button className={`g3-toggle map-profile${plot.showProfile ? " on" : ""}`} aria-pressed={!!plot.showProfile} title={t("hpToggleHint")}
              onClick={() => actions.updatePlot(plot.id, { showProfile: !plot.showProfile })}>{t("hpToggle")}</button>
            <RelationToggle plot={plot} objects={objects} />
            {extras}
          </div>
        )}
      </span>
    </div>
  );
}

