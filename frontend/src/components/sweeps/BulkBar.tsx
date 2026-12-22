import { useState } from "react";
import { useT } from "../../i18n";
import { useSweeps, type Study } from "../../sweeps/state";

/** Several rows at once: at least / at most - a value, or a percentage of each column's own range
 *  (the columns differ) - and what to optimize. */
export function BulkBar({ study, cols, outputs, onClear }: { study: Study; cols: string[]; outputs: string[]; onClear: () => void }) {
  const t = useT();
  const [lo, setLo] = useState("");
  const [hi, setHi] = useState("");
  const [pct, setPct] = useState(false);
  const [optimize, setOptimize] = useState<"" | "min" | "max" | "keep">("keep");
  const range = new Map(study.columns.map((c) => [c.name, [c.min, c.max] as const]));
  const apply = () => {
    const num = (x: string) => (x.trim() === "" ? undefined : Number(x.replace(/,/g, "")));
    const a = num(lo), b = num(hi);
    if ((a !== undefined && !Number.isFinite(a)) || (b !== undefined && !Number.isFinite(b))) return;
    const st = useSweeps.getState();
    // a percentage is of each column's range: one call per column
    const groups: [string[], number | undefined, number | undefined][] = pct
      ? cols.map((c) => {
        const [mn, mx] = range.get(c) ?? [undefined, undefined];
        const at = (p?: number) => (p === undefined || mn === undefined || mx === undefined ? undefined : mn + ((mx - mn) * p) / 100);
        return [[c], at(a), at(b)];
      })
      : [[cols, a, b]];
    for (const [cs, x, y] of groups) st.setLimits(cs, { atLeast: x, atMost: y, ...(optimize === "keep" ? {} : { optimize }) }, outputs);
  };
  return (
    <div className="sw-bulk" role="toolbar" aria-label={t("swNSelected", { n: cols.length })}>
      <b>{t("swNSelected", { n: cols.length })}</b>
      <label>{t("swLimitMin")}<input className="sw-limit-in mono" inputMode="decimal" value={lo} onChange={(e) => setLo(e.target.value)} aria-label={t("swBulkAtLeast")} /></label>
      <label>{t("swLimitMax")}<input className="sw-limit-in mono" inputMode="decimal" value={hi} onChange={(e) => setHi(e.target.value)} aria-label={t("swBulkAtMost")} /></label>
      <select value={pct ? "pct" : "abs"} onChange={(e) => setPct(e.target.value === "pct")} aria-label={t("swBulkMode")} title={t("swBulkModeHint")}>
        <option value="abs">{t("swBulkAbs")}</option><option value="pct">{t("swBulkPct")}</option>
      </select>
      <label>{t("swGoalOptimize")}<select value={optimize} onChange={(e) => setOptimize(e.target.value as typeof optimize)} aria-label={t("swBulkOptimize")}>
        <option value="keep">{t("swBulkKeep")}</option><option value="">–</option><option value="min">{t("swMinimize")}</option><option value="max">{t("swMaximize")}</option>
      </select></label>
      <button className="btn primary" onClick={apply}>{t("swApply")}</button>
      <button className="btn" onClick={onClear}>{t("swBulkClear")}</button>
    </div>
  );
}
