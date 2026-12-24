/* Data's start side (the left list of tables went: what is computed on is the strip's, the open studies are the top row's):
   the groups and what is shown now (`children`), and - for a study of several systems, or the demo - its systems' tables (a
   click opens one; *new* while a round came back that was not shown yet), the study's own definition and its About. */
import { useEffect, useState } from "react";
import { onStudy } from "../../sweeps/keptStudies";
import { useT } from "../../i18n";
import { Icon } from "../../icons";
import { recipeFiles, useSweeps, type Study } from "../../sweeps/state";
import { setupDone } from "../../sweeps/setup";
import { markSeen, showStudyTable } from "../../sweeps/studyStore";
import { studyApi, type StudyTables } from "../../sweeps/studyApi";
import { notifyError } from "../../sweeps/notify";
import { ownTable } from "../../sweeps/tableRoles";

type FileTable = StudyTables["tables"][number];
/** the open table read from this file (a tab's own file, or one of its tables'), or -1 */
const openIndex = (studies: Study[], file: string) =>
  studies.findIndex((s) => s.path === file || s.tables.some((tb) => recipeFiles(tb.recipe).includes(file)));

export default function DataSide({ children }: { children?: React.ReactNode }) {
  const t = useT();
  const studies = useSweeps((s) => s.studies);
  const active = useSweeps((s) => s.active);
  const part = useSweeps((s) => s.part);
  const common = useSweeps((s) => s.common);
  const study = studies[active];
  const on = useSweeps(onStudy), systems = on && (common.demo || !study || (common.study?.tables.length ?? 0) > 1);
  const tables = useStudyFileTables(systems ? common.path : "", common.loopProgress?.round ?? common.demoProgress?.round ?? 0,
    common.loopProgress?.runs.done ?? common.demoProgress?.runs.done ?? 0, common.seenAt);
  const done = on && common.study ? setupDone(common.study, !!common.guess) : null;
  const show = (p: "setup" | "about") => useSweeps.setState({ part: p });
  return (
    <aside className="side sw-nav" aria-label={t("nvTitle")}>
      <div className="sw-nav-tree">
        {/* the study's definition while a table that is not its own is open (the Columns step is then that table's) */}
        {study && on && (common.demo || !ownTable(common.study, study)) && <>
          <div className="sw-nav-sec"><span className="eyebrow">{t("suTitle")}</span>
            {done && <span className={`sw-nav-done${done.every(Boolean) ? " ok" : ""}`}>✓ {done.filter(Boolean).length}/3</span>}</div>
          <button className={`sw-nav-item${part === "setup" ? " on" : ""}`} data-nav="setup" aria-current={part === "setup" ? "true" : undefined}
            onClick={() => show("setup")}>
            <Icon.Settings width={14} height={14} /><span className="sw-ellipsis">{t("nvSetupItem")}</span>
          </button>
        </>}
        {on && common.demo && (
          <button className={`sw-nav-item${part === "about" ? " on" : ""}`} data-nav="about" aria-current={part === "about" ? "true" : undefined}
            onClick={() => show("about")}>
            <span aria-hidden="true">ⓘ</span><span className="sw-ellipsis">{t("nvAbout")}</span>
          </button>
        )}
        {!!tables?.tables.some((x) => x.rows) && (
          <section className="sw-tables" aria-label={t("nvTables")}>
            <div className="sw-nav-sec"><span className="eyebrow">{t("nvTables")}</span><span className="eyebrow sw-nav-n">{t("nvRuns")}</span></div>
            {tables.tables.map((ft) => {
              const files = [...(ft.whole ? [ft.whole] : []), ...ft.rounds.flatMap((r) => r.files.map((f) => f.path))];
              const i = files.map((f) => openIndex(studies, f)).find((k) => k >= 0) ?? -1;
              return <SystemItem key={ft.id} ft={ft} open={i >= 0} on={i >= 0 && i === active && part !== "setup" && part !== "about"} />;
            })}
          </section>
        )}
        {/* what groups and narrows the lines (Data's plot) */}
        {children}
      </div>
    </aside>
  );
}

/** The study file's tables and rounds, asked again when the loop moves on (a round done, runs finished). */
function useStudyFileTables(path: string, round: number, runs: number, since?: number | null): StudyTables | null {
  const [got, setGot] = useState<{ path: string; r: StudyTables | null }>({ path: "", r: null });
  useEffect(() => {
    if (!path) return;
    let live = true;
    studyApi.tables(path, since).then((r) => live && setGot({ path, r })).catch(() => live && setGot({ path, r: null }));
    return () => { live = false; };
  }, [path, round, runs, since]);
  return path && got.path === path ? got.r : null;
}

/** One system's table: every round in it with a `round` column (EV0f), written from its files as it opens. */
function SystemItem({ ft, open, on }: { ft: FileTable; open: boolean; on: boolean }) {
  const t = useT();
  const rounds = ft.rounds.filter((r) => r.round !== null);
  const go = () => {
    markSeen(ft.rounds.flatMap((r) => r.files.map((f) => f.mtime)));
    void showStudyTable(ft.id).catch(notifyError);
  };
  return (
    <button className={`sw-nav-item sw-nav-table${on ? " on" : ""}`} data-nav={open ? "table" : "file-table"} data-table={ft.id} aria-current={on ? "true" : undefined}
      title={ft.whole ?? ft.name} disabled={!ft.rows} onClick={go}>
      <span className={`sw-nav-dot${open ? "" : " off"}`} aria-hidden="true" /><span className="sw-ellipsis">{ft.name}</span>
      {rounds.length > 0 && <span className="hint sw-nav-rounds" data-rounds={rounds.length}>{t("nvRounds", { n: rounds.length })}</span>}
      {ft.rounds.some((r) => r.new) && <span className="pill on sw-nav-new">{t("nvNew")}</span>}
      <span className="sw-nav-n">{ft.rows.toLocaleString()}</span>
    </button>
  );
}
