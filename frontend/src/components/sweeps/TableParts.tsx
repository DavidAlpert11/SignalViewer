/* The tables an open study of ready tables has - those read from files and those made of them - in the strip's Details: a
   click works on one by itself, each exported whole or taken out (its notice's Undo reads it again). */
import { useT } from "../../i18n";
import { Icon } from "../../icons";
import { useApp } from "../../store";
import { notifyError } from "../../sweeps/notify";
import { recipeFiles, useSweeps, type Study } from "../../sweeps/state";
import { exportTable } from "../../sweeps/tableExport";
import { confirmAsk } from "../Overlays";

export default function TableParts({ study: s }: { study: Study }) {
  const t = useT();
  const st = useSweeps.getState();
  const work = (j: number) => { st.useTable(j); st.setShown(j); };
  return (
    <ul className="sw-table-list tp-parts" aria-label={t("tpDtEach")}>{s.tables.map((tb, j) => (
      <li key={tb.id} className={`sw-table-item${j === s.use ? " used on" : ""}`}>
        <button className="sw-table-name" title={tb.name} aria-current={j === s.use ? "true" : undefined} onClick={() => work(j)}>
          {tb.merged && <Icon.Merge width={13} height={13} />}<span className="sw-ellipsis">{tb.name}</span></button>
        <span className="sw-nav-n sw-table-rows">{tb.opened.rows.toLocaleString()}</span>
        <button className="iconbtn sm" title={t("swExportDataHint")} aria-label={`${t("swExportDataHint")}: ${tb.name}`} onClick={() => { void exportTable(t, s, tb); }}><Icon.Download width={14} height={14} /></button>
        <button className="iconbtn sm sw-rm" data-remove="part" title={t("nvRemoveN", { n: tb.name })} aria-label={t("nvRemoveN", { n: tb.name })} onClick={() => { void removePart(j, t); }}><Icon.X width={13} height={13} /></button>
      </li>))}</ul>
  );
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
