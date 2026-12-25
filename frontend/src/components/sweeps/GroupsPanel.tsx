/* Groups of sets (MF00): the automatic ones (all, holds, Pareto, fails, error, marked) and the
   user's - colour, name, count, the eye (hidden in every plot and the table), a click makes it the
   active group (what the tools read). The brush saves as a group (a live rule; Shift: the sets it
   has now, frozen). A group's menu: rename, freeze, ∪ ∩ ∖ with the active group, delete.
   SX7 (owner, 2026-12-13: "groups seem to do nothing"): a click now shows - the group's sets drawn thick in the
   parallel plot and marked in the sets table, its numbers beside All's; and each group's menu does something with
   it: compare it with the active group, keep only it / exclude it (the Keep / Exclude steps, on the whole table),
   export its runs. The first time, a short how-to with a picture says how a group is made. */
import { useMemo, useState } from "react";
import { getPref, setPref } from "../../prefs";
import { pickPath } from "../../store";
import { columnsOf } from "../../sweeps/heldSets";
import { sweepApi } from "../../sweeps/api";
import { wireQuestion } from "../../sweeps/state";
import { colLabel, scopeKey } from "../../sweeps/view";
import { notify } from "../../sweeps/notify";
import { useT, type TKey } from "../../i18n";
import { category } from "../../sweeps/colors";
import { hasFilter } from "../../sweeps/filters";
import { autoMasks, combine, count, groupMask, groupStats, indicesOf, maskOfKey, setIds, statColumns, type AutoGroup, type GroupOp } from "../../sweeps/groups";
import { useSweeps, type Study } from "../../sweeps/state";
import { noGoal } from "../../sweeps/view";
import { fmtValue } from "../../sweeps/scales";
import { saveBrushGroup } from "../../sweeps/selection";
import { notifyError } from "../../sweeps/notify";
import { openMenu } from "../Overlays";

const AUTO_KEYS: Record<AutoGroup | "marked", TKey> = {
  all: "swGrpAll", holds: "swGrpHolds", pareto: "swGrpPareto", fails: "swGrpFails", error: "swGrpError", suggested: "swGrpSuggested", marked: "swGrpMarked",
};
const HOWTO_KEY = "sv3.sweepGroupsHowTo";
const OP_KEYS: Record<GroupOp, TKey> = { union: "swGrpUnion", intersect: "swGrpIntersect", minus: "swGrpMinus" };

