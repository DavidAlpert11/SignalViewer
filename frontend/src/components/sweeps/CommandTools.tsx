/* SM-E19 / SWP-3 / ONE-1 (owner, 2026-12-30: "what we wanted is only a line of how one of the runs will look"): under the
   command's line - *Start from* while there is no argument (whole lines for the usual cases), then one *Insert* menu: the
   usual arguments not in the line yet, and each {{...}} alone; another study's set-up and a pasted line at its end. Each is
   one edit of the study (one Undo). What they become is seen in run 1, under the line. The logic is sweeps/commandPresets.ts. */
import { flushSync } from "react-dom";
import { useT, type TKey } from "../../i18n";
import { useApp, type MenuItem } from "../../store";
import { applyPreset, inLine, insertArg, insertAt, insertItems, presets, readyArgs, type InsertItem, type Preset } from "../../sweeps/commandPresets";
import { notify } from "../../sweeps/notify";
import { runWhere } from "../../sweeps/setup";
import { restText, setRest, splitProgram } from "../../sweeps/program";
import { useSweeps } from "../../sweeps/state";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";

const field = (): HTMLTextAreaElement | null => document.querySelector<HTMLTextAreaElement>(".sw-run .su-command");
/** An edit, then at once - the screen redrawn - the caret where it left it. Never later by a timer: on a slow computer the timer fired
 *  after the caret was already put elsewhere (or another field typed in), and took it back. */
const editThen = (edit: () => void, sel: string, place: (el: HTMLInputElement | HTMLTextAreaElement) => void): void => {
  flushSync(edit);
  const el = document.querySelector<HTMLInputElement | HTMLTextAreaElement>(sel);
  el?.focus();
  if (el) place(el);
};
const now = () => useStudyPanel.getState().study!;

/** A ready line taken, around the program there is; none yet: its name is what is left to give. */
const takePreset = (p: Preset): void => {
  const had = !!splitProgram(now().launcher?.submit ?? []).program.length;
  const edit = () => editStudy((x) => applyPreset(x, p));
  if (had) edit();
  else editThen(edit, ".sw-run .su-program", (el) => el.select());       // typing replaces the preset's own name
};

/** caret: where the caret was when the command field was left (null: never in it) - where an argument goes;
 *  onCaret: where it is after one of these put it somewhere. */
export function InsertRow({ caret, onCaret }: { caret: () => [number, number] | null; onCaret: (at: [number, number] | null) => void }) {
  const t = useT();
  const study = useStudyPanel((x) => x.study);
  if (!study) return null;
  const pc = runWhere(study) === "pc";
  const rest = restText(study);
  const put = (piece: string, how: typeof insertAt) => {
    const x = how(field()?.value ?? restText(now()), piece, caret()?.[0] ?? null, caret()?.[1] ?? null);
    editThen(() => editStudy((y) => setRest(y, x.text)), ".sw-run .su-command", (el) => el.setSelectionRange(x.caret, x.caret));
    onCaret([x.caret, x.caret]);
  };
  const row = (x: InsertItem): MenuItem => ({ label: x.column ? t("suInsValue", { n: x.name }) : t(`suIns_${x.name}` as TKey), keys: `{{${x.name}}}`, run: () => put(`{{${x.name}}}`, insertAt) });
  // a menu under its button (the click's own place would cover the button)
  const insert = (e: React.MouseEvent) => {
    const box = e.currentTarget.getBoundingClientRect();
    const all = insertItems(study);
    const of = (...g: InsertItem["group"][]) => all.filter((x) => g.includes(x.group)).map(row);
    const under = (label: string, items: MenuItem[]): MenuItem[] => (items.length ? [{ label, run: () => undefined, items }] : []);
    const ready = readyArgs(study).filter((r) => !inLine(field()?.value ?? rest, r));
    useApp.setState({ menu: { x: box.left, y: box.bottom + 2, items: [
      ...ready.map((r) => ({ label: t(`rxArg_${r.id}` as TKey), keys: r.piece.length > 40 ? `${r.piece.split(" ").slice(0, 2).join(" ")} …` : r.piece, title: r.piece, run: () => put(r.piece, insertArg) })),
      ...under(t("rxNameAlone"), of("main", "mc", "files")), ...under(t("suInsInput"), of("input")), ...under(t("suInsMore"), of("more"))] } });
  };
  return (
    <>
      {!rest && <div className="su-ready" role="group" aria-label={t("rxStartFrom")}>
        <span className="card-meta">{t("rxStartFrom")}</span>
        {presets(study).map((p) => <button key={p.id} className="su-ready-cmd" data-preset={p.id} title={p.command}
          onClick={() => { takePreset(p); if (splitProgram(now().launcher?.submit ?? []).program.length) notify(t("rxStarted")); onCaret(null); }}>
          <span>{t(`rxStart_${p.id}` as TKey)}</span><code dir="ltr">{p.command}</code></button>)}
      </div>}
      <div className="su-args" role="toolbar" aria-label={t("rxArgs")}>
        <button className="btn outline sm su-ins" aria-haspopup="menu" title={t("suInsTip")} onClick={insert}>{t("suIns")} ▾</button>
        <span className="spacer" />
        {!study.launcher?.submit?.length && pc && <button className="linklike su-paste" onClick={() => useSweeps.setState({ pasteOpen: true })}>{t("rxPasteLine")}</button>}
        {/* how another study runs, or a saved set-up: its *run* part is ticked there (SetupDialog) */}
        <button className="linklike su-from-setup" title={t("rxFromSetupTip")} onClick={() => useSweeps.setState({ templatesOpen: true })}>{t("rxFromSetup")}</button>
      </div>
    </>
  );
}
