/* The tables an open study of ready tables has - those read from files and those made of them - each a row in the strip's Details:
   a press on its name works on it by itself, and it is exported whole or taken out (its notice's Undo reads it again). */
import { useT } from "../../i18n";
import { Icon } from "../../icons";
import { useApp } from "../../store";
import { notifyError } from "../../sweeps/notify";
import { recipeFiles, useSweeps, type Study } from "../../sweeps/state";
import { exportTable } from "../../sweeps/tableExport";
import { confirmAsk } from "../Overlays";

/** Its name: a press works on it by itself. */
export function TableName({ study: s, j }: { study: Study; j: number }) {
  const t = useT(), tb = s.tables[j], st = useSweeps.getState();
  return <button className="sw-table-name" title={`${t("tpDtEach")}: ${tb.name}`} aria-current={j === s.use ? "true" : undefined} onClick={() => { st.useTable(j); st.setShown(j); }}>
    {tb.merged && <Icon.Merge width={13} height={13} />}<bdi>{tb.name}</bdi></button>;
}

/** Written out whole, taken out. */
export function TableActs({ study: s, j }: { study: Study; j: number }) {
  const t = useT(), tb = s.tables[j];
  return <>
    <button className="iconbtn sm" title={t("swExportDataHint")} aria-label={`${t("swExportDataHint")}: ${tb.name}`} onClick={() => { void exportTable(t, s, tb); }}><Icon.Download width={14} height={14} /></button>
    <button className="iconbtn sm sw-rm" data-remove="part" title={t("nvRemoveN", { n: tb.name })} aria-label={t("nvRemoveN", { n: tb.name })} onClick={() => { void removePart(j, t); }}><Icon.X width={13} height={13} /></button></>;
}

/** A merged one is asked about first (it cannot be read again). */
async function removePart(j: number, t: ReturnType<typeof useT>) {
  const st = useSweeps.getState(), s = st.studies[st.active], tb = s?.tables[j];
  if (!tb) return;
  const files = recipeFiles(tb.recipe);
  if (tb.merged && !(await confirmAsk(t("nvRemoveN", { n: tb.name }), t("nvRemoveMergedAsk"), t("nvRemove"), true))) return;
  st.closeTable(j);
  useApp.getState().toast({ kind: "info", text: t("nvRemoved", { n: tb.name }),
    action: !tb.merged && files.length === 1 ? { label: t("undo"), run: () => { void useSweeps.getState().addTable(files[0]).catch(notifyError); } } : undefined });
}