export default function GroupsPanel({ study }: { study: Study }) {
  const t = useT();
  const st = useSweeps.getState();
  const a = study.answer!;
  const v = study.view;
  const unjudged = noGoal(study);
  const groups = useMemo(() => v.groups ?? [], [v.groups]);
  const ids = useMemo(() => setIds(a), [a]);
  const auto = useMemo(() => autoMasks(a, [], ids), [a, ids]);
  const counts = useMemo(() => new Map(groups.map((g) => [g.id, count(groupMask(g, a, ids))])), [groups, a, ids]);
  const [editing, setEditing] = useState<string | null>(null);
  const active = v.activeGroup ?? "all";
  const brush = Object.values(v.filters).some(hasFilter);
  const nameOf = (key: string) => (key in AUTO_KEYS ? t(AUTO_KEYS[key as AutoGroup]) : groups.find((g) => g.id === key)?.name ?? key);
  const nextName = () => t("swGrpNew", { n: groups.length + 1 });

  // the owner (2026-12-14: "Fail marks them all"): a click on a group is what the results show - the table's Show ▾
  // follows it (All / Holds / Fail and the user's groups); a Fail drawn thick over a plot that showed only the holding
  // sets looked like every line marked. Pareto, errors, marked: Show ▾ has no such choice - every set, these thick.
  const showOf = (k: AutoGroup | "marked"): { show?: string } =>
    k === "all" || k === "holds" ? { show: k } : k === "fails" ? { show: "fail" } : unjudged ? {} : { show: "all" };
  const autoRows: (AutoGroup | "marked")[] = ["all", "holds",
    ...(a.sets.some((c) => c.name === "#pareto") ? ["pareto" as const] : []), "fails",
    ...(count(auto.error) ? ["error" as const] : []), ...(v.rerun.length ? ["marked" as const] : [])];

  const menu = (e: React.MouseEvent, id: string) => {
    const g = groups.find((x) => x.id === id)!;
    const other = active !== id ? maskOfKey(a, groups, active, v.rerun, [], ids) : null;
    openMenu(e, [
      { label: t("swGrpRename"), run: () => setEditing(id) },
      ...(!g.frozen ? [{ label: t("swGrpFreeze"), run: () => st.editGroup(id, { frozen: true }) }] : []),
      ...(other ? (["union", "intersect", "minus"] as GroupOp[]).map((op) => ({
        label: t(OP_KEYS[op], { a: g.name, b: nameOf(active) }),
        run: () => st.addFrozenGroup(`${g.name} ${op === "union" ? "∪" : op === "intersect" ? "∩" : "∖"} ${nameOf(active)}`, combine(op, groupMask(g, a, ids), other)),
      })) : []),
      ...groupActs(id),
      { label: t("swGrpDelete"), run: () => st.removeGroup(id) },
    ]);
  };
  const maskOf = (key: string) => maskOfKey(a, groups, key, v.rerun, [], ids) ?? new Uint8Array(ids.length);
  // SX7: what a group is for - compared, kept, left out, exported (each on the whole table: set indices of the answer)
  const groupActs = (key: string) => {
    const sets = indicesOf(maskOf(key));
    return [
      ...(active !== key ? [{ label: t("swGrpCompare", { a: nameOf(key), b: nameOf(active) }), run: () => setCompare([active, key]) }] : []),
      { label: t("swGrpKeepOnly"), run: () => st.narrow("keep", sets, scopeKey(study)) },
      { label: t("swGrpExclude"), run: () => st.narrow("exclude", sets, scopeKey(study)) },
      { label: t("swGrpExport", { n: sets.length.toLocaleString() }), run: () => void exportRuns(key, sets) },
    ];
  };
  const exportRuns = async (key: string, sets: number[]) => {
    const p = await pickPath({ mode: "save", title: t("swExportSetRuns"), exts: [".csv"], defaultName: `${study.name.replace(/\.[^.]+$/, "")}_${nameOf(key).replace(/[^\w-]+/g, "_")}.csv` });
    if (!p) return;
    try {
      const r = await sweepApi.exportRows(study.tableId, wireQuestion(study), { sets, values: columnsOf(study.answer, sets) }, p);
      notify(t("swExported", { n: r.rows, path: r.path }));
      st.journal("export", { path: r.path, n: r.rows });
    } catch (e) { notifyError(e); }
  };
  const [compare, setCompare] = useState<[string, string] | null>(null);
  const [howTo, setHowTo] = useState(() => getPref(HOWTO_KEY) !== "seen");
  const closeHowTo = () => { setPref(HOWTO_KEY, "seen"); setHowTo(false); };
  const statCols = useMemo(() => statColumns(a), [a]);
  const allStats = useMemo(() => groupStats(a, auto.all, statCols), [a, auto, statCols]);
  const activeStats = useMemo(() => (active === "all" ? null : groupStats(a, maskOf(active), statCols)),
    [a, active, groups, statCols, v.rerun]);   // eslint-disable-line react-hooks/exhaustive-deps
  const cmp = useMemo(() => (compare ? compare.map((k) => groupStats(a, maskOf(k), statCols)) : null),
    [a, compare, groups, statCols, v.rerun]);   // eslint-disable-line react-hooks/exhaustive-deps
  const num = (x: number) => (Number.isFinite(x) ? fmtValue(x) : "–");

  return (
    <div className="sw-groups" aria-label={t("swGroups")}>
      <div className="sw-groups-head">
        <b>{t("swGroups")}</b>
        <button className="btn outline" disabled={!brush} title={t(brush ? "swGrpSaveHint" : "swGrpSaveNoBrush")} data-testid="sw-grp-save"
          onClick={(e) => { saveBrushGroup(study, e.shiftKey, nextName()).catch(notifyError); }}>{t("swGrpSave")}</button>
      </div>
      <ul className="sw-groups-list">
        {autoRows.map((k) => {
          const m = k === "marked" ? maskOfKey(a, groups, "marked", v.rerun, [], ids)! : auto[k];
          return (
            <li key={k} className={`sw-group auto${active === k ? " active" : ""}`} data-group={k}
              onClick={() => st.setView({ activeGroup: k === "all" ? undefined : k, ...showOf(k) })}
              onContextMenu={(e) => { if (k !== "all") openMenu(e, groupActs(k)); }}>
              <span className="sw-group-sw auto" />
              <span className="sw-group-name">{t(AUTO_KEYS[k])}</span>
              {/* review C1: with no limit nothing was judged - no "45 hold / 0 fail" */}
              <span className="sw-group-n">{unjudged && (k === "holds" || k === "fails") ? "–" : count(m).toLocaleString()}</span>
              {k === "marked" && <button className="iconbtn" title={t("swGrpFromMarked")} aria-label={t("swGrpFromMarked")}
                onClick={(e) => { e.stopPropagation(); st.addFrozenGroup(nextName(), m); }}>+</button>}
            </li>
          );
        })}
        {groups.map((g) => (
          <li key={g.id} className={`sw-group${active === g.id ? " active" : ""}${g.hidden ? " hidden" : ""}`} data-group={g.id}
            onClick={() => st.setView({ activeGroup: g.id, show: g.id })} onContextMenu={(e) => menu(e, g.id)}>
            <span className="sw-group-sw" style={{ background: category(g.color) }} />
            {editing === g.id
              ? <input className="sw-group-edit" autoFocus defaultValue={g.name} onClick={(e) => e.stopPropagation()}
                  onBlur={(e) => { const n = e.target.value.trim(); if (n) st.editGroup(g.id, { name: n }); setEditing(null); }}
                  onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); if (e.key === "Escape") setEditing(null); }} />
              : <span className="sw-group-name" onDoubleClick={() => setEditing(g.id)}
                  title={t(g.frozen ? "swGrpFrozen" : "swGrpLive")}>{g.frozen ? "❄ " : ""}{g.name}</span>}
            <span className="sw-group-n">{(counts.get(g.id) ?? 0).toLocaleString()}</span>
            <button className="iconbtn" aria-pressed={!g.hidden} title={t(g.hidden ? "swGrpShow" : "swGrpHide")} aria-label={t(g.hidden ? "swGrpShow" : "swGrpHide")}
              onClick={(e) => { e.stopPropagation(); st.editGroup(g.id, { hidden: !g.hidden }); }}>{g.hidden ? "◌" : "◉"}</button>
            <button className="iconbtn" aria-label={t("swGrpMenu")} onClick={(e) => menu(e, g.id)}>⋯</button>
          </li>
        ))}
      </ul>
      {activeStats && (
        <div className="sw-group-stats" data-testid="sw-grp-stats" aria-live="polite">
          <span className="hint">{t("swGrpStatsOf", { g: nameOf(active), n: count(maskOf(active)).toLocaleString(), all: ids.length.toLocaleString() })}</span>
          <table className="sw-mini-table"><thead><tr><th /><th>{nameOf(active)}</th><th>{t("swGrpAll")}</th></tr></thead>
            <tbody>{activeStats.map((x, i) => (
              <tr key={x.name}><th className="sw-ellipsis" title={colLabel(t, study, x.name)}>{colLabel(t, study, x.name)}</th>
                <td className="num" title={`${num(x.min)} – ${num(x.max)}`}>{num(x.mean)}</td>
                <td className="num" title={`${num(allStats[i].min)} – ${num(allStats[i].max)}`}>{num(allStats[i].mean)}</td></tr>
            ))}</tbody></table>
          <span className="sw-group-acts">
            <button className="linklike" data-act="keep" onClick={() => st.narrow("keep", indicesOf(maskOf(active)), scopeKey(study))}>{t("swGrpKeepOnly")}</button>
            <button className="linklike" data-act="exclude" onClick={() => st.narrow("exclude", indicesOf(maskOf(active)), scopeKey(study))}>{t("swGrpExclude")}</button>
            <button className="linklike" data-act="more" onClick={(e) => openMenu(e, groupActs(active))}>{t("swGrpMore")}</button>
          </span>
        </div>
      )}
      {compare && cmp && (
        <div className="sw-group-stats sw-group-compare" data-testid="sw-grp-compare">
          <span className="sw-row"><b>{t("swGrpCompareTitle")}</b>
            <button className="iconbtn" aria-label={t("close")} onClick={() => setCompare(null)}>×</button></span>
          <table className="sw-mini-table"><thead><tr><th /><th>{nameOf(compare[0])}</th><th>{nameOf(compare[1])}</th><th>{t("swGrpDiff")}</th></tr></thead>
            <tbody>{cmp[0].map((x, i) => {
              const y = cmp[1][i], d = y.mean - x.mean;
              return <tr key={x.name}><th className="sw-ellipsis" title={colLabel(t, study, x.name)}>{colLabel(t, study, x.name)}</th>
                <td className="num">{num(x.mean)}</td><td className="num">{num(y.mean)}</td>
                <td className="num">{Number.isFinite(d) ? (d > 0 ? "+" : "") + fmtValue(d) : "–"}</td></tr>;
            })}</tbody></table>
          <span className="hint">{t("swGrpCompareHint")}</span>
        </div>
      )}
      {!groups.length && !howTo && <p className="hint" title={t("swGrpEmptyHint")}>{t("swGrpEmptyShort")}</p>}
      {!groups.length && howTo && (
        <div className="sw-group-howto" data-testid="sw-grp-howto">
          {/* a picture of the two moves: drag along an axis, then Save as group */}
          <svg viewBox="0 0 120 54" width="120" height="54" aria-hidden="true">
            {[14, 44, 74].map((x) => <line key={x} x1={x} y1={6} x2={x} y2={48} className="ax" />)}
            <rect x={39} y={14} width={10} height={18} rx={2} className="brush" />
            <path d="M6 40 L14 22 L44 20 L74 30" className="ln on" /><path d="M6 12 L14 40 L44 42 L74 10" className="ln" />
            <rect x={88} y={20} width={28} height={14} rx={3} className="btnr" /><path d="M52 23 L84 27" className="arr" />
          </svg>
          <ol><li>{t("swGrpHow1")}</li><li>{t("swGrpHow2")}</li><li>{t("swGrpHow3")}</li></ol>
          <button className="iconbtn" aria-label={t("close")} title={t("close")} onClick={closeHowTo}>×</button>
        </div>
      )}
    </div>
  );
}
