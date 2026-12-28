/* SM-E19 / SWP-3 (owner, 2026-12-28: "some ready examples like -o and so on that can already be picked"): the row under
   the command's line - *Start from* while there is no argument (whole lines for the usual cases), then the ready
   arguments, each pressed into the line at the caret and pressed again out of it; the rarer placeholders, another study's
   set-up and a pasted line at its end. Each is one edit of the study (one Undo). The logic is sweeps/commandPresets.ts. */
import { useT, type TKey } from "../../i18n";
import { useApp, type MenuItem } from "../../store";
import { applyPreset, inLine, insertAt, insertItems, looksLike, presets, readyArgs, takeOut, type InsertItem, type Preset, type Ready } from "../../sweeps/commandPresets";
import { useSample } from "../../sweeps/commands";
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

/** A ready line taken, around the program there is; none yet: its name is what is left to give. */
const takePreset = (p: Preset): void => {
  const had = !!splitProgram(now().launcher?.submit ?? []).program.length;
  editStudy((x) => applyPreset(x, p));
  if (!had) selectProgram();
};

/** caret: where the caret was when the command field was left (null: never in it) - where a ready argument goes;
 *  onCaret: where it is after one of these put it somewhere. */
export function ReadyArgs({ k, caret, onCaret }: { k: number; caret: () => [number, number] | null; onCaret: (at: [number, number] | null) => void }) {
  const t = useT();
  const study = useStudyPanel((x) => x.study);
  const sample = useSample(k);
  if (!study) return null;
  const pc = runWhere(study) === "pc";
  const rest = restText(study);
  const write = (text: string, at: number) => {
    editStudy((x) => setRest(x, text));
    onCaret([at, at]);
  };
  const putIn = (piece: string) => insertAt(field()?.value ?? restText(now()), piece, caret()?.[0] ?? null, caret()?.[1] ?? null);
  const press = (r: Ready) => {
    const text = restText(now());
    if (inLine(text, r)) { const out = takeOut(text, r); write(out, out.length); }
    else { const x = putIn(r.piece); write(x.text, x.caret); }
  };
  const tip = (r: Ready) => `${r.piece}\n${t("rxArgSample", { v: looksLike(r.piece, sample) })}\n${t(inLine(rest, r) ? "rxArgOut" : "rxArgIn")}`;
  // a menu under its button (the click's own place would cover the button)
  const row = (x: InsertItem): MenuItem => ({ label: x.column ? t("suInsValue", { n: x.name }) : t(`suIns_${x.name}` as TKey), keys: `{{${x.name}}}`,
    run: () => { const r = putIn(`{{${x.name}}}`); write(r.text, r.caret); select(r.caret, r.caret); } });
  const insert = (e: React.MouseEvent) => {
    const box = e.currentTarget.getBoundingClientRect();
    const all = insertItems(study);
    const of = (g: InsertItem["group"]) => all.filter((x) => x.group === g).map(row);
    const inputs = of("input"), more = of("more");
    useApp.setState({ menu: { x: box.left, y: box.bottom + 2, items: [...of("main"), ...(inputs.length ? [{ label: t("suInsInput"), run: () => undefined, items: inputs }] : []), ...of("mc"), ...of("files"),
      ...(more.length ? [{ label: t("suInsMore"), run: () => undefined, items: more }] : [])] } });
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
        <span className="card-meta">{t("rxArgs")}</span>
        {readyArgs(study).map((r) => <button key={r.id} className="su-arg" data-arg={r.id} aria-pressed={inLine(rest, r)} title={tip(r)}
          onClick={() => press(r)}>{t(`rxArg_${r.id}` as TKey)}</button>)}
        <button className="su-arg more su-ins" aria-haspopup="menu" title={t("suInsTip")} onClick={insert}>{t("suIns")} ▾</button>
        <span className="spacer" />
        {!study.launcher?.submit?.length && pc && <button className="linklike su-paste" onClick={() => useSweeps.setState({ pasteOpen: true })}>{t("rxPasteLine")}</button>}
        {/* how another study runs, or a saved set-up: its *run* part is ticked there (SetupDialog) */}
        <button className="linklike su-from-setup" title={t("rxFromSetupTip")} onClick={() => useSweeps.setState({ templatesOpen: true })}>{t("rxFromSetup")}</button>
      </div>
    </>
  );
}
