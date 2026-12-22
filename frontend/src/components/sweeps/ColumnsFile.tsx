/* SM-E15 (owner, 2026-12-22): Columns' *Load / save* - the definition of the columns alone, from a file of the user's or
   a template kept in the app, and back (sweeps/columnsFile.ts). A load takes the place of the columns: one Undo. */
import { useT, type TFn } from "../../i18n";
import { pickPath, type MenuItem } from "../../store";
import { ColumnsFileError, columnsText, readColumns, withColumns } from "../../sweeps/columnsFile";
import { planColumns } from "../../sweeps/setup";
import { notify, notifyError } from "../../sweeps/notify";
import { studyApi } from "../../sweeps/studyApi";
import { STUDY_EXT } from "../../sweeps/studyFile";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { choose, confirmAsk, openMenu, prompt } from "../Overlays";

type At = { path: string } | { name: string };

async function load(t: TFn, at: At): Promise<void> {
  try {
    const r = await studyApi.columnsLoad(at);
    const rows = readColumns(r.study ? columnsText(r.study) : r.text ?? "");
    editStudy((x) => withColumns(x, rows));
    notify(t("cfLoaded", { n: String(planColumns(useStudyPanel.getState().study!).length) }));
  } catch (e) {
    if (e instanceof ColumnsFileError) notify(t(`cfErr_${e.kind}`, { l: String(e.line), w: `\u2068${e.word}\u2069` }), "error", 12000);
    else notifyError(e);
  }
}

export function ColumnsFileButton() {
  const t = useT();
  const text = () => columnsText(useStudyPanel.getState().study!);
  const save = async (at: At) => {
    try { const r = await studyApi.columnsSave(at, text()); notify(t("cfSaved", { p: `\u2068${"name" in at ? at.name : r.path}\u2069` })); } catch (e) { notifyError(e); }
  };
  const open = async (e: React.MouseEvent) => {
    const at = e.nativeEvent, target = e.currentTarget.getBoundingClientRect();
    const mine = await studyApi.columnTemplates().then((r) => r.templates).catch(() => []);
    const items: MenuItem[] = [
      { label: `${t("cfLoad")}…`, run: async () => { const p = await pickPath({ mode: "open", title: t("cfLoad"), exts: [".csv", ".txt", STUDY_EXT] }); if (p) await load(t, { path: p }); } },
      { label: `${t("cfSave")}…`, run: async () => {
        const p = await pickPath({ mode: "save", title: t("cfSave"), exts: [".csv"], defaultName: "columns.csv" });
        if (p) await save({ path: p });
      } },
      { label: `${t("cfKeep")}…`, run: async () => {
        const name = (await prompt(t("cfKeep"), t("swTemplateName"), useStudyPanel.getState().study?.name ?? ""))?.trim();
        if (!name || (mine.some((x) => x.name.toLowerCase() === name.toLowerCase()) && !(await confirmAsk(t("swTplReplace"), t("swTplReplaceAsk", { n: name }))))) return;
        await save({ name });
      } },
      ...mine.map((x) => ({ label: t("cfTemplate", { n: x.name }), run: () => load(t, { name: x.name }) })),
      ...(mine.length ? [{ label: `${t("cfDelete")}…`, run: async () => {
        const n = await choose(t("cfDelete"), t("swTemplateName"), mine.map((x) => ({ value: x.name, label: x.name })), mine[0].name);
        if (n) try { await studyApi.columnsDelete(n); } catch (err) { notifyError(err); }
      } }] : []),
    ];
    openMenu({ ...e, clientX: target.left, clientY: target.bottom, preventDefault: () => at.preventDefault(), stopPropagation: () => at.stopPropagation() }, items);
  };
  return <button className="btn outline pl-file-menu" aria-haspopup="menu" title={t("cfTip")} onClick={(e) => { void open(e); }}>{t("cfMenu")} ▾</button>;
}
