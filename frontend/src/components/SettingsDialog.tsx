import KeysSettings from "./KeysSettings";
import { settingsAsFile, takeSettings } from "../settings";
import { marked } from "../i18n/drawn";
import { openView, type OpenView } from "../smartStart";
import { setPref } from "../prefs";
import { AUTO_DEFAULTS, AUTO_GROUPS, AUTO_ROWS, VEHICLE_KINDS, withVehicle, type AutoSettings, type VehicleKind } from "../autoSettings";
import { useCallback, useEffect, useLayoutEffect, useRef, useState, type ReactElement } from "react";
import { saveConfluenceMacro } from "../clip";
import { api, type ConfluenceInfo, type StorageInfo, type StorageKind } from "../api";
import { LINE_STYLES, useApp, type LineStyle } from "../store";
import { useT, type TKey } from "../i18n";
import { Icon } from "../icons";
import { fmtSize } from "../values";
import { useEscape } from "./Overlays";
import { elevationFolder, MAP_CHOICES, resetMapPrefs, setElevationFolder, setIconFor, setMapPref, type ObjClassKey } from "../mapDefaults";
import { pickPath } from "../store";
import { labInfo, type LabInfo } from "../api";
import { togglePresenter } from "../presenter";
import { resetHints } from "../hints";
import UpdatesSection from "./UpdatesSection";

/** What the app keeps on disk for speed (the CSV cache, copies of dropped files, map tiles), each
 *  with its size and a Clear button. A choice made once in a while: it lives in Settings. */
function StorageSection() {
  const t = useT();
  const [info, setInfo] = useState<StorageInfo | null>(null);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  useEffect(() => { api.storage().then(setInfo).catch(() => {}); }, []);
  const clear = async (what: StorageKind[]) => {
    setBusy(true);
    try {
      const r = await api.clearStorage(what);
      setInfo(r);
      const vals = Object.values(r.result);
      const freed = vals.reduce((a, x) => a + (x?.freed ?? 0), 0), kept = vals.reduce((a, x) => a + (x?.kept ?? 0), 0);
      setNote(t("storageFreed", { size: fmtSize(freed) }) + (kept ? " · " + t("storageKept", { n: kept }) : ""));
    } catch (e) {
      useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
    } finally { setBusy(false); }
  };
  const rows: [StorageKind, string][] = [["cache", t("storageCache")], ["uploads", t("storageUploads")], ["tiles", t("storageTiles")], ["memory", t("storageMemory")]];
  const ltr = (x: string) => marked`\u2066${x}\u2069`;      // each size isolated left-to-right inside a Hebrew sentence
  // P2: the memory cache shows its limit too ("120 MB of 1 GB"); its kinds on hover
  const sizeOf = (k: StorageKind) => !info?.[k] ? "…" : k === "memory" && info[k].limit
    ? t("storageOfLimit", { size: ltr(fmtSize(info[k].bytes)), limit: ltr(fmtSize(info[k].limit!)) }) : fmtSize(info[k].bytes);
  const titleOf = (k: StorageKind) => k === "memory" ? Object.entries(info?.[k]?.kinds ?? {}).map(([kind, v]) => `${t(("memKind_" + kind) as never)}: ${fmtSize(v.bytes)}`).join("\n") || undefined : info?.[k].path;
  return (
    <div className="set-storage">
      <div className="set-row"><span>{t("storage")}<small>{t("storageHint")}</small></span>
        <button className="btn outline" disabled={busy || !info} onClick={() => clear(["cache", "uploads"])}>{t("storageClearAll")}</button></div>
      {rows.map(([k, label]) => (
        <div className="set-row sub" key={k}>
          <span>{label}<small title={titleOf(k)}><bdi>{sizeOf(k)}</bdi></small></span>
          <button className="btn outline" disabled={busy || !info?.[k] || !info[k].bytes} onClick={() => clear([k])}>{t("storageClear")}</button>
        </div>
      ))}
      {note && <p className="hint" role="status">{note}</p>}
    </div>
  );
}

/** RL-I: the lab folder, shown only where there is one (SV_LAB_DIR, or "lab" beside the app) - its templates are in
 *  the library with the built-in ones, its settings are the defaults under the user's own. */
function LabRow() {
  const t = useT();
  const [lab, setLab] = useState<LabInfo | null>(null);
  useEffect(() => { labInfo().then(setLab).catch(() => {}); }, []);
  if (!lab?.folder) return null;
  return (
    <div className="set-row set-lab"><span>{t("setLab")}<small>{t("setLabHint")}</small></span>
      <span><bdi className="set-lab-folder" dir="ltr">{lab.folder}</bdi>
        <small className="set-lab-count">{lab.exists ? t("setLabCount", { n: lab.templates, m: lab.settings.length }) : t("setLabMissing")}
          {lab.exists && (lab.folders ?? []).some((f) => f !== "templates") && <> · {t("setLabAlso", { list: (lab.folders ?? []).filter((f) => f !== "templates").join(", ") })}</>}</small></span></div>
  );
}

