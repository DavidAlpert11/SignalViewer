/* The goal's cells of the columns' table (SM-E17): what each row asks of its column - at least / at most (a filter on
   it), what to optimize and its weight - and several rows chosen together. Shown by RolesStep; the rest of the goal is
   GoalsStep's. */
import { useState, type ReactNode } from "react";
import { useT } from "../../i18n";
import { simpleLimit } from "../../sweeps/limits";
import { shareOf } from "../../sweeps/objective";
import { useSweeps, type Study } from "../../sweeps/state";
import { LimitBox, OptimizeSelect, WeightBox } from "./ColumnCells";
import { BulkBar } from "./BulkBar";
import DistSpark from "./DistSpark";

/** The goal's cells of the columns' table: what each row asks of its column, and the rows chosen together. */
export function useGoalCells(study: Study) {
  const t = useT();
  const st = useSweeps.getState();
  const q = study.question;
  const g = q.goals[q.active];
  const a = study.answer;
  const removed = new Set(q.removed);
  const params = study.columns.filter((c) => c.role === "param" && c.kind === "number" && !removed.has(c.name));
  const outputs = [...study.columns.filter((c) => c.role === "output" && c.kind === "number" && !removed.has(c.name)),
    ...q.derived.map((d) => ({ name: d.name, min: undefined as number | undefined, max: undefined as number | undefined }))];
  const derivedNames = new Set(q.derived.map((d) => d.name));
  const seen = new Set(study.goalSeen ?? []);
  // several rows chosen (Ctrl adds one, Shift a range) - edited together in the bar above the table
  const order = [...outputs.map((c) => c.name), ...params.map((c) => c.name)];
  const [sel, setSel] = useState<string[]>([]);
  const [anchor, setAnchor] = useState<string | null>(null);
  const pick = (name: string, e: React.MouseEvent) => {
    if (e.shiftKey && anchor && order.includes(anchor)) {
      const [a, b] = [order.indexOf(anchor), order.indexOf(name)].sort((x, y) => x - y);
      setSel([...new Set([...sel, ...order.slice(a, b + 1)])]);
    } else if (e.ctrlKey || e.metaKey) {
      setSel(sel.includes(name) ? sel.filter((x) => x !== name) : [...sel, name]); setAnchor(name);
    } else { setSel(sel.length === 1 && sel[0] === name ? [] : [name]); setAnchor(name); }
  };
  const idx = (col: string, op: ">=" | "<=") => g.conditions.findIndex((c) => simpleLimit(c) && c.column === col && c.op === op);
  const setLimit = (col: string, op: ">=" | "<=", text: string) => {
    const i = idx(col, op);
    const v = Number(text.trim().replace(/,/g, ""));
    if (!text.trim()) { if (i >= 0) st.removeCondition(i); return; }
    if (!Number.isFinite(v)) return;
    if (i >= 0) st.updateCondition(i, { value: v }); else st.addCondition({ column: col, op, value: v, mode: "all" });
    st.seeInGoal([col]);
  };
  const opt = (col: string) => g.optimize.find((o) => o.column === col);
  const setOpt = (col: string, dir: "" | "min" | "max") => {
    const rest = g.optimize.filter((o) => o.column !== col);
    st.updateGoal({ optimize: dir ? [...g.optimize.map((o) => (o.column === col ? { ...o, direction: dir } : o)), ...(opt(col) ? [] : [{ column: col, direction: dir, weight: 1 }])] : rest });
    st.seeInGoal([col]);
  };
  const met = (col: string, op: ">=" | "<=") => { const i = idx(col, op); return i >= 0 ? a?.conditions[i]?.met : undefined; };
  /** the row's marks: a limit or an objective on it, chosen */
  const mark = (col: string) => `${idx(col, ">=") >= 0 || idx(col, "<=") >= 0 || opt(col) ? " sw-goal-on" : ""}${sel.includes(col) ? " sw-sel" : ""}`;
  /** the name's cell: chosen by a click; "new" on a new column until it is used here */
  const name = (col: string, more?: ReactNode) => {
    const on = order.includes(col);
    return (
      <td className={`sw-col-name${on ? " sw-pickable" : ""}`} title={on ? `${col} - ${t("swGoalPickHint")}` : col} onClick={on ? (e) => pick(col, e) : undefined}>
        <span className="sw-ellipsis">{col}</span>{more}
        {derivedNames.has(col) && !seen.has(col) && <span className="sw-new" onClick={() => st.seeInGoal([col])}>{t("swNewBadge")}</span>}</td>
    );
  };
  const dist = (col: string) => a?.dist?.[col] && <DistSpark dist={a.dist[col]} col={col}
    atLeast={idx(col, ">=") >= 0 ? g.conditions[idx(col, ">=")].value : null} atMost={idx(col, "<=") >= 0 ? g.conditions[idx(col, "<=")].value : null} />;
  /** at least, at most, optimize, weight - empty for a column a goal cannot be set on (a scenario, text, an id) */
  const cells = (col: string) => {
    if (!order.includes(col)) return <><td /><td /><td />{g.optimize.length > 1 && <td />}</>;
    const out = outputs.some((c) => c.name === col), o = opt(col);
    return (
      <>
        {([">=", "<="] as const).map((op) => { const i = idx(col, op);
          return <td key={op}><LimitBox col={col} op={op} value={i >= 0 ? g.conditions[i].value : null} met={met(col, op)} onSet={(text) => setLimit(col, op, text)} /></td>; })}
        <td>{out && <OptimizeSelect col={col} value={o?.direction ?? ""} onChange={(d) => setOpt(col, d)} />}</td>
        {g.optimize.length > 1 && <td>{out && o && <WeightBox key={`${q.active}`} col={col} weight={o.weight} share={shareOf(g.optimize.map((x) => x.weight), g.optimize.indexOf(o))}
          onSet={(w) => st.updateGoal({ optimize: g.optimize.map((x) => (x.column === col ? { ...x, weight: w } : x)) })} />}</td>}
      </>
    );
  };
  const bulk = sel.length > 1 && <BulkBar study={study} cols={sel} outputs={outputs.map((c) => c.name)} onClear={() => setSel([])} />;
  return { mark, name, dist, cells, bulk, weights: g.optimize.length, chosen: (col: string) => sel.includes(col) };
}
