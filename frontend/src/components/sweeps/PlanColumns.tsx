/* EV0c (owner, 2026-12-12): the Columns step of a study run from the app - the definition. The columns its runs will
   write, before any table exists (or beside the table it was started from): each one's role, and for the inputs the
   envelope - the values to run as typed (MATLAB-style: `1:1:15, 18`) and their count; for the outputs (and the inputs)
   what is asked of them - at least, at most, what to optimise and its weight (SM-E17: the goal lives here, on the study
   file's own `constraints` and `objective`); the tiles *In the envelope* and *Not run yet*; the side holds the goal's
   rarer parts, the linked parameters and the conditions on the inputs. Every edit is the study
   file's own blocks (sweeps/setup.ts) through editStudy - one Undo with the tables. Only what the runs are: how to
   run them and round 1 are Next runs' (owner, 2026-12-12).
   CO-1 (owner, 2026-12-23: "each time I pressed Enter it put the column somewhere and I had to look for it"): the rows
   are in the user's order (`column_order`); the table ends with an empty row, and a list is typed as in a spreadsheet:
   name, Enter, values, Enter, name ... A row is keyed by its place, not its name, so a rename or a move does not take
   the focus away with the old row; where the focus goes after an edit is `go`. */
import { useLayoutEffect, useRef, useState } from "react";
import { fmtInt, useT } from "../../i18n";
import { useApp } from "../../store";
import { Icon } from "../../icons";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { studyApi } from "../../sweeps/studyApi";
import { notify, notifyError } from "../../sweeps/notify";
import { isMany, pasteColumns } from "../../sweeps/pasteColumns";
import { useSweeps } from "../../sweeps/state";
import { keyOf } from "../../keys";
import { useCommands } from "../../sweeps/commands";
import { goFlow } from "../../sweeps/goFlow";
import { usePool } from "../../sweeps/pool";
import { addColumns, badLinks, columnNames, dropColumn, dropScales, headerNames, inColumnOrder, linkGroups, mcOf, moveColumn, paramNames, parseValues, planColumns, planGoal, readiness, renameColumn, seedsText, setAggregate,
  setEnvelope, setLink, setMonteCarlo, setPlanLimit, setPlanObjective, setPlanOther, setPlanRole, setPlanTerm, setSource, type PlanRole } from "../../sweeps/setup";
import MonteCarloSection from "./MonteCarloSection";
import { baseOf } from "../../sweeps/columnRoles";
import { scaled, shareOf } from "../../sweeps/objective";
import { JUDGES, type Judge } from "../../sweeps/model";
import { LimitBox, OptimizeSelect, RoleSelect, WeightBox } from "./ColumnCells";
import { GoalHead, McStatSelect } from "./GoalsStep";
import { chooseMany, prompt } from "../Overlays";
import { Stat } from "./Shape";
import { Field } from "./Field";
import { SourceCell } from "./CommandPreview";
import { ColumnsFileButton } from "./ColumnsFile";
import { TreeEditor } from "./OptionsEditor";

/** an input: its envelope (values to run) is typed here */
const isInput = (r: PlanRole) => baseOf(r) === "param" || baseOf(r) === "hold";

/** A text field written when it is left; the stored value shown again after an undo (key = the value) or an edit not
 *  taken (`onDone` says false). `onEnter`: where the focus goes after Enter. */
function Cell({ value, onDone, onEnter, label, ph, className }: { value: string; onDone: (v: string) => void | boolean; onEnter?: () => void; label: string; ph?: string; className?: string }) {
  return <input key={value} className={`su-in${className ? " " + className : ""}`} defaultValue={value} aria-label={label} placeholder={ph} dir="ltr"
    onBlur={(e) => { if (e.target.value !== value && onDone(e.target.value) === false) e.target.value = value; }}
    onKeyDown={(e) => { if (e.key === "Enter") { e.currentTarget.blur(); if (!e.ctrlKey && !e.metaKey) onEnter?.(); } }} />;
}

