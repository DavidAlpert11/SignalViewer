/* The Sweeps area's open tables as pills in the top row (D1: one top row - TopBar mounts the area's own part there,
   as Recordings' tools; loaded lazily with the area). A click shows a table, its × closes it. They were tabs in the
   Sweeps bar: one control, one place. */
import { useEffect, useRef } from "react";
import { useT } from "../../i18n";
import { Icon } from "../../icons";
import { useSweeps, type Study } from "../../sweeps/state";
import { onStudy } from "../../sweeps/keptStudies";
import { showStudyTab, studyFileName } from "../../sweeps/studyStore";
import "./sweeps.css";

/** The study's own name when it was saved under one, and the table worked on. */
const topName = (s: Study) => (s.savedAs && s.savedAs !== s.name.replace(/\.[^.]+$/, "") ? `${s.savedAs} · ${s.name}` : s.name);

export default function SweepsTables() {
  const t = useT();
  const studies = useSweeps((s) => s.studies);
  const active = useSweeps((s) => s.active);
  const strip = useRef<HTMLDivElement>(null);
  // many tables: the strip scrolls - the one shown is kept in view
  useEffect(() => { strip.current?.querySelector(".on")?.scrollIntoView?.({ inline: "nearest", block: "nearest" }); }, [active, studies.length]);
  const common = useSweeps((s) => s.common), ofStudy = common.open && !!common.study;
  // the study's own tab is called by the study (J1); of several systems, with the system's
  const name = (s: Study) => {
    const own = ofStudy && s.studyTable ? common.study!.tables.find((x) => x.id === s.studyTable) : undefined, said = own && studyFileName(common);
    return !said ? topName(s) : common.study!.tables.length > 1 ? `${said} · ${own.name || own.id}` : said;
  };
  if (!studies.length) return null;
  const alone = ofStudy && !studies.some((_, i) => onStudy({ studies, common, active: i }));
  const show = (i: number) => useSweeps.setState({ active: i, part: "table" });
  return (
    <div className="sw-pills" ref={strip} role="tablist" aria-label={t("swTablesOpen")}>
      {/* none of its tables is open: the way back to the study itself */}
      {alone && <button className={`pill sw-study-pill${active < 0 ? " on" : ""}`} role="tab" aria-selected={active < 0} title={common.path || undefined} onClick={showStudyTab}><bdi className="sw-ellipsis">{studyFileName(common) || t("wsUntitled")}</bdi></button>}
      {studies.map((s, i) => (
        <div key={s.tableId} role="tab" tabIndex={0} aria-selected={i === active} className={`pill sw-tbl-pill${i === active ? " on" : ""}`}
          title={s.savedAs || name(s) !== topName(s) ? `${name(s)}\n${s.path || s.name}` : s.path || s.name} onClick={() => show(i)} onKeyDown={(e) => { if (e.key === "Enter") show(i); }}>
          <bdi className="sw-ellipsis">{name(s)}</bdi>
          <span className="x" role="button" aria-label={t("swCloseStudy")} title={t("swCloseStudy")}
            onClick={(e) => { e.stopPropagation(); void useSweeps.getState().closeTabs([i]); }}><Icon.X width={11} height={11} /></span>
        </div>
      ))}
    </div>
  );
}
