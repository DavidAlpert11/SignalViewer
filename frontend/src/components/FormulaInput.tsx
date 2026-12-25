import { flushSync } from "react-dom";
import { useMemo, useRef } from "react";
import type { RunInfo } from "../api";
import { fileLabel } from "../store";
import { dividedInteg, inputUnits, perTime, refFor, resolveFormula } from "../formulaRefs";
import { signalUnit } from "../units";
import { derivedLabel } from "../derivedLabel";
import { parenProblem, VAR_E, VAR_PI, VAR_T } from "../formulaHelp";
import { useT } from "../i18n";
import ExprInput, { type SigOption } from "./ExprInput";
import { useApp } from "../store";

/** C7: a text's `code` parts isolated left to right (in Hebrew, "{Speed [m/s]}" and "abs(" were turned around) */
function withCode(text: string) {
  return text.split("`").map((part, i) => (i % 2 ? <bdi key={i} dir="ltr" className="fx-code">{part}</bdi> : part));
}

const QUICK = ["+", "−", "×", "÷", "(", ")", "^", "abs(", "sqrt(", "sin(", "deriv(", "integ(", "smooth(", "where("];
const VARS = [VAR_T, VAR_PI, VAR_E];

/** Formula editor: suggestions for signal names, functions (with what they do) and variables
 *  while typing, the arguments of the function the caret is in, and buttons for common operators. */
export default function FormulaInput({ value, onChange, runs, error }: {
  value: string; onChange: (v: string) => void; runs: RunInfo[]; error?: string;
}) {
  const t = useT();
  const ref = useRef<(HTMLInputElement & HTMLTextAreaElement) | null>(null);
  const lang = useApp((st) => st.lang);
  // WA: formulas use the raw name; a vector / attitude result shows its label beside it
  const options: SigOption[] = useMemo(() => runs.flatMap((r) => r.signals.map((s) => {
    const lb = r.format === "derived" ? derivedLabel(runs, s, lang) : null;
    return { label: lb ? `${s.name} · ${lb}` : s.name, sub: [signalUnit(runs, s.id), r.format === "derived" ? "ƒ" : fileLabel(runs, r.id)].filter(Boolean).join(" · "), file: r.format === "derived" ? "ƒ" : fileLabel(runs, r.id), insert: refFor(runs, s.id) };
  })), [runs, lang]);
  const groups = useMemo(() => {
    const m = new Map<string, SigOption[]>();
    options.forEach((o) => { const k = (o as { file?: string }).file ?? ""; m.set(k, [...(m.get(k) ?? []), o]); });
    return Array.from(m, ([label, items]) => ({ label, items }));
  }, [options]);
  const paren = value.trim() ? parenProblem(value) : null;
  const logs = useApp((s) => s.logs);
  const params = useMemo(() => {
    const m = new Map<string, number>();
    Object.values(logs).forEach((l) => l.params.forEach((p) => { if (!m.has(p.name)) m.set(p.name, p.value); }));
    return Array.from(m, ([name, v]) => ({ name, value: v })).sort((a, b) => a.name.localeCompare(b.name));
  }, [logs]);

  const quick = (q: string) => {
    const map: Record<string, string> = { "−": " - ", "×": " * ", "÷": " / ", "+": " + ", "^": "^" };
    const el = ref.current;
    const a = el?.selectionStart ?? value.length, b = el?.selectionEnd ?? value.length;
    const text = map[q] ?? q;
    const pos = a + text.length;
    flushSync(() => onChange(value.slice(0, a) + text + value.slice(b)));     // (then the caret, at once)
    el?.focus();
    el?.setSelectionRange(pos, pos);
  };

  // NC2-F: "is it in rpm now?" - a formula takes each signal as it is shown, and its unit is said here
  const inputs = useMemo(() => {
    if (!value.trim() || error) return [];
    const r = resolveFormula(value, runs, t as never);
    return r.error ? [] : inputUnits(runs, r.sources);
  }, [value, runs, error, t]);
  const rate = inputs.length === 1 && /\binteg\(/.test(value) ? perTime(inputs[0].unit) : null;
  const divided = rate ? dividedInteg(value, rate.by) : value;

  return (
    <div className="fx">
      <ExprInput value={value} onChange={onChange} vars={VARS} signals={options} params={params} multiline inputRef={ref}
        placeholder="2*Speed - RPM/95" ariaLabel={t("formula")} invalid={!!error || !!paren} />
      <div className="fx-quick">
        {QUICK.map((q) => <button key={q} type="button" onMouseDown={(e) => e.preventDefault()} onClick={() => quick(q)} dir="ltr">{q}</button>)}
        {/* M4 (student review): the signals to pick from, not only typed from memory - inserted at the caret, as
            the formula names them ({name}, {file:name} when several files have it) */}
        <select className="fx-insert" value="" aria-label={t("fxInsert")} onChange={(e) => { if (e.target.value) quick(e.target.value); }}>
          <option value="">{t("fxInsert")}</option>
          {groups.map((g) => <optgroup key={g.label} label={g.label}>
            {g.items.map((o) => <option key={o.insert + o.label} value={o.insert}>{o.label}</option>)}</optgroup>)}
        </select>
      </div>
      {inputs.length > 0 && <p className="hint fx-inputs">{t("fxInputs")} {inputs.map((x, i) => <span key={x.id}>{i > 0 && " · "}<bdi dir="ltr">{x.name}</bdi>{" "}
        {x.unit ? <b><bdi dir="ltr">{x.unit}</bdi></b> : t("fxNoUnit")}{x.changed && <> ({t("fxAsChanged")})</>}</span>)}</p>}
      {rate && divided !== value && <p className="hint fx-rate">{withCode(t("fxPerTime", { unit: inputs[0].unit!, by: rate.by, to: rate.unit }))}{" "}
        <button type="button" className="btn outline sm" onClick={() => onChange(divided)} dir="ltr">÷ {rate.by}</button></p>}
      {error ? <p className="hint err fx-err">{error}</p> : paren ? <p className="hint err fx-err">{t(paren)}</p> : <p className="hint fx-help">{withCode(t("fxHelp"))}</p>}
    </div>
  );
}
