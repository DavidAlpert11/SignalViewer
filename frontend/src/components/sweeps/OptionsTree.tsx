/* SX3: the design choices in Results - the tree answered by the server branch by branch (svcore/sweep/options.py):
   each node its best combination, the goal, the price against the best of the choices beside it (measured in some scenarios only: the best in
   each, and no price), "none meets the limits" with the
   closest set; folded to any level. Shown when the question has design choices. */
import { joined, marked } from "../../i18n/drawn";
import { noScenario } from "../../sweeps/coverage";
import { goalsSaid, setSaid } from "../../sweeps/conclusion";
import { inOrder, isHebrew, nameValue } from "../../sweeps/naming";
import { SOURCE } from "../../sweeps/readyTables";
import { stem } from "../../sweeps/stripText";
import { useEffect, useState } from "react";
import { useT, type TFn } from "../../i18n";
import { sweepApi } from "../../sweeps/api";
import { wireQuestion, type Study } from "../../sweeps/state";
import { fmtValue } from "../../sweeps/scales";
import type { OptionSet, OptionTreeAnswer, OptionTreeNode } from "../../sweeps/options";

/** A choice by its name: a table of several by its own, not by the column that says which. */
const nameOf = (n: OptionTreeNode): string => (n.column === SOURCE ? stem(n.value) : `${n.column} ${n.value}`);
/** The scenario columns the choices are compared at. */
const holdsOf = (ns: OptionTreeNode[]): string[] => Object.keys(ns.find((n) => n.each?.length)?.each![0].at ?? {});
const num = (v: number | null | undefined) => (v === null || v === undefined ? "–" : fmtValue(v));
/** "wind 5": where it was measured, by what is not taken into account. */
const leftSaid = (s: OptionSet | null): string => (s?.left ?? []).filter((x) => x.at.length).map((x) => `${x.column} ${x.at.map((v) => (typeof v === "number" ? fmtValue(v) : v)).join(", ")}`).join(" · ");
const setText = (s: OptionSet) => joined(Object.entries(s.params).filter(([, v]) => v !== null).map(([k, v]) => [k, typeof v === "number" ? fmtValue(v) : String(v)]).map(([k, v]) => (isHebrew(k + v) ? nameValue(k, v) : `${k}=${v}`)), ", ");

function depthOf(ns: OptionTreeNode[]): number {
  return ns.reduce((d, n) => Math.max(d, 1 + (n.children ? depthOf(n.children) : 0)), 0);
}

export default function OptionsTree({ study }: { study: Study }) {
  const t = useT();
  const q = study.question;
  const wire = wireQuestion(study);
  const key = q.options && q.goal ? JSON.stringify(wire) : "";
  const [r, setR] = useState<{ key: string; a?: OptionTreeAnswer; err?: string } | null>(null);
  const [fold, setFold] = useState(99);
  useEffect(() => {
    if (!key) return;
    let live = true;
    sweepApi.options(study.tableId, wire).then((a) => live && setR({ key, a }))
      .catch((e: unknown) => live && setR({ key, err: e instanceof Error ? e.message : String(e) }));
    return () => { live = false; };
    // the question in words is the key: asked again only when it changed
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, study.tableId]);
  if (!q.options) return null;
  const a = r?.key === key ? r.a : undefined;
  const depth = a ? depthOf(a.children) : 0;
  return (
    <details className="sw-fold sw-opt-tree" open data-testid="sw-options-tree">
      <summary><b>{t("swOptionsTree")}</b></summary>
      {a && <p className="hint">{t(a.where ? "swOptionsTreeLeadAt" : noScenario(study) ? "swOptionsTreeLeadFlat" : "swOptionsTreeLead", { h: marked`\u2068${holdsOf(a.children).join(" + ")}\u2069` })}</p>}
      {!q.goal ? <p className="hint">{t("swOptionsNoGoal")}</p>
        : r?.key === key && r.err ? <p className="sw-error">{r.err}</p>
        : !a ? <p className="hint">{t("swReading")}</p> : (
          <>
            {depth > 1 && (
              <label className="sw-field sw-row">{t("swOptionsFold")}
                <select value={Math.min(fold, depth)} onChange={(e) => setFold(Number(e.target.value))}>
                  {Array.from({ length: depth }, (_, i) => <option key={i} value={i + 1}>{i + 1}</option>)}
                </select>
              </label>
            )}
            <p className="hint">{(a.goals?.length ?? 0) > 1 ? t("swAcAllGoals", { list: marked`\u2068${a.goals!.join(", ")}\u2069` }) : t(a.goal.direction === "max" ? "rvLarge" : "rvSmall", { c: marked`\u2068${a.goal.column}\u2069` })}</p>
            {(a.unused ?? []).map((c) => <p key={c} className="hint" data-left={c}>{t("swLeftOutEach", { c: marked`\u2068${c}\u2069` })}</p>)}
            <ul className="sw-opt-nodes" role="tree">{a.children.map((n) => <Node key={n.label} t={t} n={n} depth={1} fold={fold} siblings={a.children} goal={marked`\u2068${a.goal.column}\u2069`} limited={a.conditions.length > 0} />)}</ul>
            {!!q.split && <p className="hint sw-opt-note">{t("swOptionsSplitNote")}</p>}
          </>
        )}
    </details>
  );
}

