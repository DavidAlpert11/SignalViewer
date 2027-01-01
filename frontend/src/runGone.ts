/* 1.40 (owner, 2026-11-29: "when the recordings are cleared, are Messages, Investigate... cleared too?"): what the
   app keeps beside the workspace about each open file - its quality, its log, the strip's selection, a condition's
   results, a dialog opened for it - forgotten with the file, so no panel shows a closed file's results. */
import { useApp } from "./store";

const without = <T,>(o: Record<string, T>, ids: Set<string>): Record<string, T> =>
  Object.fromEntries(Object.entries(o).filter(([k]) => !ids.has(k)));

function whereElseWithout(w: NonNullable<ReturnType<typeof useApp.getState>["whereElse"]>, ids: Set<string>) {
  const gone = (x?: string) => !!x && ids.has(x.split("/")[0]);
  if (gone(w.sig)) return null;
  return { ...w, at: 0, choose: w.choose?.filter((x) => !gone(x)), places: w.places?.filter((p) => !ids.has(p.rid)),
    counts: w.counts && without(w.counts, ids), upside: w.upside && without(w.upside, ids),
    missed: w.missed?.filter((m) => !ids.has(m.rid)), skipped: w.skipped?.filter((m) => !ids.has(m.rid)) };
}

/** Files just closed: every per-file result and choice about them goes (UI only - the workspace is the caller's). */
export function forgetRuns(gone: string[]) {
  const ids = new Set(gone);
  if (!ids.size) return;
  const s = useApp.getState();
  const of = (x: string | null | undefined) => !!x && ids.has(x.split("/")[0]);
  useApp.setState({
    quality: without(s.quality, ids), logs: without(s.logs, ids), findingMarks: without(s.findingMarks, ids),
    chainOf: without(s.chainOf, ids), checksOf: without(s.checksOf, ids), runModes: without(s.runModes, ids),
    newerOnDisk: without(s.newerOnDisk, ids), activity: without(s.activity, ids),
    condResults: Object.fromEntries(Object.entries(s.condResults).map(([c, r]) => [c, without(r, ids)])),
    stripSel: s.stripSel && ids.has(s.stripSel.rid) ? null : s.stripSel,
    checksRun: of(s.checksRun) ? null : s.checksRun, qualityFor: of(s.qualityFor) ? null : s.qualityFor,
    syncFor: of(s.syncFor) ? null : s.syncFor, joinFor: of(s.joinFor) ? null : s.joinFor, timeAxisFor: of(s.timeAxisFor) ? null : s.timeAxisFor,
    startCard: s.startCard && ids.has(s.startCard.runId) ? null : s.startCard,
    similarDialog: s.similarDialog && ids.has(s.similarDialog.runId) ? null : s.similarDialog,
    msgFocus: s.msgFocus?.ids.some(of) ? null : s.msgFocus,
    hiddenRecs: s.hiddenRecs.filter((x) => !ids.has(x)),      // LY4
    listSel: s.listSel.filter((x) => !of(x)), analysisSeed: s.analysisSeed?.filter((x) => !of(x)) ?? null, analysisPairSeed: null,
    objNoPosition: s.objNoPosition.filter((x) => !of(x)),
    // a comparison of the files that are left is asked again (its table counted the closed one)
    compareTable: null,
    compareJudge: s.compareJudge && (ids.has(s.compareJudge.baseline) || s.compareJudge.runs.some((r) => ids.has(r))) ? null : s.compareJudge,
    decimation: {},
    statsSplit: s.runs.some((r) => r.format !== "derived" && !ids.has(r.id)) ? s.statsSplit : null,      // before / after a moment of what is closed
    // flagship 3: a closed file's places leave the bar; the bar goes with the file it was asked about
    whereElse: s.whereElse && whereElseWithout(s.whereElse, ids),
    // IV5: the runs compared in *where they parted* - one of them closed: the mode closes with it
    parted: s.parted && [...s.parted.settings.a, ...s.parted.settings.b].some((x) => ids.has(x)) ? null : s.parted,
  });
}

/** Clear everything: the investigation's and the panels' results go with the files (the workspace is reset there). */
export function forgetAllRunState() {
  forgetRuns(useApp.getState().runs.map((r) => r.id));
  useApp.setState({ journal: [], stripSel: null, condResults: {}, condFocus: null, whereElse: null, condEdit: null, whatChanged: null, parted: null, caseOpen: null, caseFresh: null, caseDiff: {},
    changeMarks: null, statsSplit: null, compareTable: null, compareJudge: null, eventAt: null, listSel: [], analysisSeed: null, analysisPairSeed: null, startCard: null,
    msgFocus: null, compareOffer: null, quality: {}, logs: {}, findingMarks: {}, chainOf: {}, checksOf: {}, runModes: {}, decimation: {}, hiddenRecs: [] });
}
