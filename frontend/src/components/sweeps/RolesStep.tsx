/* Step 2, the columns and the goal (owner's spec, 2026-11-02; one screen with the goal since SM-E17): what each column is - a PARAMETER (what we choose;
   each combination is a parameter set), an OUTPUT (a result to set goals on), a CONDITION (what we
   don't choose: a parameter set must hold in every combination of them), an IDENTIFIER (a run id,
   or a link to the run's recording) or NOT USED. The guess is only a start.
   The middle: a tool row (undo / redo; the guessed roles back; Template ▾), the shape of the study as one row of
   numbers, the table of columns - what each is, and what is asked of it (GoalsStep's cells). The side panel: the goal
   now, then folding parts - each condition's values, the new columns, the goal's rarer options. */
import { joined, marked } from "../../i18n/drawn";
import { useEffect, useState } from "react";
import { onStudy } from "../../sweeps/keptStudies";
import { useApp, type MenuItem } from "../../store";
import { FileReadNote } from "./FileRead";
import { onlyInSaid } from "../../sweeps/onlyIn";
import NotNumbersNote from "./NotNumbersNote";
import { useT, type TKey } from "../../i18n";
import { Icon } from "../../icons";
import { sweepApi, type Role } from "../../sweeps/api";
import { assumptionsOf, useSweeps, type Study, type StudyColumn } from "../../sweeps/state";
import { colLabel, newHoldColumns } from "../../sweeps/view";
import { SOURCE } from "../../sweeps/readyTables";
import { roundsIn, stem } from "../../sweeps/stripText";
import DerivedEditor from "./DerivedEditor";
import OptionsEditor, { OptionsFound } from "./OptionsEditor";
import MonteCarloSection, { McWarnings } from "./MonteCarloSection";
import { optionColumns, removeOption } from "../../sweeps/options";
import { asOption, baseOf, kindColumns, type RoleChoice } from "../../sweeps/columnRoles";
import { fmtValue, signed } from "../../sweeps/scales";
import { notify } from "../../sweeps/notify";
import type { Derived } from "../../sweeps/model";
import { editStudy } from "../../sweeps/studyStore";
import { planColumns, planRole, setEnvelope, setPlanRole } from "../../sweeps/setup";
import { Field } from "./Field";
import { KindCells, KindHead, ResultsOnly, RoleSelect } from "./ColumnCells";
import { useRoom } from "../../sweeps/useRoom";
import { AssumeAsk } from "./ColumnValues";
import { GoalPart, GoalWarnings, TableFront } from "./GoalsStep";
import GoalLine from "./GoalLine";
import { KeepColumns, PageHead, PartCards, RowMenu } from "./ColumnsPage";
import { askValue, openPart, type PagePart } from "../../sweeps/columnsPage";
import { partOf } from "../../sweeps/coverage";
import { goalSaid } from "../../sweeps/goodWords";
import { goalsPart, tableParts } from "./columnParts";
import { runStepOf } from "../../sweeps/goFlow";
import { flowTitle, goFlow } from "./FlowNav";
import { useGoalCells } from "./GoalCells";
import { Example } from "./Example";

/** one value in every run, or empty */
const tellsNothing = (c: { constant: boolean; empty: boolean }) => c.constant || c.empty;

/** Identifiers is a run id or a recording (chosen beside it). */
const choiceOf = (r: Role): RoleChoice => (r === "id" || r === "recording" ? "ident" : r);
/** a condition with more values than this gets a search and "+N more" */
const FEW = 8;

/** The scenarios of the table, each with the values that count. */
export function Conditions({ study }: { study: Study }) {
  const t = useT();
  const holds = [...study.columns.filter((c) => c.role === "hold" && !study.question.removed.includes(c.name)), ...newHoldColumns(study)];
  return (
    <details className="sw-fold" open>
      <summary><b>{t("swConditions")}</b> <span className="hint">{holds.length}</span></summary>
      {holds.length ? holds.map((c) => <ConditionCard key={c.name} study={study} c={c} />) : <p className="hint">{t("swNoConditions")}</p>}
    </details>
  );
}

