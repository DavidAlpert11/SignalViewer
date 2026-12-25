/* SX3: the design choices in the Columns step - an indented tree: an option column, under each of its values the
   parameters that exist only there (pills) and a further option (a select), to any depth; what is under no value is
   shared. "Find in the table" asks the server for the tree the table holds by itself (svcore/sweep/options.py
   recognise) and shows it to accept. One editor for the question's `options` (a study file's table follows it). */
import { useEffect, useReducer, useState } from "react";
import { useT, type TFn } from "../../i18n";
import { sweepApi } from "../../sweeps/api";
import { useSweeps, type Study } from "../../sweeps/state";
import { SOURCE } from "../../sweeps/readyTables";
import { stem } from "../../sweeps/stripText";
import { notifyError } from "../../sweeps/notify";
import { addOption, optionColumns, ownedColumns, removeOption, setOwned, treeText, type OptionNode, type OptionPath } from "../../sweeps/options";

/** an option column has 2..this many values (more: a parameter to search, not a choice) */
const MAX_VALUES = 12;

/** a column and its values as a person says them: of several tables "table", each by its name */
const saidOf = (t: TFn) => (c: string, v?: string): string => (c === SOURCE ? (v === undefined ? t("tpDtTable") : stem(v)) : v ?? c);

interface TreeParam { name: string; values?: (string | number)[] }

const rolesOf = (study: Study) => { const out = new Set(study.question.removed); return Object.fromEntries(study.columns.map((c) => [c.name, out.has(c.name) ? "ignore" : c.role] as const)); };
const findIn = (tableId: string, roles: ReturnType<typeof rolesOf>) => sweepApi.recogniseOptions(tableId, roles).then((r) => r.tree);
/** what the tree names must be parameters (an option column too: the sets differ by it) */
function asParams(study: Study, tr: OptionNode): void {
  const want = new Set([...optionColumns(tr), ...ownedColumns(tr)]);
  for (const c of study.columns) if (want.has(c.name) && c.role !== "param") useSweeps.getState().setRole(c.name, "param");
}

/** the tables whose suggestion was turned down (*Find in the table* still finds it) */
const refused = new Set<string>();

/** SX8 (the spec: "recognised by itself"): a table that holds design choices nobody named - a line on the page until it is
 *  answered, looked for again when the columns' kinds change. */
export function OptionsFound({ study }: { study: Study }) {
  const t = useT();
  const [found, setFound] = useState<{ key: string; tree: OptionNode } | null>(null);
  const [, redraw] = useReducer((n: number) => n + 1, 0);
  const id = study.tableId, has = !!study.question.options, roles = JSON.stringify(rolesOf(study)), key = `${id}|${roles}`;
  useEffect(() => {
    if (has || refused.has(id)) return;
    let live = true;
    const timer = window.setTimeout(() => {
      findIn(id, JSON.parse(roles) as ReturnType<typeof rolesOf>).then((tree) => { if (live) setFound(tree ? { key, tree } : null); }).catch(() => { /* *Find in the table* says it, when pressed */ });
    }, 250);
    return () => { live = false; window.clearTimeout(timer); };
  }, [id, has, roles, key]);
  if (has || refused.has(id) || found?.key !== key) return null;
  return (
    <p className="sw-opt-found" role="status">{t("ecOptFound")} <code dir="ltr">{treeText(found.tree, saidOf(t))}</code>
      <button className="btn outline sm" data-answer="yes" onClick={() => { asParams(study, found.tree); useSweeps.getState().setQuestion({ options: found.tree }); }}>{t("swOptionsUse")}</button>
      <button className="btn ghost sm" data-answer="no" onClick={() => { refused.add(id); redraw(); }}>{t("swOptionsNo")}</button></p>
  );
}

/** The table's Design choices (Columns, a table open): the question's tree, found in the table by the server. */
export default function OptionsEditor({ study }: { study: Study }) {
  const removed = new Set(study.question.removed);
  const params = study.columns.filter((c) => c.role === "param" && !removed.has(c.name));
  return <TreeEditor tree={study.question.options} params={params} find={() => findIn(study.tableId, rolesOf(study))} onAccept={(tr) => asParams(study, tr)}
    onChange={(next) => useSweeps.getState().setQuestion({ options: next })} />;
}

/** The tree editor itself: one for a table's question and for a study file run from the app (PlanColumns). With no
 *  tree, an option column is chosen here (a parameter with 2..12 values). */