/** P8: Settings > Map and objects - choices for new objects, new Maps and the next export (mapDefaults.ts). */
function MapSection({ seg }: { seg: <V extends string | number>(value: V, opts: [V, string][], set: (v: V) => void, label: string) => ReactElement }) {
  const t = useT();
  const m = useApp((s) => s.mapPrefs);
  const smoothFollow = useApp((s) => s.smoothFollow);
  const [elev, setElev] = useState(elevationFolder());
  const row = (label: TKey, ctl: ReactElement, hint?: TKey) => <div className="set-row"><span>{t(label)}{hint && <small>{t(hint)}</small>}</span>{ctl}</div>;
  return (
    <section className="set-map" aria-label={t("setMap")}>
      <div className="set-group-head" data-sec="map"><h3>{t("setMap")}</h3>
        <button className="linkbtn set-map-reset" onClick={() => { resetMapPrefs(); setElev(""); }}>{t("setMapReset")}</button></div>
      <p className="hint">{t("setMapNew")}</p>
      <div className="set-row set-map-icons"><span>{t("setMapIcon")}<small>{t("setMapIconHint")}</small></span>
        <span className="set-icons">{(["truth", "navigation", "receiver", "other"] as ObjClassKey[]).map((c) => (
          <label key={c}>{t(`setCls_${c}` as TKey)} <select className={`set-icon-${c}`} value={m.icon[c]} onChange={(e) => setIconFor(c, e.target.value as never)}>
            {MAP_CHOICES.kinds.map((k) => <option key={k} value={k}>{t(`obj_${k}` as TKey)}</option>)}</select></label>
        ))}</span></div>
      {row("setMapCamera", seg(m.camera, [["free", t("g3CamFree")], ["centre", t("g3CamObject")]], (v) => setMapPref("camera", v), t("setMapCamera")))}
      {/* RV11 (review B9): how the camera follows an object - beside the camera of a new Map (it was under Time) */}
      {row("setSmoothFollow", seg(smoothFollow ? "on" : "off", [["on", t("setSmoothFollowOn")], ["off", t("setSmoothFollowOff")]], (v) => useApp.setState({ smoothFollow: v === "on" }), t("setSmoothFollow")), "setSmoothFollowHint")}
      {row("setMapRelation", seg(m.relation, [["shown", t("setShown")], ["hidden", t("setHidden")]], (v) => setMapPref("relation", v), t("setMapRelation")))}
      {row("setMapNames", seg(m.names, [["shown", t("setShown")], ["hidden", t("setHidden")]], (v) => setMapPref("names", v), t("setMapNames")))}
      {row("setMapTrack", seg(m.trackWidth, MAP_CHOICES.trackWidth.map((w) => [w, marked`\u2066${w} px\u2069`] as [number, string]), (v) => setMapPref("trackWidth", v), t("setMapTrack")))}
      {row("setMapModel", seg(m.modelSize, [[26, t("setSizeMedium")], [18, t("setSizeSmall")], [36, t("setSizeLarge")]], (v) => setMapPref("modelSize", v), t("setMapModel")))}
      {row("setMapUnits", seg(m.units, [["metric", t("setUnitsMetric")], ["imperial", t("setUnitsImperial")]], (v) => setMapPref("units", v), t("setMapUnits")))}
      {row("setMapCoords", seg(m.coords, [["dd", t("setCoordsDd")], ["dms", t("setCoordsDms")], ["mgrs", t("setCoordsMgrs")]], (v) => setMapPref("coords", v), t("setMapCoords")), "setMapCoordsHint")}
      {row("setMapElev", <span className="set-elev">
        <input dir="ltr" value={elev} placeholder="~/.signalviewer/terrain" aria-label={t("setMapElev")} onChange={(e) => setElev(e.target.value)} onBlur={() => setElevationFolder(elev)} />
        <button className="btn sm" onClick={async () => { const f = await pickPath({ mode: "folder", title: t("setMapElev") }); if (f) { setElev(f); setElevationFolder(f); } }}>{t("setMapElevPick")}</button>
      </span>, "setMapElevHint")}
      {row("setMapRate", seg(m.rate, MAP_CHOICES.rate.map((r) => [r, marked`\u2066${r}${t("setMapRateUnit")}\u2069`] as [number, string]), (v) => setMapPref("rate", v), t("setMapRate")))}
      {row("setMapStory", <span className="set-story">
        {seg(m.story, [["on", t("setOn")], ["off", t("setOff")]], (v) => setMapPref("story", v), t("setMapStory"))}
        {m.story === "on" && seg(m.storyLength, [[90, t("setStory90")], [45, t("setStory45")], [180, t("setStory180")]], (v) => setMapPref("storyLength", v), t("setMapStory"))}
      </span>, "setMapStoryHint")}
    </section>
  );
}

/** Most lines to draw (1.29): the default (200,000 - measured: the full picture in a few seconds without a
 *  graphics card) and room to raise it; 0 = no limit. */
const SWEEP_LINES = [50_000, 200_000, 500_000, 1_000_000, 0];

