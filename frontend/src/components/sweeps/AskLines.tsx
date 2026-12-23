/* The lines that switch the picture (T2.1, T2.10): the working assumption that hurts most, each value preferred for other
   reasons, the recordings - and *What if…?*, one column at a value asked by hand. Pressed again: back to the answer's picture. */
import { useState } from "react";
import { useT, type TFn } from "../../i18n";
import { said, val, whatIf, type Conclusion, type WhatIf } from "../../sweeps/conclusion";
import type { ConclusionAssumption, ConclusionPreferred } from "../../sweeps/model";
import type { View } from "../../sweeps/pictureOf";
import { notifyError } from "../../sweeps/notify";
import { recordingsOf } from "../../sweeps/record";
import { setScreen, useScreen } from "../../sweeps/screen";
import type { Study } from "../../sweeps/state";
import { useStudyPanel } from "../../sweeps/studyStore";
import { activeColumns, setColumns } from "../../sweeps/view";

/** What the open line makes the picture show. */
export function viewOf(c: Conclusion | null, line: string, asked: WhatIf | null): View {
  const of = (x: WhatIf): View => (x.kind === "assumption" ? { k: "assume", a: x } : { k: "prefer", p: x });
  if (line === "asked" && asked) return of(asked);
  const [k, col] = [line.slice(0, line.indexOf(":")), line.slice(line.indexOf(":") + 1)];
  const a = k === "assume" ? c?.assumptions.find((x) => x.column === col) : undefined, p = k === "prefer" ? c?.preferred.find((x) => x.column === col) : undefined;
  return a ? { k: "assume", a } : p ? { k: "prefer", p } : { k: "main" };
}

/** "★ gives 33.6, over the limit. 2 gives 14.3, but nothing beside it holds." (T3.6: never an arrow to a place that stands alone) */
function assumeText(t: TFn, c: Conclusion, a: ConclusionAssumption): string {
  const at = a.values.find((x) => x.value === a.hurts) ?? (a.values.length === 1 ? a.values[0] : undefined);
  if (!at) return said(t, a.said);
  return at.places.map((p, i) => {
    const n = i ? String(c.places[i]?.n ?? i + 1) : "★", place = c.places[i];
    if (!p.run || p.goal === null) return t("rvGivesNothing", { n });
    return t(p.holds === false ? "rvGivesOver" : "rvGives", { n, v: val(p.goal) }) + (i && p.holds !== false && place?.stands === "single" ? t("rvNothingBeside") : "");
  }).join(". ") + ".";
}
const assumeTitle = (t: TFn, a: ConclusionAssumption): string => {
  const v = a.hurts ?? (a.values.length === 1 ? a.values[0].value : null);
  return v === null ? t("rvIfOk", { c: a.column }) : a.assumed === null ? t("rvIfPlain", { c: a.column, v: val(v) }) : t("rvIf", { c: a.column, v: val(v), now: val(a.assumed) });
};
/** "15.6: costs 4 more, still solid." */
function preferText(t: TFn, p: ConclusionPreferred): string {
  if (p.goal === null || !p.values) return t(p.said.code === "prefer_unrun" ? "rvKeepUnrun" : p.holds === false ? "rvKeepNone" : "rvKeepUnrun");
  const how = p.stands === "solid" ? t("rvStillSolid") : p.stands === "single" || p.stands === "edge" ? t("rvNotSolid") : "";
  return (p.said.code === "prefer_is" ? t("rvKeepIs") : t((p.price ?? 0) > 1e-12 ? "rvKeepCosts" : "rvKeepSaves", { v: val(p.goal), price: val(p.price ?? 0) }) + how) + ".";
}

