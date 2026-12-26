/* S2 (PLAN_2026-11-17 §2b): the table's own tools, in the Columns step's side panel. Each one is a step of
   the study (saved with it, one Undo each, the file on disk never changes). SX4 (owner, 2026-12-13): first a new
   column from a formula - one-click transforms of a column (deg -> rad, sin, wrap to ±180...) and the mean / min /
   max / sum of several, each filled into the one editor (DerivedEditor) - then drop every *Not used* column, keep
   only the runs where a condition holds, a column's display name and unit; last, folded, one cell corrected by hand.
   Export (the Data step's table menu) writes the table as edited. */
import { useState } from "react";
import DerivedEditor from "./DerivedEditor";
import { chooseMany } from "../Overlays";
import { OF_SEVERAL, TRANSFORMS, ofSeveral, takePreset, transform, type FormulaPreset } from "../../sweeps/formulaPreset";
import { useT } from "../../i18n";
import { Icon } from "../../icons";
import { sweepApi } from "../../sweeps/api";
import type { CellFix } from "../../sweeps/model";
import { useSweeps, type Study } from "../../sweeps/state";
import { Example } from "./Example";

export default function TableTools({ study }: { study: Study }) {
  const t = useT();
  const st = useSweeps.getState();
  const q = study.question;
  const removed = new Set(q.removed);
  const unused = study.columns.filter((c) => c.role === "ignore" && !removed.has(c.name)).map((c) => c.name);
  const names = study.columns.filter((c) => !removed.has(c.name)).map((c) => c.name);
  // (which of several tables a run is from: the app's own column, by the name every screen has for it)
  const nameOf = (c: string) => (study.columns.some((x) => x.name === c && x.why?.code === "source") ? t("tpDtTable") : c);
  const [filter, setFilter] = useState(q.rowFilter ?? "");
  const [col, setCol] = useState(names[0] ?? "");
  const [label, setLabel] = useState(q.labels?.[col] ?? "");
  const [unit, setUnit] = useState(q.units?.[col] ?? "");
  const numeric = study.columns.filter((c) => c.kind === "number" && !removed.has(c.name)).map((c) => c.name)
    .concat(q.derived.filter((d) => d.kind === "row").map((d) => d.name));
  const [src, setSrc] = useState(numeric[0] ?? "");
  // asked from a column's menu (formulaPreset.ts): taken once, when Table tools appears
  const [preset, setPreset] = useState<FormulaPreset | null>(takePreset);
  const [open, setOpen] = useState(!!preset);
  const several = async (op: (typeof OF_SEVERAL)[number]) => {
    const cols = await chooseMany(t("swOfSeveralTitle", { op }), t("swOfSeveralLabel"), numeric.map((c) => ({ value: c, label: c })), []);
    if (cols && cols.length >= 2) setPreset(ofSeveral(op, cols));
  };
  const [cell, setCell] = useState<{ row: string; column: string; value: string }>({ row: "", column: names[0] ?? "", value: "" });
  const pick = (c: string) => { setCol(c); setLabel(q.labels?.[c] ?? ""); setUnit(q.units?.[c] ?? ""); };
  const without = (m: Record<string, string> | undefined, k: string, v: string) => {
    const r = { ...(m ?? {}) };
    if (v.trim()) r[k] = v.trim(); else delete r[k];
    return r;
  };
  const named = Object.keys({ ...(q.labels ?? {}), ...(q.units ?? {}) });
  const cells = q.cells ?? [];
  const n = (q.rowFilter ? 1 : 0) + named.length + cells.length + q.removed.length;
  const kind = study.columns.find((c) => c.name === cell.column)?.kind;
  const addCell = async () => {
    const row = Number(cell.row);
    if (!Number.isInteger(row) || row < 0 || !cell.column) return;
    const value: CellFix["value"] = cell.value.trim() === "" ? null : kind === "number" ? Number(cell.value) : cell.value;
    if (typeof value === "number" && !Number.isFinite(value)) return;
    // (kept with the run it is of: found by its values when the table changes)
    const run = await sweepApi.runsAt(study.tableId, [row]).then((r) => r.runs[row]).catch(() => undefined);
    st.editTable({ cells: [...cells.filter((c) => !(c.row === row && c.column === cell.column)), { row, column: cell.column, value, ...(run ? { run } : {}) }] });
    setCell({ ...cell, row: "", value: "" });
  };
  return (
    <details className="sw-fold sw-table-tools" open={open} onToggle={(e) => setOpen((e.target as HTMLDetailsElement).open)}>
      <summary><b>{t("swTableTools")}</b> <span className="hint">{n || ""}</span></summary>
      <p className="hint">{t("swTableToolsHint")}</p>
      <div className="sw-tt-group sw-tt-formula">
        <b>{t("swNewFromFormula")}</b>
        <span className="hint">{t("swNewFromFormulaHint")}</span>
        {numeric.length > 0 && <div className="sw-row">
          <select aria-label={t("swColumn")} value={src} onChange={(e) => setSrc(e.target.value)}>{numeric.map((c) => <option key={c} value={c}>{c}</option>)}</select>
        </div>}
        {numeric.length > 0 && <div className="sw-row" role="group" aria-label={t("swNewFromFormula")}>
          {TRANSFORMS.map((k) => <button key={k} className="sw-pill" data-transform={k} disabled={!src} onClick={() => setPreset(transform(src, k))}>{t(`swTf_${k}`)}</button>)}
        </div>}
        <div className="sw-row">
          {OF_SEVERAL.map((op) => <button key={op} className="sw-pill" data-several={op} disabled={numeric.length < 2} onClick={() => { void several(op); }}>{t(`swOf_${op}`)}</button>)}
          <button className="btn outline sm sw-tt-formula-any" onClick={() => setPreset({ name: "", expr: "" })}>{t("swAnyFormula")}</button>
        </div>
        {preset && <DerivedEditor key={`${preset.name}|${preset.expr}`} study={study} preset={preset} onDone={() => setPreset(null)} />}
      </div>
      <div className="sw-row">
        <button className="btn outline" disabled={!unused.length} onClick={() => st.setRemoved([...q.removed, ...unused])}>{t("swDropUnused", { n: unused.length })}</button>
        {q.removed.length > 0 && <button className="btn" onClick={() => st.setRemoved([])}>{t("swBringBack", { n: q.removed.length })}</button>}
      </div>
      <label>{t("swKeepWhere")}
        <input value={filter} dir="ltr" spellCheck={false} onChange={(e) => setFilter(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") st.editTable({ rowFilter: filter.trim() || undefined }); }}
          onBlur={() => { if ((q.rowFilter ?? "") !== filter.trim()) st.editTable({ rowFilter: filter.trim() || undefined }); }} />
        <Example say="keep" text="crashed == 0" />
      </label>
      <div className="sw-tt-group">
        <span className="hint">{t("swNameUnit")}</span>
        <div className="sw-row">
          <select aria-label={t("swColumn")} value={col} onChange={(e) => pick(e.target.value)}>{names.map((c) => <option key={c} value={c}>{nameOf(c)}</option>)}</select>
          <input aria-label={t("swShownName")} placeholder={t("swShownName")} value={label} onChange={(e) => setLabel(e.target.value)} />
          <input aria-label={t("swUnit")} placeholder={t("swUnit")} value={unit} size={5} onChange={(e) => setUnit(e.target.value)} />
          <button className="btn" disabled={!col} onClick={() => st.editTable({ labels: without(q.labels, col, label), units: without(q.units, col, unit) })}>{t("swApply")}</button>
        </div>
        {named.map((c) => (
          <div key={c} className="sw-tt-item"><span className="sw-ellipsis">{nameOf(c)} → <b>{q.labels?.[c] || nameOf(c)}{q.units?.[c] ? ` [${q.units[c]}]` : ""}</b></span>
            <button className="iconbtn sm" aria-label={t("swUndoName", { n: c })} title={t("swUndoName", { n: c })}
              onClick={() => st.editTable({ labels: without(q.labels, c, ""), units: without(q.units, c, "") })}><Icon.X width={12} height={12} /></button></div>
        ))}
      </div>
      <details className="sw-tt-group sw-tt-cell" open={cells.length > 0}>
        <summary className="hint">{t("swFixValue")}</summary>
        <p className="hint">{t("swFixValueHint")}</p>
        <div className="sw-row">
          <input aria-label={t("swRunRow")} placeholder={t("swRunRow")} inputMode="numeric" size={5} value={cell.row} onChange={(e) => setCell({ ...cell, row: e.target.value })} />
          <select aria-label={t("swColumn")} value={cell.column} onChange={(e) => setCell({ ...cell, column: e.target.value })}>{names.map((c) => <option key={c} value={c}>{nameOf(c)}</option>)}</select>
          <input aria-label={t("swValue")} placeholder={t("swValue")} size={7} value={cell.value} onChange={(e) => setCell({ ...cell, value: e.target.value })}
            onKeyDown={(e) => { if (e.key === "Enter") void addCell(); }} />
          <button className="btn" onClick={() => { void addCell(); }}>{t("swApply")}</button>
        </div>
        {cells.map((c) => (
          <div key={`${c.row}/${c.column}`} className="sw-tt-item"><span className="sw-ellipsis">#{c.row} · {nameOf(c.column)} = <b>{c.value === null ? "–" : String(c.value)}</b></span>
            <button className="iconbtn sm" aria-label={t("swUndoFix", { n: c.row })} title={t("swUndoFix", { n: c.row })}
              onClick={() => st.editTable({ cells: cells.filter((x) => x !== c) })}><Icon.X width={12} height={12} /></button></div>
        ))}
      </details>
    </details>
  );
}
