/* UP4: the notice at start - a newer version (Update now / Later / Skip this version; a required one has neither Later
   nor Skip; pip shows its command), then the copy / download with its progress, the apply, and any failure with what to
   do. Also the message the last update left (it worked, or it failed and the old version still runs). Its own small card,
   not a toast: it has three buttons and progress, and it must not time out (contracts_up_mr.md, note 5). */
import { useState } from "react";
import { api } from "../api";
import { copyText } from "../errorReport";
import { useT } from "../i18n";
import { useApp } from "../store";
import { cancelFetch, dismissMessage, offerButtons, skipVersion, updateLater, updateNow } from "../updates";

export default function UpdateNotice() {
  const t = useT();
  const n = useApp((s) => s.upgNotice);
  const cur = useApp((s) => s.upgVersion);
  const kind = useApp((s) => s.upgState?.kind);
  const [copied, setCopied] = useState(false);
  if (!n) return null;
  if (n.step === "message") {
    const m = n.message;
    return (
      <div className={`upg-notice upg-message ${m.ok ? "ok" : "bad"}`} role={m.ok ? "status" : "alert"}>
        <p className="upg-text">{m.ok ? t("upgMsgOk", { v: m.version }) : t("upgMsgFailed", { v: m.version, from: m.from, msg: m.message })}</p>
        {!m.ok && m.log && <p className="hint upg-log">{t("upgMsgLog", { log: "" })}<bdi dir="ltr" className="upg-log-path">{m.log}</bdi></p>}
        <div className="upg-buttons">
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
        {/* UPp: an install this user cannot update - what to do, and where the new file is (no Update now) */}
        {b.admin && <div className="upg-admin"><p className="hint">{t(kind === "windows-x64-installer" ? "upgAdmin_installer" : "upgAdmin_portable")}</p>
          {o.adminPath && <code dir="ltr" className="upg-admin-path">{o.adminPath}</code>}
          {o.adminPath && <button className="btn sm outline upg-admin-copy" onClick={async () => { setCopied(await copyText(o.adminPath ?? "")); }}>{t(copied ? "upgCopied" : "upgAdminCopy")}</button>}</div>}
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
          <span className="upg-phase">{t(n.phase === "download" ? "upgPhase_download" : n.phase === "check" ? "upgPhase_check" : "upgPhase_copy", { v: o.version, pct })}</span>
          <button className="btn sm outline upg-cancel" onClick={cancelFetch}>{t("cancel")}</button>
        </div>
        <div className="bar" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={pct} aria-label={t("upgNow")}>
          <span style={{ width: `${Math.max(2, pct)}%` }} />
        </div>
      </>}
      {n.step === "apply" && <p className="hint upg-applying">{t("upgApplying", { v: o.version })}</p>}
      {n.step === "done" && <p className="upg-done" data-dry-run={n.dryRun ? "1" : ""} data-closing={n.closing}>
        {n.dryRun ? t("upgDryRun", { v: o.version }) : t(n.closing === "server" ? "upgClosingServer" : "upgClosingWindow", { v: o.version })}</p>}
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
