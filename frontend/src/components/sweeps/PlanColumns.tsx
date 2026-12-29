/* EV0c (owner, 2026-12-12): the Columns step of a study run from the app - the definition. The columns its runs will
   write, before any table exists (or beside the table it was started from): each one's role, and for the inputs the
   envelope - the values to run as typed (MATLAB-style: `1:1:15, 18`) and their count; for the outputs (and the inputs)
   what is asked of them - at least, at most, what to optimise and its weight (SM-E17: the goal lives here, on the study
   file's own `constraints` and `objective`); on top how many runs the values make; the goal's rarer parts, the linked
   parameters and the conditions on the inputs are parts under the table (ColumnsPage.tsx); a study with no column yet asks how to begin
   instead (BeginWays.tsx). Every edit is the study
   file's own blocks (sweeps/setup.ts) through editStudy - one Undo with the tables. Only what the runs are: how to
   run them and round 1 are Next runs' (owner, 2026-12-12).
   CO-1 (owner, 2026-12-23: "each time I pressed Enter it put the column somewhere and I had to look for it"): the rows
   are in the user's order (`column_order`); the table ends with an empty row, and a list is typed as in a spreadsheet:
   name, Enter, values, Enter, name ... A row is keyed by its place, not its name, so a rename or a move does not take
   the focus away with the old row; where the focus goes after an edit is `go`.
   SF-3 (owner, 2026-12-23): the same screen before round 1 and after any round (an input was added after round 2 and the
   screen for it was another one). With the study's own table open it also has what that table adds: the columns the
   program wrote that nobody named, its new columns, how many sets meet a limit, and what only the results use. */
import { joined, marked, undrawn } from "../../i18n/drawn";
import { onlyWritten } from "../../sweeps/writtenRound";
import { Fragment, useEffect, useLayoutEffect, useRef, useState } from "react";
import { fmtInt, useT, type TFn } from "../../i18n";
import { useApp, type MenuItem } from "../../store";
import { helpApi, type Check } from "../../sweeps/helpApi";
import { byColumn, goalSaid, goalWords } from "../../sweeps/goodWords";
import { optionColumns } from "../../sweeps/options";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { addCells, pasteHeader } from "../../sweeps/pasteHeader";
import { copyText } from "../../errorReport";
import { notify } from "../../sweeps/notify";
import type { Study } from "../../sweeps/studyTypes";
import { isMany } from "../../sweeps/pasteColumns";
import { useSweeps } from "../../sweeps/state";
import { openSetup } from "../../sweeps/setups";
import { keyOf } from "../../keys";
import { useCommands } from "../../sweeps/commands";
import { goFlow } from "../../sweeps/goFlow";
import { usePool } from "../../sweeps/pool";
import { sayKind } from "../../sweeps/useHelp";
import { addInput, answerKind, askedKinds, badLinks, columnNames, dropAllColumns, dropColumn, typedForColumns, dropScales, inColumnOrder, isOwnValues, linkGroups, mcOf, moveColumn, paramNames, parseValues, planColumns, planGoal, readiness, renameColumn, seedsText, setAggregate,
  knowsOutputs, setAssumedValue, setEnvelope, setFront, setLink, setPrefer, setMonteCarlo, setPlanLimit, setPlanObjective, setPlanOther, setPlanTerm, type PlanRole } from "../../sweeps/setup";
import MonteCarloSection, { McWarnings } from "./MonteCarloSection";
import { baseOf, kindColumns } from "../../sweeps/columnRoles";
import { scaled, shareOf, termsOf } from "../../sweeps/objective";
import { JUDGES, type Judge } from "../../sweeps/model";
import { GoodCell, KindCells, KindHead, ResultsOnly, RoleSelect } from "./ColumnCells";
import { useRoom } from "../../sweeps/useRoom";
import { PageHead, PartCards, RowMenu } from "./ColumnsPage";
import BeginWays from "./BeginWays";
import { askValue, openPart, type PagePart } from "../../sweeps/columnsPage";
import { GoalMore, GoalRank, GoalWarnings, McStatSelect } from "./GoalsStep";
import GoalLine from "./GoalLine";
import { AddedAsk, AssumeAsk, KindAsk, TableChanges, ValuesCell } from "./ColumnValues";
import { FieldHelp, ReadLine } from "./FieldHelp";
import { goalsPart, tableParts } from "./columnParts";
import { useGoalCells } from "./GoalCells";
import { alsoWritten, ownTable } from "../../sweeps/tableRoles";
import { afterPress } from "../../sweeps/afterPress";
import { metOf } from "../../sweeps/coverage";
import { simpleLimit } from "../../sweeps/limits";
import { fmtValue } from "../../sweeps/scales";
import type { Study as Table } from "../../sweeps/state";
import { chooseMany, confirmAsk } from "../Overlays";
import { Icon } from "../../icons";
import { Field } from "./Field";
import { SourceCell } from "./CommandPreview";
import { TreeEditor } from "./OptionsEditor";
import { Example } from "./Example";

/** what the values field takes, said at its column */
const TAKES = ["20 to 80 step 5", "10, 20, 40", "soft, hard"];

/** an input: its envelope (values to run) is typed here */
const isInput = (r: PlanRole) => baseOf(r) === "param" || baseOf(r) === "hold";

/** A text field written when it is left; the stored value shown again after an undo (key = the value) or an edit not
 *  taken (`onDone` says false). `onEnter`: where the focus goes after Enter. */
