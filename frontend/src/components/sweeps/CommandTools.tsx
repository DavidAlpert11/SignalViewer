/* SM-E19 (owner, 2026-12-22: "ready options for the command, so the user need not remember the format"): the helpers of
   the command's field - *Start from* (ready commands made from this study's columns and its program word), *Insert* (a
   placeholder by what it means, put in at the caret), and the way to the saved set-ups, for how another study runs. Each
   is one edit of the study (one Undo). The logic is sweeps/commandPresets.ts. */
import { useT } from "../../i18n";
import { useApp, type MenuItem } from "../../store";
import { applyPreset, insertAt, insertItems, presets, type InsertItem, type Preset } from "../../sweeps/commandPresets";
import { notify } from "../../sweeps/notify";
import { runWhere } from "../../sweeps/setup";
import { restText, setRest, splitProgram } from "../../sweeps/program";
import { useSweeps } from "../../sweeps/state";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";

const field = (): HTMLTextAreaElement | null => document.querySelector<HTMLTextAreaElement>(".sw-run .su-command");
/** The command field focused with this selection - after the edit has redrawn it. */
const select = (a: number, b: number): void => { window.setTimeout(() => { const el = field(); el?.focus(); el?.setSelectionRange(a, b); }, 40); };
/** The program's field focused, its text selected: typing replaces it. */
const selectProgram = (): void => { window.setTimeout(() => { const el = document.querySelector<HTMLInputElement>(".sw-run .su-program"); el?.focus(); el?.select(); }, 40); };
const now = () => useStudyPanel.getState().study!;

/** A ready command taken, around the program there is; none yet: its name is what is left to give. */
const takePreset = (p: Preset): void => {
  const had = !!splitProgram(now().launcher?.submit ?? []).program.length;
  editStudy((x) => applyPreset(x, p));
  if (!had) selectProgram();
};

/** No command yet (the owner, 2026-12-23: he had to build it from memory - the ready ones were behind a button he did
 *  not notice): the ready commands themselves, each with its whole text, one click to take. Once there is a command
 *  they are under *Start from*. */
export function ReadyCommands() {
  const t = useT();
  const study = useStudyPanel((x) => x.study);
  if (!study || runWhere(study) !== "pc" || restText(study) || study.history?.length) return null;
  return (
    <div className="su-ready" role="group" aria-label={t("suReadyTitle")}>
      <span className="card-meta">{t("suReadyTitle")}</span>
      {presets(study).map((p) => <button key={p.id} className="su-ready-cmd" data-preset={p.id} onClick={() => takePreset(p)}>
        <span>{t(`suPre_${p.id}`)}</span><code dir="ltr">{p.command}</code></button>)}
    </div>
  );
}

/** caret: where the caret was when the command field was left (null: never in it) - where Insert puts its text;
 *  onCaret: where it is after one of these put it somewhere. */
export function CommandTools({ caret, onCaret }: { caret: () => [number, number] | null; onCaret: (at: [number, number] | null) => void }) {
  const t = useT();
  const study = useStudyPanel((x) => x.study);
  if (!study) return null;
  const pc = runWhere(study) === "pc";
  // a menu under its button (the click's own place would cover the button)
  const under = (box: DOMRect, items: MenuItem[]) => useApp.setState({ menu: { x: box.left, y: box.bottom + 2, items } });
  const take = (p: Preset) => {
    const had = !!now().launcher?.submit?.length;
    takePreset(p);
    if (had) notify(t("suPreReplaced"));
    onCaret(null);
  };
  const put = (name: string) => {
    const text = field()?.value ?? restText(now());
    const r = insertAt(text, `{{${name}}}`, caret()?.[0] ?? null, caret()?.[1] ?? null);
    editStudy((x) => setRest(x, r.text));
    onCaret([r.caret, r.caret]);
    select(r.caret, r.caret);
  };
  const row = (x: InsertItem): MenuItem => ({ label: x.column ? t("suInsValue", { n: x.name }) : t(`suIns_${x.name}` as never), keys: `{{${x.name}}}`, run: () => put(x.name) });
  const insert = (e: React.MouseEvent) => {
    const box = e.currentTarget.getBoundingClientRect();
    const all = insertItems(study);
    const of = (g: InsertItem["group"]) => all.filter((x) => x.group === g).map(row);
    const inputs = of("input"), more = of("more");
    under(box, [...of("main"), ...(inputs.length ? [{ label: t("suInsInput"), run: () => undefined, items: inputs }] : []), ...of("mc"), ...of("files"),
      ...(more.length ? [{ label: t("suInsMore"), run: () => undefined, items: more }] : [])]);
  };
  return (
    <div className="su-cmd-tools" role="toolbar" aria-label={t("suBlockCommand")}>
      {pc && !!study.launcher?.submit?.length && <button className="btn outline sm su-pre" aria-haspopup="menu" title={t("suPreTip")}
        onClick={(e) => under(e.currentTarget.getBoundingClientRect(), presets(study).map((p) => ({ label: t(`suPre_${p.id}`), title: p.command, run: () => take(p) })))}>{t("suPre")} ▾</button>}
      <button className="btn outline sm su-ins" aria-haspopup="menu" title={t("suInsTip")} onClick={insert}>{t("suIns")} ▾</button>
      {/* how another study runs, or a saved set-up: its *run* part is ticked there (SetupDialog) */}
      <button className="btn outline sm su-from-setup" title={t("rxFromSetupTip")} onClick={() => useSweeps.setState({ templatesOpen: true })}>{t("rxFromSetup")}</button>
    </div>
  );
}
