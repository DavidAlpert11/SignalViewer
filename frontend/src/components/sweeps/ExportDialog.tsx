/* TB5 (owner, 2026-12-02: "export the Sweeps study - the user chooses this, that, or all of it"): one dialog, the
   study's exports ticked together - the whole table, the runs the filters keep, the answer, the charts on screen
   (a PNG each) and the study's report to a Confluence page. The files go into ONE folder chosen once, named after the
   study; Confluence asks its two questions (the page, where on it). Each kind is also where it was (the table's ⬇, the
   rows' Export, File ▾ Export the answer, a chart's ⋯) - this is the way to take several at once. */
import { useState } from "react";
import { onStudy } from "../../sweeps/keptStudies";
import { pickPath } from "../../store";
import { useT } from "../../i18n";
import { columnsOf } from "../../sweeps/heldSets";
import { sweepApi } from "../../sweeps/api";
import { useSweeps, wireQuestion, type Study } from "../../sweeps/state";
import { notify, notifyError } from "../../sweeps/notify";
import { runSelection } from "../../sweeps/selection";
import { writeAnswer, sweepReportBody } from "../../sweeps/reportPart";
import { api } from "../../api";
import { sendReportToConfluence } from "../../clip";
import { useEscape } from "../Overlays";
import { paneImage } from "../../sweeps/paneImage";
import { writeTable } from "../../sweeps/tableExport";
import { columnsText } from "../../sweeps/columnsFile";
import { studyApi } from "../../sweeps/studyApi";

type Kind = "columns" | "table" | "kept" | "answer" | "charts" | "confluence";
const ORDER: Kind[] = ["table", "kept", "answer", "charts", "columns", "confluence"];

export default function ExportDialog({ study, onClose }: { /** the table shown; none: a study before its first results */ study?: Study; onClose: () => void }) {
  const t = useT();
  useEscape(onClose);
  const charts = () => [...document.querySelectorAll<HTMLElement>(".sw-desk .sw-pane")];
  const hasCharts = charts().length > 0;
  const whole = useSweeps((s) => (onStudy(s) && !s.common.demo ? s.common.study : null));          // its columns and goal, to edit in Excel
  const answer = !!study?.answer;
  const can: Record<Kind, boolean> = { table: !!study, kept: answer, answer, charts: hasCharts && !!study, columns: !!whole, confluence: answer };
  const [pick, setPick] = useState<Record<Kind, boolean>>({ table: !!study, kept: false, answer, charts: false, columns: !study, confluence: false });
  const [fmt, setFmt] = useState<"csv" | "xlsx">("csv");
  const [busy, setBusy] = useState(false);
  const chosen = ORDER.filter((k) => pick[k] && can[k]);
  const files = chosen.filter((k) => k !== "confluence");
  const stem = (study?.name ?? whole?.name ?? "").replace(/\.[^.]+$/, "").replace(/[\\/:*?"<>|]+/g, "_") || "study";
  const label: Record<Kind, string> = { table: t("swExpTable"), kept: t("swExpKept"), answer: t("swExpAnswer"), charts: t("swExpCharts", { n: charts().length }),
    columns: t("ssColumnsCsv"), confluence: t("swExpConfluence") };
  const why: Partial<Record<Kind, string>> = { table: t("ssExpNeedsTable"), columns: t("ssColumnsCsvNone"), kept: t("swExpNeedsAnswer"), answer: t("swExpNeedsAnswer"), charts: t("swExpNeedsCharts"), confluence: t("swExpNeedsAnswer") };

  const go = async () => {
    if (!chosen.length) return;
    let dir: string | null = null;
    if (files.length) {
      dir = await pickPath({ mode: "folder", title: t("swExpFolder") });
      if (!dir) return;
    }
    setBusy(true);
    const sep = dir && dir.includes("\\") && !dir.includes("/") ? "\\" : "/";
    const at = (name: string) => `${dir!.replace(/[\\/]+$/, "")}${sep}${name}`;
    const done: string[] = [];
    try {
      const ext = fmt === "xlsx" ? ".xlsx" : ".csv";
      if (pick.columns && whole) done.push((await studyApi.columnsSave({ path: at(`${stem}_columns.csv`) }, columnsText(whole))).path);
      if (study && pick.table && can.table) {
        const tb = study.tables.find((x) => x.id === study.tableId) ?? study.tables[0];
        if (tb) { const r = await writeTable(t, study, tb, at(`${stem}_table${ext}`)); if (r) done.push(r.path); }
      }
      if (study && pick.kept && can.kept) {
        const select = runSelection(study);
        const r = await sweepApi.exportRows(study.tableId, wireQuestion(study), { select, values: columnsOf(study.answer, select.sets ?? []) }, at(`${stem}_kept${ext}`));
        done.push(r.path);
      }
      if (study && pick.answer && can.answer) {
        const r = await writeAnswer(study, at(`${stem}_answer.csv`));
        if (r) done.push(r.path);
      }
      if (pick.charts && can.charts) {
        let i = 0;
        for (const el of charts()) {
          i++;
          const url = await paneImage(el, 2);
          if (!url) continue;
          const r = await api.saveImage(at(`${stem}_chart${i}_${el.dataset.kind ?? "chart"}.png`), url);
          done.push(r.path);
        }
      }
      if (done.length) {
        if (study) useSweeps.getState().journal("export", { path: dir!, n: done.length });
        notify(t("swExpDone", { n: done.length, dir: dir! }), "info", 12000);
      }
      onClose();
      if (study && pick.confluence && can.confluence) {
        const { body, title } = await sweepReportBody(study);
        await sendReportToConfluence(body, title);
      }
    } catch (e) {
      notifyError(e);
    } finally { setBusy(false); }
  };

  return (
    <div className="scrim" onMouseDown={onClose}>
      <div className="dialog sw-export-dialog" role="dialog" aria-label={t("swExpTitle")} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t("swExpTitle")}</h2></div>
        <div className="dialog-pad">
          <p className="hint">{t("swExpIntro")}</p>
          {ORDER.map((k) => (
            <label key={k} className={`acheck sw-exp-row${can[k] ? "" : " off"}`} data-kind={k}>
              <input type="checkbox" checked={pick[k] && can[k]} disabled={!can[k]} onChange={(e) => setPick({ ...pick, [k]: e.target.checked })} />
              <span>{label[k]}{!can[k] && why[k] ? <small className="muted"> - {why[k]}</small> : null}</span>
            </label>
          ))}
          <label className="afield sw-exp-fmt"><span>{t("swExpFormat")}</span>
            <select value={fmt} onChange={(e) => setFmt(e.target.value as "csv" | "xlsx")} aria-label={t("swExpFormat")}>
              <option value="csv">CSV</option><option value="xlsx">Excel (.xlsx)</option>
            </select></label>
        </div>
        <div className="dialog-foot"><span className="spacer" />
          <button className="btn outline" onClick={onClose}>{t("cancel")}</button>
          <button className="btn primary sw-exp-go" disabled={!chosen.length || busy} onClick={() => { void go(); }}>
            {busy ? t("loading") : t("swExpGo", { n: chosen.length })}</button>
        </div>
      </div>
    </div>
  );
}