/** Where the focus goes once the table is drawn: a row's cell (`nth` control of the cell), or the empty row. */
type Spot = "new" | { row: number; cell: number; nth?: number };
const NAME = 0, ROLE = 1, VALUES = 2;
const CONTROLS = "input, select, textarea, button";

export default function PlanColumns() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useStudyPanel((x) => x.study);
  const guess = useStudyPanel((x) => x.guess);
  const path = useStudyPanel((x) => x.path);
  const table = useRef<HTMLTableElement>(null), next = useRef<Spot | null>(null);
  const [, redraw] = useState(0);
  const [files, setFiles] = useState(false);              // the File column, for a program whose values are fields of a file
  // EV1: the envelope counted by the server (linked parameters, the conditions, what was proposed) - never listed here
  const { pool, error: poolError } = usePool(study, path);
  const found = useCommands(Object.keys(study?.launcher?.sources ?? {}).length > 0).p?.sources ?? [];
  useLayoutEffect(() => {
    const to = next.current, body = table.current?.tBodies[0];
    next.current = null;
    if (!to || !body) return;
    const at = to === "new" ? null : body.rows[to.row]?.matches("[data-col]") ? body.rows[to.row].cells[to.cell] : null;
    const el = at?.querySelectorAll<HTMLElement>(CONTROLS)[typeof to === "object" ? to.nth ?? 0 : 0] ?? body.querySelector<HTMLElement>(".pl-new");
    el?.focus();
    if (el instanceof HTMLInputElement) el.select();
  });
  if (!study) return null;
  const cols = planColumns(study), r = readiness(study, guess), mc = mcOf(study);
  const names = columnNames(study);
  const rows = inColumnOrder(study, [...cols, ...(mc ? [{ name: mc.column, seeds: mc }] : [])]);
  const go = (to: Spot) => { next.current = to; redraw((n) => n + 1); };
  /** A name typed in the empty row: a new parameter at the end, or the row that has it already. */
  const add = (typed: string): string => {
    const n = typed.trim();
    if (n && names.includes(n)) notify(t("plNameThere", { n: `\u2068${n}\u2069` }));
    else if (n) editStudy((x) => setPlanRole(x, n, "param"));
    return n;
  };
  const rename = (from: string, typed: string): boolean => {
    const to = typed.trim();
    if (!to || to === from) return false;
    if (names.includes(to)) { notify(t("plNameThere", { n: `\u2068${to}\u2069` })); return false; }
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
    const text = e.clipboardData.getData("text");
    if (!isMany(text)) return;
    e.preventDefault();
    let got = { taken: 0, bad: [] as number[] };
    editStudy((x) => { const p = pasteColumns(x, text); got = p; return p.study; });
    if (got.bad.length) notify(t("plPastedBad", { n: String(got.taken), l: got.bad.join(", ") }), "error", 12000);
    else notify(t("plPasted", { n: String(got.taken) }));
    go("new");
  };
  const src = study.launcher?.sources ?? {}, withFiles = files || Object.keys(src).length > 0;
  const inputs = cols.filter((c) => isInput(c.role)).map((c) => c.name);
  const g = planGoal(study), weights = g.terms.length > 1;
  const width = 8 + (withFiles ? 1 : 0) + (weights ? 1 : 0);
  const limit = (col: string, op: ">=" | "<=", text: string) => {
    const v = Number(text.replace(/,/g, ""));
    if (!text || Number.isFinite(v)) editStudy((x) => setPlanLimit(x, col, op, text ? v : null));
  };
  const sent = (study.history ?? []).reduce((a, h) => a + (h.proposals?.length ?? 0), 0) * r.combos;
  const about = (n: number) => (pool?.estimated ? t("plAbout", { n: fmtInt(n, lang) }) : fmtInt(n, lang));
  // a parameter with no values typed yet is not "continuous" (the student's review C2): say what is missing
  const inEnvelope = r.missing.includes("range") ? t("plNoValuesYet")
    : pool ? (pool.runs !== null ? about(pool.runs) : t("plContinuous"))
    : r.fullRuns !== null ? fmtInt(r.fullRuns, lang) : paramNames(study).length ? t("plContinuous") : "–";
  const notRun = pool ? (pool.remaining_runs !== undefined && pool.runs !== null ? about(pool.remaining_runs) : "–")
    : r.fullRuns !== null ? fmtInt(Math.max(0, r.fullRuns - sent), lang) : "–";
  const countOf = (c: { name: string; count: number | null }) => pool?.params.find((x) => x.name === c.name)?.count ?? c.count;
  const seen = Object.fromEntries([...(guess?.params ?? []), ...(guess?.scenarios ?? [])].map((x) => [x.name, x.values]));
  /** an input with nothing to run: said in its row, and named in Next runs (readiness) */
  const lacks = (c: { name: string; text: string }) => !c.text && (r.noValues.params.includes(c.name) || r.noValues.scenarios.includes(c.name));
  /** what is asked of the column: an output, or a number we choose */
  const goalCells = (c: { name: string; role: PlanRole }) => {
    const out = c.role === "output", lim = g.limits[c.name] ?? {}, i = g.terms.findIndex((x) => x.column === c.name);
    if (!out && c.role !== "param") return <><td /><td /><td />{weights && <td />}</>;
    return (
      <>
        {([">=", "<="] as const).map((op) => <td key={op}><LimitBox col={c.name} op={op} value={lim[op] ?? null} className="pg-limit" onSet={(v) => limit(c.name, op, v)} /></td>)}
        <td>{out && <OptimizeSelect col={c.name} value={i >= 0 ? g.terms[i].direction : ""} onChange={(d) => editStudy((x) => setPlanTerm(x, c.name, { direction: d }))} />}</td>
        {weights && <td>{i >= 0 && <WeightBox col={c.name} weight={g.terms[i].weight} share={shareOf(g.terms.map((x) => x.weight), i)}
          onSet={(w) => editStudy((x) => setPlanTerm(x, c.name, { weight: w }))} />}</td>}
      </>
    );
  };
  const paste = async () => {
    const line = await prompt(t("plPasteTitle"), t("plPasteLabel"), "");
    const header = line ? headerNames(line) : [];
    if (!header.length) return;
    try {
      const { roles } = await studyApi.fromHeader(header);
      editStudy((x) => addColumns(x, Object.fromEntries(header.map((n) => [n, ({ param: "param", hold: "hold", output: "output", mc_seed: "mc_seed" } as Record<string, PlanRole>)[roles[n]] ?? "ignore"]))));
    } catch (e) { notifyError(e); }
  };
  return (
    <div className="sw-study sw-plan" data-part="setup" data-missing={r.missing.join(" ")} style={{ gridTemplateColumns: "280px minmax(0, 1fr)" }}>
      <aside className="side sw-left" aria-label={t("swStepColumns")}><div className="sw-left-body"><PlanSide /></div></aside>
      <main className="sw-center sw-plan-center">
        <div className="sw-toolrow" role="toolbar" aria-label={t("swStepColumns")}>
          <button className="btn outline pl-add" onClick={() => go("new")}><Icon.Plus width={14} height={14} /> {t("plAddColumn")}</button>
          <button className="btn outline pl-paste" onClick={() => { void paste(); }}>{t("plPaste")}…</button>
          <ColumnsFileButton />
          {/* off by default: only for a program whose values are fields of a file; with one set it stays */}
          {!Object.keys(src).length && <button className={`btn outline pl-files${files ? " on" : ""}`} aria-pressed={files} title={t("suSourcesTip")} onClick={() => setFiles(!files)}>{t("plFiles")}</button>}
          <span className="spacer" />
          <Field value={study.name ?? ""} label={t("suName")} ph={t("suNamePh")} className="su-name pl-name" onDone={(v) => editStudy((x) => ({ ...x, name: v }))} />
        </div>
        <div className="sw-shape sw-shape-bar">
          <Stat label={t("plInEnvelope")} value={<span className="pl-in-envelope">{inEnvelope}</span>} />
          <Stat label={t("plNotRun")} value={<span className="pl-not-run">{notRun}</span>} />
          <Stat label={t("swRoleParam")} value={cols.filter((c) => baseOf(c.role) === "param").length} />
          <Stat label={t("swCombos")} value={r.combos} />
        </div>
        <div className="sw-table-wrap">
          <table ref={table} className="sw-table sw-roles sw-goal-table sw-sticky-first pl-cols" onKeyDown={onKeys}>
            <thead><tr><th>{t("swColumn")}</th>
              <th>{t("swRole")}</th><th title={t("plEnvelopeTip")}>{t("plEnvelope")}</th><th>{t("plCount")}</th><GoalHead weights={weights} />{withFiles && <th title={t("suSourcesTip")}>{t("plFile")}</th>}<th /></tr></thead>
            <tbody>
              {rows.map((c, i) => ("seeds" in c ? (
                /* MC: the seed column is the app's - its values are Monte Carlo's seeds (at the side), never typed here */
                <tr key="mc" className="pl-mc-row" data-col={c.name} data-role="mc_seed" title={t("mcSeedRowHint")}>
                  <td className="sw-col-name"><span className="sw-ellipsis">{c.name}</span></td>
                  <td className="sw-role-cell"><RoleSelect name={c.name} value="mc_seed" where="plan" disabled onChange={() => {}} /></td>
                  <td className="pl-envelope hint pl-mc-seeds">{t("mcSeedRow", { seeds: "" })}<bdi dir="ltr">{seedsText(c.seeds.seeds)}</bdi></td>
                  <td className="num pl-count">{fmtInt(c.seeds.count, lang)}</td><td /><td /><td />{weights && <td />}{withFiles && <td />}<td /></tr>
              ) : (
                <tr key={i} data-col={c.name} data-role={c.role} className={`${c.role === "ignore" ? "sw-unused" : ""}${g.limits[c.name] || g.terms.some((x) => x.column === c.name) ? " sw-goal-on" : ""}`}>
                  <td className="sw-col-name"><Cell value={c.name} label={t("swColumn")} onDone={(v) => rename(c.name, v)}
                    onEnter={() => go({ row: i, cell: isInput(c.role) ? VALUES : NAME })} /></td>
                  <td className="sw-role-cell"><RoleSelect name={c.name} value={c.role} where="plan"
                    onChange={(role) => editStudy((x) => { x = setPlanRole(x, c.name, role); return isInput(role) ? x : setSource(x, c.name, ""); })} /></td>
                  <td className="pl-envelope">{isInput(c.role)
                    ? <><Cell value={c.text} label={t("plEnvelope")} className={`pl-text${lacks(c) ? " warn" : ""}`} onEnter={() => go("new")}
                        ph={seen[c.name] ? t("plSeen", { list: seen[c.name]!.slice(0, 6).join(", ") }) : c.role === "param" ? "1:1:15, 18" : c.role === "option" ? "A, B" : "0, 5, 10"}
                        onDone={(v) => editStudy((x) => setEnvelope(x, c.name, v))} />
                      {lacks(c) && <span className="sw-warn pl-no-values">{t(baseOf(c.role) === "hold" ? "plNotSent" : "plNoValuesRun")}</span>}</>
                    : <span className="hint">{t(c.role === "output" ? "plWritten" : "plNotUsed")}</span>}</td>
                  <td className="num pl-count">{isInput(c.role) ? (countOf(c) === null ? (c.text ? t("plContinuous") : "–") : fmtInt(countOf(c)!, lang)) : ""}</td>
                  {goalCells(c)}
                  {withFiles && <td className="pl-file">{isInput(c.role) && <SourceCell key={c.name} name={c.name} all={inputs} found={found} />}</td>}
                  <td className="pl-row-tools">
                    {([-1, 1] as const).map((by) => { const off = by < 0 ? i === 0 : i === rows.length - 1, say = t(by < 0 ? "plMoveUp" : "plMoveDown", { n: c.name });
                      return <button key={by} className={`iconbtn sm pl-move${by > 0 ? " down" : ""}`} aria-label={say} title={`${say} (Alt+${by < 0 ? "↑" : "↓"})`} aria-disabled={off}
                        onClick={(e) => { const at = spotOf(e.currentTarget); if (at && !off) move(at, by); }}><Icon.Up width={14} height={14} /></button>; })}
                    <button className="iconbtn pl-remove" aria-label={t("suRemove", { name: c.name })} title={t("suRemove", { name: c.name })}
                      onClick={() => editStudy((x) => dropColumn(x, c.name))}>×</button></td>
                </tr>
              )))}
              <tr key="new" className="pl-new-row"><td className="sw-col-name"><input className="su-in pl-new" aria-label={t("plNewColumn")} placeholder={t("plNewColumn")} dir="ltr"
                onPaste={onPaste} onBlur={(e) => { add(e.target.value); e.target.value = ""; }}
                onKeyDown={(e) => {
                  const box = e.currentTarget;
                  if (e.key === "Escape") box.value = "";
                  if (!(e.key === "Enter" || (e.key === "Tab" && !e.shiftKey)) || e.ctrlKey || e.metaKey || !box.value.trim()) return;
                  e.preventDefault();
                  const n = add(box.value);
                  box.value = "";
                  const s = useStudyPanel.getState().study!, row = columnNames(s).indexOf(n), role = planColumns(s).find((c) => c.name === n)?.role;
                  go({ row, cell: role && isInput(role) ? VALUES : ROLE });
                }} /></td><td colSpan={width - 1} className="hint pl-new-hint">{t("plNewHint")}</td></tr>
              {!cols.length && <tr><td colSpan={width} className="hint pl-empty">{t("plEmpty")}</td></tr>}
            </tbody>
          </table>
        </div>
        {poolError && <p className="sw-warn pl-pool-error" role="alert">{poolError}</p>}
        <PlanGoalLine />
        <p className="hint pl-hint">{t("plHint")}</p>
        <div className="card-next pl-next"><button className="btn primary pl-to-next" onClick={() => goFlow("next")}>{t("pgToNext")} →</button></div>
      </main>
    </div>
  );
}

