/* SM-E19 (owner, 2026-12-22: "ready options for the command, so the user need not remember the format"): the three
   helpers above Next runs' command field - *Start from* (ready commands made from this study's columns and its
   program word), *Insert* (a placeholder by what it means, put in at the caret) and *My commands* (the command and
   how it runs kept under a name, taken into any study). Each is one edit of the study (one Undo). The logic is
   sweeps/commandPresets.ts. */
import { useT } from "../../i18n";
import { pickPath, useApp, type MenuItem } from "../../store";
import { applyCommandTemplate, applyPreset, commandTemplate, insertAt, insertItems, presets, runOfStudy, unknownNames, type CommandTemplate, type InsertItem, type Preset } from "../../sweeps/commandPresets";
import { notify, notifyError } from "../../sweeps/notify";
import { joinCommand, runWhere } from "../../sweeps/setup";
import { restText, setRest, splitProgram } from "../../sweeps/program";
import { studyApi } from "../../sweeps/studyApi";
import { STUDY_EXT } from "../../sweeps/studyFile";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { choose, confirmAsk, prompt } from "../Overlays";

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
  const takeSaved = (name: string, launcher: CommandTemplate["launcher"]) => {
    editStudy((x) => applyCommandTemplate(x, { version: 1, launcher }));
    const unknown = unknownNames(now(), launcher.submit ?? []);
    notify(unknown.length ? t("suTplUnknown", { n: name, list: unknown.map((u) => `\u2068{{${u}}}\u2069`).join(", ") }) : t("suTplTaken", { n: name }), unknown.length ? "error" : "info", unknown.length ? 12000 : undefined);
  };
  const mine = async (e: React.MouseEvent) => {
    const box = e.currentTarget.getBoundingClientRect();          // before the wait: the event is the handler's only
    const list = await studyApi.commandTemplates().then((r) => r.templates).catch(() => []);
    const has = !!study.launcher?.submit?.length;
    const save = async () => {
      const s = now();
      const name = (await prompt(t("suTplSave"), t("swTemplateName"), s.name ?? ""))?.trim();
      if (!name || (list.some((x) => x.name.toLowerCase() === name.toLowerCase()) && !(await confirmAsk(t("swTplReplace"), t("swTplReplaceAsk", { n: name }))))) return;
      const folder = s.launcher?.workdir?.per_run ? "" : s.launcher?.workdir?.folder ?? "";
      const keep = folder ? await choose(t("suTplSave"), t("suTplFolderAsk", { p: `\u2068${folder}\u2069` }),
        [{ value: "no", label: t("suTplFolderNo") }, { value: "yes", label: t("suTplFolderYes") }], "no") : "no";
      if (keep === null) return;
      try { await studyApi.commandSave(name, commandTemplate(s, keep === "yes")); notify(t("suTplSaved", { n: name })); } catch (err) { notifyError(err); }
    };
    const fromStudy = async () => {
      const p = await pickPath({ mode: "open", title: t("suTplFrom"), exts: [STUDY_EXT] });
      if (!p) return;
      try {
        const r = await studyApi.columnsLoad({ path: p });
        if (!r.study?.launcher?.submit?.length) { notify(t("suTplFromNone"), "error"); return; }
        takeSaved(r.study.name || (p.split(/[\\/]/).pop() ?? p), runOfStudy(r.study, r.path).launcher);
      } catch (err) { notifyError(err); }
    };
    under(box, [
      { label: `${t("suTplFrom")}…`, title: t("suTplFromTip"), run: () => { void fromStudy(); } },
      { label: `${t("suTplSave")}…`, run: () => { void save(); }, disabled: !has, why: has ? undefined : t("rsNoCommand") },
      ...(list.length ? [{ label: t("suTplUse"), heading: true, run: () => undefined }] : []),
      ...list.map((x) => ({ label: x.name, title: joinCommand(x.launcher.submit ?? []), run: () => takeSaved(x.name, x.launcher) })),
      ...(list.length ? [{ label: "", sep: true, run: () => undefined }, { label: `${t("suTplDelete")}…`, run: async () => {
        const n = await choose(t("suTplDelete"), t("swTemplateName"), list.map((x) => ({ value: x.name, label: x.name })), list[0].name);
        if (n) try { await studyApi.commandDelete(n); notify(t("suTplDeleted", { n })); } catch (err) { notifyError(err); }
      } }] : []),
    ]);
  };
  return (
    <div className="su-cmd-tools" role="toolbar" aria-label={t("suBlockCommand")}>
      {pc && !!study.launcher?.submit?.length && <button className="btn outline sm su-pre" aria-haspopup="menu" title={t("suPreTip")}
        onClick={(e) => under(e.currentTarget.getBoundingClientRect(), presets(study).map((p) => ({ label: t(`suPre_${p.id}`), title: p.command, run: () => take(p) })))}>{t("suPre")} ▾</button>}
      <button className="btn outline sm su-ins" aria-haspopup="menu" title={t("suInsTip")} onClick={insert}>{t("suIns")} ▾</button>
      <button className="btn outline sm su-tpl" aria-haspopup="menu" title={t("suTplTip")} onClick={(e) => { void mine(e); }}>{t("suTpl")} ▾</button>
    </div>
  );
}