function Cell({ value, onDone, onEnter, label, className }: { value: string; onDone: (v: string) => void | boolean; onEnter?: () => void; label: string; className?: string }) {
  return <input key={value} className={`su-in${className ? " " + className : ""}`} defaultValue={value} aria-label={label} dir="ltr"
    onBlur={(e) => { const at = e.target, v = at.value; if (v !== value) afterPress(() => { if (onDone(v) === false) at.value = value; }); }}
    onKeyDown={(e) => { if (e.key === "Enter") { e.currentTarget.blur(); if (!e.ctrlKey && !e.metaKey) onEnter?.(); } }} />;
}

/** Where the focus goes once the table is drawn: a row's cell (`nth` control of the cell), or the empty row. */
type Spot = "new" | { row: number; cell: number; nth?: number };
const NAME = 0, ROLE = 1;                  // the kinds are a cell each from ROLE on; the values come after them
/** the table's width from which the kinds are columns, beside the values and what is good */
const KINDS_ROOM = 1040;
const CONTROLS = "input, select, textarea, button";

export default function PlanColumns() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useStudyPanel((x) => x.study);
  const guess = useStudyPanel((x) => x.guess);
  const path = useStudyPanel((x) => x.path);
  const table = useRef<HTMLTableElement>(null), next = useRef<Spot | null>(null);
  const [, redraw] = useState(0);
  const [roomRef, wide] = useRoom(KINDS_ROOM);
  const kinds = wide ? kindColumns("plan").length : 1, VALUES = ROLE + kinds, TOOLS = VALUES + 3, ALL = TOOLS + 1;
  const [filing, setFiling] = useState<string | null>(null);            // the column whose file is being typed (its row's menu)
  // EV1: the envelope counted by the server (linked parameters, the conditions, what was proposed) - never listed here
  const { pool, error: poolError } = usePool(study, path);
  const own = useSweeps((x) => (x.common.demo ? null : ownTable(x.common.study, x.studies[x.active])));
  const changes = useStudyPanel((x) => x.loopProgress?.changes);
  const found = useCommands(Object.keys(study?.launcher?.sources ?? {}).length > 0).p?.sources ?? [];
  useLayoutEffect(() => {
    const to = next.current, body = table.current?.tBodies[0];
    next.current = null;
    if (!to || !body) return;
    const row = to !== "new" && body.rows[to.row]?.matches("[data-col]") ? body.rows[to.row] : null;
    // the kinds: the circle that is on (or the list)
    const at = row && to !== "new" ? (to.cell === ROLE ? row.querySelector("input[type=radio]:checked, input[type=radio][data-guess]")?.closest("td") : null) ?? row.cells[to.cell] : null;
    const el = at?.querySelectorAll<HTMLElement>(CONTROLS)[typeof to === "object" ? to.nth ?? 0 : 0] ?? body.querySelector<HTMLElement>(".pl-new");
    el?.focus();
    if (el instanceof HTMLInputElement) el.select();
  });
  // begun from *How do you want to begin?* by the keyboard: it goes on at the first value to type
  const began = useRef(false);
  useEffect(() => {
    const none = !!document.querySelector(".bg-begin");
    if (began.current && !none && document.activeElement === document.body) table.current?.querySelector<HTMLElement>(".pl-text, .pl-new")?.focus();
    began.current = none;
  });
  if (!study) return null;
  const cols = planColumns(study), r = readiness(study, guess), mc = mcOf(study);
  const names = columnNames(study);
  const rows = inColumnOrder(study, [...cols, ...(mc ? [{ name: mc.column, seeds: mc }] : [])]);
  const go = (to: Spot) => { next.current = to; redraw((n) => n + 1); };
  const many = (text: string) => addCells(t, text);
  /** A name typed in the empty row: a new parameter at the end, or the row that has it already. */
  const add = (typed: string): string => {
    const n = typed.trim();
    if (isMany(n)) { many(n); return ""; }
    if (n && names.includes(n)) notify(t("plNameThere", { n: marked`\u2068${n}\u2069` }));
    else if (n) editStudy((x) => addInput(x, n));
    return n;
  };
  const rename = (from: string, typed: string): boolean => {
    const to = typed.trim();
    if (!to || to === from) return false;
    if (names.includes(to)) { notify(t("plNameThere", { n: marked`\u2068${to}\u2069` })); return false; }
    editStudy((x) => renameColumn(x, from, to));
    return true;
  };
  const spotOf = (el: HTMLElement): Exclude<Spot, "new"> | null => {
    const td = el.closest("td"), tr = td?.closest("tr");
    return td && tr?.dataset.col !== undefined ? { row: tr.sectionRowIndex, cell: td.cellIndex, nth: Math.max(0, [...td.querySelectorAll(CONTROLS)].indexOf(el)) } : null;
  };
  /** The row moved one place; what was being typed in it is written first, and the focus goes with it. */
  const move = (at: Exclude<Spot, "new">, by: -1 | 1) => {
    (document.activeElement as HTMLElement | null)?.blur();
    const now = columnNames(useStudyPanel.getState().study!), to = at.row + by;
    if (to >= 0 && to < now.length) editStudy((x) => moveColumn(x, now[at.row], by));
    go({ ...at, row: Math.max(0, Math.min(now.length - 1, to)) });
  };
  /** The row's ×: the column and what was said of it, at once; the keyboard is on the × that took its place. */
  const remove = (name: string, row: number) => {
    editStudy((x) => dropColumn(x, name));
    notify(t("plDeleted", { c: marked`\u2068${name}\u2069` }));
    go({ row, cell: TOOLS, nth: 1 });
  };
  const removeAll = async () => {
    if (typedForColumns(study) && !(await confirmAsk(t("plDeleteAllAsk"), t("plDeleteAllText"), t("plDeleteAll"), true))) return;
    editStudy(dropAllColumns);
    notify(t("plDeletedAll"));
  };
  const onKeys = (e: React.KeyboardEvent<HTMLElement>) => {
    const el = e.target as HTMLElement, k = keyOf(e.nativeEvent);
    const at = spotOf(el);
    if (e.altKey && !e.ctrlKey && !e.metaKey && (k === "ArrowUp" || k === "ArrowDown")) {
      e.preventDefault();                               // (Alt+Down on a list would open it)
      if (at) move(at, k === "ArrowUp" ? -1 : 1);
    } else if ((e.ctrlKey || e.metaKey) && !e.altKey && (k === "z" || k === "y") && el instanceof HTMLInputElement && el.value === el.defaultValue) {
      // the focus stays in the table after each edit: with nothing typed in the cell, Undo is the study's
      e.preventDefault();
      const st = useSweeps.getState();
      if (k === "y" || e.shiftKey) st.redo(); else st.undo();
      go(at ?? "new");
    }
  };
  const onPaste = (e: React.ClipboardEvent<HTMLInputElement>) => {
    const text = undrawn(e.clipboardData.getData("text"));
    if (!isMany(text)) return;
    e.preventDefault();
    many(text);
    go("new");
  };
  const src = study.launcher?.sources ?? {};
  const inputs = cols.filter((c) => isInput(c.role)).map((c) => c.name);
  const g = planGoal(study), tableGoal = own?.question.goals[own.question.active];
  const limit = (col: string, op: ">=" | "<=", text: string) => {
    const v = Number(text.replace(/,/g, ""));
    if (!text || Number.isFinite(v)) editStudy((x) => setPlanLimit(x, col, op, text ? v : null));
  };
  const sent = (study.history ?? []).filter((h) => !onlyWritten(h)).reduce((a, h) => a + (h.proposals?.length ?? 0), 0) * r.combos;
  const about = (n: number) => (pool?.estimated ? t("plAbout", { n: fmtInt(n, lang) }) : fmtInt(n, lang));
  const left = pool ? (pool.not_run_runs !== undefined && pool.runs !== null ? pool.not_run_runs : null)
    : r.fullRuns !== null ? Math.max(0, r.fullRuns - sent) : null;
  const countOf = (c: { name: string; count: number | null }) => c.count ?? pool?.params.find((x) => x.name === c.name)?.count ?? null;   // (the server answers a moment later)
  const seen = Object.fromEntries([...(guess?.params ?? []), ...(guess?.scenarios ?? [])].map((x) => [x.name, x.values]));
  /** an input with nothing to run: said in its row, and named in Next runs (readiness) */
  const lacks = (c: { name: string; text: string }) => !c.text && (r.noValues.params.includes(c.name) || r.noValues.scenarios.includes(c.name));
  const asked = new Set(askedKinds(study));
  /** D5: it varies and nobody said whether it is chosen */
  const asks = (c: { name: string; text: string }) => asked.has(c.name) && (countOf({ ...c, count: null }) ?? parseValues(c.text).length) > 1;
  // the study's own table: under its files' names (`rename`)
  const ownName = Object.fromEntries(Object.entries(own ? study.tables[0].rename ?? {} : {}).map(([o, n]) => [n, o]));
  const met = (col: string, op: ">=" | "<=") => {
    const i = tableGoal?.conditions.findIndex((c) => simpleLimit(c) && c.column === (ownName[col] ?? col) && c.op === op) ?? -1;
    return own ? metOf(own, i) : undefined;
  };
  const span = (col: string) => { const c = own?.columns.find((x) => x.name === (ownName[col] ?? col)); return c && c.min !== undefined && c.max !== undefined ? t("ecInRuns", { lo: fmtValue(c.min), hi: fmtValue(c.max) }) : ""; };
  /** *Good when*: what is asked of the column - an output, or a number we choose */
  const said = byColumn(t, g.other, names);
  const good = (c: { name: string; role: PlanRole }) => {
    const out = c.role === "output", i = g.terms.findIndex((x) => x.column === c.name), ws = g.terms.map((x) => x.weight);
    if (!out && c.role !== "param") return null;
    return <GoodCell col={c.name} input={!out} weights={ws} met={(op) => met(c.name, op)}
      ask={{ limits: g.limits[c.name] ?? {}, also: said.also[c.name], ...(i >= 0 ? { direction: g.terms[i].direction, weight: ws[i], share: shareOf(ws, i) } : {}) }}
      onDrop={(k) => editStudy((x) => setPlanOther(x, planGoal(x).other.filter((_, j) => j !== k)))} onLimit={(op, v) => limit(c.name, op, v)} onDirection={(d) => editStudy((x) => setPlanTerm(x, c.name, { direction: d }))}
      onWeight={(w) => editStudy((x) => setPlanTerm(x, c.name, { weight: w }))} />;
  };
  const assumedAt = (n: string) => study.assumed?.[n];
  /** the kind with its value, and what the row's menu sets */
  const kindSaid = (c: { name: string; role: PlanRole }) => (c.role === "assume" && assumedAt(c.name) !== undefined ? t("ecAssumed", { v: assumedAt(c.name)! })
    : c.role === "param" && study.prefer?.[c.name] !== undefined ? t("ecRather", { v: study.prefer[c.name] }) : undefined);
  const varied = cols.filter((c) => isInput(c.role) && c.text), counts = varied.map(countOf);
  // "9 azimuth × 2 wind": said only where the product is the whole story (no links, no conditions)
  const product = counts.reduce<number>((a, n) => a * (n ?? 0), 1), times = mc && pool?.runs ? pool.runs / product : 1;
  const why = varied.length > (mc ? 0 : 1) && pool && !pool.estimated && pool.runs !== null && Number.isInteger(times) && (times === 1 || times === mc?.count) && product * times === pool.runs
    ? marked`\u2066${[...varied.map((c, i) => `${fmtInt(counts[i]!, lang)} ${c.name}`), ...(times > 1 ? [`${fmtInt(times, lang)} ${mc!.column}`] : [])].join(" × ")}\u2069` : "";
  const stepless = r.noValues.params.filter((n) => cols.find((c) => c.name === n)?.text?.trim());       // (typed, and a range with no step: 50-70)
  const bare = r.noValues.params.filter((n) => !stepless.includes(n)).join(", "), total = pool ? pool.runs : r.fullRuns, reading = !pool && !poolError && r.fullRuns === 0;          // (design choices: how many is the server's to say)
  const answer = r.missing.includes("params") ? t("ecAnsNothing") : r.missing.includes("range") ? (stepless.length ? t("ecAnsNoStep", { c: marked`\u2068${stepless.join(", ")}\u2069` }) : t("ecAnsNoValues")) : total === null ? t("ecAnsOpen")
    : <><span className="pl-in-envelope">{reading ? "…" : about(total)}</span> {t(total === 1 ? "ecAnsRun" : "ecAnsRuns")}</>;
  const lead = r.missing.includes("range") && bare ? t("ecAnsType", { list: marked`\u2068${bare}\u2069` })
    : !r.missing.includes("params") && total === null ? t("ecAnsOpenWhy", { list: marked`\u2068${varied.filter((_, i) => counts[i] === null).map((c) => c.name).join(", ")}\u2069` })
      : <><span className="pl-runs-of">{why && <bdi dir="ltr">{why}</bdi>}</span>{left !== null && total !== null && left < total && <>{why && " · "}<span className="pl-not-run">{t("ecNotRun", { n: about(left) })}</span></>}</>;
  const unread = cols.some((c) => c.role === "param" && !isOwnValues(c.text));       // said at its field
  const empty = !rows.length && !own;                                  // no column yet: how to begin, not an empty table
  const idle = r.missing.includes("params") || r.missing.includes("range");   // nothing to run: *Next* is not the thing to do
  const first = cols.find((c) => isInput(c.role) && !c.text) ?? cols.find((c) => isInput(c.role));
  const parts: PagePart[] = [
    { id: "goal", title: t("pgMore"), tip: t("ecTip_goal"), add: t("ecAdd_goal"), used: study.tables[0]?.aggregate && study.tables[0].aggregate !== "worst" ? t("ecUseJudge", { v: t(`swJudge_${study.tables[0].aggregate}`) }) : own?.question.robust && Object.keys(own.question.robust).length ? t("ecUseGoal") : "",
      body: () => <PlanGoalPart own={own} /> },
    ...planParts(t, study),
    ...(own ? [goalsPart(t, own)] : []),
    ...(own ? tableParts(t, own, true) : []),
    { id: "name", title: t("suName"), tip: t("ecTip_name"), add: t("ecAdd_name"), body: () => <NamePart /> },
  ];
  const seenIn = (n: string) => found.find((f) => f.name === n);
  const preferOf = async (c: { name: string; text: string }) => {
    const v = await askValue(`${c.name}: ${t("ecRowPrefer")}`, t("ecPreferWhy"), t("ecNone"), parseValues(c.text), study.prefer?.[c.name]);
    if (v !== undefined) editStudy((x) => setPrefer(x, c.name, v));
  };
  const menuOf = (c: { name: string; role: PlanRole; text: string }, i: number): (MenuItem | false)[] => {
    const vals = parseValues(c.text), pick = (title: string, note: string, now: number | string | undefined, f: (x: Study, v: number | string | null) => Study) => async () => {
      const v = await askValue(title, note, t("ecNone"), vals, now);
      if (v !== undefined) editStudy((x) => f(x, v));
    };
    return [
      c.role === "param" && { label: t("ecRowLimit"), run: () => useSweeps.setState({ goodOpen: c.name }) },
      isInput(c.role) && { label: t("ecRowFile"), run: () => setFiling(c.name) },
      c.role === "assume" && vals.length > 1 && { label: t("ecRowAssume"), run: () => { void pick(t("ecAssumeAsk"), t("ecAssumeWhy"), assumedAt(c.name), (x, v) => setAssumedValue(x, c.name, v))(); } },
      c.role === "param" && vals.length > 1 && { label: t("ecRowPrefer"), run: () => { void preferOf(c); } },
      !!own && baseOf(c.role) === "hold" && { label: t("ecRowValues"), run: () => openPart("scenarios") },
      { label: t("ecRowUp"), keys: "Alt+↑", disabled: i === 0, run: () => move({ row: i, cell: TOOLS }, -1) },
      { label: t("ecRowDown"), keys: "Alt+↓", disabled: i === rows.length - 1, run: () => move({ row: i, cell: TOOLS }, 1) },
      wide && { label: t("ecRowSeed"), title: t("swRoleMcSeedTip"), run: () => sayKind(c.name, "mc_seed") },
    ];
  };
  return (
    <div className="sw-study sw-plan ec-page" data-part="setup" data-missing={r.missing.join(" ")}>
      <main className="sw-center sw-plan-center">
        <PageHead answer={empty ? t("bgTitle") : answer} lead={empty ? undefined : lead} good={<><PlanGoalLine own={own} /><FrontChoice />{own && <GoalLine study={own} />}</>}
          primary={<button className={`btn ${idle ? "outline" : "primary"} pl-to-next`} onClick={() => goFlow("next")}>{t("pgToNext")} {lang === "he" ? "←" : "→"}</button>} />
        {own && <GoalWarnings study={own} />}
        <McWarnings />
        <TableChanges />
        {poolError && !unread && !bare && <PoolProblem error={poolError} />}
        {empty ? <BeginWays /> : <>
        <div className="pl-header-tools">
          <button type="button" className="btn outline sm pl-paste-header" title={t("plPasteTip")} onClick={() => { void pasteHeader(t); }}>{t("plPaste")}…</button>
          <button type="button" className="btn outline sm pl-copy-header" title={t("plCopyTip")} disabled={!names.length}
            onClick={() => { const line = names.join(","); void copyText(line).then((ok) => notify(ok ? t("plCopied", { line: marked`\u2066${line}\u2069` }) : t("plCopyFailed"), ok ? "info" : "error")); }}>{t("plCopyHeader")}</button>
          <button type="button" className="btn outline sm pl-delete-all" disabled={!rows.length} onClick={() => { void removeAll(); }}>{t("plDeleteAll")}</button>
          <button type="button" className="btn outline sm pl-save-columns" disabled={!names.length} onClick={() => openSetup("save")}>{t("plSaveColumns")}</button>
          <button type="button" className="btn outline sm pl-load-columns" onClick={() => openSetup("load")}>{t("plLoadColumns")}</button>
        </div>
        <div className="sw-table-wrap" ref={roomRef}>
          <table ref={table} className="sw-table sw-roles sw-goal-table sw-sticky-first pl-cols" onKeyDown={onKeys}>
            <thead><KindHead where="plan" wide={wide} column={first?.name}
              before={<th rowSpan={wide ? 2 : 1} className="pl-name-h">{t("swColumn")}</th>}
              after={<><th rowSpan={wide ? 2 : 1}>{t("plEnvelope")} <FieldHelp field="values" column={first?.name} onPut={first && !first.text ? (v) => editStudy((x) => setEnvelope(x, first.name, v)) : undefined} />
                <span className="hint pl-takes" title={t("plTakes")}>{TAKES.map((x, i) => <Fragment key={x}>{i > 0 && " · "}<bdi dir="ltr">{x}</bdi></Fragment>)}</span></th>
              <th rowSpan={wide ? 2 : 1} className="num">{t("plCount")}</th>
              <th rowSpan={wide ? 2 : 1}>{t("ecGood")} <FieldHelp field="at_most" column={cols.find((c) => c.role === "output")?.name} /></th><th rowSpan={wide ? 2 : 1} /></>} /></thead>
            <tbody>
              {rows.map((c, i) => ("seeds" in c ? (
                /* MC: the seed column is the app's - its values are Monte Carlo's seeds (at the side), never typed here */
                <tr key="mc" className="pl-mc-row" data-col={c.name} data-role="mc_seed" title={t("mcSeedRowHint")}>
                  <td className="sw-col-name"><span className="sw-ellipsis">{c.name}</span></td>
                  <td className="sw-role-cell" colSpan={kinds}><RoleSelect name={c.name} value="mc_seed" where="plan" disabled onChange={() => {}} /></td>
                  <td className="pl-envelope hint pl-mc-seeds">{t("mcSeedRow", { seeds: "" })}<bdi dir="ltr">{seedsText(c.seeds.seeds)}</bdi></td>
                  <td className="num pl-count">{fmtInt(c.seeds.count, lang)}</td><td /><td /></tr>
              ) : (
                <tr key={i} data-col={c.name} data-role={c.role} className={`${c.role === "ignore" ? "sw-unused" : ""}${g.limits[c.name] || said.also[c.name] || g.terms.some((x) => x.column === c.name) ? " sw-goal-on" : ""}`}>
                  <td className="sw-col-name"><Cell value={c.name} label={t("swColumn")} onDone={(v) => rename(c.name, v)}
                    onEnter={() => go({ row: i, cell: isInput(c.role) ? VALUES : NAME })} />
                    {isInput(c.role) && (filing === c.name ? <FileSpot name={c.name} all={inputs} found={found} onLeave={() => setFiling(null)} />
                      : src[c.name] && <button type="button" tabIndex={-1} className={`linklike pl-file${seenIn(c.name)?.exists === false || seenIn(c.name)?.count === 0 ? " sw-error" : ""}`} data-source={c.name} title={src[c.name]} onClick={() => setFiling(c.name)}>{t("ecInFile", { f: marked`\u2066${src[c.name].split(/[\\/]/).pop()}\u2069` })}</button>)}</td>
                  <KindCells name={c.name} value={c.role} where="plan" wide={wide} asked={asks(c)} said={kindSaid(c)} onChange={(role) => sayKind(c.name, role)} />
                  <td className="pl-envelope">{isInput(c.role)
                    ? <><ValuesCell name={c.name} value={c.text} words={c.role !== "param" || asked.has(c.name)} held={baseOf(c.role) === "hold"} label={t("plEnvelope")} none={lacks(c) ? t(baseOf(c.role) === "hold" ? "plNotSent" : "plNoValuesRun") : ""}
                        onEnter={() => go("new")} onDone={() => go({ row: i, cell: VALUES })}
                        choices={c.role === "option"} seen={seen[c.name]?.slice(0, 6).join(", ")} />
                      {/* T12: of values typed as a list - with the caret in them, or once one is preferred. Its place is kept: nothing moves */}
                      {c.role === "param" && !asks(c) && !c.text.includes(":") && (study.prefer?.[c.name] !== undefined || parseValues(c.text).length > 1) && <button type="button" tabIndex={-1} className="linklike pl-prefer" data-on={study.prefer?.[c.name] !== undefined ? "1" : "0"}
                        title={t("ecPreferWhy")} onMouseDown={(e) => e.preventDefault()} onClick={() => { void preferOf(c); }}>{study.prefer?.[c.name] !== undefined ? t("ecPrefers", { v: study.prefer[c.name] }) : t("ecPreferAsk")}</button>}
                      {/* what the list said in its closed cell: the value assumed, or preferred (typed values say it by their link) */}
                      {wide && kindSaid(c) && !(c.role === "param" && !asks(c) && !c.text.includes(":")) && <span className="hint pl-kind-said">{kindSaid(c)}</span>}
                      {asks(c) && <KindAsk name={c.name} />}
                      {c.role === "assume" && (countOf(c) ?? 0) > 1 && assumedAt(c.name) === undefined && <AssumeAsk values={parseValues(c.text)} onPick={(v) => editStudy((x) => setAssumedValue(x, c.name, v))} />}
                      {c.role === "param" && g.limits[c.name] && <span className="hint pl-limit-says">{t("ecLimitOnInput", { c: marked`\u2068${c.name}\u2069` })}</span>}
                      {changes?.added.filter((a) => a.column === c.name).map((a) => <AddedAsk key={a.column} a={a} inFile={(src[c.name] && found.find((f) => f.name === c.name)?.value) || null} />)}</>
                    : <span className="hint">{(c.role === "output" && span(c.name)) || t(c.role === "output" ? "plWritten" : "plNotUsed")}</span>}</td>
                  <td className="num pl-count">{isInput(c.role) ? (countOf(c) === null ? (c.text ? t("plContinuous") : "–") : fmtInt(countOf(c)!, lang)) : ""}</td>
                  <td className="gw-cell">{good(c)}</td>
                  <td className="pl-row-tools"><RowMenu name={c.name} items={menuOf(c, i)} />
                    <button type="button" className="iconbtn sm pl-row-del" aria-label={t("plDelCol", { c: c.name })} title={t("plDelCol", { c: c.name })} onClick={() => remove(c.name, i)}><Icon.X width={13} height={13} /></button></td>
                </tr>
              )))}
              <tr key="new" className="pl-new-row"><td className="sw-col-name"><input className="su-in pl-new" aria-label={t("plNewColumn")} placeholder={t("ecNewRow")} dir="ltr"
                onPaste={onPaste} onBlur={(e) => { const at = e.target, v = at.value; if (v) afterPress(() => { add(v); at.value = ""; }); }}
                onKeyDown={(e) => {
                  const box = e.currentTarget;
                  if (e.key === "Escape") box.value = "";
                  if (!(e.key === "Enter" || (e.key === "Tab" && !e.shiftKey)) || e.ctrlKey || e.metaKey || !box.value.trim()) return;
                  e.preventDefault();
                  const n = add(box.value);
                  box.value = "";
                  if (!n) { go("new"); return; }
                  const s = useStudyPanel.getState().study!, row = columnNames(s).indexOf(n), role = planColumns(s).find((c) => c.name === n)?.role;
                  go({ row, cell: role && isInput(role) ? VALUES : ROLE });
                }} /></td><td colSpan={ALL - 1} className="hint pl-new-hint">{t("plNewHint")}</td></tr>
              {own && <TableRows table={own} study={study} names={alsoWritten(study, own, names)} ownName={ownName} wide={wide} />}
              {!cols.length && <tr><td colSpan={ALL} className="hint pl-empty">{t("plEmpty")}</td></tr>}
            </tbody>
          </table>
        </div>
        <PartCards parts={parts} />
        </>}
      </main>
    </div>
  );
}