/** A condition's values: a folding card, its kept values in its title ("8 of 24"). Few values:
 *  chips; many: a search, the first chips, "+N more" (the whole list, each with its runs, the kept
 *  first), All / None on what the search finds; a number with many values can be a range. */
function ConditionCard({ study, c }: { study: Study; c: StudyColumn }) {
  const t = useT();
  const st = useSweeps.getState();
  const all = c.values ?? [];
  const many = !c.values || all.length > FEW;
  const keptNow = study.question.holdValues[c.name] ?? [];
  const [full, setFull] = useState<{ values: [string | number, number][]; numeric: boolean } | null>(null);
  const [q, setQ] = useState("");
  const [more, setMore] = useState(false);
  const [range, setRange] = useState<{ lo: string; hi: string } | null>(null);
  // the whole list (a column with more than 50 values has none in its description), with each value's runs
  useEffect(() => {
    if (!many) return;
    let live = true;
    sweepApi.values(study.tableId, c.name).then((r) => live && setFull({ values: r.values, numeric: r.numeric })).catch(() => {});
    return () => { live = false; };
  }, [many, study.tableId, c.name]);
  const values: (string | number)[] = full ? full.values.map((x) => x[0]) : all;
  const runsOf = new Map((full?.values ?? []).map(([v, n]) => [String(v), n]));
  const kept = keptNow.length ? keptNow : values;
  const keptSet = new Set(kept.map(String));
  const set = (next: (string | number)[]) => { if (next.length) st.setHoldValues(c.name, next.length >= values.length ? [] : next); };
  const toggle = (v: string | number) => set(keptSet.has(String(v)) ? kept.filter((x) => String(x) !== String(v)) : [...kept, v]);
  const fq = q.trim().toLowerCase();
  const found = values.filter((v) => !fq || String(v).toLowerCase().includes(fq));
  const chip = (v: string | number) => {
    const on = keptSet.has(String(v));
    return <button key={String(v)} className={`sw-pill${on ? " on" : ""}`} aria-pressed={on} title={runsOf.has(String(v)) ? t("swRunsN", { n: runsOf.get(String(v))! }) : undefined}
      onClick={() => toggle(v)}>{String(v)}</button>;
  };
  // closed: the kept values are always shown (and the first others, to tick)
  const firstChips = [...found.filter((v) => keptSet.has(String(v)) && keptNow.length), ...found.filter((v) => !(keptSet.has(String(v)) && keptNow.length))].slice(0, FEW);
  const rest = found.length - firstChips.length;
  const listed = [...found].sort((a, b) => Number(!keptSet.has(String(a))) - Number(!keptSet.has(String(b))));
  return (
    <details className="sw-cond-card">
      <summary><span className="sw-ellipsis" title={c.name}>{c.name}</span>
        <span className="hint">{t("swKeptOf", { n: kept.length, of: values.length || c.distinct })}</span></summary>
      <label className="acheck sw-split-toggle" title={t("swSplitThisHint")}>
        <input type="checkbox" checked={study.question.split === c.name} onChange={(e) => st.setSplit(e.target.checked ? c.name : null)} /> {t("swSplitThis")}
      </label>
      {!many ? <div className="sw-hold-values">{values.map(chip)}</div> : (
        <>
          <div className="sw-row">
            <input className="sw-search" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("swSearchValues")} aria-label={t("swSearchValues")} />
            <button className="linklike" onClick={() => set([...new Set([...kept.filter((x) => !found.includes(x)), ...found])])}>{t("swAll")}</button>
            <button className="linklike" onClick={() => set(kept.filter((x) => !found.some((f) => String(f) === String(x))))}>{t("swNone")}</button>
          </div>
          {!more && <div className="sw-hold-values">{firstChips.map(chip)}
            {rest > 0 && <button className="sw-pill sw-more" onClick={() => setMore(true)}>{t("swNMore", { n: rest })}</button>}</div>}
          {!more && keptNow.length > 0 && keptNow.length > FEW && <p className="hint">{t("swKeptList", { list: keptNow.slice(0, 20).join(", ") + (keptNow.length > 20 ? "…" : "") })}</p>}
          {more && (
            <div className="sw-value-list" role="group" aria-label={c.name}>
              {listed.map((v) => (
                <label key={String(v)} className="acheck"><input type="checkbox" checked={keptSet.has(String(v))} onChange={() => toggle(v)} />
                  <span className="sw-ellipsis" title={String(v)}>{String(v)}</span><span className="hint">{runsOf.get(String(v)) ?? ""}</span></label>
              ))}
              <button className="linklike" onClick={() => setMore(false)}>{t("swFewer")}</button>
            </div>
          )}
          {(full?.numeric ?? c.kind === "number") && (range ? (
            <div className="sw-row sw-range">
              <input type="number" value={range.lo} onChange={(e) => setRange({ ...range, lo: e.target.value })} aria-label={t("swRangeFrom")} />
              {c.min !== undefined && c.max !== undefined && <Example say="inData" range={[fmtValue(c.min), fmtValue(c.max)]} />}
              <span>–</span>
              <input type="number" value={range.hi} onChange={(e) => setRange({ ...range, hi: e.target.value })} aria-label={t("swRangeTo")} />
              {c.min !== undefined && c.max !== undefined && <Example say="inData" range={[fmtValue(c.min), fmtValue(c.max)]} />}
              <button className="btn outline sm" onClick={() => {
                const lo = range.lo === "" ? -Infinity : Number(range.lo), hi = range.hi === "" ? Infinity : Number(range.hi);
                const inside = values.filter((v) => typeof v === "number" && v >= lo && v <= hi);
                if (!inside.length) { notify(t("swRangeEmpty"), "error"); return; }
                set(inside); setRange(null);
              }}>{t("swApply")}</button>
            </div>
          ) : <button className="linklike" onClick={() => setRange({ lo: "", hi: "" })}>{t("swPickRange")}</button>)}
        </>
      )}
    </details>
  );
}