/* T18: Settings - kept between starts (prefs.ts / settings.ts), and a session file opened later
   does not change them. Each choice has ONE place: the language and the theme here (CC1: no longer buttons in the
   top row; also in the palette), live mode's choices stay in File ▾ → Live (both are kept between starts the same way). */
export default function SettingsDialog() {
  const t = useT();
  const theme = useApp((s) => s.theme);
  const lang = useApp((s) => s.lang);
  const uiScale = useApp((s) => s.uiScale);
  const presenter = useApp((s) => s.presenter);
  const timeFormat = useApp((s) => s.timeFormat);
  const askBeforeClose = useApp((s) => s.askBeforeClose);
  const clickPlacesCursor = useApp((s) => s.clickPlacesCursor);
  const addNewFiles = useApp((s) => s.addNewFiles);
  const lineWidth = useApp((s) => s.lineWidth);
  const lineStyle = useApp((s) => s.lineStyle);
  const bandInCard = useApp((s) => s.bandInCard);
  const runLineAs = useApp((s) => s.runLineAs);
  const tplTabChoice = useApp((s) => s.tplTabChoice);
  const confluenceMacro = useApp((s) => s.confluenceMacro);
  const copyScale = useApp((s) => s.copyScale);
  const reportPaths = useApp((s) => s.reportPaths);
  const diffTop = useApp((s) => s.diffTop);
  const diffSmall = useApp((s) => s.diffSmall);
  const offlineOnly = useApp((s) => s.offlineOnly);
  const offlineForced = useApp((s) => s.offlineForced);
  const sweepLines = useApp((s) => s.sweepLines);
  const sweepOver = useApp((s) => s.sweepOver);
  const close = () => useApp.setState({ settingsOpen: false });
  useEscape(close, true);
  // The owner, 2026-12-26 ("as VS Code does"): the sections at the side, one of them at a time; the search looks in all of them. A section is a
  // heading and what follows it, up to the next one - the rows know nothing of it (layOut hides what is not asked for).
  const body = useRef<HTMLDivElement>(null);
  const [q, setQ] = useState("");
  const [heads, setHeads] = useState<string[]>([]);
  const asked = useApp((s) => s.settingsSection);
  const [sec, setSec] = useState(0);
  const layOut = useCallback(() => {
    const el = body.current;
    if (!el) return;
    const words = q.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const hit = (x: Element) => { const s = (x.textContent ?? "").toLowerCase(); return words.every((w) => s.includes(w)); };
    const items = [...el.children].flatMap((x) => (x.classList.contains("set-map") ? [...x.children] : [x])) as HTMLElement[];
    const names: string[] = [];
    let any = false, head: HTMLElement | null = null, headHit = false, seen = false;
    const endOf = () => { if (head && words.length) head.hidden = !seen; };              // a heading with nothing found under it hides too
    for (const x of items) {
      if (x.matches(".set-filter-none")) continue;
      if (x.matches(".set-group-title, .set-group-head")) {
        endOf();
        names.push((x.querySelector("h3") ?? x).textContent ?? "");
        head = x; headHit = !!words.length && hit(x); seen = false;
        x.hidden = !words.length && names.length - 1 !== sec;
        continue;
      }
      let show = words.length ? headHit || hit(x) : names.length - 1 === sec;
      if (x.matches("details.set-sub")) {                                             // a group of limits: closed, open on what is found in it
        const whole = headHit || !!words.length && hit(x.querySelector("summary")!);
        const rows = [...x.querySelectorAll<HTMLElement>(".set-row")];
        for (const r of rows) r.hidden = !!words.length && !whole && !hit(r);
        if (words.length) { show = rows.some((r) => !r.hidden); (x as HTMLDetailsElement).open = show; x.dataset.found = "1"; }
        else if (x.dataset.found) { (x as HTMLDetailsElement).open = false; delete x.dataset.found; }
      }
      x.hidden = !show;
      if (show && words.length) { any = true; seen = true; }
    }
    endOf();
    el.dataset.none = words.length && !any ? "1" : "";
    setHeads((was) => (was.join("|") === names.join("|") ? was : names));
  }, [q, sec]);
  useLayoutEffect(() => {
    layOut();
    if (!body.current) return;
    body.current.scrollTop = 0;
    const seen = new MutationObserver(layOut);              // (rows that come later: the updates' state, a choice that opens others, the language)
    seen.observe(body.current, { childList: true, subtree: true, characterData: true });
    return () => seen.disconnect();
  }, [layOut]);
  useLayoutEffect(() => {                    // opened from a link about one section (Checks ▸ Open Settings): it is the one shown
    if (!asked) return;
    useApp.setState({ settingsSection: "" });
    const at = [...(body.current?.querySelectorAll<HTMLElement>(".set-group-title, .set-group-head") ?? [])].findIndex((h) => h.dataset.sec === asked);
    if (at >= 0) { setQ(""); setSec(at); }
  }, [asked]);
  const [openAs, setOpenAs] = useState<OpenView>(openView);
  const seg = <V extends string | number>(value: V, opts: [V, string][], set: (v: V) => void, label: string) => (
    <span className="seg" role="radiogroup" aria-label={label}>
      {opts.map(([v, l]) => <button key={String(v)} role="radio" aria-checked={value === v} className={value === v ? "on" : ""} onClick={() => set(v)}>{l}</button>)}
    </span>
  );
  return (
    <div className="scrim" onMouseDown={close}>
      <div className="dialog settings" role="dialog" aria-label={t("settings")} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t("settings")}</h2>
          <button className="iconbtn" onClick={close} aria-label={t("close")}><Icon.X /></button></div>
        <div className="set-filter">
          {/* LK-1: the search is where the dialog opens (the close button opened with a focus box around it) */}
          <label className="filter dialog-filter"><Icon.Search />
            <input type="search" className="set-filter-q" autoFocus value={q} placeholder={t("setFilter")} aria-label={t("setFilter")}
              onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => { if (e.key === "Escape" && q) { e.stopPropagation(); e.nativeEvent.stopImmediatePropagation(); setQ(""); } }} /></label>
        </div>
        <div className="set-two">
        <nav className="set-sections" aria-label={t("setSections")}>
          {heads.map((h, i) => <button key={h} className={`set-section${!q.trim() && i === sec ? " on" : ""}`} aria-current={!q.trim() && i === sec ? "true" : undefined}
            onClick={() => { setQ(""); setSec(i); }}>{h}</button>)}
        </nav>
        <div className="dialog-body settings-body" ref={body}>
          {q.trim() && <p className="hint set-filter-none">{t("setFilterNone")}</p>}
          <h3 className="set-group-title" data-sec="look">{t("setGrpLook")}</h3>
          <div className="set-row"><span>{t("setLanguage")}</span>
            {seg(lang, [["en", "English"], ["he", "עברית"]], (v) => useApp.setState({ lang: v }), t("setLanguage"))}</div>
          <div className="set-row"><span>{t("theme")}</span>
            {seg(theme, [["light", t("light")], ["dark", t("dark")]], (v) => useApp.setState({ theme: v }), t("theme"))}</div>
          <div className="set-row"><span>{t("hTextSize")}</span>
            {seg(uiScale, [[1, "100%"], [1.12, "112%"], [1.25, "125%"], [1.5, "150%"], [2, "200%"]], (v) => useApp.setState({ uiScale: v }), t("hTextSize"))}</div>
          {/* RL-I: the presenter view - also Ctrl+K (presenter.ts) */}
          <div className="set-row set-presenter"><span>{t("setPresenter")}<small>{t("setPresenterHint")}</small></span>
            {seg(presenter ? "on" : "off", [["off", t("setPresenterOff")], ["on", t("setPresenterOn")]], (v) => togglePresenter(v === "on"), t("setPresenter"))}</div>
          {/* N3: the width and style of new lines (UR14: giving them to the lines drawn is an action - the plots' ⋯ and Ctrl+K) */}
          <div className="set-row set-lines"><span>{t("setLines")}<small>{t("setLinesHint")}</small></span>
            <span className="set-lines-ctl">
              <label>{t("setLineWidth")} <input type="number" className="set-line-width" min={0.5} max={6} step={0.5} value={lineWidth}
                onChange={(e) => { const v = Number(e.target.value); if (Number.isFinite(v) && v >= 0.5 && v <= 6) useApp.setState({ lineWidth: v }); }} /></label>
              <label>{t("setLineStyle")} <select className="set-line-style" value={lineStyle} onChange={(e) => useApp.setState({ lineStyle: e.target.value as LineStyle })}>
                {LINE_STYLES.map((k) => <option key={k} value={k}>{t(`lineStyle_${k}` as TKey)}</option>)}</select></label>
            </span></div>
          {/* CP7: the pictures copied - as on the screen, or drawn again at 2 / 3 times the pixels */}
          <div className="set-row set-copy-scale"><span>{t("setCopyScale")}<small>{t("setCopyScaleHint")}</small></span>
            {seg(copyScale, [[1, t("setCopyScale1")], [2, t("setCopyScale2")], [3, t("setCopyScale3")]], (v) => useApp.setState({ copyScale: v }), t("setCopyScale"))}</div>
          <div className="set-row"><span>{t("setBandInCard")}<small>{t("setBandInCardHint")}</small></span>
            {seg(bandInCard ? "in" : "above", [["in", t("setBandInCardIn")], ["above", t("setBandInCardAbove")]], (v) => useApp.setState({ bandInCard: v === "in" }), t("setBandInCard"))}</div>
          <h3 className="set-group-title" data-sec="time">{t("setGrpTime")}</h3>
          <div className="set-row"><span>{t("setTime")}<small>{t("setTimeHint")}</small></span>
            {seg(timeFormat, [["seconds", t("setTimeSeconds")], ["clock", t("setTimeClock")]], (v) => useApp.setState({ timeFormat: v }), t("setTime"))}</div>
                    <div className="set-row"><span>{t("setClickCursor")}<small>{t("setClickCursorHint")}</small></span>
            {seg(clickPlacesCursor ? "on" : "off", [["on", t("setClickCursorOn")], ["off", t("setClickCursorOff")]], (v) => useApp.setState({ clickPlacesCursor: v === "on" }), t("setClickCursor"))}</div>
          <h3 className="set-group-title" data-sec="keys">{t("setGrpKeys")}</h3>
          <KeysSettings />
          <h3 className="set-group-title" data-sec="work">{t("setGrpWork")}</h3>
          <div className="set-row set-add-new"><span>{t("setAddNew")}<small>{t("setAddNewHint")}</small></span>
            {seg(addNewFiles ? "always" : "ask", [["ask", t("setAddNewAsk")], ["always", t("setAddNewAlways")]], (v) => useApp.setState({ addNewFiles: v === "always" }), t("setAddNew"))}</div>
          <div className="set-row set-open-view"><span>{t("setOpenView")}<small>{t("setOpenViewHint")}</small></span>
            {seg(openAs, [["empty", t("setOpenEmpty")], ["fit", t("setOpenFit")], ["drawn", t("setOpenDrawn")]], (v) => { setPref("sv3.openView", v); setOpenAs(v); }, t("setOpenView"))}</div>
          <div className="set-row set-run-line"><span>{t("setRunLine")}<small>{t("setRunLineHint")}</small></span>
            {seg(runLineAs, [["short", t("setRunLineShort")], ["full", t("setRunLineFull")], ["none", t("setRunLineNone")]], (v) => useApp.setState({ runLineAs: v }), t("setRunLine"))}</div>
          <div className="set-row"><span>{t("setTabChoice")}<small>{t("setTabChoiceHint")}</small></span>
            {seg(tplTabChoice, [["ask", t("setTabChoiceAsk")], ["defaults", t("setTabChoiceDefaults")]], (v) => useApp.setState({ tplTabChoice: v }), t("setTabChoice"))}</div>
                    <div className="set-row"><span>{t("setAskClose")}<small>{t("setAskCloseHint")}</small></span>
            {seg(askBeforeClose ? "on" : "off", [["on", t("setAskCloseOn")], ["off", t("setAskCloseOff")]], (v) => useApp.setState({ askBeforeClose: v === "on" }), t("setAskClose"))}</div>
          {/* DS1: the tips shown once (hints.ts) - back again */}
          <div className="set-row set-tips"><span>{t("setTips")}<small>{t("setTipsHint")}</small></span>
            <button className="btn outline set-tips-again" onClick={resetHints}>{t("setTipsAgain")}</button></div>
          {/* FD-1: the Sweeps choices under their own heading (they were the last rows of Working) */}
          <h3 className="set-group-title" data-sec="sweeps">{t("areaSweeps")}</h3>
          {/* 1.29: one cap for the Sweeps plots (the Data step, All runs, a table's HTML page) - counts and actions are of
              the whole table whatever it is */}
          <div className="set-row set-sweep-lines"><span>{t("setSweepLines")}<small>{t(sweepLines === 0 || sweepLines > 1_000_000 ? "setSweepLinesWarn" : "setSweepLinesHint")}</small></span>
            {seg(sweepLines, SWEEP_LINES.map((n) => [n, n ? n.toLocaleString() : t("setSweepLinesAll")] as [number, string]),
              (v) => useApp.setState({ sweepLines: v }), t("setSweepLines"))}</div>
          <div className="set-row set-sweep-over"><span>{t("setSweepOver")}<small>{t(sweepOver === "density" ? "setSweepOverDensityHint" : "setSweepOverSampleHint")}</small></span>
            {seg(sweepOver, [["density", t("setSweepOverDensity")], ["sample", t("setSweepOverSample")]], (v) => useApp.setState({ sweepOver: v }), t("setSweepOver"))}</div>
          <AutoEventsSection />
          <h3 className="set-group-title" data-sec="reports">{t("setGrpReports")}</h3>
          <BrandSection />
          <div className="set-row set-report-paths"><span>{t("setReportPaths")}<small>{t("setReportPathsHint")}</small></span>
            {seg(reportPaths ? "full" : "name", [["name", t("setReportPathsName")], ["full", t("setReportPathsFull")]], (v) => useApp.setState({ reportPaths: v === "full" }), t("setReportPaths"))}</div>
          {/* TR18: [[differences]]'s defaults - the Report's library writes them into the part */}
          <div className="set-row set-diff-top"><span>{t("setDiffTop")}<small>{t("setDiffTopHint")}</small></span>
            <input type="number" className="set-num" aria-label={t("setDiffTop")} min={1} max={100} step={1} value={diffTop}
              onChange={(e) => { const v = Number(e.target.value); if (Number.isInteger(v) && v >= 1 && v <= 100) useApp.setState({ diffTop: v }); }} /></div>
          <div className="set-row set-diff-small"><span>{t("setDiffSmall")}<small>{t("setDiffSmallHint")}</small></span>
            <span className="set-lines-ctl"><input type="number" className="set-num" aria-label={t("setDiffSmall")} min={0.1} max={100} step={0.5} value={diffSmall}
              onChange={(e) => { const v = Number(e.target.value); if (Number.isFinite(v) && v > 0 && v <= 100) useApp.setState({ diffSmall: v }); }} /> %</span></div>
          <h3 className="set-group-title" data-sec="confluence">{t("cfGroup")}</h3>
          <ConfluenceSection />
          {/* CP3: how Copy for Confluence shows the page - the HTML macro, or the user macro an administrator installs once */}
          <div className="set-row set-confluence"><span>{t("setConfluence")}<small>{t(confluenceMacro === "user" ? "setConfluenceUserHint" : "setConfluenceHint")}</small></span>
            <span className="set-lines-ctl">
              {seg(confluenceMacro, [["html", t("setConfluenceHtml")], ["user", t("setConfluenceUser")]], (v) => useApp.setState({ confluenceMacro: v }), t("setConfluence"))}
              <button className="btn sm outline set-confluence-save" onClick={() => { void saveConfluenceMacro(); }}>{t("setConfluenceSaveBtn")}</button>
            </span></div>
          <h3 className="set-group-title" data-sec="net">{t("setGrpNet")}</h3>
          <div className="set-row"><span>{t("setOffline")}<small>{t(offlineForced ? "setOfflineForced" : "setOfflineHint")}</small></span>
            {offlineForced
              ? <span className="seg" aria-label={t("setOffline")}><button className="on" disabled aria-checked>{t("setOfflineOn")}</button></span>
              : seg(offlineOnly ? "on" : "off", [["off", t("setOfflineOff")], ["on", t("setOfflineOn")]],
                (v) => useApp.setState({ offlineOnly: v === "on" }), t("setOffline"))}</div>

          {/* W3 (UP): how new versions are looked for, the version you have, Check now */}
          <UpdatesSection />

          <MapSection seg={seg} />
          <h3 className="set-group-title" data-sec="files">{t("setGrpFiles")}</h3>
          <SettingsFileRow />
          <LabRow />
          <p className="hint">{t("setKept")}</p>
          <h4 className="set-sub-title">{t("storage")}</h4>
          <StorageSection />
        </div>
        </div>
      </div>
    </div>
  );
}