/** The file of a column, typed under its name: it stays, with what was found in the file, until one goes on elsewhere. */
function FileSpot({ onLeave, ...cell }: { name: string; all: string[]; found: Parameters<typeof SourceCell>[0]["found"]; onLeave: () => void }) {
  const box = useRef<HTMLDivElement>(null), leave = useRef(onLeave);
  useEffect(() => { leave.current = onLeave; });
  useEffect(() => {
    const away = (e: Event) => { if (e.target instanceof Node && e.target.isConnected && !box.current?.contains(e.target)) leave.current(); };
    const tab = (e: KeyboardEvent) => { if (e.key === "Tab") away(e); };
    window.addEventListener("click", away); window.addEventListener("keyup", tab);
    return () => { window.removeEventListener("click", away); window.removeEventListener("keyup", tab); };
  }, []);
  return <div ref={box}><SourceCell {...cell} focus /></div>;
}

/** The rows the study's table adds: the columns its program wrote that nobody named, then the new columns. Their limits
 *  and goal are set on the table, which writes them into the study's goal (studyStore.followTableGoals). */
function TableRows({ table, study, names, ownName, wide }: { table: Table; study: Study; names: string[]; ownName: Record<string, string>; wide: boolean }) {
  const t = useT();
  const goal = useGoalCells(table);
  const kinds = wide ? kindColumns("plan").length : 1;
  const range = (n: string) => { const c = table.columns.find((x) => x.name === n); return c?.min !== undefined && c.max !== undefined ? t("ecInRuns", { lo: fmtValue(c.min), hi: fmtValue(c.max) }) : t("plWritten"); };
  return (
    <>
      {names.length > 0 && <tr className="pl-also"><td colSpan={kinds + 5} className="hint">{t("ecAlso")}</td></tr>}
      {names.map((n) => { const o = ownName[n] ?? n; return (
        <tr key={`also ${n}`} data-col={n} data-role="output" data-also="1" className={goal.mark(o).trim()}>
          <td className="sw-col-name"><span className="sw-ellipsis" title={n}>{n}</span></td>
          <KindCells name={n} value="output" where="plan" wide={wide} onChange={(role) => editStudy((x) => answerKind(x, n, role as PlanRole))} />
          <td className="pl-envelope hint">{range(o)}</td><td /><td className="gw-cell">{goal.good(o)}</td><td /></tr>); })}
      {table.question.derived.filter((d) => !study.tables[0].roles?.[d.name]).map((d) => (
        <tr key={`ƒ${d.name}`} data-col={d.name} data-role="derived" className={goal.mark(d.name).trim()}>
          <td className="sw-col-name"><span className="sw-ellipsis" title={d.name}>ƒ {d.name}</span></td>
          <td className="hint" colSpan={kinds}>{t("swNewColumn")}{d.kind !== "row" && <> <ResultsOnly /></>}</td><td className="pl-envelope hint">{goal.dist(d.name)}</td><td /><td className="gw-cell">{goal.good(d.name)}</td><td /></tr>
      ))}
    </>
  );
}