/** The new columns: a list (change, delete); the form opens only on + Add. `mark`: a study's own table - a column made
 *  per set is the results' alone (a formula of each run is in the goal the next rounds go by). */
export function NewColumns({ study, mark }: { study: Study; mark?: boolean }) {
  const t = useT();
  const st = useSweeps.getState();
  const [form, setForm] = useState<{ i: number; d: Derived } | "new" | null>(null);
  const derived = study.question.derived;
  return (
    <details className="sw-fold" open>
      <summary><b>{t("swNewColumns")}</b> <span className="hint">{derived.length}</span></summary>
      {derived.map((d, i) => (form && form !== "new" && form.i === i ? null : (
        <div key={d.name} className="sw-derived">
          <b className="sw-ellipsis" title={d.name}>ƒ {d.name}</b>
          <span className="hint sw-ellipsis" dir="ltr" title={d.kind === "row" ? d.expr : `${d.op}(${d.column})`}>{d.kind === "row" ? d.expr : `${d.op}(${d.column})`}</span>
          {mark && d.kind !== "row" && <ResultsOnly />}
          <button className="iconbtn sm" aria-label={t("swEditColumn", { n: d.name })} title={t("swEditColumn", { n: d.name })} onClick={() => setForm({ i, d })}><Icon.Edit width={13} height={13} /></button>
          <button className="iconbtn sm" aria-label={t("swRemove")} title={t("swRemove")} onClick={() => st.removeDerived(i)}><Icon.X width={13} height={13} /></button>
        </div>
      )))}
      {form ? <DerivedEditor key={form === "new" ? "new" : form.i} study={study} edit={form === "new" ? undefined : form} onDone={() => setForm(null)} />
        : <button className="btn outline" onClick={() => setForm("new")}><Icon.Plus width={14} height={14} /> {t("swAdd")}</button>}
    </details>
  );
}