function Node({ t, n, depth, fold, siblings, goal, limited }: { /** no limit set: nothing "meets the limits" */ limited: boolean; t: TFn; n: OptionTreeNode; depth: number; fold: number; siblings: OptionTreeNode[]; goal: string }) {
  const win = siblings.find((x) => x.isBest);
  const head = (
    <span className="sw-opt-node-head">
      <span className={`sw-tag${n.isBest ? " sw-opt-win" : ""}`}><bdi dir="ltr">{nameOf(n)}</bdi></span>
      {n.each ? null : n.best ? <><b className="sw-opt-goal">{n.best.goals ? goalsSaid(t, goal, n.best.goal, n.best.goals) : num(n.best.goal)}</b>{leftSaid(n.best) && <span className="hint" data-at>{t("swOptionsAt", { at: marked`\u2066${leftSaid(n.best)}\u2069` })}</span>}</> : <span className="sw-warn-txt">{n.holding > 0 ? t("swOptionsNoValue", { g: goal }) : t("swOptionsNoneHolds")}</span>}
      {n.isBest ? <span className="hint">{t("swOptionsBest")}</span>
        : n.apart ? <span className="hint">{t("swElsewhere")}</span>
        : n.price !== null && n.price !== undefined && win ? <span className="hint">{t("swOptionsPrice", { p: num(n.price), v: win.column === SOURCE ? stem(win.value) : win.value })}{n.pricePct !== null && n.pricePct !== undefined ? ` (${num(n.pricePct)} %)` : ""}</span> : null}
    </span>
  );
  const body = (
    <div className="sw-opt-node-body">
      <div className="hint">{t(limited ? "swOptionsBranchRuns" : "swOptionsBranchSets", { sets: n.sets.toLocaleString(), holding: n.holding.toLocaleString() })}</div>
      {n.each && <ul className="sw-opt-each">{n.each.map((x, i) => (
        <li key={i} data-star={x.star ? 1 : undefined}><bdi>{setSaid(x.at)}</bdi>: {x.goal === null ? <span className="hint">{x.holding > 0 ? t("swOptionsNoValue", { g: goal }) : t("swOptionsNoneHolds")}</span> : <>{x.star && <span className="fr-star ok">★</span>}<b>{x.goals ? goalsSaid(t, goal, x.goal, x.goals) : num(x.goal)}</b> · <bdi>{setSaid(x.params ?? {})}</bdi></>}
          {limited && <span className="hint"> · {t("rvByTableOf", { k: x.holding, n: x.sets, p: Math.round((100 * x.holding) / Math.max(1, x.sets)) })}</span>}</li>))}</ul>}
      {!n.each && n.best && <div className="sw-opt-set"><bdi>{inOrder(setText(n.best))}</bdi></div>}
      {!n.each && !n.best && n.closest && <div className="hint">{t("swOptionsClosest", { s: inOrder(setText(n.closest)) })}</div>}
      {n.why && <div className="hint">{n.why}</div>}
    </div>
  );
  return (
    <li role="treeitem" aria-expanded={n.children ? depth < fold : undefined} data-branch={n.label}>
      {n.children ? (
        <details open={depth < fold}>
          <summary>{head}</summary>
          {body}
          <ul className="sw-opt-nodes">{n.children.map((c) => <Node key={c.label} t={t} n={c} depth={depth + 1} fold={fold} siblings={n.children!} goal={goal} limited={limited} />)}</ul>
        </details>
      ) : <>{head}{body}</>}
    </li>
  );
}