/** Under the answer: what is good, in words - or that nothing says it yet. */
function PlanGoalLine({ own }: { own: Table | null }) {
  const t = useT();
  const study = useStudyPanel((x) => x.study)!;
  const g = planGoal(study);
  const goal = own?.question.goals[own.question.active], also = byColumn(t, g.other, columnNames(study));
  const say = goal ? goalSaid(t, goal) : goalWords(t, g.limits, g.terms, also.also, also.rest, g.terms.length ? "" : g.expr, g.sense);
  // D6: what the program writes is not known yet, so there is nothing to choose from: one run shows it
  const unknown = !knowsOutputs(study) && !!study.launcher?.submit?.length;
  // no result column yet: nothing to say a goal of
  if (!say && !unknown && !own && !planColumns(study).some((c) => c.role === "output")) return null;
  return (
    <p className={`pg-now ec-good${say ? "" : " sw-warn"}`} data-goal={say ? "1" : "0"} role="status">{say ? t("ecGoodSay", { g: say })
      : unknown ? <>{t("rxNoOutputs")} <button className="btn outline sm pg-try" onClick={() => { useSweeps.setState({ tryAsked: true }); goFlow("next"); }}>{t("rnTry")}</button></>
        : t("ecNoGoalYet")}</p>
  );
}

