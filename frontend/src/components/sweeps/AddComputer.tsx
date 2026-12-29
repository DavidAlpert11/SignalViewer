/* RMT-1 *Add a computer...*: another computer that sees the study's folder and lets this one in by the user's own SSH. Checked before
   it is added - each thing said by itself - and nothing here asks for a password or a key. */
import { useState } from "react";
import { useT, type TKey } from "../../i18n";
import { pickPath } from "../../store";
import { addFar, checkFar, FAR_STEPS, folderFor, removeFar, stepWords, type FarReq, type FarStep, type FarView } from "../../far";
import { refusedWords } from "../../sweeps/farWords";
import { notify } from "../../sweeps/notify";
import { useEscape } from "../Overlays";
import "../../styles/sweeps_far.css";

const COMMAND = "signalviewer-cli study";

/** of: one of the list, looked at again; path: the study's file ("": not saved yet); onDone: it is in the list by this name. */
export function AddComputer({ of, path, onDone, onClose }: { of?: FarView; path: string; onDone: (name: string) => void; onClose: () => void }) {
  const t = useT();
  useEscape(onClose);
  const home = path.replace(/[\\/][^\\/]*$/, "");
  const pair = of && folderFor(of.folders, path);
  const [d, setD] = useState<Required<Omit<FarReq, "study_path">>>({ name: of?.name ?? "", ssh: of?.ssh ?? "", command: of?.command ?? COMMAND, here: pair?.here ?? home, there: pair?.there ?? "" });
  const [steps, setSteps] = useState<FarStep[] | null>(null);
  const [ok, setOk] = useState(false);
  const [busy, setBusy] = useState(false);
  const put = (x: Partial<typeof d>) => { setD({ ...d, ...x }); if (!("name" in x)) { setSteps(null); setOk(false); } };
  const full = !!(d.name.trim() && d.ssh.trim() && d.command.trim() && d.here.trim() && d.there.trim());
  const run = async (f: () => Promise<void>) => { setBusy(true); try { await f(); } catch (e) { notify(refusedWords(t, e as Error), "error"); } finally { setBusy(false); } };
  const check = () => run(async () => {
    setSteps([]);
    setOk(false);
    try { const got = await checkFar({ ...d, study_path: path || null }); setSteps(got.steps); setOk(got.ok); } catch (e) { setSteps(null); throw e; }
  });
  const add = () => run(async () => { await addFar(d); notify(t("farAdded", { name: `\u2068${d.name.trim()}\u2069` })); onDone(d.name.trim()); });
  const forget = () => run(async () => { await removeFar(of!.name); onClose(); });
  const pick = async () => { const got = await pickPath({ mode: "folder", title: t("farHere"), startIn: d.here || undefined }); if (got) put({ here: got }); };
  const field = (k: keyof typeof d, label: TKey, hint: TKey, ph: string, more?: React.ReactNode) => (
    <label className="afield"><span>{t(label)}</span>
      <span className="fa-line"><input type="text" className={`fa-${k}`} dir={k === "name" ? "auto" : "ltr"} spellCheck={false} value={d[k]} placeholder={ph} disabled={busy || (k === "name" && !!of)}
        onChange={(e) => put({ [k]: e.target.value })} />{more}</span>
      <small className="hint">{t(hint)}</small></label>);
  const shown = FAR_STEPS.filter((k) => k !== "program" || path);
  return (
    <div className="scrim" onMouseDown={onClose}>
      <div className="dialog fa-dialog" role="dialog" aria-modal="true" aria-label={t("farTitle")} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t("farTitle")}</h2></div>
        <form className="fa-form" onSubmit={(e) => { e.preventDefault(); if (ok) void add(); else if (full && !busy) void check(); }}>
          <div className="dialog-pad">
            <p className="hint">{t("farIntro")}</p>
            <div className="fa-two">
              {field("name", "farName", "farNameHint", "labpc")}
              {field("ssh", "farSsh", "farSshHint", "me@10.0.0.7")}
            </div>
            {field("command", "farCommand", "farCommandHint", COMMAND)}
            {field("here", "farHere", "farHereHint", home, <button type="button" className="btn outline sm" disabled={busy} onClick={() => { void pick(); }}>{t("foBrowse")}</button>)}
            {field("there", "farThere", "farThereHint", "/mnt/lab")}
            {steps && <ul className="fa-steps" aria-live="polite" ref={(el) => el?.scrollIntoView({ block: "nearest" })}>{shown.map((k) => {
              const s = steps.find((x) => x.key === k), state = s ? (s.ok ? "ok" : k === "clock" || k === "program" ? "warn" : "no") : busy ? "wait" : "off";
              return <li key={k} data-step={k} data-state={state}><span className="fa-mark" aria-hidden="true">{{ ok: "✓", no: "✗", warn: "!", wait: "…", off: "–" }[state]}</span>
                <span>{s ? stepWords(t, s) : t(`farStep_${k}`)}</span></li>;
            })}</ul>}
            {ok && <p className="hint fa-new">{t("farNew")}</p>}
          </div>
          <div className="dialog-foot">
            {of && <button type="button" className="btn outline fa-remove" disabled={busy} onClick={() => { void forget(); }}>{t("farRemove")}</button>}
            <span className="spacer" />
            <button type="button" className="btn outline" onClick={onClose}>{t("cancel")}</button>
            {ok ? <button type="submit" className="btn primary fa-add" disabled={busy}>{t(of ? "farKeep" : "farAdd")}</button>
              : <button type="submit" className="btn primary fa-check" disabled={!full || busy}>{t(busy ? "farChecking" : "farCheck")}</button>}
          </div>
        </form>
      </div>
    </div>
  );
}
