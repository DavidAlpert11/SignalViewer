/* ARCH-3: the fields of an operation, drawn from the options of its card (svcore/operations). The kinds with a control of
   their own in the panel - "update", "expression" - are drawn there. */
import type { OperationOption } from "../api";
import { inWords } from "../operations";

/** The label with the unit after it, where the label does not say it. */
const withUnit = (label: string, unit: string) => (!unit || /[()]/.test(label) ? label : `${label} (${unit})`);

export default function OperationFields({ options, value, set }: { options: OperationOption[]; value: (o: OperationOption) => unknown; set: (key: string, v: unknown) => void }) {
  const field = (o: OperationOption) => {
    const label = inWords(o.label);
    if (o.kind === "toggle") {
      const on = o.choices[0].value;
      return <label key={o.key} className="check"><input type="checkbox" className={`op-${o.key}`} checked={value(o) === on} onChange={(e) => set(o.key, e.target.checked ? on : o.default)} />{label}</label>;
    }
    if (o.kind === "choice") return <label key={o.key} className="afield"><span>{label}</span>
      <select value={String(value(o))} onChange={(e) => set(o.key, e.target.value)}>
        {o.choices.map((c) => <option key={c.value} value={c.value}>{inWords(c.label)}</option>)}</select></label>;
    // a window emptied goes back to the signal's own (10 of its samples)
    return <label key={o.key} className="afield" title={o.hint ? inWords(o.hint) : undefined}><span>{withUnit(label, o.unit)}</span>
      <input type="number" className={`op-${o.key}`} step="any" min={o.min ?? undefined} aria-label={label} value={value(o) as number}
        onChange={(e) => set(o.key, o.auto === "window" && !(+e.target.value > 0) ? undefined : +e.target.value)} /></label>;
  };
  const numbers = options.filter((o) => o.kind === "number"), rest = options.filter((o) => o.kind === "choice" || o.kind === "toggle");
  return <>
    {numbers.length > 1 ? <div className="arow">{numbers.map(field)}</div> : numbers.map(field)}
    {rest.map(field)}
  </>;
}
