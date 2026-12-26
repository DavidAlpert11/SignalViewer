import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useApp } from "../store";
import { useT, type TKey } from "../i18n";
import { effectiveBase, isOnlineBase, isPhotoBase, type GeoBase, isOwnBase, tileSrc } from "../mapBase";
import { removeMyMap, tileAt, useLayerDown, useMyMaps } from "../mapLayers";
import { softwareWebGL } from "./globe3dParts";
import KeepAreaDialog, { type AreaOf } from "./KeepAreaDialog";
import MyMapDialog from "./MyMapDialog";

/* M1: the map's background, chosen in one place - a button in the map's top-end corner (2D and 3D) opening a
   picker: a thumbnail of each layer at the place on screen (the offline map drawn here; an online layer only from
   what is on the disk - opening the picker downloads nothing), ☁ on the online ones, the reason when "Never use
   the network" is on, the Borders switch, My maps (M4) and Keep this area offline… (M3). The choice is the app's
   (remembered, and kept with a session, as before). */

/** One choice first - Landscape (a photo this computer has, else the landscape) or Map (the drawing) - then every other background. */
const KINDS: GeoBase[] = ["land", "auto"], MORE: GeoBase[] = ["osm", "esri", "light", "dark", "satellite", "satroads", "topo"];

export default function MapLayers({ where, areaOf, plain = false }: {
  /** the recording has no place on the earth: there is no ground to choose, and the picker says why */
  plain?: boolean;
  /** the place on screen and its zoom (for the thumbnails); null when unknown */
  where: () => { lat: number; lon: number; z: number } | null;
  areaOf: AreaOf;
}) {
  const t = useT();
  const chosen = useApp((s) => s.geoBase);
  const netOff = useApp((s) => s.offlineOnly || s.offlineForced);
  const forced = useApp((s) => s.offlineForced);
  const dark = useApp((s) => s.theme) === "dark";
  const borders = useApp((s) => s.geoBorders), photoOn = useApp((s) => s.geoPhoto), landLines = useApp((s) => s.geoLandLines);
  const mine = useMyMaps();
  const [open, setOpen] = useState(false);
  const [dialog, setDialog] = useState<"keep" | "add" | null>(null);
  const rootRef = useRef<HTMLDivElement>(null);
  const popRef = useRef<HTMLDivElement>(null);
  const [at, setAt] = useState<React.CSSProperties>({});
  const shown = effectiveBase(chosen, netOff);
  const sel = chosen === "offline" ? "auto" : chosen;
  const noLink = useLayerDown(shown, !isOwnBase(shown));      // the offline map stands in for an unreachable layer

  useEffect(() => {
    if (!open) return;
    const away = (e: MouseEvent) => { if (!rootRef.current?.contains(e.target as Node) && !popRef.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") { e.stopPropagation(); setOpen(false); } };
    const moved = () => setOpen(false);                          // (its place is the button's: a resized window closes it)
    document.addEventListener("mousedown", away);
    document.addEventListener("keydown", esc, true);
    window.addEventListener("resize", moved);
    return () => { document.removeEventListener("mousedown", away); document.removeEventListener("keydown", esc, true); window.removeEventListener("resize", moved); };
  }, [open]);
  // LM-1: the picker is sized by the WINDOW, not by the plot (in a 2x2 pane it showed 3 of 8 backgrounds): drawn on the
  // page under its button, as tall as the window allows - moved up when the button is low on the screen
  const toggle = () => {
    const r = rootRef.current?.querySelector(".map-layers-btn")?.getBoundingClientRect();
    if (!open && r) {
      const W = window.innerWidth, H = window.innerHeight;
      const maxH = Math.min(620, H - 16);
      const top = Math.max(8, Math.min(r.bottom + 6, H - 8 - Math.min(maxH, 520)));
      const rtl = document.documentElement.dir === "rtl";
      setAt({ position: "fixed", top, maxHeight: Math.min(maxH, H - top - 8),
        ...(rtl ? { left: Math.max(8, Math.min(r.left, W - 8 - 420)) } : { right: Math.max(8, Math.min(W - r.right, W - 8 - 420)) }) });
    }
    setOpen(!open);
  };

  const here = open ? where() : null;
  const [z, x, y] = here ? tileAt(here.lat, here.lon, Math.max(2, Math.min(13, Math.round(here.z) - 1))) : [2, 2, 1];
  const thumb = (b: string) => b === "auto" ? `/api/tiles/${dark ? "offline_topo_dark" : "offline_topo"}/${z}/${x}/${y}`
    : b === "land" ? `/api/tiles/${tileSrc(b, dark)}/${z}/${x}/${y}` : `/api/tiles/${encodeURIComponent(b)}/${z}/${x}/${y}?cached=1`;
  // (the store's own type of geoBase is narrower until L3 widens it to GeoBase - TASKS.md, a request from L4)
  type StoreBase = ReturnType<typeof useApp.getState>["geoBase"];
  const choose = (b: GeoBase) => { useApp.setState({ geoBase: b as StoreBase }); };

  const own = isOwnBase(shown) || !isOnlineBase(shown);
  const card = (b: GeoBase, label: string, extra?: { title?: string; problem?: string; remove?: () => void }) => {
    const online = isOnlineBase(b);
    const off = plain || (online && netOff) || !!extra?.problem;
    return (
      <div key={b} className={`ml-card${sel === b ? " on" : ""}${off ? " off" : ""}`} data-base={b}>
        <button className="ml-pick" role="radio" aria-checked={sel === b} disabled={off}
          title={plain ? t("mlNoPlace") : extra?.problem || (online && netOff ? t("geoLayerHintOff") : extra?.title ?? label)} onClick={() => choose(b === "auto" ? "offline" : b)}>
          <span className="ml-thumb">{!plain && <img src={thumb(b)} alt="" loading="lazy" onError={(e) => { (e.target as HTMLImageElement).style.visibility = "hidden"; }} />}</span>
          <span className="ml-name">{online && <span className="ml-cloud" aria-label={t("mlOnline")}>☁ </span>}{label}</span>
        </button>
        {extra?.remove && <button className="iconbtn sm ml-remove" aria-label={t("mlRemove")} title={t("mlRemove")} onClick={extra.remove}>×</button>}
      </div>
    );
  };

  return (
    <div ref={rootRef} className="map-layers" onMouseDown={(e) => e.stopPropagation()} onDoubleClick={(e) => e.stopPropagation()}>
      <button className={`map-layers-btn${open ? " on" : ""}`} aria-expanded={open} aria-haspopup="dialog" title={t("mlTitle")}
        onClick={toggle}>
        <svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
          <path d="M8 2 1.5 5.5 8 9l6.5-3.5L8 2ZM1.5 8.5 8 12l6.5-3.5M1.5 11 8 14.5l6.5-3.5" /></svg>
        <span>{t("mlButton")}</span>
        {!plain && (isOnlineBase(shown) || noLink) && <span className="ml-cloud" role="status" title={t(noLink ? "netOnlineDownHint" : "netOnlineHint")}>{noLink ? "⚠" : "☁"}</span>}
      </button>
      {open && createPortal(
        <div ref={popRef} className="map-layers-pop" style={at} role="dialog" aria-label={t("mlTitle")}
          onMouseDown={(e) => e.stopPropagation()} onDoubleClick={(e) => e.stopPropagation()}>
          <div className="ml-head">
            <b>{t("mlTitle")}</b>
            <span className="ml-net">{t(forced ? "mlNetForced" : netOff ? "mlNetOff" : own || plain ? "mlNetNone" : "mlNetUsed")}</span>
          </div>
          {plain && <p className="ml-note ml-noplace" role="note">{t("mlNoPlace")}</p>}
          {!plain && noLink && <p className="ml-note ml-down" role="status">{t("netOnlineDown")}. {t("netOnlineDownHint")}</p>}
          <div className="ml-grid ml-kinds" role="radiogroup" aria-label={t("mlTitle")}>
            {KINDS.map((b) => card(b, t(`ml_${b}` as TKey), { title: t(b === "land" ? "mlLandCredit" : "mlDrawingHint") }))}
          </div>
          <span className="ml-more">{t("mlMore")}</span>
          <div className="ml-grid" role="radiogroup" aria-label={t("mlMore")}>
            {MORE.map((b) => card(b, t(`ml_${b}` as TKey)))}
            {mine.map((m) => card(m.src as GeoBase, m.name, {
              title: m.kind === "mbtiles" ? m.path : m.url, problem: m.ok ? "" : m.problem,
              remove: () => { if (sel === m.src) choose("auto"); void removeMyMap(m.src); } }))}
          </div>
          {!plain && (isOwnBase(shown) || isPhotoBase(shown)) && (
            <label className="acheck ml-borders" title={t("geoBordersHint")}>
              <input type="checkbox" checked={borders} onChange={(e) => useApp.setState({ geoBorders: e.target.checked })} />{t(shown === "land" ? "geoNames" : "geoBorders")}</label>
          )}
          {!plain && shown === "land" && <label className="acheck ml-lines">
            <input type="checkbox" checked={landLines} disabled={!borders} onChange={(e) => useApp.setState({ geoLandLines: e.target.checked })} />{t("geoBorders")}</label>}
          {!plain && shown === "land" && <label className="acheck ml-photo" title={t("mlPhotoHint")}>
            <input type="checkbox" checked={photoOn} onChange={(e) => useApp.setState({ geoPhoto: e.target.checked })} />{t("mlPhoto")}</label>}
          <p className="ml-note">{t(netOff ? "mlOffNote" : "mlOnlineNote")}</p>
          {softwareWebGL() && <p className="ml-note ml-light">{t("globeLightHint")}</p>}
          <div className="ml-actions">
            <button className="btn sm" disabled={plain} title={plain ? t("mlNoPlace") : undefined} onClick={() => { setOpen(false); setDialog("keep"); }}>{t("mlKeep")}</button>
            <button className="btn sm ghost" onClick={() => { setOpen(false); setDialog("add"); }}>{t("mlAdd")}</button>
          </div>
        </div>, document.body,
      )}
      {dialog === "keep" && createPortal(<KeepAreaDialog areaOf={areaOf} base={shown} onClose={() => setDialog(null)} />, document.body)}
      {dialog === "add" && createPortal(<MyMapDialog onClose={() => setDialog(null)} onAdded={(src) => choose(src as GeoBase)} />, document.body)}
    </div>
  );
}
