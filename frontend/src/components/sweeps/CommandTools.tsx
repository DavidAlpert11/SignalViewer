/* SM-E19 / SWP-3 (owner, 2026-12-28: "some ready examples like -o and so on that can already be picked"): the row under
   the command's line - *Start from* while there is no argument (whole lines for the usual cases), then the ready
   arguments, each pressed into the line at the caret and pressed again out of it; the rarer placeholders, another study's
   set-up and a pasted line at its end. Each is one edit of the study (one Undo). The logic is sweeps/commandPresets.ts.
   SWP-4 (owner: "an example of the whole command: -o ... -per ... -perdata ..."): each argument says under its name what
   it becomes in run 1, and once something is typed a whole command stays at hand as an example. */
import { useT, type TKey } from "../../i18n";
import { useApp, type MenuItem } from "../../store";
import { applyPreset, cutMiddle, exampleArgs, inLine, insertArg, insertAt, insertItems, looksLike, presets, programWord, readyArgs, shellPieces, takeOut, type InsertItem, type Preset, type Ready } from "../../sweeps/commandPresets";
import { useCommands, useSample } from "../../sweeps/commands";
import { notify } from "../../sweeps/notify";
import { joinCommand, runWhere, splitCommand } from "../../sweeps/setup";
import type { Study } from "../../sweeps/studyTypes";
import { CommandText } from "./CommandText";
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

/** The study with the whole example for its command: asked of the server, so it reads as the run would get it. */
function withExample(s: Study): Study {
  const { by_number: _b, ...launcher } = s.launcher ?? {};
  const submit = splitCommand(`${programWord(joinCommand(launcher.submit ?? []))} ${exampleArgs(s)}`);
  return { ...s, launcher: { ...launcher, submit } };
}
/** A run's words in short: a long one (a folder) is cut in its middle. */
const shortened = (words: string[], max: number): string => words.map((w) => cutMiddle(w, max)).join(" ");
/** The whole example's arguments as run 1 of round k gets them; "" until the server said. */
function useFilled(k: number): { short: string; whole: string; sample: boolean } {
  const p = useCommands(true, k, undefined, withExample, true).p;
  const run = p?.runs[0];
  if (!run) return { short: "", whole: "", sample: false };
  const words = shellPieces(run.command_text).filter((w) => w.trim()).slice(splitProgram(run.command).program.length);
  return { short: shortened(words, 24), whole: words.join(" "), sample: !!p.sampled?.length };
}

/** One small line: the whole command's arguments, what they become in run 1, and the press that writes them. */
function WholeExample({ k, rest, use }: { k: number; rest: string; use: () => void }) {
  const t = useT();
  const study = useStudyPanel((x) => x.study)!;
  const filled = useFilled(k);
  const args = exampleArgs(study);
  return (
    <div className="su-whole" role="group" aria-label={t("rxWhole")}>
      <span className="card-meta">{t("rxWhole")}</span>
      <button type="button" className="linklike su-whole-use" disabled={rest === args} title={t("rxUseItTip")} onClick={use}>{t("rxUseIt")}</button>
      <code className="su-whole-args" dir="ltr" title={args}>{args}</code>
      {filled.short && <p className="su-whole-becomes"><span className="card-meta">{t(filled.sample ? "rxForExampleRun" : "rxBecomes", { n: "1" })}</span>{" "}
        <span className="su-whole-filled" dir="ltr" title={filled.whole}><CommandText text={filled.short} /></span></p>}
    </div>
  );
}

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
  const putIn = (piece: string, arg = false) => (arg ? insertArg : insertAt)(field()?.value ?? restText(now()), piece, caret()?.[0] ?? null, caret()?.[1] ?? null);
  const press = (r: Ready) => {
    const text = restText(now());
    if (inLine(text, r)) { const out = takeOut(text, r); write(out, out.length); }
    else { const x = putIn(r.piece, true); write(x.text, x.caret); }
  };
  // what it becomes, once every name of it is known
  const becomes = (r: Ready): string => { const v = looksLike(r.piece, sample); return v.includes("{{") ? "" : cutMiddle(shortened(shellPieces(v).filter((w) => w.trim()), 16), 20); };
  const tip = (r: Ready) => `${t(`rxArg_${r.id}` as TKey)}\n${r.piece}\n${t("rxArgSample", { v: looksLike(r.piece, sample) })}\n${t(inLine(rest, r) ? "rxArgOut" : "rxArgIn")}`;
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
          aria-label={`${t(`rxArg_${r.id}` as TKey)}: ${r.piece}`} onClick={() => press(r)}>
          <span className="su-arg-written">{(r.id === "in_order" || r.id === "envelope") && <span className="su-arg-name">{t(`rxArg_${r.id}` as TKey)} </span>}
            <bdi dir="ltr">{cutMiddle(r.piece, r.id === "in_order" || r.id === "envelope" ? 10 : 19)}</bdi></span>
          {becomes(r) && <span className="su-arg-as" dir="ltr"><span aria-hidden="true">→ </span><CommandText text={becomes(r)} /></span>}</button>)}
        <button className="su-arg more su-ins" aria-haspopup="menu" title={t("suInsTip")} onClick={insert}>{t("suIns")} ▾</button>
        <span className="spacer" />
        {!study.launcher?.submit?.length && pc && <button className="linklike su-paste" onClick={() => useSweeps.setState({ pasteOpen: true })}>{t("rxPasteLine")}</button>}
        {/* how another study runs, or a saved set-up: its *run* part is ticked there (SetupDialog) */}
        <button className="linklike su-from-setup" title={t("rxFromSetupTip")} onClick={() => useSweeps.setState({ templatesOpen: true })}>{t("rxFromSetup")}</button>
      </div>
      {!!rest && pc && <WholeExample k={k} rest={rest} use={() => { editStudy((x) => setRest(x, exampleArgs(x))); onCaret(null); }} />}
    </>
  );
}
