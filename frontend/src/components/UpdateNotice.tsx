/* UP4: the notice at start - a newer version (Update now / Later / Skip this version; a required one has neither Later
   nor Skip; pip shows its command), then the copy / download with its progress, the apply, and any failure with what to
   do. Also the message the last update left (it worked, or it failed and the old version still runs). Its own small card,
   not a toast: it has three buttons and progress, and it must not time out (contracts_up_mr.md, note 5). */
import { useState } from "react";
import { api } from "../api";
import { copyText } from "../errorReport";
import { useT } from "../i18n";
import { useApp } from "../store";
import { cancelFetch, dismissMessage, isManual, manualKey, offerButtons, retryUpdate, revealPath, skipVersion, updateLater, updateNow } from "../updates";

/** U4: the kinds Update now closes and starts again (the notice says so before the click) */
const RESTARTS = ["windows-x64-installer", "windows-x64-portable", "linux-x64-portable", "macos-arm64-portable"];

/** UPl item 7: a path the notice gives - with Copy and Open folder beside it (the server opens only the update's own
 *  folders, through the app's one way of opening a folder) */
function PathRow({ path, cls }: { path: string; cls: string }) {
  const t = useT();
  const [copied, setCopied] = useState(false);
  return (
    <div className={`upg-path-row ${cls}`}>
      <code dir="ltr" className="upg-path">{path}</code>
      <button className="btn sm outline upg-path-copy" onClick={async () => { setCopied(await copyText(path)); }}>{t(copied ? "upgCopied" : "upgCopy")}</button>
      <button className="btn sm outline upg-path-open" onClick={() => { void revealPath(path); }}>{t("upgOpenFolder")}</button>
    </div>
  );
}