/** Under the table: what the goal says now, and that the next rounds go by it. */
function PlanGoalLine() {
  const t = useT();
  const study = useStudyPanel((x) => x.study)!;
  const g = planGoal(study);
  const ws = g.terms.map((x) => x.weight);
  const say = g.terms.length ? g.terms.map((x, i) => `${x.direction === "max" ? "↑" : "↓"} ${x.column}${ws.length > 1 ? ` ${Math.round(shareOf(ws, i) * 100)}%` : ""}`).join(" · ")
    : g.expr ? `${g.sense === "max" ? "↑" : "↓"} ${g.expr}` : "";
  return (
    <p className={`pg-now ${say ? "hint" : "sw-warn"}`} data-goal={say ? "1" : "0"} role="status">{say ? <>{t("pgDrives")} <bdi dir="ltr" className="mono">{say}</bdi>
      {g.terms.some(scaled) && <> <button className="linklike sw-rescale" title={t("swRescaleHint")} onClick={() => editStudy(dropScales)}>{t("swRescale")}</button></>}</> : t("pgNoGoal")}</p>
  );
}

/** The goal's rarer parts: how a set is judged over its runs, conditions of other forms, an expression to optimise. */
function PlanGoalSide() {
  const t = useT();
  const study = useStudyPanel((x) => x.study)!;
  const g = planGoal(study), mc = mcOf(study);
  const own = g.terms.length ? "" : g.expr;              // an expression written by hand, not a column
  return (
    <details className="sw-fold pg-more" open={g.other.length > 0 || !!own || !!mc}>
      <summary><b>{t("pgMore")}</b></summary>
      {/* MC: the two levels - over a set's samples, then across the scenarios */}
      {mc && <McStatSelect value={mc.statistic} onChange={(s) => editStudy((x) => setMonteCarlo(x, { statistic: s }))} />}
      <label className="sw-field sw-judge" title={t("swJudgeHint")}>{t(mc ? "mcAcross" : "swJudgeBy")}
        <select className="pg-judge" value={study.tables[0]?.aggregate ?? "worst"} onChange={(e) => editStudy((x) => setAggregate(x, e.target.value as Judge))}>
          {JUDGES.map((j) => <option key={j} value={j}>{t(`swJudge_${j}`)}</option>)}
        </select></label>
      <label className="sw-field">{t("pgOther")}
        <textarea key={g.other.join("\n")} className="su-in pg-other" dir="ltr" rows={3} spellCheck={false} defaultValue={g.other.join("\n")}
          aria-label={t("pgOther")} placeholder="overshoot < 5"
          onBlur={(e) => { const v = e.target.value.split("\n").map((x) => x.trim()).filter(Boolean); if (v.join("\n") !== g.other.join("\n")) editStudy((x) => setPlanOther(x, v)); }} />
      </label>
      <p className="hint">{t("pgOtherHint")}</p>
      <label className="sw-field">{t("pgExpr")}
        <Cell value={own} className="pg-expr" label={t("pgExpr")} ph="energy + 10 * overshoot" onDone={(v) => editStudy((x) => setPlanObjective(x, v, g.sense))} />
      </label>
      {own && <div className="seg">{(["min", "max"] as const).map((d) => <button key={d} className={g.sense === d ? "on" : ""} aria-pressed={g.sense === d}
        onClick={() => editStudy((x) => setPlanObjective(x, own, d))}>{t(d === "min" ? "swMinimize" : "swMaximize")}</button>)}</div>}
      <p className="hint">{t("pgExprHint")}</p>
    </details>
  );
}

