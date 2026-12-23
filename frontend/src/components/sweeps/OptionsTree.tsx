/* SX3: the design choices in Results - the tree answered by the server branch by branch (svcore/sweep/options.py):
   each node its best set, the goal, the limiting margin, the price against its best sibling, "no set holds" with the
   closest set; folded to any level. Shown when the question has design choices. */
import { noScenario } from "../../sweeps/coverage";
import { useEffect, useState } from "react";
import { useT, type TFn } from "../../i18n";
import { sweepApi } from "../../sweeps/api";
import { wireQuestion, type Study } from "../../sweeps/state";
import { fmtValue } from "../../sweeps/scales";
import type { OptionSet, OptionTreeAnswer, OptionTreeNode } from "../../sweeps/options";

const num = (v: number | null | undefined) => (v === null || v === undefined ? "–" : fmtValue(v));
const setText = (s: OptionSet) => Object.entries(s.params).map(([k, v]) => `${k}=${v === null ? "–" : typeof v === "number" ? fmtValue(v) : v}`).join(", ");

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
      <p className="hint">{t(noScenario(study) ? "swOptionsTreeLeadFlat" : "swOptionsTreeLead")}</p>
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
            <p className="hint"><bdi dir="ltr">{a.goal.column}</bdi> ({a.goal.direction})</p>
            <ul className="sw-opt-nodes" role="tree">{a.children.map((n) => <Node key={n.label} t={t} n={n} depth={1} fold={fold} siblings={a.children} />)}</ul>
            {!noScenario(study) && <p className="hint sw-opt-note">{t("swOptionsSplitNote")}</p>}
          </>
        )}
    </details>
  );
}

function Node({ t, n, depth, fold, siblings }: { t: TFn; n: OptionTreeNode; depth: number; fold: number; siblings: OptionTreeNode[] }) {
  const win = siblings.find((x) => x.isBest);
  const head = (
    <span className="sw-opt-node-head">
      <span className={`sw-tag${n.isBest ? " sw-opt-win" : ""}`}><bdi dir="ltr">{n.column}={n.value}</bdi></span>
      {n.best ? <b className="sw-opt-goal" dir="ltr">{num(n.best.goal)}</b> : <span className="sw-warn-txt">{t("swOptionsNoneHolds")}</span>}
      {n.isBest ? <span className="hint">{t("swOptionsBest")}</span>
        : n.price !== null && n.price !== undefined && win ? <span className="hint">{t("swOptionsPrice", { p: num(n.price), v: win.value })}{n.pricePct !== null && n.pricePct !== undefined ? ` (${num(n.pricePct)} %)` : ""}</span> : null}
    </span>
  );
  const body = (
    <div className="sw-opt-node-body">
      <div className="hint">{t("swOptionsBranchRuns", { sets: n.sets.toLocaleString(), holding: n.holding.toLocaleString() })}</div>
      {n.best && <div className="sw-opt-set" dir="ltr">{setText(n.best)}</div>}
      {!n.best && n.closest && <div className="hint">{t("swOptionsClosest", { s: setText(n.closest) })}</div>}
      {n.why && <div className="hint">{n.why}</div>}
    </div>
  );
  return (
    <li role="treeitem" aria-expanded={n.children ? depth < fold : undefined} data-branch={n.label}>
      {n.children ? (
        <details open={depth < fold}>
          <summary>{head}</summary>
          {body}
          <ul className="sw-opt-nodes">{n.children.map((c) => <Node key={c.label} t={t} n={c} depth={depth + 1} fold={fold} siblings={n.children!} />)}</ul>
        </details>
      ) : <>{head}{body}</>}
    </li>
  );
}