/** TR20 (owner, 2026-12-07): the report carries its author - a logo, the organisation, the author, a footer line in
 *  the header of every report (page, PDF, Word, Confluence). Off by default. The words are settings (settings.ts); the
 *  logo a file the app keeps in its settings folder. *Keep in this report*: the report (and a template saved from it)
 *  carries the signature itself - a team's template. */
function BrandSection() {
  const t = useT();
  const on = useApp((s) => s.reportBrand);
  const org = useApp((s) => s.reportOrg), author = useApp((s) => s.reportAuthor), footer = useApp((s) => s.reportFooter);
  const own = useApp((s) => s.ws.report?.brand);
  const made = useApp((s) => s.reportMadeLine);
  const [logo, setLogo] = useState<string | null>(null);
  const [user, setUser] = useState("");
  const [err, setErr] = useState("");
  const file = useRef<HTMLInputElement>(null);
  useEffect(() => { void api.reportBrand().then((b) => { setLogo(b.logo); setUser(b.user); }).catch(() => {}); }, []);
  const pick = (f: File | undefined) => {
    if (!f) return;
    setErr("");
    const r = new FileReader();
    r.onload = () => {
      const data = String(r.result).split(",")[1] ?? "";
      api.setReportLogo(f.name, data).then((x) => setLogo(x.logo)).catch((e) => setErr((e as Error).message));
    };
    r.readAsDataURL(f);
  };
  const keep = () => useApp.getState().commit((w) => {
    const brand = { ...(org ? { org } : {}), author: author || user, ...(footer ? { footer } : {}), ...(logo ? { logo } : {}) };
    w.report = { title: "", intro: "", summary: "", lang: useApp.getState().lang, theme: "light", scope: "tab", ...(w.report ?? {}), brand };
    return w;
  });
  const drop = () => useApp.getState().commit((w) => { if (w.report) delete w.report.brand; return w; });
  const field = (cls: string, label: TKey, key: "reportOrg" | "reportAuthor" | "reportFooter", value: string, ph = "") => (
    <label className={`set-brand-field ${cls}`}><span>{t(label)}</span>
      <input aria-label={t(label)} placeholder={ph} value={value} maxLength={200} onChange={(e) => useApp.setState({ [key]: e.target.value } as never)} /></label>
  );
  return (<>
    <div className="set-row set-made"><span>{t("setMade")}<small>{t("setMadeHint")}</small></span>
      <span className="seg" role="radiogroup" aria-label={t("setMade")}>
        {([[true, t("setMadeShow")], [false, t("setMadeHide")]] as const).map(([v, l]) => (
          <button key={String(v)} role="radio" aria-checked={v === made} className={v === made ? "on" : ""} onClick={() => useApp.setState({ reportMadeLine: v })}>{l}</button>))}
      </span></div>
    <div className="set-row set-brand"><span>{t("setBrand")}<small>{t("setBrandHint")}</small></span>
      <span className="seg" role="radiogroup" aria-label={t("setBrand")}>
        {([["off", t("setBrandOff")], ["on", t("setBrandOn")]] as const).map(([v, l]) => (
          <button key={v} role="radio" aria-checked={(v === "on") === on} className={(v === "on") === on ? "on" : ""}
            onClick={() => useApp.setState({ reportBrand: v === "on" })}>{l}</button>))}
      </span></div>
    {on && <div className="set-row set-brand-detail"><span>{t("setBrandWho")}<small>{t("setBrandLogoHint")}</small></span>
      <span className="set-brand-ctl">
        {field("set-brand-org", "setBrandOrg", "reportOrg", org)}
        {field("set-brand-author", "setBrandAuthor", "reportAuthor", author, user)}
        {field("set-brand-footer", "setBrandFooter", "reportFooter", footer, t("setBrandFooterPh"))}
        <span className="set-brand-logo">
          {logo ? <img src={logo} alt={t("setBrandLogo")} /> : <small>{t("setBrandNoLogo")}</small>}
          <input ref={file} type="file" accept=".png,.jpg,.jpeg,.svg,image/png,image/jpeg,image/svg+xml" hidden
            onChange={(e) => { pick(e.target.files?.[0]); e.target.value = ""; }} />
          <button className="btn sm outline set-brand-pick" onClick={() => file.current?.click()}>{t("setBrandLogoPick")}</button>
          {logo && <button className="btn sm outline set-brand-remove" onClick={() => { void api.clearReportLogo().then(() => setLogo(null)); }}>{t("setBrandLogoRemove")}</button>}
        </span>
        {err && <small className="set-cf-state bad" role="alert" ref={(el) => el?.scrollIntoView({ block: "nearest" })}>⚠ {err}</small>}
      </span></div>}
    <div className="set-row set-brand-own"><span>{t(own ? "setBrandOwn" : "setBrandKeep")}<small>{t("setBrandKeepHint")}</small></span>
      {own ? <button className="btn sm outline set-brand-drop" onClick={drop}>{t("setBrandOwnRemove")}</button>
        : <button className="btn sm outline set-brand-keep" disabled={!on} onClick={keep}>{t("setBrandKeepBtn")}</button>}</div>
  </>);
}