/** The side: parameters that move together, and the conditions the inputs must meet. */
function PlanSide() {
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
    <div className="sw-side-step">
      <p className="sw-step-intro">{t("plLead")}</p>
      <details className="sw-fold pl-links" open>
        <summary><b>{t("plLinked")}</b> <span className="hint">{Object.keys(groups).length}</span></summary>
        {Object.entries(groups).map(([g, ns]) => (
          <div key={g} className={`pl-link${bad.has(g) ? " warn" : ""}`} data-link={g}>
            <span>{ns.join(" ↔ ")}</span>
            <button className="linklike" onClick={() => editStudy((x) => setLink(x, ns, null))}>{t("plUnlink")}</button>
            {bad.has(g) && <p className="sw-warn">{t("plLinkCounts")}</p>}
          </div>
        ))}
        {!Object.keys(groups).length && <p className="hint">{t("plLinkedHint")}</p>}
        <button className="btn outline sm pl-link-add" disabled={paramNames(study).length < 2 || free.length + Object.keys(groups).length < 2}
          onClick={() => { void link(); }}>{t("plLink")}…</button>
      </details>
      {/* SX3: the design choices of a study run from the app - values from each parameter's envelope as typed */}
      <PlanGoalSide />
      <MonteCarloSection />
      <TreeEditor tree={study.options} params={planColumns(study).filter((c) => c.role === "param").map((c) => ({ name: c.name, values: parseValues(c.text) }))}
        onChange={(tree) => editStudy((x) => { const n = { ...x }; if (tree) n.options = tree; else delete n.options; return n; })} />
      <details className="sw-fold pl-conds" open>
        <summary><b>{t("plConditions")}</b> <span className="hint">{(study.search?.constraints ?? []).length}</span></summary>
        <p className="hint">{t("plConditionsHint")}</p>
        <textarea key={(study.search?.constraints ?? []).join("\n")} className="su-in pl-cond-text" dir="ltr" rows={3} spellCheck={false}
          aria-label={t("plConditions")} placeholder={t("suConstraintsPh")} defaultValue={(study.search?.constraints ?? []).join("\n")}
          onBlur={(e) => {
            const v = e.target.value.split(/[\n;]/).map((c) => c.trim()).filter(Boolean);
            if (v.join("\n") !== (study.search?.constraints ?? []).join("\n"))
              editStudy((x) => ({ ...x, search: { params: x.search?.params ?? {}, ...x.search, constraints: v } }));
          }} />
      </details>
    </div>
  );
}