export default function AskLines({ study, c, asked, setAsked }: { study: Study; c: Conclusion | null; asked: WhatIf | null; setAsked: (w: WhatIf | null) => void }) {
  const t = useT();
  const { line, panel } = useScreen(study.tableId);
  const file = useStudyPanel((s) => (s.open && !s.demo && study.studyTable ? s.study : null)), recs = recordingsOf(file).length;
  const press = (key: string) => setScreen(study.tableId, { panel: "picture", line: line === key && panel === "picture" ? "" : key });
  const card = (key: string, title: string, text: string, bad = false) => (
    <button key={key} className={`ask${bad ? " bad" : ""}${line === key && panel === "picture" ? " on" : ""}`} data-line={key} aria-pressed={line === key && panel === "picture"} onClick={() => press(key)}>
      <b>{title}<i className="caret-mark to-side" aria-hidden="true" /></b>{text && <span>{text}</span>}</button>
  );
  const [worst, ...rest] = c?.assumptions ?? [], hurts = rest.filter((x) => x.hurts !== null);
  return <>
    {c && worst && card(`assume:${worst.column}`, assumeTitle(t, worst), assumeText(t, c, worst) + (hurts.length ? ` ${t(hurts.length === 1 ? "rvIfMore1" : "rvIfMore", { n: hurts.length, list: hurts.map((x) => x.column).join(", ") })}` : ""), worst.damage[0] > 0)}
    {/* the others: a line each only while the worst one is open ("2 more" are inside it, T2.10) */}
    {c && line.startsWith("assume:") && hurts.map((a) => card(`assume:${a.column}`, assumeTitle(t, a), assumeText(t, c, a), a.damage[0] > 0))}
    {c?.preferred.map((p) => card(`prefer:${p.column}`, t("rvKeep", { c: p.column, v: val(p.value) }), preferText(t, p)))}
    {recs > 0 && <button className={`ask${panel === "recordings" ? " on" : ""}`} data-line="recordings" onClick={() => setScreen(study.tableId, { panel: panel === "recordings" ? "picture" : "recordings" })}><b>{t(recs === 1 ? "rdOne" : "rdMany", { n: recs })}<i className="caret-mark to-side" aria-hidden="true" /></b></button>}
    {c && c.places.length > 0 && <WhatIfLine study={study} c={c} asked={asked} setAsked={setAsked} card={(w) => card("asked", w.kind === "assumption" ? assumeTitle(t, w) : t("rvKeep", { c: w.column, v: val(w.value) }), w.kind === "assumption" ? assumeText(t, c, w) : preferText(t, w), w.kind === "assumption" && w.damage[0] > 0)} />}
  </>;
}

/** *What if…?*: a column and a value -> a line like the others. */
function WhatIfLine({ study, c, asked, setAsked, card }: { study: Study; c: Conclusion; asked: WhatIf | null; setAsked: (w: WhatIf | null) => void; card: (w: WhatIf) => React.ReactNode }) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const [col, setCol] = useState("");
  const cols = setColumns(study);
  const valuesOf = (name: string): (string | number)[] => {
    const x = cols.get(name), a = c.judged_on.assumed.find((y) => y.column === name), s = c.judged_on.scenarios.find((y) => y.column === name);
    if (a) return a.values.filter((v) => v !== a.value);
    if (s) return s.values ?? [];
    if (!x) return study.columns.find((y) => y.name === name)?.values ?? [];
    const best = c.best?.values[name];
    if (x.kind === "cat") return (x.labels ?? []).filter((v) => v !== best);
    return (c.picture?.lines[name]?.[0]?.points.map((p) => p.x) ?? [...new Set(x.values)].filter(Number.isFinite).map((v) => +v.toPrecision(7)).sort((p, q) => p - q)).filter((v) => v !== best);
  };
  const names = [...study.answer!.sets.filter((x) => x.group === "param").map((x) => x.name), ...activeColumns(study, "hold")].filter((x) => valuesOf(x).length > 0);
  if (!names.length) return null;
  const ask = (name: string, i: number) => {
    void whatIf(study, name, valuesOf(name)[i]).then((w) => { setAsked(w); setScreen(study.tableId, { panel: "picture", line: "asked" }); }).catch(notifyError);
  };
  const name = col || names[0];
  if (!open) return <button className="linklike ask-if" data-act="what-if" title={t("rvWhatIfTip")} onClick={() => setOpen(true)}>{t("rvWhatIf")}</button>;
  return (
    <div className="fr-card ask-form">
      <div className="fr-bar"><b>{t("rvWhatIf")}</b>
        <select aria-label={t("rvWhatColumn")} value={name} onChange={(e) => { setCol(e.target.value); setAsked(null); }}>{names.map((x) => <option key={x} value={x}>{x}</option>)}</select>
        <span>{t("rvWhatValue")}</span>
        <select aria-label={`${name} ${t("rvWhatValue")}`} value={asked && asked.column === name ? String(valuesOf(name).findIndex((v) => v === (asked.kind === "assumption" ? asked.values[0]?.value : asked.value))) : ""} onChange={(e) => { if (e.target.value) ask(name, Number(e.target.value)); }}>
          <option value="">…</option>{valuesOf(name).map((v, i) => <option key={String(v)} value={i}>{val(v)}</option>)}</select>
        <span className="fr-gap" /><button className="iconbtn sm" aria-label={t("rvWhatClose")} title={t("rvWhatClose")} onClick={() => { setOpen(false); setAsked(null); setScreen(study.tableId, { line: "" }); }}>×</button></div>
      {asked && card(asked)}
    </div>
  );
}