/** CP4: where Send to Confluence sends - the address, (Cloud) the e-mail, the token; Save and test says who Confluence
 *  says you are, or what is wrong. The token is never shown back: kept, or replaced by typing a new one. */
function ConfluenceSection() {
  const t = useT();
  const [info, setInfo] = useState<ConfluenceInfo | null>(null);
  const [url, setUrl] = useState(""), [user, setUser] = useState(""), [token, setToken] = useState("");
  const [state, setState] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { void api.confluence().then((c) => { setInfo(c); setUrl(c.url); setUser(c.user); }).catch(() => {}); }, []);
  const saveTest = async () => {
    setBusy(true); setState(null);
    try {
      const c = await api.confluenceSet({ url, user, ...(token ? { token } : {}) });
      setInfo(c); setUrl(c.url); setToken("");
      const me = await api.confluenceTest();
      setState({ ok: true, text: t("cfConnected", { user: me.user }) });
    } catch (e) {
      setState({ ok: false, text: (e as Error).message });
    } finally { setBusy(false); }
  };
  return (
    <div className="set-row set-confluence-conn"><span>{t("cfConn")}<small>{t("cfConnHint")}</small></span>
      <span className="set-cf-ctl">
        <input className="set-cf-url" dir="ltr" placeholder="https://confluence.example.com" value={url} onChange={(e) => setUrl(e.target.value)} aria-label={t("cfUrl")} />
        <input className="set-cf-token" dir="ltr" type="password" autoComplete="off" value={token} onChange={(e) => setToken(e.target.value)}
          placeholder={info?.hasToken ? t("cfTokenKept") : t("cfToken")} aria-label={t("cfToken")} />
        <input className="set-cf-user" dir="ltr" placeholder={t("cfUser")} value={user} onChange={(e) => setUser(e.target.value)} aria-label={t("cfUser")} />
        <button className="btn sm outline set-cf-test" disabled={busy || !url || !(token || info?.hasToken)} onClick={() => { void saveTest(); }}>{t("cfSaveTest")}</button>
        {state && <small className={`set-cf-state ${state.ok ? "ok" : "bad"}`} role="status">{state.ok ? "✓ " : "⚠ "}{state.text}</small>}
      </span></div>
  );
}


