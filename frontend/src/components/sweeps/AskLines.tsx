/* The lines that switch the picture (T2.1, T2.10): the working assumption that hurts most, each value preferred for other
   reasons, the recordings - and *What if…?*, one column at a value asked by hand. Pressed again: back to the answer's picture. */
import { joined, marked } from "../../i18n/drawn";
import { useState } from "react";
import { useT, type TFn } from "../../i18n";
import { fileOf, chosenApart, goalsSaid, markOf, numbered, placeOf, said, setSaid, val, whatIf, type Conclusion, type WhatIf } from "../../sweeps/conclusion";
import type { Concluded, ConclusionAssumption, ConclusionPreferred } from "../../sweeps/model";
import { notifyError } from "../../sweeps/notify";
import { SOURCE } from "../../sweeps/readyTables";
import { stem } from "../../sweeps/stripText";
import { recordingsOf } from "../../sweeps/record";
import { setScreen, useScreen } from "../../sweeps/screen";
import type { Study } from "../../sweeps/state";
import { useStudyPanel } from "../../sweeps/studyStore";
import { assumeWords } from "./resultsHead";
import { activeColumns, setColumns } from "../../sweeps/view";

/** "★ gives 33.6, over the limit. 2 gives 14.3, but nothing beside it holds." (T3.6: never an arrow to a place that stands alone) */
function assumeText(t: TFn, c: Conclusion, a: ConclusionAssumption): string {
  // the server's sentence for each shown one (the chosen one first), the shared "if payload is 120" being the card's title
  const mine = a.each.some((x) => x.args.n === "chosen") ? chosenApart(c) : null, each = a.each.filter((x) => x.args.n === "chosen" || !mine || placeOf(c, x)?.set !== mine.set).filter((x) => { const p = placeOf(c, x); return !p || numbered(c, p); });
  if (!each.length) return said(t, a.said);
  return joined([...each].sort((x, y) => Number(y.args.n === "chosen") - Number(x.args.n === "chosen")).map((x) => {
    const place = placeOf(c, x), n = x.args.n === "chosen" ? "✓" : place ? markOf(c, place.set, place.n) : "";
    if (x.code === "assume_unrun_at") return t("rvGivesNothing", { n });
    const over = x.code.startsWith("assume_breaks"), v = typeof x.args.now === "string" ? marked`\u2066${x.args.now}\u2069` : goalsSaid(t, String(x.args.goal), x.args.then as number | null);
    if (over && Array.isArray(x.args.items)) return t("rvGivesBy", { n, items: joined((x.args.items as Concluded[]).map((y) => said(t, y)), ", ") });
    return t(over ? "rvGivesOver" : "rvGives", { n, v }) + (!over && place && place.n !== 1 && place.stands === "single" ? t("rvNothingBeside") : "");
  }), ". ") + ".";
}
const assumeTitle = (t: TFn, a: ConclusionAssumption): string => {
  const v = a.hurts ?? (a.values.length === 1 ? a.values[0].value : null);
  return v === null ? t("rvIfOk", { c: a.column }) : a.assumed === null ? t("rvIfPlain", { c: a.column, v: val(v) }) : t("rvIf", { c: a.column, v: val(v), now: val(a.assumed) });
};
/** Does the value that hurts take one that is shown over a limit? */
const breaks = (a: ConclusionAssumption): boolean => { const at = a.values.find((x) => x.value === a.hurts); return a.damage[0] > 0 || at?.chosen?.holds === false || !!at?.places.some((p) => p.run && p.holds === false); };
/** "Keep gain at 1?"; of several tables: "The best of design_A?" */
const keepTitle = (t: TFn, p: ConclusionPreferred): string => (p.column === SOURCE ? t("rvKeepTable", { v: marked`\u2068${stem(String(p.value))}\u2069` }) : t("rvKeep", { c: p.column, v: val(p.value) }));
/** "15.6: costs 4 more, still solid." */
function preferText(t: TFn, study: Study, c: Conclusion, p: ConclusionPreferred): string {
  if (p.goal === null || !p.values) return p.holds === false || p.said.code === "prefer_no_result" ? said(t, p.said) : t("rvKeepUnrun");
  const how = p.stands === "solid" ? t("rvStillSolid") : p.stands === "single" || p.stands === "edge" ? t("rvNotSolid") : "";
  const mine = chosenApart(c), was = mine && p.set === mine.set ? "✓ " : "", gives = goalsSaid(t, study.question.goal?.column ?? "", p.goal, p.goals);
  if (p.apart) return marked`${was}${gives}. ${setSaid(p.values, p.place?.table)}. ${said(t, p.cost_said)}`;          // (no price between two winds)
  // several goals: each one's number - what one of them alone costs is not what it costs
  if (p.cost_said?.code === "prefer_goals") return marked`${was}${said(t, p.cost_said)} ${setSaid(p.values, p.place?.table)}`;
  return joined([was, (p.said.code === "prefer_is" ? t("rvKeepIs") : t((p.price ?? 0) > 1e-12 ? "rvKeepCosts" : "rvKeepSaves", { v: gives, price: val(p.price ?? 0) })), p.said.code === "prefer_is" ? "" : how, ".", p.said.code === "prefer_is" ? "" : " ", p.said.code === "prefer_is" ? "" : setSaid(p.values, p.place?.table), ...(p.place ? assumeWords(t, study, p.place).flatMap((x) => [" · ", x]) : [])], "");
}