/** Two results or more to optimise: one best by the weights, or the whole front - what the next runs look for, and when they stop. */
function FrontChoice() {
  const t = useT();
  const objective = useStudyPanel((x) => x.study!.tables[0]?.objective);
  if (termsOf(objective).length < 2) return null;
  const all = !!objective?.front;
  return (
    <div className="pg-front" data-testid="sw-front"><span id="pg-front">{t("frAsk")}</span>
      <div className="seg" role="group" aria-labelledby="pg-front">{([false, true] as const).map((on) => <button type="button" key={String(on)} data-act={on ? "front" : "one-best"} className={all === on ? "on" : ""} aria-pressed={all === on}
        title={t(on ? "frAllTip" : "frOneTip")} onClick={() => editStudy((x) => setFront(x, on))}>{t(on ? "frAll" : "frOne")}</button>)}</div>
      {all && <span className="hint">{t("frAllSay")}</span>}</div>
  );
}

/** What the server could not count, in the page's language: its checks of the conditions and the links; else its own words. */
function PoolProblem({ error }: { error: string }) {
  const study = useStudyPanel((x) => x.study)!, path = useStudyPanel((x) => x.path);
  const [list, setList] = useState<Check[] | null>(null);
  useEffect(() => {
    let live = true;
    helpApi.check(study, path).then((r) => { if (live) setList(r.checks.filter((c) => c.level === "error" && ["condition", "condition_names", "links"].includes(c.code))); }).catch(() => { if (live) setList([]); });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- asked once for each error said
  }, [error]);
  if (!list) return null;
  return <div className="pl-pool-error" role="alert">{list.length ? list.map((c, i) => <ReadLine key={i} check={c} />) : <p className="sw-warn">{error}</p>}</div>;
}