/** The columns that tell nothing (one value in every run, or empty): "not used" in one click. */
function NothingBox({ study }: { study: Study }) {
  const t = useT();
  const st = useSweeps.getState();
  const removed = new Set(study.question.removed);
  const nothing = study.columns.filter(tellsNothing).filter((c) => c.role !== "ignore" && !removed.has(c.name));
  if (!nothing.length) return null;
  return (
    <div className="sw-hide-box">
      <b>{t("swHideNothing")}</b>
      <span className="hint">{t("swCleanNothing", { n: nothing.length })} {nothing.map((c) => c.name).join(", ")}</span>
      <button className="btn outline" onClick={() => nothing.forEach((c) => st.setRole(c.name, "ignore"))}>{t("swNothingUnused", { n: nothing.length })}</button>
    </div>
  );
}

export function RolesCenter({ study }: { study: Study }) {
  const t = useT();
  const st = useSweeps.getState();
  const removed = new Set(study.question.removed);
  const cols = study.columns;
  const check = new Set(study.toCheck ?? []);
  const sm = study.summary;
  const lang = useApp((x) => x.lang);
  // a column taken out in the old "clean" step shows as not used; any other role brings it back
  const roleOf = (c: StudyColumn): Role => (removed.has(c.name) ? "ignore" : c.role);
  const assumed = new Set(assumptionsOf(study));
  const tree = study.question.options, optCols = new Set(optionColumns(tree));
  const choose = (c: StudyColumn, r: RoleChoice) => {
    // MS-1: an input the study varies keeps the study's role - changed only here, this table counted other sets than
    // the study ("5 of 9 sets hold" beside "8 of 12"); What varies changes it for both, and deals with the earlier rounds
    const mine = study.studyTable ? plan?.[studyName(c.name)] : undefined;
    if (mine && (baseOf(mine.role as RoleChoice) === "param" || baseOf(mine.role as RoleChoice) === "hold") && baseOf(r) !== baseOf(mine.role as RoleChoice)) {
      notify(t("msRoleStudy", { c: studyName(c.name) }), "info", 12000);
      return;
    }
    if (removed.has(c.name)) st.setRemoved([...removed].filter((x) => x !== c.name));
    if (r === "assume") { st.setAssume(c.name, true); return; }
    if (assumed.has(c.name)) st.setAssume(c.name, false);
    if (r === "option") {
      if (c.role !== "param") st.setRole(c.name, "param");
      st.setQuestion({ options: asOption(tree, c.name, c.values ?? []) });
      return;
    }
    if (optCols.has(c.name)) st.setQuestion({ options: removeOption(tree, c.name) });
    const role: Role = r === "ident" ? (c.guessRole === "recording" || c.paths ? "recording" : "id") : r;
    st.setRole(c.name, role);
  };
  const goal = useGoalCells(study);
  const [roomRef, wide] = useRoom(1110);           // (one kind more than a study's own: identifiers)
  const kinds = wide ? kindColumns("table").length : 1;
  const changed = cols.some((c) => c.role !== c.guessRole);
  // EV0c: with the study file open, the inputs' envelope beside the values in the data - widening it asks for more runs
  // ... once it is to be run: a ready table has no program, and nothing here speaks of one (people test 13)
  const program = useSweeps(runStepOf);
  const cs = useSweeps((x) => (program && onStudy(x) && !x.common.demo ? x.common.study : null));
  const spec = cs ? cs.tables.find((x) => x.id === study.studyTable) ?? cs.tables[0] : null;
  const plan = cs ? Object.fromEntries(planColumns(cs).map((c) => [c.name, c])) : null;
  const studyName = (n: string) => spec?.rename?.[n] ?? n;
  const envelope = (c: StudyColumn, ch: RoleChoice) => {
    const base = baseOf(ch);
    if (!plan || (base !== "param" && base !== "hold")) return null;
    const n = studyName(c.name), p = plan[n];
    // a column the study does not name yet joins it as a plain input; its design choice / assumption is the table's
    // question, which the study file follows (studyStore.followTableGoals)
    return <><Field num value={p?.text ?? ""} label={t("plEnvelope")} className="pl-text"
      onDone={(v) => editStudy((x) => setEnvelope(planRole(x, n) ? x : setPlanRole(x, n, base), n, v))} /><Example say="values" field="values" column={n} /></>;
  };
  const part = partOf(study), once = !!part && part.each.length === part.scenarios && part.each.reduce((n, x) => n + x.sets, 0) === part.sets;
  const all = sm.rowsAll ?? sm.rows, q = study.question, g = q.goals[q.active], ps = sm.params.map((c) => colLabel(t, study, c)).join(" + ");
  // one count of rows with no result on every screen: the answer's, once there is one; and what was unticked is said here too
  const on = study.answer?.computed_on, noRes = on?.no_result ?? sm.failedRuns, off = on?.not_counted ?? [], offT = on?.tables_not_counted ?? [];
  const out = joined([off.length ? t(off.length === 1 ? "ecOutRound" : "ecOutRounds", { list: roundsIn(off) }) : "", offT.length ? t("ecOut", { list: joined(offT.map((x) => marked`\u2068${stem(x.name)}\u2069`), ", ") }) : ""].filter(Boolean), " · ");
  // (what is not counted is in none of the numbers under this line: here neither)
  const rows = out && on ? Math.min(sm.rows, on.runs) : sm.rows, sets = out ? study.answer!.counts.sets : sm.sets;
  const values = (c: StudyColumn) => c.values ?? [];
  const mcCol = cols.find((c) => c.role === "mc_seed" && !removed.has(c.name));
  const parts: PagePart[] = [
    { id: "goal", title: t("pgMore"), tip: t("ecTip_goal"), add: t("ecAdd_goal"), used: g.judge && g.judge !== "worst" ? t("ecUseJudge", { v: t(`swJudge_${g.judge}`) }) : q.robust && Object.keys(q.robust).length ? t("ecUseGoal") : "", body: () => <GoalPart study={study} /> },
    { id: "options", title: t("swOptions"), tip: t("ecTip_options"), add: t("ecAdd_options"), used: tree ? t("ecUseOptions", { v: marked`\u2068${optionColumns(tree).map((c) => colLabel(t, study, c)).join(", ")}\u2069` }) : "", body: () => <OptionsEditor study={study} /> },
    { id: "mc", title: t("mcTitle"), tip: t("ecTip_mc"), add: t("ecAdd_mc"), used: mcCol ? marked`${t("mcTitle")}: \u2068${mcCol.name}\u2069` : "", body: () => <MonteCarloSection table={study} /> },
    goalsPart(t, study),
    ...tableParts(t, study),
  ];
  const kindSaid = (c: StudyColumn, ch: RoleChoice) => { const v = q.assumed?.[c.name], p = q.prefer?.[c.name];
    return ch === "assume" && v !== undefined ? t("ecAssumed", { v }) : ch === "param" && p !== undefined ? t("ecRather", { v: p }) : undefined; };
  const assumeAt = (n: string, v: number | string | null) => { const next = { ...(q.assumed ?? {}) }; if (v === null) delete next[n]; else next[n] = v; st.setQuestion({ assumed: next }); };
  const menuOf = (c: StudyColumn, ch: RoleChoice): (MenuItem | false)[] => {
    const vals = values(c);
    const assume = async () => { const v = await askValue(t("ecAssumeAsk"), t("ecAssumeWhy"), t("ecNone"), vals, q.assumed?.[c.name]); if (v !== undefined) assumeAt(c.name, v); };
    const prefer = async () => { const v = await askValue(`${c.name}: ${t("ecRowPrefer")}`, t("ecPreferWhy"), t("ecNone"), vals, q.prefer?.[c.name]); if (v === undefined) return;
      const next = { ...(q.prefer ?? {}) };
      if (v === null) delete next[c.name]; else next[c.name] = v;
      st.setQuestion({ prefer: Object.keys(next).length ? next : undefined }); };
    return [goal.limitable(c.name) && { label: t("ecRowLimit"), run: () => useSweeps.setState({ goodOpen: c.name }) },
      ch === "assume" && vals.length > 1 && { label: t("ecRowAssume"), run: () => { void assume(); } },
      ch === "param" && vals.length > 1 && { label: t("ecRowPrefer"), run: () => { void prefer(); } },
      baseOf(ch) === "hold" && { label: t("ecRowValues"), run: () => openPart("scenarios") },
      wide && ch !== "mc_seed" && c.name !== SOURCE && { label: t("ecRowSeed"), title: t("swRoleMcSeedTip"), run: () => choose(c, "mc_seed") }];
  };
  return (
    <>
      <PageHead answer={<><span className="ec-runs" data-n={rows}>{all !== rows ? t("swNOfM", { n: rows.toLocaleString(), of: all.toLocaleString() }) : rows.toLocaleString()}</span> {t(rows === 1 ? "ecAnsRun" : "ecAnsRuns")}</>}
        lead={!ps ? t("ecNoInput") : <>{t("ecCombos", { n: sets.toLocaleString(), p: marked`\u2066${ps}\u2069` })}{sm.combos > 1 && <>, {!part ? t("ecEachIn", { n: sm.combos.toLocaleString() }) : t(once ? "ecEachOne" : "ecEachSome", { n: part.scenarios.toLocaleString(), h: part.holds.join(" + ") })}</>}
          {sm.missing > 0 && !part && <span className="sw-warn-txt"> · {t("ecNotMeasured", { n: sm.missing.toLocaleString() })}</span>}{noRes > 0 && <span className="sw-warn-txt" data-n={noRes}> · {t(noRes === 1 ? "ecNoResult1" : "ecNoResult", { n: noRes.toLocaleString() })}</span>}{out && <span className="sw-warn-txt" data-out="1"> · {out}</span>}</>}
        good={<>{goalSaid(t, g) && <p className="pg-now ec-good" data-goal="1" role="status">{t("ecGoodSay", { g: goalSaid(t, g) })}</p>}<TableFront study={study} /><GoalLine study={study} link={false} /></>}
        primary={<button className="btn primary ec-next" onClick={() => goFlow("results")}>{flowTitle(t, "results")} {lang === "he" ? "←" : "→"}</button>} />
      <NotNumbersNote study={study} />
      <FileReadNote study={study} />
      {sm.duplicates > 0 && <p className="sw-warn">{t(sm.combos > 1 ? "swDuplicates" : "swDuplicatesFlat", { n: sm.duplicates })}</p>}
      {(sm.onlyIn ?? []).length > 0 && <p className="hint sw-only-in">{onlyInSaid(t, sm.onlyIn!)}</p>}
      {check.size > 0 && <p className="hint sw-check-note">{t("swToCheck", { n: check.size })}</p>}
      <OptionsFound study={study} />
      <NothingBox study={study} />
      {program && <McWarnings />}
      <GoalWarnings study={study} />
      {goal.bulk}
      <div className="pl-header-tools">
        <button type="button" className="btn outline sm sw-reset-roles" disabled={!changed} onClick={st.resetRoles}>{t("swResetGuessed")}</button>
        <KeepColumns />
      </div>
      <div className="sw-table-wrap" ref={roomRef}>
        <table className="sw-table sw-roles sw-goal-table sw-sticky-first">
          <thead><KindHead where="table" wide={wide} column={cols.find((c) => c.role === "param")?.name}
            before={<th rowSpan={wide ? 2 : 1} className="pl-name-h">{t("swColumn")}</th>}
            after={<><th rowSpan={wide ? 2 : 1}>{t("swValuesShort")}</th>{plan && <th rowSpan={wide ? 2 : 1} title={t("plEnvelopeTip")}>{t("plEnvelope")}</th>}<th rowSpan={wide ? 2 : 1} className="num">{t("plCount")}</th><th rowSpan={wide ? 2 : 1} title={t("swOptimizeMoreHint")}>{t("ecGood")}</th><th rowSpan={wide ? 2 : 1} /></>} /></thead>
          <tbody>{cols.map((c) => {
            const role = roleOf(c), ch: RoleChoice = assumed.has(c.name) ? "assume" : optCols.has(c.name) && role === "param" ? "option" : choiceOf(role);
            return (
              <tr key={c.name} data-col={c.name} data-role={ch} aria-selected={goal.chosen(c.name)}
                className={`${role === "ignore" ? "sw-unused" : ""}${check.has(c.name) ? " sw-to-check" : ""}${goal.mark(c.name)}`}>
                {goal.name(c.name, c.role !== c.guessRole && <span className="sw-changed"> · {t("swYourChoice")}</span>)}
                {wide && ch === "mc_seed"
                  ? <td className="sw-role-cell" colSpan={kinds}><RoleSelect name={c.name} value={ch} where="table" onChange={(r) => choose(c, r)} /></td>
                  : <KindCells name={c.name} value={ch} where="table" wide={wide} said={kindSaid(c, ch)} onChange={(r) => choose(c, r)}
                      why={c.role === c.guessRole && c.why ? t("swWhyRole", { why: t(`swWhy_${c.why.code}` as TKey, c.why.args) }) : undefined} />}
                <td className="hint sw-range-cell" title={c.kind === "number" ? t("swKindNumber") : t("swKindText")}>{goal.dist(c.name)}
                  <span>{c.values && c.values.length <= 6 ? joined(c.values.map((v) => (c.name === SOURCE ? stem(String(v)) : typeof v === "number" ? signed(String(v)) : v)), ", ")
                    : c.min !== undefined && c.max !== undefined ? marked`${fmtValue(c.min)} – ${fmtValue(c.max)}` : t("swDistinct", { n: c.distinct })}</span>
                  {tellsNothing(c) ? <span className="sw-warn-txt"> · {c.distinct === 0 ? t("swIsEmpty") : c.missing > 0 ? t("swFilledIn", { n: (all - c.missing).toLocaleString(), of: all.toLocaleString() }) : t("swTellsNothing")}</span> : null}
                  {ch === "ident" && (
                    <select className="sw-ident-kind" value={role} aria-label={t("swIdentKind")} onChange={(e) => st.setRole(c.name, e.target.value as Role)}>
                      <option value="id">{t("swRoleId")}</option><option value="recording">{t("swRoleRecording")}</option>
                    </select>
                  )}
                  {wide && kindSaid(c, ch) && <span className="pl-kind-said">{kindSaid(c, ch)}</span>}
                  {ch === "assume" && values(c).length > 1 && q.assumed?.[c.name] === undefined && <AssumeAsk values={values(c)} onPick={(v) => assumeAt(c.name, v)} />}</td>
                {plan && <td className="pl-envelope" data-col={c.name}>{envelope(c, ch)}</td>}
                <td className="num pl-count">{baseOf(ch) === "param" || baseOf(ch) === "hold" ? c.distinct.toLocaleString() : ""}</td>
                <td className="gw-cell">{goal.good(c.name)}</td><td className="pl-row-tools"><RowMenu name={c.name} items={menuOf(c, ch)} /></td>
              </tr>
            );
          })}
          {/* the new columns are outputs too: a goal is set on them here, their formula is at the side */}
          {study.question.derived.map((d) => (
            <tr key={`ƒ${d.name}`} data-col={d.name} data-role="derived" aria-selected={goal.chosen(d.name)} className={goal.mark(d.name).trim()}>
              {goal.name(d.name)}<td className="hint" colSpan={kinds}>ƒ {t("swNewColumn")}</td><td className="hint sw-range-cell">{goal.dist(d.name)}</td>
              {plan && <td />}<td /><td className="gw-cell">{goal.good(d.name)}</td><td /></tr>
          ))}</tbody>
        </table>
      </div>
      <PartCards parts={parts} />
    </>
  );
}
