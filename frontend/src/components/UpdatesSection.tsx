/* UP3: Settings ▸ Updates, and the choices it shares with the first-start question (UpdatesAskDialog): how to look for
   new versions (in a folder - the default -, in a folder and online, not at all), the folder, the version you have and
   the kind of installation, and Check now. Saved by the server (contracts_up_mr.md §1: POST /api/updates/settings). */
import { marked } from "../i18n/drawn";
import { useEffect, useState } from "react";
import { api, type UpdatesMode } from "../api";
import { useT, type TKey } from "../i18n";
import { pickPath, useApp } from "../store";
import { cancelPending, checkUpdates, folderProblemKey, kindKey, noUpdatesKey, retryUpdate, saveUpdatesChoice, useOnlineOff, type CheckResult } from "../updates";
import { openUpdatesGuide } from "../updates";

/** The three ways and the folder (with Browse). Controlled: the parent saves (Settings at once, the question on OK). */
export function UpdateChoices({ mode, folder, onMode, onFolder, onFolderDone, onlineOff, name, pip = false }: {
  mode: UpdatesMode; folder: string; onMode: (m: UpdatesMode) => void; onFolder: (f: string) => void;
  /** the folder was typed and left, or picked: save it */
  onFolderDone: (f: string) => void; onlineOff: "" | TKey; name: string;
  /** a pip install: no folder applies (pip installs from PyPI) - online (GitHub says there is a newer version) or not at all */
  pip?: boolean;
}) {
  const t = useT();
  if (pip) {
    const on = mode === "folder+online";
    return (
      <div className="upg-choices" role="radiogroup" aria-label={t("upgHow")}>
        <label className={`acheck upg-mode upg-mode-folder-online${onlineOff ? " off" : ""}`}>
          <input type="radio" name={name} checked={on} disabled={!!onlineOff} onChange={() => onMode("folder+online")} /> {t("upgModeOnlinePip")}
        </label>
        {onlineOff && <small className="hint upg-online-off">{t(onlineOff)}</small>}
        <label className="acheck upg-mode upg-mode-off">
          <input type="radio" name={name} checked={!on} onChange={() => onMode("off")} /> {t("upgModeOff")}
        </label>
      </div>
    );
  }
  const opt = (m: UpdatesMode, label: TKey, disabled = false) => (
    <label className={`acheck upg-mode upg-mode-${m.replace("+", "-")}${disabled ? " off" : ""}`}>
      <input type="radio" name={name} value={m} checked={mode === m} disabled={disabled} onChange={() => onMode(m)} /> {t(label)}
    </label>
  );
  const pick = async () => {
    const f = await pickPath({ mode: "folder", title: t("upgFolder"), startIn: folder.trim() || undefined });
    if (f) { onFolder(f); onFolderDone(f); }
  };
  return (
    <div className="upg-choices" role="radiogroup" aria-label={t("upgHow")}>
      {opt("folder", "upgModeFolder")}
      <div className="upg-folder">
        <input className="upg-folder-input" dir="ltr" value={folder} aria-label={t("upgFolder")} placeholder={t("upgFolder")}
          disabled={mode === "off"} onChange={(e) => onFolder(e.target.value)} onBlur={(e) => onFolderDone(e.target.value.trim())}
          onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }} />
        <button className="btn sm outline upg-folder-pick" disabled={mode === "off"} onClick={() => { void pick(); }}>{t("upgFolderPick")}</button>
      </div>
      {opt("folder+online", "upgModeFolderOnline", !!onlineOff)}
      {onlineOff && <small className="hint upg-online-off">{t(onlineOff)}</small>}
      {opt("off", "upgModeOff")}
    </div>
  );
}

/** a time of the last scan, in the user's locale (isolated left-to-right inside a Hebrew sentence) */
const when = (at: number | null | undefined) => (at ? marked`\u2066${new Date(at * 1000).toLocaleString()}\u2069` : "…");