/** The goal's rarer parts: how a set is judged over its runs, conditions of other forms, an expression to optimise. */
function PlanGoalPart({ own }: { own: Table | null }) {
  const t = useT();
  const study = useStudyPanel((x) => x.study)!;
  const g = planGoal(study), mc = mcOf(study);
  const results = planColumns(study).filter((c) => c.role === "output").map((c) => c.name);
  const expr = g.terms.length ? "" : g.expr;              // an expression written by hand, not a column
  return (
    <div className="pg-more">
      {/* MC: the two levels - over a set's samples, then across the scenarios */}
      {mc && <McStatSelect value={mc.statistic} onChange={(s) => editStudy((x) => setMonteCarlo(x, { statistic: s }))} />}
      <label className="sw-field sw-judge" title={t("swJudgeHint")}>{t(mc ? "mcAcross" : "swJudgeBy")}
        <select className="pg-judge" value={study.tables[0]?.aggregate ?? "worst"} onChange={(e) => editStudy((x) => setAggregate(x, e.target.value as Judge))}>
          {JUDGES.map((j) => <option key={j} value={j}>{t(`swJudge_${j}`)}</option>)}
        </select></label>
      <label className="sw-field">{t("pgOther")}
        <textarea key={g.other.join("\n")} className="su-in pg-other" dir="ltr" rows={3} spellCheck={false} defaultValue={g.other.join("\n")}
          aria-label={t("pgOther")}
          onBlur={(e) => { const v = e.target.value.split("\n").map((x) => x.trim()).filter(Boolean); if (v.join("\n") !== g.other.join("\n")) editStudy((x) => setPlanOther(x, v)); }} />
        <Example say="otherGoal" text={`${results[0] ?? "overshoot"} < ${results[1] ?? "rise_time"}`} />
      </label>
      <p className="hint">{t("pgOtherHint")}</p>
      <label className="sw-field">{t("pgExpr")}
        <Cell value={expr} className="pg-expr" label={t("pgExpr")} onDone={(v) => editStudy((x) => setPlanObjective(x, v, g.sense))} />
        <Example say="formula" text={`${results[0] ?? "energy"} + 10 * ${results[1] ?? "overshoot"}`} />
      </label>
      {expr && <div className="seg">{(["min", "max"] as const).map((d) => <button key={d} className={g.sense === d ? "on" : ""} aria-pressed={g.sense === d}
        onClick={() => editStudy((x) => setPlanObjective(x, expr, d))}>{t(d === "min" ? "swMinimize" : "swMaximize")}</button>)}</div>}
      <p className="hint">{t("pgExprHint")}</p>
      {own ? <><GoalRank study={own} /><GoalMore study={own} own /></>
        : g.terms.some(scaled) && <button className="linklike sw-rescale" title={t("swRescaleHint")} onClick={() => editStudy(dropScales)}>{t("swRescale")}</button>}
    </div>
  );
}