export function TreeEditor({ tree, params, onChange, find, onAccept }: { tree?: OptionNode; params: TreeParam[];
  onChange: (next: OptionNode | undefined) => void; find?: () => Promise<OptionNode | null>; onAccept?: (tr: OptionNode) => void }) {
  const t = useT();
  const opts = new Set(optionColumns(tree)), owned = new Set(ownedColumns(tree));
  const plain = params.filter((c) => !opts.has(c.name)).map((c) => c.name);
  const canNest = params.filter((c) => !opts.has(c.name) && (c.values?.length ?? 0) >= 2 && (c.values?.length ?? 0) <= MAX_VALUES);
  const [found, setFound] = useState<OptionNode | null | undefined>(undefined);
  const set = onChange;
  const look = () => { if (find) find().then(setFound).catch(notifyError); };
  const accept = (tr: OptionNode) => { onAccept?.(tr); set(tr); setFound(undefined); };

  const level = (node: OptionNode, path: OptionPath, depth: number, above: Set<string> = new Set()) => (
    <div className="sw-opt-level" data-option={node.column} style={{ paddingInlineStart: depth ? 14 : 0 }}>
      <div className="sw-opt-head"><b>{saidOf(t)(node.column)}</b>
        <button className="linklike" onClick={() => set(removeOption(tree, node.column))}>{t("swOptionsRemove")}</button></div>
      {Object.entries(node.values).map(([v, sub]) => {
        const here: OptionPath = [...path, [node.column, v]];
        const mine = new Set(sub.params ?? []);
        return (
          <div key={v} className="sw-opt-value" data-value={v}>
            <div className="sw-opt-name"><span className="sw-tag">{saidOf(t)(node.column, v)}</span></div>
            <div className="sw-row" role="group" aria-label={t("swOptionsAddParam", { v: saidOf(t)(node.column, v) })}>
              {plain.filter((p) => !above.has(p)).map((p) => (
                <button key={p} className={`sw-pill${mine.has(p) ? " on" : ""}`} aria-pressed={mine.has(p)}
                  onClick={() => tree && set(setOwned(tree, here, p, !mine.has(p)))}>{p}</button>
              ))}
            </div>
            {!sub.options && canNest.length > 0 && (
              <label className="sw-opt-nest">{t("swOptionsUnder", { v: saidOf(t)(node.column, v) })}{" "}
                <select value="" onChange={(e) => {
                  const c = canNest.find((x) => x.name === e.target.value);
                  if (c && tree) set(addOption(tree, c.name, c.values ?? [], here));
                }}>
                  <option value="">{t("swOptionsUnderNone")}</option>
                  {canNest.map((c) => <option key={c.name} value={c.name}>{c.name}</option>)}
                </select>
              </label>
            )}
            {sub.options && level(sub.options, here, depth + 1, new Set([...above, ...mine]))}
          </div>
        );
      })}
    </div>
  );

  const shared = plain.filter((p) => !owned.has(p));
  return (
    <details className="sw-fold sw-options" open={!!tree || !!found}>
      <summary><b>{t("swOptions")}</b> <span className="hint">{tree ? optionColumns(tree).length : ""}</span></summary>
      <p className="hint">{t("swOptionsLead")}</p>
      {found && (
        <div className="sw-opt-looked" role="status">
          <p>{t("swOptionsFound")}</p>
          <code dir="ltr">{treeText(found, saidOf(t))}</code>
          <div className="sw-row"><button className="btn primary" onClick={() => accept(found)}>{t("swOptionsUse")}</button>
            <button className="btn outline" onClick={() => setFound(undefined)}>{t("swOptionsNo")}</button></div>
        </div>
      )}
      {found === null && <p className="hint">{t("swOptionsNotFound")}</p>}
      {tree ? level(tree, [], 0) : <p className="hint">{t("swOptionsNone")}</p>}
      {!tree && canNest.length > 0 && (
        <label className="sw-opt-nest sw-opt-root">{t("swOptionsRoot")}{" "}
          <select value="" onChange={(e) => {
            const c = canNest.find((x) => x.name === e.target.value);
            if (c) set(addOption(undefined, c.name, c.values ?? []));
          }}>
            <option value="">{t("swOptionsUnderNone")}</option>
            {canNest.map((c) => <option key={c.name} value={c.name}>{c.name}</option>)}
          </select>
        </label>
      )}
      {tree && shared.length > 0 && <p className="hint sw-opt-shared">{t("swOptionsShared")}: <bdi dir="ltr">{shared.join(", ")}</bdi></p>}
      {!found && find && <button className="btn outline" onClick={look}>{t("swOptionsFind")}</button>}
    </details>
  );
}