export default function UpdateNotice() {
  const t = useT();
  const n = useApp((s) => s.upgNotice);
  const cur = useApp((s) => s.upgVersion);
  const kind = useApp((s) => s.upgState?.kind);
  const pending = useApp((s) => s.upgState?.pending);
  const [copied, setCopied] = useState(false);
  if (!n) return null;
  if (n.step === "message") {
    const m = n.message;
    // UPl: a folder in use is not a failure - the update waits for the next start (calm, no log)
    const tone = m.ok ? "ok" : m.pending ? "pending" : "bad";
    return (
      <div className={`upg-notice upg-message ${tone}`} role={tone === "bad" ? "alert" : "status"}>
        <p className="upg-text">{m.ok ? t("upgMsgOk", { v: m.version })
          : m.pending ? (pending && !pending.waiting ? t("upgPendingStopped", { v: m.version, tries: pending.tries }) : t("upgMsgPending", { v: m.version }))
            : t(m.version === cur ? "upgMsgFailedNewRuns" : "upgMsgFailed", { v: m.version, from: m.from, msg: m.message })}</p>
        {!m.ok && !m.pending && m.path && <><p className="hint upg-run-by-hand">{t("upgMsgRunByHand")}</p><PathRow path={m.path} cls="upg-msg-path" /></>}
        {!m.ok && !m.pending && m.log && <><p className="hint upg-log">{t("upgMsgLog", { log: "" })}</p><PathRow path={m.log} cls="upg-log-path" /></>}
        <div className="upg-buttons">
          <span className="upg-gap" />
          {/* DS1: what the new version brought - in the app (offline), not the online Releases page */}
          {m.ok && <button className="btn outline upg-msg-whats-new" onClick={() => useApp.setState({ capsOpen: true, capsTab: "new" })}>{t("upgMsgWhatsNew")}</button>}
          {m.canRetry && <button className="btn outline upg-msg-retry" onClick={() => { void retryUpdate(m.version); }}>{t("upgRetry")}</button>}
          <button className="btn primary upg-dismiss" onClick={() => { void dismissMessage(); }}>{t("upgDismiss")}</button>
        </div>
      </div>
    );
  }
  const o = n.offer;
  const pct = n.step === "fetch" ? Math.round(n.progress * 100) : 0;
  const whatsNew = async () => {
    try {
      const r = await api.openReleases();
      useApp.getState().toast({ kind: "info", text: t(r.opened ? "releasesOpened" : "releasesOpenHere", { url: o.notes || r.url, v: cur }), ms: r.opened ? 10000 : 20000 });
    } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
  };
  const b = offerButtons(o);
  return (
    <div className={`upg-notice upg-step-${n.step}${o.required ? " required" : ""}`} role="status" aria-live="polite" data-version={o.version}>
      <p className="upg-text">{t("upgAvailable", { v: o.version, cur })}
        {o.required && <> <strong className="upg-required">{t("upgRequired")}</strong></>}
        {o.skipped && <> <span className="hint">{t("upgSkippedNote")}</span></>}</p>
      {n.step === "offer" && <>
        {n.note && <p className="hint upg-note">{n.note}</p>}
        {b.pip && <div className="upg-pip"><p className="hint">{t("upgPip")}</p>
          <code dir="ltr" className="upg-pip-cmd">{o.pipCommand}</code>
          <button className="btn sm outline upg-pip-copy" onClick={async () => { setCopied(await copyText(o.pipCommand ?? "")); }}>{t(copied ? "upgCopied" : "upgCopy")}</button></div>}
        {/* UPp / UPl: the app's folder is not writable - said before Update now (Windows' approval, or a manual install) */}
        {b.admin && <p className="hint upg-admin">{t(kind === "windows-x64-installer" ? "upgAdmin_elevate" : "upgAdmin_manual")}</p>}
        {b.now && kind && RESTARTS.includes(kind) && !isManual(kind, o) && <p className="hint upg-restart-note">{t("upgRestartNote")}</p>}
        <div className="upg-buttons">
          {o.notes && <button className="linklike upg-whats-new" onClick={() => { void whatsNew(); }}>{t("upgWhatsNew")}</button>}
          <span className="upg-gap" />
          {b.skip && <button className="btn outline upg-skip" onClick={() => { void skipVersion(o.version); }}>{t("upgSkip")}</button>}
          {b.later && <button className="btn outline upg-later" onClick={updateLater}>{t("upgLater")}</button>}
          {b.now && <button className="btn primary upg-now" onClick={() => { void updateNow(o); }}>{t("upgNow")}</button>}
        </div>
      </>}
      {n.step === "fetch" && <>
        <div className="upg-progress-line">
          <span className="upg-phase">{t(n.phase === "download" ? "upgPhase_download" : n.phase === "check" ? "upgPhase_check"
            : n.phase === "extract" ? "upgPhase_extract" : "upgPhase_copy", { v: o.version, pct })}</span>
          <button className="btn sm outline upg-cancel" onClick={cancelFetch}>{t("cancel")}</button>
        </div>
        <div className="bar" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={pct} aria-label={t("upgNow")}>
          <span style={{ width: `${Math.max(2, pct)}%` }} />
        </div>
      </>}
      {n.step === "apply" && <p className="hint upg-applying">{t("upgApplying", { v: o.version })}</p>}
      {n.step === "done" && <p className="upg-done" data-dry-run={n.dryRun ? "1" : ""} data-closing={n.closing}>
        {n.dryRun ? t("upgDryRun", { v: o.version }) : t(n.closing === "server" ? "upgClosingServer" : "upgClosingWindow", { v: o.version })}</p>}
      {n.step === "manual" && <>
        <p className="hint upg-manual">{t(manualKey(n.manual.path), { v: o.version })}</p>
        <PathRow path={n.manual.path} cls="upg-manual-path" />
        <div className="upg-buttons">
          <span className="upg-gap" />
          <button className="btn outline upg-close" onClick={updateLater}>{t("upgClose")}</button>
        </div>
      </>}
      {n.step === "error" && <>
        <p className="upg-error" role="alert">{t("upgFetchFailed", { v: o.version, err: withStop(n.error) })}</p>
        <div className="upg-buttons">
          <span className="upg-gap" />
          {!o.required && <button className="btn outline upg-close" onClick={updateLater}>{t("upgClose")}</button>}
          <button className="btn primary upg-retry" onClick={() => { void updateNow(o); }}>{t("upgRetry")}</button>
        </div>
      </>}
    </div>
  );
}

/** "the file is damaged" -> "the file is damaged." - the message goes on with another sentence */
function withStop(s: string): string {
  const x = s.trim();
  return /[.!?…]$/.test(x) ? x : `${x}.`;
}