/** The parts of a study itself, about its inputs: what moves together, the conditions, the design choices, Monte Carlo. */
function planParts(t: TFn, study: Study): PagePart[] {
  const groups = Object.values(linkGroups(study)), conds = study.search?.constraints ?? [], mc = mcOf(study);
  return [
    { id: "links", title: t("plLinked"), tip: t("ecTip_links"), add: t("ecAdd_links"), used: groups.length ? t("ecUseLinks", { v: joined(groups.map((g) => marked`\u2066${g.join(" ↔ ")}\u2069`), "; ") }) : "", body: () => <LinksPart /> },
    { id: "conditions", title: t("plConditions"), tip: t("ecTip_conditions"), add: t("ecAdd_conditions"), used: conds.length ? t("ecUseConditions", { v: marked`\u2066${conds.join("; ")}\u2069` }) : "", body: () => <InputConditions /> },
    { id: "options", title: t("swOptions"), tip: t("ecTip_options"), add: t("ecAdd_options"), used: study.options ? t("ecUseOptions", { v: marked`\u2068${optionColumns(study.options).join(", ")}\u2069` }) : "",
      body: () => <TreeEditor tree={study.options} params={planColumns(study).filter((c) => c.role === "param" || c.role === "option").map((c) => ({ name: c.name, values: parseValues(c.text) }))}
        onChange={(tree) => editStudy((x) => { const n = { ...x }; if (tree) n.options = tree; else delete n.options; return n; })} /> },
    { id: "mc", title: t("mcTitle"), tip: t("ecTip_mc"), add: t("ecAdd_mc"), used: mc ? t("ecUseMc", { n: mc.count }) : "", body: () => <MonteCarloSection /> },
  ];
}