/* N6-N8 (owner, 2026-12-08: "yes - let them be changed"): the thresholds of the events the app finds by itself */
function AutoEventsSection() {
  const t = useT();
  const o = useApp((s) => s.autoEvents);
  const set = (patch: Partial<AutoSettings>) => useApp.setState({ autoEvents: { ...o, ...patch } });
  const num = ({ k, unit, step, min, max }: (typeof AUTO_ROWS)[number]) => (
    <div className={`set-row set-auto-${k}`} key={k}><span>{t(`setAuto_${k}` as TKey)}<small>{t(`setAuto_${k}Hint` as TKey)}</small></span>
      <span className="set-lines-ctl"><input type="number" dir="ltr" className="set-num" aria-label={t(`setAuto_${k}` as TKey)} min={min} max={max} step={step} value={o[k]}
        onChange={(e) => { const v = Number(e.target.value); if (e.target.value !== "" && Number.isFinite(v) && v >= min && v <= max) set({ [k]: v }); }} /> <bdi dir="ltr">{unit}</bdi></span></div>
  );
  const onOff = (k: "inactive" | "shade" | "states" | "modelSigns") => (
    <div className={`set-row set-auto-${k}`} key={k}><span>{t(`setAuto_${k}` as TKey)}<small>{t(`setAuto_${k}Hint` as TKey)}</small></span>
      <label className="check"><input type="checkbox" checked={o[k]} onChange={(e) => set({ [k]: e.target.checked })} aria-label={t(`setAuto_${k}` as TKey)} /></label></div>
  );
  const changed = Object.keys(AUTO_DEFAULTS).filter((k) => o[k as keyof AutoSettings] !== AUTO_DEFAULTS[k as keyof AutoSettings]).length;
  return <>
    <h3 className="set-group-title" data-sec="auto">{t("setGrpAuto")}</h3>
    {/* 1.50: every threshold of the automatic checks is here; a recording's thresholds file (the Checks panel) comes over them */}
    <p className="hint set-auto-note" data-changed={changed}>{t("setAutoNote")} {changed ? t("setAutoChanged", { n: changed }) : t("setAutoAllDefault")}</p>
    {/* REV B3: the kind of vehicle sets its groups of thresholds at once (each one still changed below) */}
    <div className="set-row set-auto-vehicle"><span>{t("setAutoVehicle")}<small>{t("setAutoVehicleHint")}</small></span>
      <select aria-label={t("setAutoVehicle")} value={o.vehicle ?? "generic"} onChange={(e) => useApp.setState({ autoEvents: withVehicle(o, e.target.value as VehicleKind) })}>
        {VEHICLE_KINDS.map((v) => <option key={v} value={v}>{t(`setVehicle_${v}` as TKey)}</option>)}
      </select></div>
    {/* each group closed, with what was changed in it: thirty numbers in a row were the loudest thing of the settings (owner, 2026-12-26) */}
    {AUTO_GROUPS.map((g) => {
      const rows = AUTO_ROWS.filter((r) => r.grp === g), own = rows.filter((r) => o[r.k] !== AUTO_DEFAULTS[r.k]).length;
      return <details key={g} className="set-sub" data-auto-group={g}>
        <summary>{t(`setAutoGrp_${g}` as TKey)}{own > 0 && <small className="set-sub-own">{t("setAutoOwn", { n: own })}</small>}</summary>
        {rows.map(num)}
        {g === "pairs" && <>{onOff("inactive")}{onOff("shade")}{onOff("states")}</>}
        {g === "act" && onOff("modelSigns")}
      </details>; })}
    <div className="set-row"><span /><button className="linklike set-auto-reset" onClick={() => useApp.setState({ autoEvents: AUTO_DEFAULTS })}>{t("setAutoReset")}</button></div>
  </>;
}

