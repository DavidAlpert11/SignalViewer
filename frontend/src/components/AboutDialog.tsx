/* UG: Help ▸ About Signal Viewer - what the person who looks after the computer asks first: the version, the kind of
   installation and where it is, where each user's settings are, how it looks for new versions and when it last looked,
   what draws it; with Check now, Settings ▸ Updates and the page on how updates work (docs/updates.md, offline).
   The updates' state is Settings ▸ Updates' own (store upgState, api.updatesState, checkUpdates) - not a second copy. */
import { marked } from "../i18n/drawn";
import { useEffect, useState, type ReactNode } from "react";
import { api } from "../api";
import { copyText } from "../errorReport";
import { useT, type TKey } from "../i18n";
import { BrandMark, Icon } from "../icons";
import { useApp } from "../store";
import { checkUpdates, folderProblemKey, kindKey, noUpdatesKey, openUpdatesGuide, openUpdatesSettings, type CheckResult } from "../updates";
import { useEscape } from "./Overlays";

/** The web engine from the user agent: WebView2 and Edge say Edg/, Chrome Chrome/. */
function engineName(): string {
  const ua = navigator.userAgent;
  const m = /Edg\/(\d+)/.exec(ua) || /Chrome\/(\d+)/.exec(ua) || /Firefox\/(\d+)/.exec(ua);
  if (!m) return ua;
  return (ua.includes("Edg/") ? "Edge / WebView2 " : ua.includes("Firefox/") ? "Firefox " : "Chrome ") + m[1];
}

/** a time of the last scan, in the user's locale (isolated left-to-right inside a Hebrew sentence) */
const when = (at: number | null | undefined) => marked`\u2066${new Date((at ?? 0) * 1000).toLocaleString()}\u2069`;

function PathValue({ path }: { path: string }) {
  const t = useT();
  const [copied, setCopied] = useState(false);
  return (
    <span className="about-path">
      <code dir="ltr">{path}</code>
      <button className="btn sm outline about-copy" onClick={async () => { setCopied(await copyText(path)); }}>{t(copied ? "upgCopied" : "upgCopy")}</button>
    </span>
  );
}

export default function AboutDialog() {
  const t = useT();
  const s = useApp((x) => x.upgState);
  const version = useApp((x) => x.upgVersion);
  const [where, setWhere] = useState<{ appDir: string; dataDir: string; updateLog: string } | null>(null);
  const [mode, setMode] = useState("");
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<CheckResult | null>(null);
  const close = () => useApp.setState({ aboutOpen: false });
  useEscape(close, true);
  useEffect(() => {
    // fresh each time it opens, as Settings ▸ Updates does
    api.updatesState().then((x) => useApp.setState({ upgState: x, upgVersion: x.version })).catch(() => {});
    api.updatesAbout().then(setWhere).catch(() => {});
    api.windowNote().then((w) => setMode(w.mode || "")).catch(() => {});
  }, []);
  const check = async () => {
    setBusy(true); setRes(null);
    try { setRes(await checkUpdates(true, false)); } finally { setBusy(false); }
  };
  const how: string = !s ? "…" : s.noUpdates ? t(noUpdatesKey(s.noUpdatesReason))
    : s.settings.mode === "off" ? t("upgModeOff")
    : `${t(s.settings.mode === "folder+online" ? "upgModeFolderOnline" : "upgModeFolder")}${s.settings.folder ? ":" : ""}`;
  const shown = mode === "window" ? "engineWindow" : mode === "app-window" ? "engineAppWindow" : "engineBrowser";
  const row = (label: TKey, value: ReactNode, cls: string) => (
    <div className={`about-row ${cls}`}><span className="about-label">{t(label)}</span><span className="about-value">{value}</span></div>
  );
  return (
    <div className="scrim" onMouseDown={close}>
      <div className="dialog about" role="dialog" aria-label={t("menuAbout")} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t("menuAbout")}</h2>
          <button className="iconbtn" onClick={close} aria-label={t("close")}><Icon.X /></button></div>
        <div className="dialog-pad about-body">
          <div className="about-title"><BrandMark /><b>{t("appName")}</b> <bdi dir="ltr" className="about-version">v{version || "…"}</bdi></div>
          <p className="hint about-tagline">{t("aboutTagline")}</p>
          {s && row("upgKind", t(kindKey(s.kind)), "about-kind")}
          {where && row("aboutInstalled", <PathValue path={where.appDir} />, "about-app-dir")}
          {where && row("aboutData", <PathValue path={where.dataDir} />, "about-data-dir")}
          {row("upgHow", <>{how}{s && !s.noUpdates && s.settings.mode !== "off" && s.settings.folder
            ? <> <code dir="ltr">{s.settings.folder}</code></> : null}</>, "about-how")}
          {s && !s.noUpdates && s.settings.mode !== "off" && row("aboutLastCheck", s.lastCheck ? when(s.lastCheck) : t("aboutNotYet"), "about-last-check")}
          {s?.folderProblem && s.settings.mode !== "off" && <p className="hint about-folder-problem">{t(folderProblemKey(s.folderProblem), { when: when(s.lastCheck) })}</p>}
          {where && row("aboutLog", <PathValue path={where.updateLog} />, "about-log")}
          {row("aboutDisplay", t("aboutEngine", { engine: engineName(), where: t(shown) }), "about-engine")}
          <p className="hint about-source">{t("aboutSource")} <bdi dir="ltr">github.com/DavidAlpert11/SignalViewer</bdi></p>
          {res && <p className={`hint about-check-result${res.error ? " bad" : ""}`} role="status">{res.text}</p>}
        </div>
        <div className="dialog-foot about-foot">
          <button className="btn outline about-guide" onClick={openUpdatesGuide}>{t("upgGuideLink")}</button>
          <button className="btn outline about-settings" onClick={() => { close(); openUpdatesSettings(); }}>{t("aboutSettings")}</button>
          {s && !s.noUpdates && <button className="btn primary about-check" disabled={busy} onClick={() => { void check(); }}>
            {t(busy ? "upgChecking" : "upgCheckNow")}</button>}
        </div>
      </div>
    </div>
  );
}