/** Settings ▸ Updates. Its rows are direct children of the settings body (the dialog's filter hides row by row). */
export default function UpdatesSection() {
  const t = useT();
  const s = useApp((x) => x.upgState);
  const version = useApp((x) => x.upgVersion);
  const [mode, setMode] = useState<UpdatesMode>(s?.settings.mode ?? "folder");
  const [folder, setFolder] = useState(s?.settings.folder ?? "");
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<CheckResult | null>(null);
  const onlineOff = useOnlineOff(s);
  const pip = s?.kind === "pip";
  // fresh from the server each time Settings opens (Network's offline choice may have changed what is allowed)
  useEffect(() => {
    api.updatesState().then((x) => {
      useApp.setState({ upgState: x, upgVersion: x.version });
      setMode(x.settings.mode); setFolder(x.settings.folder);
    }).catch(() => {});
  }, []);
  const save = (c: { mode?: UpdatesMode; folder?: string }) => { void saveUpdatesChoice(c); };
  const check = async () => {
    setBusy(true); setRes(null);
    try { setRes(await checkUpdates(true, false)); } finally { setBusy(false); }
  };
  return (<>
    <h3 className="set-group-title" data-sec="updates">{t("upgGroup")}</h3>
    <p className="hint upg-guide-link"><button className="linklike" onClick={openUpdatesGuide}>{t("upgGuideLink")}</button></p>{/* UG: docs/updates.md */}
    <div className="set-row upg-version-row"><span>{t("upgVersion")}{s && <small className="upg-kind">{t("upgKind")}: {t(kindKey(s.kind))}</small>}</span>
      <bdi className="upg-version-value" dir="ltr">{version || "…"}</bdi></div>
    {s?.noUpdates ? <p className="hint upg-no-updates">{t(noUpdatesKey(s.noUpdatesReason))}</p> : s && <>
      <div className="set-row upg-how"><span>{t("upgHow")}<small>{t("upgHowHint")}</small></span>
        <UpdateChoices name="upg-set-mode" mode={mode} folder={folder} onlineOff={onlineOff} pip={pip}
          onMode={(m) => { setMode(m); save({ mode: m, folder }); }} onFolder={setFolder}
          onFolderDone={(f) => { if (f !== s.settings.folder) save({ folder: f }); }} /></div>
      {/* pip installs from PyPI with its own checks: no folder, no package signature here */}
      {pip ? <p className="hint upg-pip-hint">{t("upgPipHint")}</p> : <>
        <p className="hint upg-folder-hint">{t("upgFolderHint")}</p>
        {/* SEC2: whom an update is trusted by - the release signature, or the checksum and the folder */}
        <p className={`hint upg-signature ${s.signature === "required" ? "signed" : "unsigned"}`}>{t(s.signature === "required" ? "upgSigned" : "upgUnsigned")}</p>
        {/* calm, here only - never a message at start for a folder problem */}
        {s.folderProblem && mode !== "off" && <p className="hint upg-folder-problem">{t(folderProblemKey(s.folderProblem), { when: when(s.lastCheck) })}</p>}
      </>}
      {s.lastCheck ? <p className="hint upg-last-check">{t("upgLastCheck", { when: when(s.lastCheck) })}</p> : null}
      {s.nextCheck && mode !== "off" ? <p className="hint upg-next-check">{t((s.failures ?? 0) >= (s.failuresWeekly ?? 3) ? "upgNextCheckWeekly" : "upgNextCheck",
        { when: when(s.nextCheck), n: s.failures ?? 0 })}</p> : null}
    </>}
    {/* UPl: an update that waits for its folder to be free - already approved by its Update now; Cancel drops it,
        Try again (after the automatic tries stopped) runs it now */}
    {s?.pending && <div className="set-row upg-pending-row" role="status"><span className="upg-pending-text">
        {t(s.pending.waiting ? "upgPending" : "upgPendingStopped", { v: s.pending.version, tries: s.pending.tries, max: s.pending.maxTries })}</span>
      <span className="upg-pending-buttons">
        {!s.pending.waiting && <button className="btn sm outline upg-pending-retry" onClick={() => { void retryUpdate(s.pending?.version ?? ""); }}>{t("upgRetry")}</button>}
        <button className="btn sm outline upg-pending-cancel" onClick={() => { void cancelPending(); }}>{t("upgPendingCancel")}</button>
      </span></div>}
    {s && !s.noUpdates && <div className="set-row upg-check"><span>
        {res && <small className={`upg-check-result${res.error ? " bad" : ""}`} role="status">{res.text}</small>}</span>
      <button className="btn sm outline upg-check-now" disabled={busy} onClick={() => { void check(); }}>{t(busy ? "upgChecking" : "upgCheckNow")}</button></div>}
  </>);
}