function NamePart() {
  const t = useT();
  const name = useStudyPanel((x) => x.study?.name ?? "");
  return <div className="ec-name"><Field value={name} label={t("suName")} className="su-name pl-name" onDone={(v) => editStudy((x) => ({ ...x, name: v }))} /><Example say="studyName" text={t("exStudyName")} /></div>;
}

/** Parameters that move together: value k of one with value k of the others. */
function LinksPart() {
  const t = useT();
  const study = useStudyPanel((x) => x.study)!;
  const groups = linkGroups(study), bad = new Set(badLinks(study));
  const free = paramNames(study).filter((n) => !study.search?.params?.[n]?.link);
  const link = async () => {
    const names = await chooseMany(t("plLinkTitle"), t("plLinkLabel"), paramNames(study).map((n) => ({ value: n, label: n })), []);
    if (!names || names.length < 2) return;
    const used = new Set(Object.keys(groups));
    const g = "ABCDEFGHIJKLMNOPQRSTUVWXYZ".split("").find((x) => !used.has(x)) ?? String(used.size + 1);
    editStudy((x) => setLink(x, names, g));
  };
  return (
    <div className="pl-links">
      {Object.entries(groups).map(([g, ns]) => (
        <div key={g} className={`pl-link${bad.has(g) ? " warn" : ""}`} data-link={g}>
          <span>{ns.join(" ↔ ")}</span>
          <button className="linklike" onClick={() => editStudy((x) => setLink(x, ns, null))}>{t("plUnlink")}</button>
          {bad.has(g) && <p className="sw-warn">{t("plLinkCounts")}</p>}
        </div>
      ))}
      <p className="hint">{t("plLinkedHint")}</p>
      <button className="btn outline sm pl-link-add" disabled={paramNames(study).length < 2 || free.length + Object.keys(groups).length < 2}
        onClick={() => { void link(); }}>{t("plLink")}…</button>
    </div>
  );
}

/** The conditions the inputs must meet: a combination that breaks one is never run. */
function InputConditions() {
  const t = useT();
  const said = useStudyPanel((x) => (x.study?.search?.constraints ?? []).join("\n"));
  return (
    <div className="pl-conds">
      <p className="hint">{t("plConditionsHint")}</p>
      <textarea key={said} className="su-in pl-cond-text" dir="ltr" rows={3} spellCheck={false} aria-label={t("plConditions")} defaultValue={said}
        onBlur={(e) => {
          const v = e.target.value.split(/[\n;]/).map((c) => c.trim()).filter(Boolean);
          if (v.join("\n") !== said) editStudy((x) => ({ ...x, search: { params: x.search?.params ?? {}, ...x.search, constraints: v } }));
        }} />
      <Example say="conditions" field="conditions" />
    </div>
  );
}
