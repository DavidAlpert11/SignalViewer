/* 1.50: the thresholds the automatic checks judge this file by, said where their findings are (the Checks panel) -
   the app's Settings, or the recording's own thresholds file (`<name>.thresholds.json`, or `thresholds.json` in its
   folder), which comes before them. The file is kept, updated and removed from here; its numbers are changed in
   Settings ▸ Events found by themselves (the one place a threshold is set). */
import { useEffect, useState } from "react";
import { api, type ThresholdsInfo } from "../api";
import { AUTO_ROWS, chainOpts, type AutoSettings } from "../autoSettings";
import { fmtNum, useT, type TKey } from "../i18n";
import { flushPrefs } from "../prefs";
import { useApp } from "../store";

const SHOWN = 6;
const base = (p: string) => p.slice(Math.max(p.lastIndexOf("/"), p.lastIndexOf("\\")) + 1);

export function ChecksThresholds({ runId, runKey, onChanged }: { runId: string; runKey: string; onChanged: () => void }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const auto = useApp((s) => s.autoEvents);
  const [info, setInfo] = useState<ThresholdsInfo | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let gone = false;
    void flushPrefs().then(() => api.runThresholds(runId)).then((r) => { if (!gone) setInfo(r); }).catch(() => { if (!gone) setInfo(null); });
    return () => { gone = true; };
  }, [runId, runKey, auto]);
  if (!info) return null;
  const mine = chainOpts(auto);
  const run = (p: Promise<ThresholdsInfo>, done: TKey) => {
    setBusy(true);
    p.then((r) => { setInfo(r); onChanged(); useApp.getState().toast({ kind: "info", text: t(done, { file: base(r.file ?? r.wouldWrite ?? "") }) }); })
      .catch((e: unknown) => useApp.getState().toast({ kind: "error", text: e instanceof Error ? e.message : String(e) }))
      .finally(() => setBusy(false));
  };
  const unit = (k: string) => AUTO_ROWS.find((r) => r.k === k)?.unit ?? "";
  const val = (k: string, v: number) => (k === "modelSigns" ? t(v ? "chkThrOn" : "chkThrOff") : `${fmtNum(v, lang, 6)}${unit(k) ? `${unit(k).startsWith("°") ? "" : " "}${unit(k)}` : ""}`);
  const label = (k: string) => t(`setAuto_${k}` as TKey).replace(/[\s:־-]+$/, "");
  const fileName = info.file ? base(info.file) : "";
  const ft = info.fileThresholds;
  const diff = ft ? Object.keys(ft).filter((k) => k in mine && Math.abs(ft[k] - mine[k]) > 1e-12) : [];
  const nChanged = Object.keys(info.changed).length;
  const take = () => {
    if (!ft) return;
    const next: Record<string, number | boolean> = {};
    for (const [k, v] of Object.entries(ft)) if (k in auto) next[k] = typeof auto[k as keyof AutoSettings] === "boolean" ? !!v : v;
    useApp.setState({ autoEvents: { ...auto, ...next, vehicle: (info.fileVehicle ?? "generic") as AutoSettings["vehicle"] } as AutoSettings });
    useApp.getState().toast({ kind: "info", text: t("chkThrTaken", { file: fileName }) });
  };
  return (
    <section className="checks-sec chk-thr" aria-label={t("chkThr")} data-thr-file={fileName} data-thr-changed={nChanged} data-thr-diff={diff.length}>
      <h3 className="eyebrow">{t("chkThr")}</h3>
      {info.error && <p className="empty-state"><span>{t("chkThrBroken", { why: info.error })}</span></p>}
      {info.vehicle && info.vehicle !== "generic" && <p className="card-meta chk-thr-vehicle" data-vehicle={info.vehicle}>{t("chkThrVehicle", { kind: t(`setVehicle_${info.vehicle}` as TKey) })}</p>}
      {info.file && !info.error ? (
        <>
          <p className="card-meta" title={info.file}>{t(info.own ? "chkThrFile" : "chkThrFolder", { file: fileName })}</p>
          <p className="card-meta">{diff.length ? t("chkThrDiff", { n: diff.length }) : t("chkThrSame")}</p>
          {diff.length > 0 && (
            <ul className="chk-thr-list">
              {diff.slice(0, SHOWN).map((k) => <li key={k} data-thr={k}>{label(k)}: <bdi dir="ltr">{val(k, ft![k])}</bdi> ({t("chkThrMine")}: <bdi dir="ltr">{val(k, mine[k])}</bdi>)</li>)}
              {diff.length > SHOWN && <li className="muted">{t("chkThrMore", { n: diff.length - SHOWN })}</li>}
            </ul>
          )}
          {info.unknown.length > 0 && <p className="card-meta">{t("chkThrUnknown", { list: info.unknown.join(", ") })}</p>}
        </>
      ) : (
        <p className="card-meta">{nChanged ? t("chkThrSettings", { n: nChanged }) : t("chkThrDefault")}</p>
      )}
      <div className="card-next chk-thr-actions">
        <button className="linklike" data-testid="thr-settings" onClick={() => useApp.setState({ settingsOpen: true, settingsSection: "auto" })}>{t("chkThrOpen")}</button>
        {info.file && !info.error && diff.length > 0 && (
          <button className="linklike" data-testid="thr-take" disabled={busy} title={t("chkThrTakeHint")} onClick={take}>{t("chkThrTake")}</button>)}
        {info.canKeep && (!info.file || info.error || diff.length > 0) && (
          <button className="linklike" data-testid="thr-keep" disabled={busy} title={t("chkThrKeepHint", { file: base(info.wouldWrite ?? "") })}
            onClick={() => run(api.keepThresholds(runId, mine, auto.vehicle), "chkThrKept")}>{t(info.file ? "chkThrWrite" : "chkThrKeep")}</button>)}
        {info.file && (
          <button className="linklike" data-testid="thr-remove" disabled={busy} title={t("chkThrRemoveHint", { file: fileName })}
            onClick={() => run(api.removeThresholds(runId), "chkThrRemoved")}>{t("chkThrRemove")}</button>)}
      </div>
    </section>
  );
}
