/* SM-E19 (owner, 2026-12-22: "ready options for the command, so the user need not remember the format"): the three
   helpers above Run settings' command field - *Start from* (ready commands made from this study's columns and its
   program word), *Insert* (a placeholder by what it means, put in at the caret) and *My commands* (the command and
   how it runs kept under a name, taken into any study). Each is one edit of the study (one Undo). The logic is
   sweeps/commandPresets.ts. */
import { useT } from "../../i18n";
import { useApp, type MenuItem } from "../../store";
import { applyCommandTemplate, applyPreset, commandTemplate, insertAt, insertItems, presets, unknownNames, type CommandTemplate, type InsertItem, type Preset } from "../../sweeps/commandPresets";
import { notify, notifyError } from "../../sweeps/notify";
import { joinCommand, runWhere, setRun } from "../../sweeps/setup";
import { studyApi } from "../../sweeps/studyApi";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { choose, confirmAsk, prompt } from "../Overlays";

const field = (): HTMLTextAreaElement | null => document.querySelector<HTMLTextAreaElement>(".sw-run .su-command");
/** The command field focused with this selection - after the edit has redrawn it. */
const select = (a: number, b: number): void => { window.setTimeout(() => { const el = field(); el?.focus(); el?.setSelectionRange(a, b); }, 40); };
const now = () => useStudyPanel.getState().study!;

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
    editStudy((x) => applyPreset(x, p));
    if (had) notify(t("suPreReplaced"));
    onCaret(null);
    select(0, /^("[^"]*"|\S+)/.exec(p.command)?.[0].length ?? 0);          // the program's word selected: typing replaces it
  };
  const put = (name: string) => {
    const text = field()?.value ?? joinCommand(now().launcher?.submit ?? []);
    const r = insertAt(text, `{{${name}}}`, caret()?.[0] ?? null, caret()?.[1] ?? null);
    editStudy((x) => setRun(x, { command: r.text }));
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
    under(box, [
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
      {pc && <button className="btn outline sm su-pre" aria-haspopup="menu" title={t("suPreTip")}
        onClick={(e) => under(e.currentTarget.getBoundingClientRect(), presets(study).map((p) => ({ label: t(`suPre_${p.id}`), title: p.command, run: () => take(p) })))}>{t("suPre")} ▾</button>}
      <button className="btn outline sm su-ins" aria-haspopup="menu" title={t("suInsTip")} onClick={insert}>{t("suIns")} ▾</button>
      <button className="btn outline sm su-tpl" aria-haspopup="menu" title={t("suTplTip")} onClick={(e) => { void mine(e); }}>{t("suTpl")} ▾</button>
    </div>
  );
}