/** The settings as a file: everything chosen here and the keys, for another computer - or, named settings.json, for a lab's folder. */
function SettingsFileRow() {
  const t = useT();
  const file = useRef<HTMLInputElement>(null);
  const toast = useApp((s) => s.toast);
  const save = async () => {
    const path = await pickPath({ mode: "save", title: t("setFileSave"), exts: [".json"], defaultName: "settings.json" });
    if (!path) return;
    try { const r = await api.saveText(path, JSON.stringify(settingsAsFile(), null, 2) + "\n", ".json", false); toast({ kind: "info", text: t("setFileSaved", { path: r.path }) }); }
    catch (e) { toast({ kind: "error", text: (e as Error).message }); }
  };
  const load = async (f: File | undefined) => {
    if (!f) return;
    const undo = t("undo");
    try {
      const got = takeSettings(await f.text());
      toast({ kind: "info", text: t("setFileTaken", { n: got.taken, name: f.name }) + (got.left.length ? " " + t("setFileLeft", { list: got.left.slice(0, 5).join(", ") + (got.left.length > 5 ? "…" : "") }) : ""),
        ms: 12000, action: { label: undo, run: got.back } });
    } catch { toast({ kind: "error", text: t("setFileBad", { name: f.name }) }); }
  };
  return (
    <div className="set-row set-file"><span>{t("setFile")}<small>{t("setFileHint")}</small></span>
      <span className="set-lines-ctl">
        <button className="btn sm outline set-file-save" onClick={() => { void save(); }}>{t("setFileSave")}</button>
        <button className="btn sm outline set-file-load" onClick={() => file.current?.click()}>{t("setFileLoad")}</button>
        <input ref={file} type="file" accept=".json,application/json" hidden onChange={(e) => { void load(e.target.files?.[0]); e.target.value = ""; }} />
      </span></div>
  );
}
