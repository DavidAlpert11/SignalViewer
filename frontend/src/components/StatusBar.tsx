import { countRender } from "../perf";
import { activeTab, useApp } from "../store";
import { listRecordings } from "../recordings";
import { linkRunning } from "../live";
import { cursorDecimals, cursorTime, cursorTimeText } from "../values";
import { fmtInt, useT } from "../i18n";
import { effectiveBase, isOnlineBase, isOwnBase } from "../mapBase";
import { useLayerDown } from "../mapLayers";
import RunningInBackground from "./RunningInBackground";

export default function StatusBar() {
  countRender("StatusBar");
  const t = useT();
  const lang = useApp((s) => s.lang);
  const all = useApp((s) => s.runs);
  // UAT: a joined recording is not one more file - "3 recordings · 15 files", its samples counted once
  const tDec = cursorDecimals(all);
  const runs = all.filter((r) => r.format !== "derived" && r.format !== "group");
  const joined = all.some((r) => r.format === "group");
  const nRec = joined ? listRecordings(all).length : runs.length;
  const tab = useApp((s) => activeTab(s.ws));
  const dec = useApp((s) => s.decimation);
  const cursor = useApp((s) => s.cursor);
  const streaming = useApp((s) => s.streaming);
  const busy = useApp((s) => s.busy);
  const activity = useApp((s) => s.activity);
  const autoStop = useApp((s) => s.liveAutoStop);
  const followed = runs.filter((r) => !r.copy);
  const updating = followed.filter((r) => (activity[r.id] ?? Infinity) < 3).length;
  const idle = useApp((s) => s.liveIdle);
  const linkOn = useApp(linkRunning);                           // a connected link: live mode does not stop by itself
  const plot = tab.plots[tab.active];
  const d = plot ? dec[plot.id] : undefined;
  const samples = runs.reduce((a, r) => a + r.samples, 0);
  const eventAt = useApp((s) => s.eventAt);
  // 26.U6 (O1): what leaves the PC - map tiles while a map / 3D view on screen uses an online layer;
  // "Network off" when the setting forbids it. Nothing is said in the default (nothing is sent).
  const netOff = useApp((s) => s.offlineOnly || s.offlineForced);
  const geoBase = useApp((s) => s.geoBase);
  const shownBase = effectiveBase(geoBase, netOff);
  const onMap = tab.plots.some((p) => p.mode === "geo" || p.mode === "3d");
  const online = !netOff && isOnlineBase(shownBase) && onMap;
  // the layer chosen (an online one, or a tile server of My maps) does not answer: the offline map stands in
  const noLink = useLayerDown(shownBase, !isOwnBase(shownBase) && onMap);
  return (
    <footer className="status" role="status">
      <span>{joined ? t("recsAndFiles", { r: nRec, n: runs.length }) : runs.length === 1 ? t("filesOpenOne") : t("filesOpen", { n: runs.length })}</span>
      <span>{t("samples", { n: fmtInt(samples, lang) })}</span>
      {/* W6: a sentence; the numbers one hover away */}
      {d && d.total > 0 && <span className="status-points" data-reduced={d.shown < d.total ? "1" : "0"}
        title={d.shown < d.total ? `${t("shownPoints", { n: fmtInt(d.shown, lang), total: fmtInt(d.total, lang) })}. ${t("shownPointsHint")}` : t("statusEveryHint", { total: fmtInt(d.total, lang) })}>
        {d.shown < d.total ? t("statusReduced") : t("allPoints")}</span>}
      {busy > 0 && <span>{t("loading")}</span>}
      <span style={{ flex: 1 }} />
      <RunningInBackground />
      {/* 26.U8: the event ] / [ went to, while the cursor is on it */}
      {eventAt && cursor.on && cursor.t1 === eventAt.t && (
        <span className={`ev-at ${eventAt.level}`} title={t("hEvents")}>◆ {eventAt.n}/{eventAt.of} · {eventAt.text}</span>
      )}
      {noLink ? <span className="net-state down" title={t("netOnlineDownHint")}>● {t("netOnlineDown")}</span>
        : online && <span className="net-state online" title={t("netOnlineHint")}>● {t("netOnline")}</span>}
      {netOff && <span className="net-state off" title={t("netOffHint")}>{t("netOff")}</span>}
      {streaming && <span className={`live${updating ? " on" : ""}`}>● {t("streamOn")} · {t("liveCount", { n: updating, total: followed.length })}
        {autoStop && !linkOn && idle > 5 ? ` · ${t("liveStopsIn", { s: Math.max(0, Math.ceil(autoStop - idle)) })}` : ""}</span>}
      {/* W16: the shortcuts are in Help ▾ and on the ? key (and the palette) - not a third button here */}
      {cursor.on && cursor.t1 !== null && <span className="ct">T1 {cursorTimeText(cursor.t1, tDec)}{cursor.dual && cursor.t2 !== null ? `   T2 ${cursorTimeText(cursor.t2, tDec)}   ΔT ${cursorTimeText(cursorTime(cursor.t2, tDec) - cursorTime(cursor.t1, tDec), tDec)}` : ""}</span>}
    </footer>
  );
}