export default function AskLines({ study, c, asked, setAsked }: { study: Study; c: Conclusion | null; asked: WhatIf | null; setAsked: (w: WhatIf | null) => void }) {
  const t = useT();
  const { line, panel } = useScreen(study.tableId);
  const file = useStudyPanel(() => fileOf(study)), recs = recordingsOf(file).length;
  const press = (key: string) => setScreen(study.tableId, { panel: "picture", line: line === key && panel === "picture" ? "" : key });
  const card = (key: string, title: string, text: string, bad = false) => (
    <button key={key} className={`ask${bad ? " bad" : ""}${line === key && panel === "picture" ? " on" : ""}`} data-line={key} aria-pressed={line === key && panel === "picture"} onClick={() => press(key)}>
      <b>{title}<i className="caret-mark to-side" aria-hidden="true" /></b>{text && <span>{text}</span>}</button>
  );
  const [worst, ...rest] = c?.assumptions ?? [], hurts = rest.filter((x) => x.hurts !== null);
  return <>
    {c && worst && card(`assume:${worst.column}`, assumeTitle(t, worst), assumeText(t, c, worst) + (hurts.length ? ` ${t(hurts.length === 1 ? "rvIfMore1" : "rvIfMore", { n: hurts.length, list: hurts.map((x) => x.column).join(", ") })}` : ""), breaks(worst))}
    {/* the others: a line each only while the worst one is open ("2 more" are inside it, T2.10) */}
    {c && line.startsWith("assume:") && hurts.map((a) => card(`assume:${a.column}`, assumeTitle(t, a), assumeText(t, c, a), breaks(a)))}
    {c?.preferred.map((p) => card(`prefer:${p.column}`, keepTitle(t, p), preferText(t, study, c, p)))}
    {recs > 0 && <button className={`ask${panel === "recordings" ? " on" : ""}`} data-line="recordings" onClick={() => setScreen(study.tableId, { panel: panel === "recordings" ? "picture" : "recordings" })}><b>{t(recs === 1 ? "rdOne" : "rdMany", { n: recs })}<i className="caret-mark to-side" aria-hidden="true" /></b></button>}
    {c && c.places.length > 0 && <WhatIfLine study={study} c={c} asked={asked} setAsked={setAsked} card={(w) => card("asked", w.kind === "assumption" ? assumeTitle(t, w) : keepTitle(t, w), w.kind === "assumption" ? assumeText(t, c, w) : preferText(t, study, c, w), w.kind === "assumption" && w.damage[0] > 0)} />}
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
    if (a) { const told = c.assumptions.find((y) => y.column === name)?.hurts; return a.values.filter((v) => v !== a.value && v !== told); }          // (that one is its card's)
    if (s) return s.values ?? [];
    if (!x) return study.columns.find((y) => y.name === name)?.values ?? [];
    const best = c.best?.values[name];
    if (x.kind === "cat") return (x.labels ?? []).filter((v) => v !== best);
    return (c.picture?.inputs?.[name]?.lines[0]?.points.map((p) => p.x) ?? [...new Set(x.values)].filter(Number.isFinite).map((v) => +v.toPrecision(7)).sort((p, q) => p - q)).filter((v) => v !== best);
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
        <select aria-label={t("rvWhatColumn")} value={name} onChange={(e) => { setCol(e.target.value); setAsked(null); }}>{names.map((x) => <option key={x} value={x}>{x === SOURCE ? t("tpDtTable") : x}</option>)}</select>
        <span>{t("rvWhatValue")}</span>
        <select aria-label={`${name} ${t("rvWhatValue")}`} value={asked && asked.column === name ? String(valuesOf(name).findIndex((v) => v === (asked.kind === "assumption" ? asked.values[0]?.value : asked.value))) : ""} onChange={(e) => { if (e.target.value) ask(name, Number(e.target.value)); }}>
          <option value="">…</option>{valuesOf(name).map((v, i) => <option key={String(v)} value={i}>{name === SOURCE ? stem(String(v)) : val(v)}</option>)}</select>
        <span className="fr-gap" /><button className="iconbtn sm" aria-label={t("rvWhatClose")} title={t("rvWhatClose")} onClick={() => { setOpen(false); setAsked(null); setScreen(study.tableId, { line: "" }); }}>×</button></div>
      {asked && card(asked)}
    </div>
  );
}
