/* TR1 - Across a column (owner, 2026-12-03): "I would choose the parameters for one value of a column, but I want to
   see how they behave at its other values." A tab of Results: the column and what the report shows above; below,
   for each value the best set chosen on its own runs and that set run at every other value - a summary per choice,
   the goal across the values (% worse than each value's own best), the loss table, each condition's margin (the
   limiting one outlined) and the sets. TR2 (owner, 2026-12-04): the goal and each condition at each value scenario by
   scenario - violins coloured by the value the set was chosen for, the price of a value other than planned. The
   numbers are the server's (svcore/sweep/transfer.py); the same study goes into the report document ([[sweep]]) and
   into its own report (Save the report…: page, PDF, Word, Markdown, CSV). TR3 (owner, 2026-12-04): each chosen set's
   runs as a parallel plot coloured as asked (rank or a column), and the report's own words - kept with the study and
   its template, so the report is made the same for the next table. */
import { joined, marked } from "../../i18n/drawn";
import ColourRamp from "../ColourRamp";
import { setScreen } from "../../sweeps/screen";
import { fitText } from "../../sweeps/fitText";
import { useEffect, useMemo, useRef, useState } from "react";
import { useT } from "../../i18n";
import { pickPath, useApp } from "../../store";
import { sweepApi, type AcrossAnswer, type AcrossCell, type AcrossChosen, type AcrossOption } from "../../sweeps/api";
import { ACROSS_PARTS, type AcrossSpec } from "../../sweeps/model";
import { fmtValue } from "../../sweeps/scales";
import { ramp, rampCss } from "../../sweeps/colors";
import { say } from "../../sweeps/notify";
import { putAcrossInReport } from "../../sweeps/reportPart";
import { acrossOf, assumptionsOf, combosInLikelyOrder, inLikelyOrder, useSweeps, type Study } from "../../sweeps/state";
import { colLabel } from "../../sweeps/view";
import { partOf } from "../../sweeps/coverage";
import { conclusionQuestion, fileOf } from "../../sweeps/conclusion";
import { startJob } from "../../files";
import { SOURCE } from "../../sweeps/readyTables";
import { stem } from "../../sweeps/stripText";
import { setSaid } from "../../sweeps/conclusion";
import { isHebrew, setInOrder } from "../../sweeps/naming";
import { goFlow } from "../../sweeps/goFlow";
import { showPareto } from "../../sweeps/showPareto";

type T = ReturnType<typeof useT>;
const ROBUST = "*";
const SERIES = 8;                                   // --acr-1 .. --acr-8 (sweeps.css): a value's colour follows the value

/** The question as the whole table asks it: Split by's value shown does not narrow the column studied. */
// (with the decision, also one not saved yet: the page must not call another the one to take)
const acrossQuestion = (s: Study) => conclusionQuestion({ ...s, view: { ...s.view, splitValue: null } });

/** The columns that can be studied value by value: the scenarios and the parameters. */
const acrossColumns = (s: Study) => s.columns.filter((c) => (c.role === "hold" || c.role === "param") && !s.question.removed.includes(c.name));

const fmt = (v: number | string | null | undefined) => (v === null || v === undefined ? "–" : typeof v === "number" ? fmtValue(v) : String(v));
const pct = (v: number | null | undefined) => (v === null || v === undefined ? "–" : `${v >= 0 ? "+" : ""}${v.toFixed(1)} %`);
const params = (p: Record<string, string | number | null>) => { const text = Object.entries(p).map(([k, v]) => `${k} = ${fmt(v)}`).join(", "); return isHebrew(text) ? setInOrder(text) : text; };

/** The answer with the tables as one names them: "table design_A", never the app's own column (as sweep_transfer.called). */
function called(r: AcrossAnswer, word: string): AcrossAnswer {
  const mine = r.column === SOURCE;
  if (!mine && !r.params.includes(SOURCE)) return r;
  const name = (c: string) => (c === SOURCE ? word : c), val = <V,>(v: V): V => (mine && typeof v === "string" ? stem(v) as V : v);
  const pars = <P extends Record<string, string | number | null> | null>(p: P): P => (p && Object.fromEntries(Object.entries(p).map(([k, v]) => [name(k), k === SOURCE && typeof v === "string" ? stem(v) : v]))) as P;
  return { ...r, column: name(r.column), columns: r.columns?.map(name), params: r.params.map(name), values: r.values.map(val), differs: r.differs?.map(name), bestOption: val(r.bestOption),
    perValue: r.perValue.map((x) => ({ ...x, value: val(x.value), bestParams: pars(x.bestParams) })),
    chosen: r.chosen.map((c) => ({ ...c, anchor: val(c.anchor), params: pars(c.params), at: c.at.map((a) => ({ ...a, value: val(a.value) })) })),
    options: r.options?.map((o) => ({ ...o, value: val(o.value), top: o.top.map((s) => ({ ...s, params: pars(s.params) })), ...(o.each ? { each: o.each.map((e) => ({ ...e, params: e.params ? pars(e.params as Record<string, string | number | null>) : e.params })) } : {}), closest: o.closest && { ...o.closest, params: pars(o.closest.params) } })) };
}
/** "7 / 17 · 5 not known": a run that gave no result is neither within a limit nor past it. */
const heldText = (t: T, o: AcrossOption) => <><bdi dir="ltr">{o.holding} / {o.sets}</bdi>{!!o.open && <> · {t("swNotKnown", { k: o.open })}</>}</>;
/** Several goals: ranked by all of them together, so each one's number is shown - and no chart or price of the first alone. */
const manyOf = (r: AcrossAnswer): boolean => (r.goals?.length ?? 0) > 1;
const goalNames = (r: AcrossAnswer): string => (manyOf(r) ? r.goals!.join(" + ") : r.goal.column);
const goalNums = (g?: { column: string; value: number | null }[]): string => (g ?? []).map((x) => `${x.column} ${fmt(x.value)}`).join(" · ");
/** No limit is set: a hint without its ✗ (what breaks a limit). */
const unbroken = (r: AcrossAnswer, s: string): string => (r.conditions.length ? s : s.replace(/\s*\(✗[^)]*\)|\s*(?:A red outline and |מסגרת אדומה ו-)?✗.*$/, ""));
/** "wind 5": where a set was measured, by what is not taken into account. */
const leftSaid = (left?: { column: string; at: (string | number)[] }[]): string => (left ?? []).filter((x) => x.at.length).map((x) => `${x.column} ${x.at.map(fmt).join(", ")}`).join(" · ");

/** The first-place sets to draw, named: the robust one only when no value chose the same set (else that value's name
 *  says it is the robust one too) - as the report draws them (app/sweep_transfer.py _drawn). */
function drawn(r: AcrossAnswer, t: T): { c: AcrossChosen; name: string; colour: string }[] {
  const first = r.chosen.filter((c) => c.place === 1);
  const same = (a: AcrossChosen, b: AcrossChosen) => JSON.stringify(a.params) === JSON.stringify(b.params);
  const rob = first.find((c) => c.anchor === ROBUST);
  const out: { c: AcrossChosen; name: string; colour: string }[] = [];
  for (const c of first) {
    if (c.anchor === ROBUST) {
      if (!first.some((x) => x !== c && same(x, c))) out.push({ c, name: t("swAcRobustName"), colour: "var(--ink-strong)" });
      continue;
    }
    // the colour follows the set's place among those drawn (owner, 2026-12-07): two sets never share a hue, none is red
    const i = out.filter((x) => x.c.anchor !== ROBUST).length;
    out.push({ c, name: t("swAcChosenFor", { c: r.column, v: fmt(c.anchor) }) + (rob && same(rob, c) ? ` = ${t("swAcRobustShort")}` : ""),
      colour: `var(--acr-${(i % SERIES) + 1})` });
  }
  return out;
}

/** The values under a chart's x axis: slanted when there are many or they are long (owner, 2026-12-07: no label
 *  over another); `slantOf` says so, so the chart can make room (SLANT px). */
const slantOf = (r: AcrossAnswer) => r.values.length > 8 || r.values.some((v) => String(v).length > 10);
const SLANT = 34;
function XLabels({ r, x, y, label }: { r: AcrossAnswer; x: (i: number) => number; y: number; label?: (v: AcrossAnswer["values"][number]) => string }) {
  const slant = slantOf(r);
  return <>{r.values.map((v, i) => slant
    ? <text key={String(v)} className="cp-tick" transform={`translate(${x(i) + 3},${y - 6}) rotate(-40)`} textAnchor="end">{fmt(v)}</text>
    : <text key={String(v)} className="cp-tick" x={x(i)} y={y} textAnchor="middle">{label ? label(v) : fmt(v)}</text>)}</>;
}

const condOf = (r: AcrossAnswer, a: AcrossCell) => (a.binding !== null && a.binding !== undefined ? r.conditions[a.binding]?.label ?? "" : "");

const notRunSaid = (t: T, a: AcrossCell): string => (a.lacks === undefined ? t("swAcNotRunS") : a.lacks ? t("swAcNoResultAt", { at: a.lacks }) : t("swAcNoResult"));

function verdict(t: T, r: AcrossAnswer, c: AcrossChosen): string {
  const bits = [t(r.conditions.length ? "swAcHoldsIn" : "swAcRanIn", { h: c.holdsIn, n: r.values.length })];
  for (const a of c.at) {
    if (!a.ran) bits.push(a.lacks === undefined ? t("swAcNotRun", { v: fmt(a.value) }) : t("swAcNotKnown", { v: fmt(a.value), x: notRunSaid(t, a) }));
    else if (!a.holds) bits.push(t("swAcFailsAt", { v: fmt(a.value), cond: condOf(r, a) }));
  }
  const held = c.at.filter((a) => a.ran && a.holds && a.loss !== null && a.loss !== undefined);
  const worst = held.reduce<AcrossCell | null>((m, a) => (!m || (a.loss ?? 0) > (m.loss ?? 0) ? a : m), null);
  bits.push(worst && (worst.loss ?? 0) > 0 ? t("swAcLoss", { loss: fmt(worst.loss), pct: pct(worst.lossPct), v: fmt(worst.value) }) : t("swAcNoLoss"));
  const lim = c.at.filter((a) => a.ran && a.holds && condOf(r, a)).map((a) => `${fmt(a.value)}: ${condOf(r, a)}`);
  if (lim.length) bits.push(t("swAcLimits", { list: lim.join(", ") }));
  return bits.join("; ");
}

/** TR9: the combinations of the working assumptions' values the tab offers - each one's kept values (the Columns
 *  step's *Keep only these*), every combination or the i-th of each together; null when a column's values are not
 *  listed (too many) or there would be too many to tick one by one. */
function keptValues(s: Study, name: string): (string | number)[] | null {
  const c = s.columns.find((x) => x.name === name);
  const kept = s.question.holdValues[name];
  return c?.values ? (kept?.length ? c.values.filter((v) => kept.some((k) => String(k) === String(v))) : c.values) : null;
}
function combosOf(s: Study, cols: string[], pairing: "all" | "index"): (string | number)[][] | null {
  const per = cols.map((name) => keptValues(s, name));
  if (per.some((v) => !v)) return null;
  const vs = per as (string | number)[][];
  if (pairing === "index") return vs.every((v) => v.length === vs[0].length) ? vs[0].map((_, i) => vs.map((v) => v[i])) : null;
  if (vs.reduce((n, v) => n * v.length, 1) > MAX_LISTED) return null;
  return vs.reduce<(string | number)[][]>((acc, v) => acc.flatMap((a) => v.map((x) => [...a, x])), [[]]);
}
const MAX_LISTED = 400;
const MAX_VALUES = 50;                               // ... of one column (TooMany)
const MAX_COMBOS = 64;                               // svcore/sweep/transfer.py MAX_COMBOS
/** a combination's name, as the server writes it (transfer.label: a whole number without ".0") */
const comboLabel = (c: (string | number)[]) => c.map((v) => String(v)).join(" / ");

export default function AcrossView({ study }: { study: Study }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const st = useSweeps.getState();
  const cols = acrossColumns(study);
  const assumed = assumptionsOf(study);
  const stored = study.question.across;
  const spec = acrossOf(study);
  // one column chosen here when the study has no working assumptions (TR1); else the assumptions (TR9)
  const column = assumed.length ? assumed[0] : spec?.column && cols.some((c) => c.name === spec.column) ? spec.column : "";
  const multi = assumed.length > 1;
  // TR21 (owner, 2026-12-07): a parameter is a choice - its options side by side, no "what if we are wrong"
  const isOptions = !assumed.length && cols.find((c) => c.name === column)?.role === "param";
  const pairing = multi ? spec?.pairing ?? "all" : "all";
  // the owner's likelihood order: each assumption's values, the most likely first - the combinations follow (the server's)
  const orderCols = assumed.length ? assumed : column ? [column] : [];
  const order = Object.fromEntries(orderCols.filter((c) => spec?.order?.[c]?.length).map((c) => [c, spec!.order![c]]));
  const hasOrder = Object.keys(order).length > 0;
  // (what the study assumes is the case it plans for: first, as the server puts it)
  const plans = study.question.assumed ?? (fileOf(study) as { assumed?: Record<string, string | number> } | null)?.assumed ?? {};
  const inOrder = <T extends string | number>(vs: T[], c: string): T[] => {
    const of = inLikelyOrder(vs, order[c]), at = of.findIndex((v) => plans[c] !== undefined && String(v) === String(plans[c]));
    return at > 0 ? [of[at], ...of.filter((_, i) => i !== at)] : of;
  };
  const raw = multi ? combosOf(study, assumed, pairing) : null;
  const listed = raw ? combosInLikelyOrder(raw, assumed, Object.fromEntries(assumed.filter((c) => order[c] || plans[c] !== undefined).map((c) => [c, inOrder(keptValues(study, c) ?? [], c)]))) : null;
  const dropped = new Set((spec?.drop ?? []).map(comboLabel));
  const values: (string | number)[] = multi ? (listed ?? []).map(comboLabel).filter((l) => !dropped.has(l))
    : inOrder(cols.find((c) => c.name === column)?.values ?? [], column);
  const many = multi ? 0 : values.length || cols.find((c) => c.name === column)?.distinct || 0;            // (its values are not listed when there are many)
  const goal = study.question.goal?.column;
  const set = (p: Partial<AcrossSpec>) => st.setAcross({ ...(stored ?? {}), ...(assumed.length ? { column, columns: assumed } : { column }), ...(spec ?? {}), ...p } as AcrossSpec);
  const question = acrossQuestion(study);
  const anchorsSent = spec?.anchors?.length ? spec.anchors.filter((a) => !multi || values.some((v) => String(v) === String(a))) : undefined;
  // what the answer depends on (not the report's parts: those change only what the report shows)
  // R48-B1: no column and no working assumptions - the study as asked, one case: its own answer first
  const whole = !column && !assumed.length;
  // SM-E20: a goal that ranks by several outputs (a weighted score, a Pareto front) - Decide compares ONE output case
  // by case, so the page says what the goal is and where its ranking is, instead of the server's refusal alone
  const g = study.question.goals[study.question.active];
  const several = (g?.optimize.length ?? 0) > 1;
  const ask: AcrossSpec | null = !column ? (whole ? { column: "", whole: true } : null) : isOptions ? { column, top: spec?.top ?? 1, robust: false }
    : { column, ...(assumed.length ? { columns: assumed } : {}), anchors: anchorsSent?.length ? anchorsSent : undefined,
      top: spec?.top ?? 1, robust: spec?.robust !== false, ...(multi ? { pairing, drop: spec?.drop?.length ? spec.drop : undefined } : {}),
      ...(hasOrder ? { order } : {}) };
  const key = JSON.stringify([study.tableId, question, ask]);
  const [res, setRes] = useState<{ key: string; r?: AcrossAnswer; error?: string; stopped?: boolean } | null>(null);
  const [progress, setProgress] = useState<{ key: string; p: number } | null>(null);
  const [stop, setStop] = useState<(() => void) | null>(null);
  useEffect(() => {
    if (!ask || !goal || (several && whole)) return;
    let live = true;
    // TR9: a background job (a big table and many combinations take a while): the page keeps working, the bar shows
    // how far it is, a change of the question stops the old one
    const job = startJob<AcrossAnswer>("sweepAcross", { id: study.tableId, question, across: ask }, (p) => live && setProgress({ key, p }));
    setStop(() => () => { job.cancel(); if (live) setRes({ key, stopped: true }); live = false; });
    job.result.then((r) => { if (live && r) setRes({ key, r }); })
      .catch((e) => live && setRes({ key, error: e instanceof Error ? e.message : String(e) }))
      .finally(() => live && setStop(null));
    return () => { live = false; job.cancel(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, goal]);
  const r = res?.key === key ? res.r : undefined;
  const error = res?.key === key ? res.error : undefined;
  const stopped = res?.key === key && res.stopped;
  const named = useMemo(() => (r ? called(r, t("tpDtTable")) : null), [r, t]), lines = useMemo(() => (named ? drawn(named, t) : []), [named, t]);
  // TR23: the decision view - the saved page's own, drawn from the same answer (kept by the server: no second job)
  const [page, setPage] = useState<{ key: string; html: string | null; why?: string } | null>(null);
  const pageKey = `${key}|${lang}|${JSON.stringify(spec?.texts ?? null)}`;
  useEffect(() => {
    if (!r || r.kind === "options" || !ask) return;
    let live = true;
    sweepApi.acrossPage(study.tableId, question, { ...ask, texts: spec?.texts }, lang)
      .then((x) => live && setPage({ key: pageKey, html: x.html, why: x.why }))
      .catch((e) => live && setPage({ key: pageKey, html: null, why: e instanceof Error ? e.message : String(e) }));
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [r, pageKey]);
  const view = page?.key === pageKey ? page : null;
  // the report: the decision alone, or with the engineers' appendix (every other part)
  const optionsMode = isOptions || r?.kind === "options";
  const full = optionsMode ? spec?.include?.level !== false : spec?.include?.summary !== false;
  const setFull = (on: boolean) => set({ include: on ? undefined
    : Object.fromEntries(ACROSS_PARTS.map((k) => [k, k === (optionsMode ? "options" : "decision")])) as AcrossSpec["include"] });
  const save = async () => {
    if (!ask) return;
    const p = await pickPath({ mode: "save", title: t("swAcSave"), exts: [".html", ".pdf", ".docx", ".md", ".csv"],
      defaultName: `${study.name.replace(/\.[^.]+$/, "")}_across_${(assumed.length ? assumed.join("_") : column).replace(/[^\w.-]+/g, "_")}.html` });
    if (!p) return;
    const ext = (p.match(/\.(html|pdf|docx|md|csv)$/i)?.[1] ?? "html").toLowerCase();
    say(sweepApi.acrossReport(study.tableId, question, { ...ask, include: spec?.include, colour: spec?.colour, texts: spec?.texts }, { format: ext, path: p, lang })
      .then((x) => { useSweeps.getState().journal("report", { path: x.path }); return t("swSaved", { path: x.path }); }));
  };
  const anchors = anchorsSent?.length ? anchorsSent.map(String) : values.map(String);
  const have = r?.combos ? new Set(r.combos.map(comboLabel)) : null;
  const pct0 = progress?.key === key ? Math.round(progress.p * 100) : 0;
  // R48-B2: the setup (assumptions, likelihood order, combinations) as one line that unfolds
  const setupOn = !isOptions && (assumed.length > 0 || orderCols.length > 0) && !whole;
  const [setupOpen, setSetupOpen] = useState(false);
  // "2 / 6 / 20" keeps its order in Hebrew, and in one piece (C1: broken over two lines it read "6 / 2 … 20 /")
  const ltr = (x: string) => (lang === "he" ? marked`\u2066${x.replace(/ /g, "\u00a0")}\u2069` : x);
  const setupLine = joined([assumed.length ? (assumed.length > 1 ? t("swAcSetupN", { n: assumed.length }) : assumed[0]) + `: ${ltr(assumed.join(" / "))}` : column,
    multi && listed ? t("swAcSetupCombos", { n: values.length, m: listed.length }) : t("swAcSetupValues", { n: values.length }),
    values.length ? t(hasOrder ? "swAcSetupLikely" : "swAcSetupFirst", { v: ltr(String(values[0])) }) : ""].filter(Boolean), " · ");
  const chooser = (
    <label className="sw-row">{t("swAcColumn")}
      <select aria-label={t("swAcColumn")} value={column} onChange={(e) => st.setAcross(e.target.value ? { ...(stored ?? {}), column: e.target.value, anchors: undefined } : null)}>
        <option value="">{t("swAcNone")}</option>
        {/* TR21: a scenario is an assumption (what if it turns out otherwise); a parameter - options to choose from */}
        {cols.some((c) => c.role === "hold") && <optgroup label={t("swAcGroupScen")}>
          {cols.filter((c) => c.role === "hold").map((c) => <option key={c.name} value={c.name}>{colLabel(t, study, c.name)}</option>)}</optgroup>}
        {cols.some((c) => c.role === "param") && <optgroup label={t("swAcGroupOpt")}>
          {cols.filter((c) => c.role === "param").map((c) => <option key={c.name} value={c.name}>{colLabel(t, study, c.name)}</option>)}</optgroup>}
      </select>
          </label>
  );
  return (
    <div className="sw-across-view" data-testid="across" data-multi={multi ? "1" : "0"}>
      {!(several && whole) && !(whole && partOf(study)) && <p className="sw-step-intro">{t(isOptions ? r?.apart ? "swAcOptIntroApart" : "swAcOptIntro" : whole ? "swAcWholeIntro" : "swAcIntro")}</p>}
      {!whole && !assumed.length && <div className="sw-row sw-across-bar">
        {assumed.length ? <span className="sw-row sw-across-assume" title={t("swAcAssumeHint")}>{t("swAcAssumptions")}:
          {assumed.map((c) => <b key={c}>{c}</b>)}</span>
          : chooser}
        {multi && <label className="sw-row">{t("swAcPairing")}
          <select aria-label={t("swAcPairing")} value={pairing} onChange={(e) => set({ pairing: e.target.value === "index" ? "index" : undefined, drop: undefined, anchors: undefined })}>
            <option value="all">{t("swAcPairAll")}</option><option value="index">{t("swAcPairIndex")}</option>
          </select></label>}
        {column && !isOptions && values.length > 0 && view?.html === null && (
          <span className="sw-row sw-across-anchors" role="group" aria-label={t("swAcChooseFor")}>{t("swAcChooseFor")}
            {values.map((v) => {
              const on = anchors.includes(String(v));
              return <label key={String(v)} className="sw-row"><input type="checkbox" checked={on} onChange={() => {
                const next = on ? anchors.filter((x) => x !== String(v)) : [...anchors, String(v)];
                const keep = values.filter((x) => next.includes(String(x)));
                set({ anchors: keep.length === values.length || !keep.length ? undefined : keep });
              }} />{String(v)}</label>;
            })}
          </span>
        )}
        {column && (isOptions || view?.html === null) && <label className="sw-row">{t(isOptions ? "swAcOptTop" : "swAcTop")}
          <input type="number" min={1} max={10} value={spec?.top ?? 1} aria-label={t(isOptions ? "swAcOptTop" : "swAcTop")} onChange={(e) => set({ top: Math.max(1, Math.min(10, Number(e.target.value) || 1)) })} /></label>}
        {column && !isOptions && view?.html === null && <label className="sw-row"><input type="checkbox" checked={spec?.robust !== false} onChange={(e) => set({ robust: e.target.checked })} />{t("swAcRobust")}</label>}
      </div>}
      {setupOn && (
        <details className="sw-across-setup" open={setupOpen} onToggle={(e) => { if (e.target === e.currentTarget) setSetupOpen(e.currentTarget.open); }}>
          {/* R48-B2: the setup folded to one line - the decision is the first thing seen */}
          <summary><span className="sw-across-setup-line">{setupLine}</span> <span className="btn ghost sm sw-across-edit">{t(setupOpen ? "swAcSetupDone" : "swAcSetupEdit")}</span></summary>
          {assumed.length > 0 && <div className="sw-row sw-across-bar">
        {assumed.length ? <span className="sw-row sw-across-assume" title={t("swAcAssumeHint")}>{t("swAcAssumptions")}:
          {assumed.map((c) => <b key={c}>{c}</b>)}</span>
          : chooser}
        {multi && <label className="sw-row">{t("swAcPairing")}
          <select aria-label={t("swAcPairing")} value={pairing} onChange={(e) => set({ pairing: e.target.value === "index" ? "index" : undefined, drop: undefined, anchors: undefined })}>
            <option value="all">{t("swAcPairAll")}</option><option value="index">{t("swAcPairIndex")}</option>
          </select></label>}
        {column && !isOptions && values.length > 0 && view?.html === null && (
          <span className="sw-row sw-across-anchors" role="group" aria-label={t("swAcChooseFor")}>{t("swAcChooseFor")}
            {values.map((v) => {
              const on = anchors.includes(String(v));
              return <label key={String(v)} className="sw-row"><input type="checkbox" checked={on} onChange={() => {
                const next = on ? anchors.filter((x) => x !== String(v)) : [...anchors, String(v)];
                const keep = values.filter((x) => next.includes(String(x)));
                set({ anchors: keep.length === values.length || !keep.length ? undefined : keep });
              }} />{String(v)}</label>;
            })}
          </span>
        )}
        {column && (isOptions || view?.html === null) && <label className="sw-row">{t(isOptions ? "swAcOptTop" : "swAcTop")}
          <input type="number" min={1} max={10} value={spec?.top ?? 1} aria-label={t(isOptions ? "swAcOptTop" : "swAcTop")} onChange={(e) => set({ top: Math.max(1, Math.min(10, Number(e.target.value) || 1)) })} /></label>}
        {column && !isOptions && view?.html === null && <label className="sw-row"><input type="checkbox" checked={spec?.robust !== false} onChange={(e) => set({ robust: e.target.checked })} />{t("swAcRobust")}</label>}
      </div>}
      {orderCols.length > 0 && !isOptions && (
          <details className="sw-across-order" open>
            <summary>{t("swAcOrder")}</summary>
            <p className="hint">{t("swAcOrderHint")}</p>
            {orderCols.map((c) => {
              const vs = inOrder(keptValues(study, c) ?? [], c), held = plans[c] !== undefined && String(vs[0]) === String(plans[c]) ? 1 : 0;
              const move = (i: number, d: number) => {
                const next = [...vs];
                [next[i], next[i + d]] = [next[i + d], next[i]];
                set({ order: { ...(spec?.order ?? {}), [c]: next }, anchors: undefined });
              };
              return <div key={c} className="sw-row sw-across-order-row" data-order={c} role="group" aria-label={c}>
                <b>{c}</b>
                {vs.length > 40 ? <span className="hint">{t("swAcOrderMany", { n: vs.length })}</span> : vs.map((v, i) => (
                  <span key={String(v)} className="sw-across-order-v" data-v={String(v)}>
                    <button className="btn ghost sm" disabled={i <= held} title={t("swAcMoreLikely")} aria-label={`${t("swAcMoreLikely")}: ${v}`} onClick={() => move(i, -1)}>{lang === "he" ? "›" : "‹"}</button>
                    <span className="sw-across-rank" title={t("swAcRankHint", { n: i + 1 })}>#{i + 1}</span><b>{String(v)}</b>
                    <button className="btn ghost sm" disabled={i < held || i === vs.length - 1} title={t("swAcLessLikely")} aria-label={`${t("swAcLessLikely")}: ${v}`} onClick={() => move(i, 1)}>{lang === "he" ? "‹" : "›"}</button>
                  </span>))}
              </div>;
            })}
            {hasOrder && <button className="btn outline sm" onClick={() => {
              const rest = { ...(spec?.order ?? {}) };
              for (const c of orderCols) delete rest[c];
              set({ order: Object.keys(rest).length ? rest : undefined, anchors: undefined });
            }}>{t("swAcOrderReset")}</button>}
          </details>
        )}
        {multi && listed && (
          <details className="sw-across-combos" open={listed.length <= 27}>
            <summary>{t("swAcCombos", { n: values.length, m: listed.length })}</summary>
            <p className="hint">{t("swAcCombosHint")}</p>
            <div className="sw-row sw-across-combo-list" role="group" aria-label={t("swAcPairing")}>
              <button className="btn outline sm" disabled={!dropped.size} onClick={() => set({ drop: undefined, anchors: undefined })}>{t("swAcAllCombos")}</button>
              {listed.map((c) => {
                const l = comboLabel(c), on = !dropped.has(l);
                return <label key={l} className={`sw-row${on && have && !have.has(l) ? " sw-across-norun" : ""}`} data-combo={l}
                  title={on && have && !have.has(l) ? t("swAcNoRuns") : undefined}>
                  <input type="checkbox" checked={on} onChange={() => {
                    const drop = on ? [...(spec?.drop ?? []), c] : (spec?.drop ?? []).filter((d) => comboLabel(d) !== l);
                    set({ drop: drop.length ? drop : undefined, anchors: spec?.anchors?.filter((a) => String(a) !== l) });
                  }} />{l}</label>;
              })}
            </div>
          </details>
        )}
        </details>
      )}
      {column && (
        <div className="sw-row sw-across-bar">
          <label className="sw-row">{t("swAcParts")}
            <select aria-label={t("swAcParts")} value={full ? "full" : "short"} onChange={(e) => setFull(e.target.value === "full")}>
              <option value="short">{t(optionsMode ? "swAcShortOptions" : "swAcShort")}</option>
              <option value="full">{t("swAcFull")}</option>
            </select></label>
          <span className="sw-grow" />
          <button className="btn outline sm sw-across-save" disabled={!r} title={t("swAcSaveHint")} onClick={() => void save()}>{t("swAcSave")}</button>
          <button className="btn primary sm sw-across-report" disabled={!r} title={t("swAcToReportHint")} onClick={() => void putAcrossInReport()}>{t("swAcToReport")}</button>
        </div>
      )}
      {!goal ? <p className="empty-note">{t("swAcNoGoal")}</p>
        : several && whole ? <SeveralGoals study={study} />
        : !column && !whole ? <p className="empty-note">{t("swAcPick")}</p>
        : !multi && many > MAX_VALUES ? <p className="empty-note sw-across-error">{t("swAcManyValues", { c: marked`\u2068${colLabel(t, study, column)}\u2069`, n: many, max: MAX_VALUES })}</p>
        : multi && values.length > MAX_COMBOS ? <p className="empty-note sw-across-error">{t("swAcTooMany", { n: values.length, max: MAX_COMBOS })}</p>
        : error ? <p className="empty-note sw-across-error">{error}</p>
        : stopped ? <p className="hint">{t("swAcStopped")}</p>
        : !r ? <p className="hint sw-across-working">{t("swAcProgress", { p: `${pct0} %` })}
          <progress max={100} value={pct0} />{stop && <button className="btn outline sm" onClick={stop}>{t("swAcCancel")}</button>}</p>
        : r.kind === "options" ? <OptionsBody t={t} r={named!} />
        : !view ? <p className="hint sw-across-working">{t("swAcWorking")}</p>
        : view.html ? <DecisionFrame html={view.html} />
        : whole ? <p className="hint sw-across-why">{view.why}</p>
        : <>{several ? <ValuesTable t={t} r={named!} /> : <>{view.why && <p className="hint sw-across-why">{view.why}</p>}<AcrossBody t={t} r={named!} lines={lines} colour={spec?.colour} /></>}</>}
      {whole && <div className="sw-row sw-across-bar sw-across-next"><span className="hint">{t("swAcWhatIf")}</span>{chooser}</div>}
      {column && <Words t={t} lang={lang} texts={spec?.texts?.[lang] ?? {}} onChange={(own) => set({ texts: { ...(spec?.texts ?? {}), [lang]: own } })} />}
    </div>
  );
}

/** SM-E20: Decide for a goal of several outputs - what the goal is, why this page has nothing for it, and the ways
 *  to where its ranking is (the sets table, the Pareto chart) or to a goal Decide can read (one output to optimize). */
function SeveralGoals({ study }: { study: Study }) {
  const t = useT();
  const g = study.question.goals[study.question.active];
  const list = g.optimize.map((o) => `${o.direction === "max" ? "↑" : "↓"}${o.column} ×${o.weight}`).join(", ");
  return (
    <div className="sw-across-several" data-testid="across-several">
      <p className="sw-step-intro"><b>{t(g.rankBy === "pareto" ? "swAcSeveralPareto" : "swAcSeveralScore")}</b> <bdi dir="ltr">{list}</bdi></p>
      <p className="hint">{t("swAcSeveralWhy")}</p>
      <div className="sw-row sw-across-bar">
        <button className="btn primary sm sw-across-to-sets" onClick={() => { useSweeps.getState().setView({ center: "lines" }); setScreen(study.tableId, { panel: "list" }); }}>{t("sfRanking")} →</button>
        <button className="btn sm sw-across-to-pareto" onClick={() => showPareto(study)}>{t("swShowPareto")} →</button>
        <button className="linklike sw-across-to-goal" onClick={() => goFlow("columns")}>{t("swAcSeveralOne")}</button>
      </div>
    </div>
  );
}

/** TR23 (owner, 2026-12-07: "the screen and the report for the general case - a tool to decide, nothing unnecessary"):
 *  the decision view in the tab - the saved page's own (app/report_assets/decision*.js), so the app, the page and the
 *  Report show one thing. As tall as its content; the app's theme; Present takes the whole window. */
function DecisionFrame({ html }: { html: string }) {
  const theme = useApp((s) => s.theme);
  const ref = useRef<HTMLIFrameElement>(null);
  const [h, setH] = useState(600);
  const [full, setFull] = useState(false);
  useEffect(() => {
    const f = ref.current;
    if (!f) return;
    let ro: ResizeObserver | null = null;
    const fit = () => { const d = f.contentDocument; if (d?.documentElement) setH(d.documentElement.scrollHeight); };
    const load = () => {
      f.contentDocument?.documentElement?.setAttribute("data-theme", useApp.getState().theme);
      fit();
      ro = new ResizeObserver(fit);
      if (f.contentDocument?.body) ro.observe(f.contentDocument.body);
    };
    f.addEventListener("load", load);
    if (f.contentDocument?.readyState === "complete" && f.contentDocument.body?.childElementCount) load();   // loaded before us
    const every = window.setInterval(fit, 800);          // charts drawn later, a fold opened: the frame follows
    const msg = (m: MessageEvent) => { if (m.source === f.contentWindow && m.data && "svPresent" in m.data) setFull(!!m.data.svPresent); };
    window.addEventListener("message", msg);
    return () => { f.removeEventListener("load", load); window.removeEventListener("message", msg); ro?.disconnect(); window.clearInterval(every); };
  }, [html]);
  // a srcdoc just set has a document with no <html> yet (seen on a busy machine): skip it - its load sets the theme
  useEffect(() => { ref.current?.contentDocument?.documentElement?.setAttribute("data-theme", theme); }, [theme]);
  return <iframe ref={ref} name="sv-decision-app" className={`sw-decision${full ? " present" : ""}`} title="decision" srcDoc={html}
    style={full ? undefined : { height: h }} allow="fullscreen" />;
}

/** TR9: each working assumption alone wrong, for each chosen set - a row per set, a column per assumption: in how
 *  many of the combinations that differ only there it still holds, and the largest loss there. */
function Sensitivity({ t, r }: { t: T; r: AcrossAnswer }) {
  const rows = r.chosen.filter((c) => c.sensitivity?.length);
  if (!rows.length || !r.columns || r.columns.length < 2) return null;
  const worst = Math.max(1e-9, ...rows.flatMap((c) => c.sensitivity!.map((x) => x.worstLossPct ?? 0)));
  return (
    <div className="sw-table-wrap"><table className="sw-table sw-across-matrix sw-across-sens">
      <thead><tr><th>{t("swAcChosenForH")}</th>{r.columns.map((c) => <th key={c}>{t("swAcSensCol")} {c}</th>)}</tr></thead>
      <tbody>{rows.map((c) => (
        <tr key={`${c.anchor}#${c.place}`} data-anchor={String(c.anchor)}>
          <th>{`${r.column} = ${fmt(c.anchor)}`}{r.top > 1 ? ` #${c.place}` : ""}</th>
          {c.sensitivity!.map((x) => {
            const held = x.ran - x.fails, share = Math.max(0, x.worstLossPct ?? 0) / worst;
            return <td key={x.column} className={`sw-across-cell${x.fails ? " fails" : ""}`} data-column={x.column} data-fails={x.fails}
              style={x.fails ? undefined : { background: `color-mix(in srgb, var(--info) ${Math.round(share * 45)}%, transparent)` }}>
              {`${held} / ${x.cells}`}<small>{x.fails ? `✗ ${t("swAcSensFails")} ${x.fails}` : x.worstLossPct !== null ? pct(x.worstLossPct) : "–"}</small></td>;
          })}
        </tr>
      ))}</tbody>
    </table></div>
  );
}

function AcrossBody({ t, r, lines, colour }: { t: T; r: AcrossAnswer; lines: ReturnType<typeof drawn>; colour?: string }) {
  const first = r.chosen.filter((c) => c.place === 1);
  const rob = first.find((c) => c.anchor === ROBUST);
  const goal = r.goal.column;
  return (
    <>
      <section className="sw-across-sec">
        <h3>{t("swAcSummary")}</h3>
        <ul className="sw-across-summary">
          {r.perValue.filter((pv) => pv.best === null).map((pv) => <li key={`none${pv.value}`} className="sw-across-fail">{t("swAcNoneHold", { v: `${r.column} = ${fmt(pv.value)}` })}</li>)}
          {first.map((c) => {
            const twin = c.anchor === ROBUST ? first.find((x) => x !== c && x.anchor !== ROBUST && JSON.stringify(x.params) === JSON.stringify(c.params)) : undefined;
            const who = c.anchor === ROBUST ? t("swAcRobustName") : t("swAcChosenFor", { c: r.column, v: fmt(c.anchor) });
            return <li key={String(c.anchor)} data-anchor={String(c.anchor)}><b>{who}</b>{twin ? `: ${t("swAcSameAs", { c: r.column, v: fmt(twin.anchor) })}`
              : <> <span className="mono">({params(c.params)})</span>: {verdict(t, r, c)}</>}</li>;
          })}
          {!rob && r.chosen.length > 0 && (r.everywhere !== undefined && r.sets !== undefined && r.everywhere < r.sets ? <li>{t(r.everywhere ? "swAcRobustSome" : "swAcRobustNone", { c: r.column, n: r.everywhere, k: r.sets - r.everywhere })}</li>
            : <li className="sw-across-fail">{t("swAcNoRobust", { c: r.column })}</li>)}
          {r.inside && <li>{t("swAcInside", { c: r.column })}</li>}
        </ul>
      </section>
      <section className="sw-across-sec" data-part="level">
        <h3>{t("swAcLevel", { goal })}</h3>
        <p className="hint">{unbroken(r, t("swAcLevelHint", { c: r.column, goal }))}</p>
        <LevelChart t={t} r={r} lines={lines} />
      </section>
      {r.columns && r.columns.length > 1 && <section className="sw-across-sec" data-part="sensitivity">
        <h3>{t("swAcSensitivity")}</h3>
        <p className="hint">{t("swAcSensitivityHint")}</p>
        <Sensitivity t={t} r={r} />
      </section>}
      {lines.some((l) => l.c.at.some((a) => a.runs?.goal.length)) && <section className="sw-across-sec">
        <h3>{t("swAcViolins", { goal })}</h3>
        <p className="hint">{unbroken(r, t("swAcViolinsHint", { c: r.column, goal }))}</p>
        <Violins t={t} r={r} lines={lines} name={goal} runs={(a) => a.runs?.goal ?? []} weights={(a) => a.runs?.w?.goal} fails={(a) => !a.holds}
          refs={r.perValue.map((pv) => pv.best)} refName={t("swAcWorstBest")} />
      </section>}
      {r.conditions.length > 0 && <section className="sw-across-sec">
        <h3>{t("swAcConstraints")}</h3>
        <p className="hint">{t("swAcConstraintsHint", { c: r.column })}</p>
        {r.conditions.map((cd, q) => (
          <Violins key={cd.label} t={t} r={r} lines={lines} name={cd.label} caption={cd.label} small runs={(a) => a.runs?.conditions[q] ?? []} weights={(a) => a.runs?.w?.conditions[q]}
            fails={(a) => !a.conditions?.[q]?.ok} limit={cd.limit} past={pastOf(cd.op, cd.limit)} mark={(a) => a.binding === q} legend={q === 0} />
        ))}
      </section>}
      {lines.some((l) => l.c.at.some((a) => a.runs?.w)) && <section className="sw-across-sec">
        <h3>{t("swAcParallel")}</h3>
        <p className="hint sw-across-big">{t("swAcParallelBig")}</p>
      </section>}
      {lines.some((l) => l.c.at.some((a) => a.runs?.scenario.length)) && <section className="sw-across-sec">
        <h3>{t("swAcParallel")}</h3>
        <p className="hint">{t("swAcParallelHint", { c: r.column, goal })}</p>
        <Parallel t={t} r={r} lines={lines} colour={colour} />
      </section>}
      <section className="sw-across-sec">
        <h3>{t("swAcGoalFig", { goal })}</h3>
        <LossChart t={t} r={r} lines={lines} />
      </section>
      <section className="sw-across-sec">
        <h3>{t("swAcMatrix")}</h3>
        <p className="hint">{unbroken(r, t("swAcMatrixHint"))}</p>
        <Matrix t={t} r={r} />
      </section>
      {r.conditions.length > 0 && <section className="sw-across-sec">
        <h3>{t("swAcMargins")}</h3>
        <p className="hint">{t("swAcMarginsHint")}</p>
        <Margins t={t} r={r} lines={lines} />
      </section>}
      <section className="sw-across-sec">
        <h3>{t("swAcSets")}</h3>
        <div className="sw-table-wrap"><table className="sw-table">
          <thead><tr><th>{t("swAcChosenForH")}</th>{r.top > 1 && <th>#</th>}{r.params.map((p) => <th key={p}>{p}</th>)}
            <th>{t("swAcHoldsInH")}</th><th>{t("swAcWorst", { goal })}</th><th>{t("swAcMaxLoss")}</th></tr></thead>
          <tbody>{r.chosen.map((c) => (
            <tr key={`${c.anchor}#${c.place}`}><td>{c.anchor === ROBUST ? t("swAcRobustName") : `${r.column} = ${fmt(c.anchor)}`}</td>{r.top > 1 && <td className="num">{c.place}</td>}
              {r.params.map((p) => <td key={p} className="num">{fmt(c.params[p])}</td>)}
              <td className="num">{c.holdsIn} / {r.values.length}</td><td className="num">{fmt(c.worstGoal)}</td><td className="num">{fmt(c.maxLoss)}</td></tr>
          ))}</tbody>
        </table></div>
      </section>
      <ValuesTable t={t} r={r} />
    </>
  );
}

function ValuesTable({ t, r }: { t: T; r: AcrossAnswer }) {
  const goal = goalNames(r), many = manyOf(r);
  return (
    <section className="sw-across-sec" data-part="values">
      <h3>{t("swAcValues")}</h3>
      {many && <p className="hint" data-goals={r.goals!.length}>{t("swAcAllGoals", { list: marked`\u2068${r.goals!.join(", ")}\u2069` })}</p>}
      <div className="sw-table-wrap"><table className="sw-table">
        <thead><tr><th>{r.column}</th><th>{t("swAcSetsN")}</th>{r.conditions.length > 0 && <th>{t("swAcHolding")}</th>}<th>{t("swAcBest", { goal })}</th><th>{t("swAcBestSet")}</th></tr></thead>
        <tbody>{r.perValue.map((pv) => (
          <tr key={String(pv.value)}><td>{fmt(pv.value)}</td><td className="num">{pv.sets}</td>{r.conditions.length > 0 && <td className="num">{pv.holding}</td>}
            <td className="num">{many ? <bdi dir="ltr">{goalNums(pv.goals)}</bdi> : fmt(pv.best)}</td><td className="mono">{pv.bestParams ? params(pv.bestParams) : "–"}</td></tr>
        ))}</tbody>
      </table></div>
    </section>
  );
}

/** The condition that limits a set at its option, with its margin (% of the limit; below 0 - past it). */
function limiting(r: AcrossAnswer, a: AcrossCell): string {
  const b = a.binding;
  if (b === null || b === undefined || !r.conditions[b]) return "–";
  const m = a.conditions?.[b]?.norm;
  return `${r.conditions[b].label} (${m === null || m === undefined ? "–" : pct(100 * m)})`;
}

/** TR21 (owner, 2026-12-07: "a parameter we hesitate to choose - the set of the other parameters best for one option and
 *  for another"): the best option said, what else changes with it, each option's best set scenario by scenario with its
 *  price, a row per option (and its next best sets) - or, where nothing holds, the closest set and what it breaks;
 *  then the goal at every option and each option alone. As the report's `options` part (app/sweep_transfer.py). */
function OptionsBody({ t, r }: { t: T; r: AcrossAnswer }) {
  const goal = r.goal.column;
  const opts = r.options ?? [];
  const best = opts.find((o) => o.value === r.bestOption && o.best !== null);
  const isBest = (o: AcrossOption) => o.value === r.bestOption, many = manyOf(r);
  if (r.apart) return <OptionsApart t={t} r={r} />;
  return (
    <>
      <section className="sw-across-sec" data-part="options">
        <h3>{t("swAcOptions")}</h3>
        <ul className="sw-across-summary">
          <li className={best ? "sw-across-best" : "sw-across-fail"}>{best ? t("swAcOptBest", { c: r.column, v: fmt(best.value), goal: many ? "" : goal, g: many ? goalNums(best.top[0]?.goals) : fmt(best.best) }).replace("( ", "(") : t("swAcOptNoBest")}</li>
          {(r.differs ?? []).length > 0 ? <li className="sw-across-differs">{t("swAcOptChanges")}{" "}
            {r.differs!.map((p) => <span key={p} className="mono"><b>{p}</b> ({opts.filter((o) => o.top.length).map((o) => `${fmt(o.value)}: ${fmt(o.top[0].params[p])}`).join(", ")}) </span>)}</li>
            : opts.filter((o) => o.top.length).length > 1 && <li>{t("swAcOptSame", { c: r.column })}</li>}
        </ul>
        {!many && <p className="hint">{unbroken(r, t(r.scenarios?.length ? "swAcOptionsHint" : "swAcOptionsHintFlat", { c: r.column, goal }))}</p>}
        {(r.goals?.length ?? 0) > 1 && <p className="hint" data-goals={r.goals!.length}>{t("swAcAllGoals", { list: marked`\u2068${r.goals!.join(", ")}\u2069` })}</p>}
        {(r.unused ?? []).map((c) => <p key={c} className="hint" data-left={c}>{t("swLeftOutEach", { c })}</p>)}
        {!many && <OptionsChart t={t} r={r} />}
        <div className="sw-table-wrap"><table className="sw-table sw-across-options">
          <thead><tr><th>{t("swAcOptOption")}</th>{r.top > 1 && <th>#</th>}<th>{t("swAcBest", { goal: goalNames(r) })}</th>{!many && <th>{t("swAcOptPrice")}</th>}
            <th>{t(r.conditions.length ? "swAcHolding" : "swAcSetsN")}</th><th>{t("swAcOptBestSet")}</th><th>{t("swAcOptLimiting")}</th></tr></thead>
          <tbody>{opts.flatMap((o) => (o.top.length ? o.top.map((s) => (
            <tr key={`${o.value}#${s.place}`} data-option={String(o.value)} className={isBest(o) && s.place === 1 ? "sw-across-best" : undefined}>
              <td>{s.place === 1 ? `${r.column} = ${fmt(o.value)}` : ""}</td>{r.top > 1 && <td className="num">{s.place}</td>}
              <td className="num">{many ? <>{s.place === 1 && isBest(o) && <span className="fr-star ok">★</span>}<bdi dir="ltr">{goalNums(s.goals)}</bdi></> : fmt(s.goal)}</td>
              {!many && <td className="num">{s.place === 1 && isBest(o) ? t("swAcOptBestCell") : o.elsewhere ? t("swElsewhere") : pct(s.pricePct)}</td>}
              <td className="num">{s.place === 1 ? (r.conditions.length ? heldText(t, o) : o.sets) : ""}</td>
              <td className="mono">{params(s.params)}{leftSaid(s.left) && <span className="hint"> · {t("swOptionsAt", { at: marked`\u2066${leftSaid(s.left)}\u2069` })}</span>}</td><td>{limiting(r, s)}</td></tr>))
            : [<tr key={String(o.value)} data-option={String(o.value)} className="sw-across-fail">
              <td>{`${r.column} = ${fmt(o.value)}`}</td>{r.top > 1 && <td />}<td>{o.open ? `? ${t("swAcOptNoneKnown")}` : `✗ ${t("swAcOptNone")}`}</td>{!many && <td>–</td>}
              <td className="num">{heldText(t, o)}</td>
              <td className="mono">{o.closest ? t("swAcOptClosest", { p: params(o.closest.params) }) : "–"}</td>
              <td>{o.closest ? limiting(r, o.closest) : "–"}</td></tr>]))}</tbody>
        </table></div>
      </section>
      {!many && <section className="sw-across-sec" data-part="level">
        <h3>{t("swAcLevel", { goal })}</h3>
        <p className="hint">{t("swAcOptLevelHint", { c: r.column, goal })}</p>
        <LevelChart t={t} r={r} lines={[]} />
      </section>}
      {!many && <ValuesTable t={t} r={r} />}
    </>
  );
}

/** The options where their bests may not be compared (the server's rule: options.set_beside) - as the design choices say it. */
function OptionsApart({ t, r }: { t: T; r: AcrossAnswer }) {
  const opts = r.options ?? [], ats = [...new Map(opts.flatMap((o) => o.each ?? []).map((e) => [setSaid(e.at), e.at])).keys()];
  const h = Object.keys(opts.find((o) => o.each?.length)?.each![0].at ?? {}).join(" + ");
  return (
    <section className="sw-across-sec" data-part="options" data-apart="1">
      <h3>{t("swAcOptions")}</h3>
      <p className="hint">{t("swOptionsTreeLeadAt", { h: marked`\u2068${h}\u2069` })}</p>
      {(r.goals?.length ?? 0) > 1 && <p className="hint" data-goals={r.goals!.length}>{t("swAcAllGoals", { list: marked`\u2068${r.goals!.join(", ")}\u2069` })}</p>}
      <div className="sw-table-wrap"><table className="sw-table sw-across-options">
        <thead><tr><th>{r.column}</th>{ats.map((a) => <th key={a}><bdi>{a}</bdi></th>)}</tr></thead>
        <tbody>{opts.map((o) => <tr key={String(o.value)} data-option={String(o.value)}><td><bdi dir="ltr">{fmt(o.value)}</bdi></td>{ats.map((a) => {
          const e = o.each?.find((x) => setSaid(x.at) === a);
          return <td key={a} data-star={e?.star ? 1 : undefined}>{!e ? "–" : <>
            {e.goal === null ? <span className="hint">{e.holding > 0 ? t("swOptionsNoValue", { g: r.goal.column }) : t("swOptionsNoneHolds")}</span> : <>{e.star && <span className="fr-star ok">★</span>}<b dir="ltr">{e.goals ? e.goals.map((g) => `${g.column} ${fmt(g.value)}`).join(" · ") : fmt(e.goal)}</b> <bdi className="mono">{setSaid(e.params ?? {})}</bdi></>}
            {r.conditions.length > 0 && <div className="hint">{t("rvByTableOf", { k: e.holding, n: e.sets, p: Math.round((100 * e.holding) / Math.max(1, e.sets)) })}</div>}</>}</td>;
        })}</tr>)}</tbody>
      </table></div>
    </section>
  );
}

/** TR21: each option's best set, scenario by scenario - a violin, every run a dot (a big table: height steps with
 *  their counts), its worst case as a dash, the price above; nothing holds - ✗ at the closest set's goal. */
function OptionsChart({ t, r }: { t: T; r: AcrossAnswer }) {
  const opts = r.options ?? [];
  const runsOf = (o: AcrossOption) => (o.bestRuns?.goal ?? []).filter((y): y is number => y !== null && Number.isFinite(y));
  const ys = opts.flatMap((o) => [...runsOf(o), o.best, o.closest?.goal ?? null]).filter((v): v is number => v !== null && v !== undefined && Number.isFinite(v));
  if (!ys.length) return null;
  const lo0 = Math.min(...ys), hi0 = Math.max(...ys), pad = (hi0 - lo0) * 0.1 || 1, lo = lo0 - pad, hi = hi0 + pad * 1.6;
  const n = opts.length, band = (VW - VP.l - VP.r) / n, HH = 260;
  const sx = (i: number) => VP.l + band * (i + 0.5);
  const sy = (v: number) => VP.t + (hi - v) / (hi - lo) * (HH - VP.t - VP.b);
  const ticks = niceTicks(lo, hi, 5);
  return (
    <figure className="sw-across-fig sw-across-options-fig">
      <svg ref={fitText} viewBox={`0 0 ${VW} ${HH}`} role="img" aria-label={t("swAcOptions")}>
        {ticks.map((v) => <g key={v}><line className="cp-grid" x1={VP.l} x2={VW - VP.r} y1={sy(v)} y2={sy(v)} />
          <text className="cp-tick" x={VP.l - 6} y={sy(v) + 3} textAnchor="end">{fmt(v)}</text></g>)}
        {opts.map((o, i) => {
          const runs = runsOf(o), colour = o.value === r.bestOption ? "var(--acr-3)" : "var(--acr-1)";
          const path = runs.length ? violinPath(runs, sx(i), band * 0.3, sy, o.bestRuns?.w) : null;
          const top = o.best !== null ? Math.max(o.best, ...runs) : o.closest?.goal ?? null;
          const words = o.best !== null ? (o.value === r.bestOption ? t("swAcOptBestCell") : o.pricePct === null ? "" : pct(o.pricePct)) : "✗";
          return <g key={String(o.value)} data-option={String(o.value)}>
            {path && <path d={path} style={{ fill: colour, fillOpacity: 0.28, stroke: colour }} />}
            {runs.length <= 400 && runs.map((y, k) => <circle key={k} className="sw-across-dot" cx={sx(i)} cy={sy(y)} r={2.2} style={{ fill: colour }} />)}
            {o.best !== null && <line className="sw-across-dash" x1={sx(i) - band * 0.3} x2={sx(i) + band * 0.3} y1={sy(o.best)} y2={sy(o.best)} />}
            {o.best === null && o.closest?.goal !== null && o.closest?.goal !== undefined && <text className="sw-across-x" x={sx(i)} y={sy(o.closest.goal) + 5} textAnchor="middle">✗
              <title>{`${r.column} = ${fmt(o.value)}: ${t("swAcOptNone")} - ${limiting(r, o.closest)}`}</title></text>}
            {top !== null && <text className={`cp-tick sw-across-price${o.best === null ? " sw-across-fail" : ""}`} x={sx(i)} y={sy(top) - 8} textAnchor="middle">{words}</text>}
            <text className="cp-tick" x={sx(i)} y={HH - VP.b + 16} textAnchor="middle">{fmt(o.value)}</text>
            <title>{`${r.column} = ${fmt(o.value)}: ${r.goal.column} ${fmt(o.best)}${o.top[0] ? ` · ${params(o.top[0].params)}` : ""}`}</title>
          </g>;
        })}
        <text className="cp-axis-name" x={(VW + VP.l) / 2} y={HH - 3} textAnchor="middle">{r.column}</text>
      </svg>
    </figure>
  );
}

const W = 640, H = 260, PAD = { l: 52, r: 16, t: 12, b: 34 };

/** TR10 (owner, 2026-12-06: "a chart of what the optimized output gets in every option"): the goal itself at each
 *  value - the band of every set that holds there (worst to best), each value's best (dashed), each chosen set on it
 *  (the values that chose the same set share one line). */
function LevelChart({ t, r, lines }: { t: T; r: AcrossAnswer; lines: ReturnType<typeof drawn> }) {
  const n = r.values.length;
  const groups = new Map<string, { l: (typeof lines)[number]; n: number }>();
  for (const l of lines) {
    const k = JSON.stringify(Object.entries(l.c.params).sort());
    const g = groups.get(k);
    if (g) g.n += 1; else groups.set(k, { l, n: 0 });
  }
  const ys = [...r.perValue.flatMap((pv) => pv.goalRange ?? []), ...r.perValue.map((pv) => pv.best),
    ...lines.flatMap((l) => l.c.at.map((a) => (a.ran ? a.goal : null)))].filter((v): v is number => v !== null && v !== undefined && Number.isFinite(v));
  if (!ys.length) return null;
  const lo0 = Math.min(...ys), hi0 = Math.max(...ys), pad = (hi0 - lo0) * 0.08 || 1, lo = lo0 - pad, hi = hi0 + pad;
  const band = (W - PAD.l - PAD.r) / n;
  const sx = (i: number) => PAD.l + band * (i + 0.5);
  const sy = (v: number) => PAD.t + (hi - v) / (hi - lo) * (H - PAD.t - PAD.b);
  const ticks = niceTicks(lo, hi, 5);
  const slant = n > 8 || r.values.some((v) => String(v).length > 10);
  const HH = H + (slant ? 30 : 0);
  return (
    <figure className="sw-across-fig" data-level={n}>
      <div className="sw-across-legend">
        <span><i className="sw-across-key box sw-across-band" />{t("swAcLevelBand")}</span>
        <span><i className="sw-across-key dashed" />{t("swAcBestEach")}</span>
        {[...groups.values()].map(({ l, n: more }) => <span key={l.name}><i className="sw-across-key" style={{ background: l.colour }} />
          {more ? t("swAcLevelSame", { name: l.name, n: more }) : l.name}</span>)}
        {lines.length > 0 && <span className="sw-across-fail">✗ {t("swAcFails")}</span>}
      </div>
      <svg ref={fitText} viewBox={`0 0 ${W} ${HH}`} role="img" aria-label={t("swAcLevel", { goal: r.goal.column })}>
        {ticks.map((v) => <g key={v}><line className="cp-grid" x1={PAD.l} x2={W - PAD.r} y1={sy(v)} y2={sy(v)} />
          <text className="cp-tick" x={PAD.l - 6} y={sy(v) + 3} textAnchor="end">{fmt(v)}</text></g>)}
        {r.values.map((v, i) => slant
          ? <text key={String(v)} className="cp-tick" transform={`translate(${sx(i)},${H - PAD.b + 10}) rotate(-40)`} textAnchor="end">{fmt(v)}</text>
          : <text key={String(v)} className="cp-tick" x={sx(i)} y={H - PAD.b + 16} textAnchor="middle">{fmt(v)}</text>)}
        <text className="cp-axis-name" x={(W + PAD.l) / 2} y={HH - 3} textAnchor="middle">{r.column}</text>
        {r.perValue.map((pv, i) => pv.goalRange ? <rect key={i} className="sw-across-band" x={sx(i) - band * 0.32} width={band * 0.64}
          y={sy(pv.goalRange[1])} height={Math.max(1, sy(pv.goalRange[0]) - sy(pv.goalRange[1]))}>
          <title>{`${r.column} = ${fmt(pv.value)}: ${t("swAcLevelBand")} ${fmt(pv.goalRange[0])} – ${fmt(pv.goalRange[1])} (${pv.holding})`}</title></rect> : null)}
        {r.perValue.map((pv, i) => (pv.best === null ? null : <line key={`b${i}`} className="sw-across-zero sw-across-ref" x1={sx(i) - band * 0.36} x2={sx(i) + band * 0.36} y1={sy(pv.best)} y2={sy(pv.best)} />))}
        {[...groups.values()].map(({ l }) => {
          const pts = l.c.at.map((a, i) => ({ a, i })).filter(({ a }) => a.ran && a.goal !== null && a.goal !== undefined);
          return <g key={l.name} data-anchor={String(l.c.anchor)}>
            <path className="sw-across-line" style={{ stroke: l.colour }} d={pts.map(({ a, i }, k) => `${k ? "L" : "M"}${sx(i)} ${sy(a.goal!)}`).join(" ")} />
            {pts.map(({ a, i }) => a.holds
              ? <circle key={i} className="sw-across-pt" cx={sx(i)} cy={sy(a.goal!)} r={4} style={{ fill: l.colour }}><title>{`${l.name} · ${r.column} = ${fmt(a.value)}: ${r.goal.column} = ${fmt(a.goal)}`}</title></circle>
              : <text key={i} className="sw-across-x" x={sx(i)} y={sy(a.goal!) + 5} textAnchor="middle">✗<title>{`${l.name} · ${r.column} = ${fmt(a.value)}: ${r.goal.column} = ${fmt(a.goal)} - ${t("swAcFails")} (${condOf(r, a)})`}</title></text>)}
          </g>;
        })}
      </svg>
    </figure>
  );
}

/** The goal across the values: each chosen set's % worse than that value's best (0: the dashed line); ✗ where it fails. */
function LossChart({ t, r, lines }: { t: T; r: AcrossAnswer; lines: ReturnType<typeof drawn> }) {
  const n = r.values.length, HL = H + (slantOf(r) ? SLANT : 0);
  const ys = lines.flatMap((l) => l.c.at.map((a) => a.lossPct).filter((v): v is number => v !== null && v !== undefined));
  const lo = Math.min(0, ...ys), hi = Math.max(0, ...ys), pad = (hi - lo) * 0.12 || 1;
  const sx = (i: number) => PAD.l + (n === 1 ? 0.5 : i / (n - 1)) * (W - PAD.l - PAD.r);
  const sy = (v: number) => PAD.t + (hi + pad - v) / (hi - lo + 2 * pad) * (H - PAD.t - PAD.b);
  const ticks = niceTicks(lo - pad, hi + pad, 5);
  return (
    <figure className="sw-across-fig" data-loss="1">
      <div className="sw-across-legend">
        <span><i className="sw-across-key dashed" />{t("swAcBestEach")}</span>
        {lines.map((l) => <span key={l.name}><i className="sw-across-key" style={{ background: l.colour }} />{l.name}</span>)}
        <span className="sw-across-fail">✗ {t("swAcFails")}</span>
      </div>
      <svg ref={fitText} viewBox={`0 0 ${W} ${HL}`} role="img" aria-label={t("swAcGoalFig", { goal: r.goal.column })}>
        {ticks.map((v) => <g key={v}><line className="cp-grid" x1={PAD.l} x2={W - PAD.r} y1={sy(v)} y2={sy(v)} />
          <text className="cp-tick" x={PAD.l - 6} y={sy(v) + 3} textAnchor="end">{v.toFixed(Math.abs(hi - lo) < 5 ? 1 : 0)} %</text></g>)}
        <XLabels r={r} x={sx} y={H - PAD.b + 16} />
        <text className="cp-axis-name" x={(W + PAD.l) / 2} y={HL - 3} textAnchor="middle">{r.column}</text>
        <line className="sw-across-zero" x1={PAD.l} x2={W - PAD.r} y1={sy(0)} y2={sy(0)} />
        {lines.map((l) => {
          const pts = l.c.at.map((a, i) => ({ a, i })).filter(({ a }) => a.ran && a.lossPct !== null && a.lossPct !== undefined);
          return <g key={l.name}>
            <path className="sw-across-line" style={{ stroke: l.colour }} d={pts.map(({ a, i }, k) => `${k ? "L" : "M"}${sx(i)} ${sy(a.lossPct!)}`).join(" ")} />
            {pts.map(({ a, i }) => a.holds
              ? <circle key={i} className="sw-across-pt" cx={sx(i)} cy={sy(a.lossPct!)} r={5} style={{ fill: l.colour }}><title>{`${l.name} · ${r.column} = ${fmt(a.value)}: ${fmt(a.goal)} (${pct(a.lossPct)})`}</title></circle>
              : <text key={i} className="sw-across-x" x={sx(i)} y={sy(a.lossPct!) + 5} textAnchor="middle">✗<title>{`${l.name} · ${r.column} = ${fmt(a.value)}: ${t("swAcFails")} - ${condOf(r, a)}`}</title></text>)}
          </g>;
        })}
      </svg>
    </figure>
  );
}

/** A run past a condition's limit (the comparison it fails). */
function pastOf(op: string | null | undefined, lim: number | null): ((y: number) => boolean) | undefined {
  if (lim === null || lim === undefined) return undefined;
  if (op === "<=") return (y) => y > lim;
  if (op === "<") return (y) => y >= lim;
  if (op === ">=") return (y) => y < lim;
  if (op === ">") return (y) => y <= lim;
  return undefined;
}

/** The violin's outline: a Gaussian kernel density (Silverman's bandwidth) between the least and the most run - as
 *  the report draws it (matplotlib's violinplot); half its width at the densest. */
function violinPath(ys: number[], cx: number, half: number, sy: (v: number) => number, w?: number[]): string | null {
  const lo = Math.min(...ys), hi = Math.max(...ys);
  if (new Set(ys).size < 3 || hi <= lo) return null;
  // a big table's runs come as height steps with their counts (w): the same density, each run counted once
  const wt = (i: number) => (w ? w[i] ?? 1 : 1);
  const n = ys.reduce((a, _, i) => a + wt(i), 0), mean = ys.reduce((a, y, i) => a + y * wt(i), 0) / n;
  const sd = Math.sqrt(ys.reduce((a, y, i) => a + wt(i) * (y - mean) ** 2, 0) / Math.max(1, n - 1)) || (hi - lo) / 4;
  const bw = 1.06 * sd * n ** -0.2;
  const K = 40, at = Array.from({ length: K + 1 }, (_, i) => lo + (hi - lo) * i / K);
  const d = at.map((x) => ys.reduce((a, y, i) => a + wt(i) * Math.exp(-0.5 * ((x - y) / bw) ** 2), 0));
  const top = Math.max(...d);
  const right = at.map((x, i) => `${cx + half * d[i] / top} ${sy(x)}`);
  const left = at.map((x, i) => `${cx - half * d[i] / top} ${sy(x)}`).reverse();
  return `M${right.join(" L")} L${left.join(" L")} Z`;
}

const VW = 640, VP = { l: 52, r: 12, t: 16, b: 34 };

/** TR2 (owner, 2026-12-04): x - the column's values; at each, one violin per chosen set (colour: the value it was
 *  chosen for) of what its runs gave there, scenario by scenario, every run a dot (none is left out). The goal: the
 *  dash is the worst case of that value's own best; a condition: the dashed line is its limit, runs past it in red. */
function Violins({ t, r, lines, name, caption, runs, weights, fails, refs, refName, limit, past, mark, small, legend = true }: {
  t: T; r: AcrossAnswer; lines: ReturnType<typeof drawn>; name: string; caption?: string; runs: (a: AcrossCell) => (number | null)[];
  weights?: (a: AcrossCell) => number[] | undefined;
  fails: (a: AcrossCell) => boolean; refs?: (number | null)[]; refName?: string; limit?: number | null;
  past?: (y: number) => boolean; mark?: (a: AcrossCell) => boolean; small?: boolean; legend?: boolean;
}) {
  const slant = slantOf(r);
  const VH = (small ? 190 : 280) + (slant ? SLANT : 0);
  const VB = VP.b + (slant ? SLANT : 0);                     // the bottom margin (the slanted values)
  const n = r.values.length, k = Math.max(1, lines.length);
  const band = (VW - VP.l - VP.r) / n, slot = (band * 0.84) / k, half = Math.min(slot * 0.46, 34);
  const all = lines.flatMap((l) => l.c.at.flatMap((a) => (a.ran ? runs(a) : []))).filter((v): v is number => v !== null);
  const extra = [...(refs ?? []), limit].filter((v): v is number => v !== null && v !== undefined);
  const lo0 = Math.min(...all, ...extra), hi0 = Math.max(...all, ...extra);
  const pad = (hi0 - lo0) * 0.1 || 1, lo = lo0 - pad, hi = hi0 + pad * 1.6;
  const sy = (v: number) => VP.t + (hi - v) / (hi - lo) * (VH - VP.t - VB);
  const crowded = n * k > 12 || half < 9;                   // no room for words over a violin: its mark alone
  const cx = (j: number, q: number) => VP.l + band * j + band * 0.08 + slot * (q + 0.5);
  const ticks = niceTicks(lo, hi, small ? 4 : 5);
  if (!all.length) return null;
  return (
    <figure className={`sw-across-fig${small ? " sm" : ""}`} data-violins={name}>
      {caption && <figcaption>{caption}</figcaption>}
      {legend && <div className="sw-across-legend">
        {lines.map((l) => <span key={l.name}><i className="sw-across-key box" style={{ background: l.colour }} />{l.name}</span>)}
        {refName && <span><i className="sw-across-key dashed" />{refName}</span>}
        {limit !== undefined && <span><i className="sw-across-key dashed limit" />{t("swAcLimit")}</span>}
        {past && <span className="sw-across-fail">● {t("swAcBeyond")}</span>}
        {!past && <span className="sw-across-fail">✗ {t("swAcFails")}</span>}
      </div>}
      <svg ref={fitText} viewBox={`0 0 ${VW} ${VH}`} role="img" aria-label={caption ?? name}>
        {ticks.map((v) => <g key={v}><line className="cp-grid" x1={VP.l} x2={VW - VP.r} y1={sy(v)} y2={sy(v)} />
          <text className="cp-tick" x={VP.l - 6} y={sy(v) + 3} textAnchor="end">{fmt(v)}</text></g>)}
        <XLabels r={r} x={(j) => VP.l + band * (j + 0.5)} y={VH - VB + 16} />
        <text className="cp-axis-name" x={(VW + VP.l) / 2} y={VH - 3} textAnchor="middle">{r.column}</text>
        {limit !== null && limit !== undefined && <line className="sw-across-limit" x1={VP.l} x2={VW - VP.r} y1={sy(limit)} y2={sy(limit)} />}
        {refs?.map((b, j) => (b === null ? null : <line key={j} className="sw-across-zero sw-across-ref" x1={VP.l + band * j + band * 0.04} x2={VP.l + band * (j + 0.96)} y1={sy(b)} y2={sy(b)} />))}
        {lines.map((l, q) => l.c.at.map((a, j) => {
          if (!a.ran) return null;
          const all_ = runs(a), w0 = weights?.(a);
          const ys = all_.filter((v): v is number => v !== null);
          const w = w0 && all_.flatMap((v, i) => (v === null ? [] : [w0[i] ?? 1]));
          if (!ys.length) return null;
          const x = cx(j, q), bad = fails(a), path = violinPath(ys, x, half, sy, w);
          const order = ys.map((y, i) => ({ y, i })).sort((u, v) => u.y - v.y).map((o) => o.i);
          const rank: number[] = []; order.forEach((i, p) => { rank[i] = p; });
          const total = w ? w.reduce((s_, k) => s_ + k, 0) : ys.length;
          const nPast = past ? ys.reduce((s_, y, i) => s_ + (past(y) ? (w ? w[i] : 1) : 0), 0) : 0;
          const label = `${nPast && !crowded ? `${nPast}/${total}` : ""}${mark?.(a) ? " ▲" : ""}${!past && bad ? "✗" : ""}`.trim();
          const sc = a.runs?.scenario ?? [];
          return <g key={`${q}-${j}`} className={`sw-across-violin${bad ? " fails" : ""}`} data-holds={a.holds ? "1" : "0"}>
            {path ? <path d={path} style={{ fill: l.colour, stroke: bad ? "var(--danger)" : l.colour }} />
              : <line x1={x} x2={x} y1={sy(Math.min(...ys))} y2={sy(Math.max(...ys))} style={{ stroke: l.colour }} />}
            {ys.map((y, i) => {
              const off = ys.length > 1 ? (rank[i] / (ys.length - 1) - 0.5) * half * 0.7 : 0;   // spread by rank: no two dots hide
              const p = past?.(y) ?? false;
              return <circle key={i} className={`sw-across-run${p ? " past" : ""}`} cx={x + off} cy={sy(y)} r={3} style={p ? undefined : { fill: l.colour }}>
                <title>{`${l.name} · ${r.column} = ${fmt(a.value)}${sc[i] ? ` · ${sc[i]}` : ""}: ${name} = ${fmt(y)}${w && w[i] > 1 ? ` (${t("swAcRunsHere", { n: w[i] })})` : ""}`}</title></circle>;
            })}
            {label && <text className={`sw-across-vlabel${nPast || bad ? " bad" : ""}`} x={x} y={sy(Math.max(...ys)) - 5} textAnchor="middle">{label}</text>}
          </g>;
        }))}
      </svg>
    </figure>
  );
}

/** The parallel plot's axes: the parameters (TR6), the column studied, the scenarios, the conditions' columns, the
 *  goal (as the report). */
function parallelAxes(r: AcrossAnswer): string[] {
  const out: string[] = [];
  for (const c of [...r.params, r.column, ...(r.scenarios ?? []), ...r.conditions.map((x) => x.column), r.goal.column]) if (c && !out.includes(c)) out.push(c);
  return out;
}

type PRow = { v: Record<string, string | number | null>; colour: number | null; label: string };

/** Each drawn set's runs at every value, a row per run with its colour value (app/sweep_transfer.py parallel_runs). */
function parallelRows(r: AcrossAnswer, lines: ReturnType<typeof drawn>, axes: string[], colour: string): PRow[][] {
  const conds = new Map(r.conditions.map((x, q) => [x.column, q] as const));
  return lines.map((l) => l.c.at.flatMap((a) => {
    if (!a.ran || !a.runs) return [];
    const ru = a.runs;
    return ru.scenario.map((sc, k) => {
      const v: Record<string, string | number | null> = {};
      for (const ax of axes) {
        const q = conds.get(ax);
        v[ax] = ax in l.c.params ? l.c.params[ax] : ax === r.column ? a.value : ax === r.goal.column ? ru.goal[k] : q !== undefined ? ru.conditions[q][k] : ru.values?.[ax]?.[k] ?? null;
      }
      const cv = colour === "#rank" ? a.rank ?? null : colour === r.column ? a.value : (v[colour] ?? ru.values?.[colour]?.[k] ?? null);
      return { v, colour: typeof cv === "number" ? cv : null, label: `${r.column} = ${fmt(a.value)} · ${sc}` };
    });
  }));
}

const PW = 700, PH = 196, PP = { l: 30, r: 50, t: 34, b: 8 };
type PScale = { num: true; lo: number; hi: number } | { num: false; cats: string[] };

/** TR3: one parallel plot per chosen set - every run of it at every value, a line through the same axes on the same
 *  scales; colour - the rank of the set at that value or a column (one scale for every plot); the conditions' limits
 *  marked, past them shaded. */
function Parallel({ t, r, lines, colour }: { t: T; r: AcrossAnswer; lines: ReturnType<typeof drawn>; colour?: string }) {
  const axes = parallelAxes(r);
  const key = colour || r.goal.column;
  const rows = parallelRows(r, lines, axes, key);
  const every = rows.flat();
  const scale = new Map<string, PScale>();
  for (const ax of axes) {
    const vs = every.map((x) => x.v[ax]).filter((v): v is string | number => v !== null && v !== undefined);
    if (vs.length && vs.every((v) => typeof v === "number")) {
      const lim = r.conditions.find((x) => x.column === ax)?.limit;
      const ns = [...(vs as number[]), ...(lim !== null && lim !== undefined ? [lim] : [])];
      const lo = Math.min(...ns), hi = Math.max(...ns);
      scale.set(ax, { num: true, lo, hi: hi > lo ? hi : lo + 1 });
    } else {
      scale.set(ax, { num: false, cats: ax === r.column ? r.values.map(String) : [...new Set(vs.map(String))] });
    }
  }
  const pos = (ax: string, v: string | number | null | undefined): number | null => {
    if (v === null || v === undefined) return null;
    const sc = scale.get(ax);
    if (!sc) return null;
    if (sc.num) return typeof v === "number" ? (v - sc.lo) / (sc.hi - sc.lo) : null;
    const i = sc.cats.indexOf(String(v));
    return i < 0 ? null : i / Math.max(1, sc.cats.length - 1);
  };
  const cs = every.map((x) => x.colour).filter((v): v is number => v !== null);
  const clo = cs.length ? Math.min(...cs) : 0, chi = cs.length ? Math.max(...cs) : 1;
  const rank = key === "#rank";
  const tc = (c: number) => { const u = chi > clo ? (c - clo) / (chi - clo) : 0.5; return rank ? 1 - u : u; };
  const sx = (i: number) => PP.l + (axes.length === 1 ? 0.5 : i / (axes.length - 1)) * (PW - PP.l - PP.r);
  const sy = (u: number) => PP.t + (1 - u) * (PH - PP.t - PP.b);
  // each axis's names at their places: a number axis its ends, a text axis at most ~8 of its values, evenly (owner,
  // 2026-12-07: 26 combinations on one axis were one blot)
  const ends = (ax: string): [string, number][] => {
    const sc = scale.get(ax);
    if (!sc) return [];
    if (sc.num) return [[fmt(sc.lo), 0], [fmt(sc.hi), 1]];
    const m = sc.cats.length, step = Math.max(1, Math.ceil(m / 8));
    const at = [...new Set([...Array.from({ length: Math.ceil(m / step) }, (_, q) => q * step), m - 1])];
    if (at.length > 1 && at[at.length - 1] - at[at.length - 2] < step) at.splice(at.length - 2, 1);
    return at.map((q) => [sc.cats[q], m === 1 ? 0.5 : q / (m - 1)]);
  };
  return (
    <div className="sw-across-parallel" data-colour={key}>
      <div className="sw-across-legend">
        <span>{rank ? t("swAcColourRank") : key}</span>
        <ColourRamp lo={<b>{rank ? fmt(chi) : fmt(clo)}</b>} hi={<b>{rank ? fmt(clo) : fmt(chi)}</b>} background={rampCss} />
        <span><i className="sw-across-key dashed limit" />{t("swAcLimit")}</span>
      </div>
      {lines.map((l, k) => (
        <figure key={l.name} className="sw-across-fig sm" data-parallel={String(l.c.anchor)}>
          <figcaption><i className="sw-across-key box" style={{ background: l.colour }} />{l.name} <span className="mono">({params(l.c.params)})</span></figcaption>
          <svg ref={fitText} viewBox={`0 0 ${PW} ${PH}`} role="img" aria-label={`${t("swAcParallel")} - ${l.name}`}>
            {axes.map((ax, i) => {
              const cd = r.conditions.find((x) => x.column === ax);
              const y = cd && cd.limit !== null ? pos(ax, cd.limit) : null;
              const up = cd?.op === "<=" || cd?.op === "<";
              return <g key={ax}>
                <line className="cp-grid" x1={sx(i)} x2={sx(i)} y1={sy(0)} y2={sy(1)} />
                <text className="cp-axis-name" x={sx(i)} y={axes.length > 7 && i % 2 ? 23 : 11} textAnchor={i === 0 ? "start" : i === axes.length - 1 ? "end" : "middle"}>{ax}</text>
                {y !== null && <rect className="sw-across-pastband" x={sx(i) - 5} width={10} y={up ? sy(1) : sy(y)} height={Math.max(0, up ? sy(y) - sy(1) : sy(0) - sy(y))} />}
              </g>;
            })}
            {[...rows[k]].sort((a, b) => (a.colour === null ? -1 : b.colour === null ? 1 : tc(a.colour) - tc(b.colour))).map((row, j) => {
              const pts: [number, number][] = [];
              axes.forEach((ax, i) => { const u = pos(ax, row.v[ax]); if (u !== null) pts.push([sx(i), u]); });
              return <path key={j} className={`sw-across-pline${row.colour === null ? " none" : ""}`} d={pts.map(([x, u], q) => `${q ? "L" : "M"}${x} ${sy(u)}`).join(" ")}
                style={row.colour === null ? undefined : { stroke: ramp(tc(row.colour)) }}><title>{`${row.label}${row.colour !== null ? ` · ${rank ? t("swAcColourRank") : key} = ${fmt(row.colour)}` : ""}`}</title></path>;
            })}
            {axes.map((ax, i) => {                         // over the lines: each axis's values and its limit's mark
              const cd = r.conditions.find((x) => x.column === ax);
              const y = cd && cd.limit !== null ? pos(ax, cd.limit) : null;
              return <g key={`e-${ax}`}>
                {y !== null && <line className="sw-across-limitmark" x1={sx(i) - 10} x2={sx(i)} y1={sy(y)} y2={sy(y)} />}
                {ends(ax).map(([txt, u], j) => <text key={j} className="cp-tick sw-across-end" x={sx(i) + 4} y={sy(u) + 3}>{txt}</text>)}
              </g>;
            })}
          </svg>
        </figure>
      ))}
    </div>
  );
}

/** TR3: the report's words - the study's own over the defaults (by language), empty = the default. */
function Words({ t, lang, texts, onChange }: { t: T; lang: string; texts: Record<string, string>; onChange: (own: Record<string, string>) => void }) {
  const [base, setBase] = useState<Record<string, string> | null>(null);
  const [open, setOpen] = useState(false);
  useEffect(() => {
    if (!open) return;
    let live = true;
    sweepApi.acrossTexts(lang).then((b) => live && setBase(b)).catch(() => live && setBase({}));
    return () => { live = false; };
  }, [open, lang]);
  const own = Object.keys(texts).filter((k) => texts[k]?.trim()).length;
  const put = (k: string, v: string) => { if ((texts[k] ?? "") !== v) onChange({ ...texts, [k]: v }); };
  return (
    <details className="sw-across-words" onToggle={(e) => setOpen((e.target as HTMLDetailsElement).open)}>
      <summary>{t("swAcWords")}{own ? ` (${own})` : ""}</summary>
      <p className="hint">{t("swAcWordsHint", { lang })}</p>
      {own > 0 && <button className="btn outline sm" onClick={() => onChange({})}>{t("swAcWordsReset")}</button>}
      {base && <div className="sw-across-words-grid" key={JSON.stringify(texts)}>
        {Object.entries(base).map(([k, d]) => (
          <label key={k} className="sw-across-word" data-key={k}>
            <span>{d}</span>
            {d.length > 70
              ? <textarea rows={2} defaultValue={texts[k] ?? ""} placeholder={t("swAcWordsYours")} aria-label={d} onBlur={(e) => put(k, e.target.value)} />
              : <input defaultValue={texts[k] ?? ""} placeholder={t("swAcWordsYours")} aria-label={d} onBlur={(e) => put(k, e.target.value)} />}
          </label>
        ))}
      </div>}
    </details>
  );
}


function niceTicks(lo: number, hi: number, k: number): number[] {
  const step0 = (hi - lo) / k, mag = 10 ** Math.floor(Math.log10(step0 || 1));
  const step = [1, 2, 5, 10].map((m) => m * mag).find((s) => s >= step0) ?? mag * 10;
  const out: number[] = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(Math.round(v / step) * step);
  return out;
}

/** The loss table: the chosen sets (rows) at each value (columns); shade - the loss %, a failing cell in red. */
function Matrix({ t, r }: { t: T; r: AcrossAnswer }) {
  const top = Math.max(1e-9, ...r.chosen.flatMap((c) => c.at.map((a) => (a.ran && a.holds ? Math.max(0, a.lossPct ?? 0) : 0))));
  return (
    <div className="sw-table-wrap"><table className="sw-table sw-across-matrix">
      <thead><tr><th>{t("swAcChosenForH")}</th>{r.values.map((v) => <th key={String(v)}>{t("swAcAt", { v: `${r.column} = ${fmt(v)}` })}</th>)}</tr></thead>
      <tbody>{r.chosen.map((c) => (
        <tr key={`${c.anchor}#${c.place}`}>
          <th>{c.anchor === ROBUST ? t("swAcRobustName") : `${r.column} = ${fmt(c.anchor)}`}{r.top > 1 ? ` #${c.place}` : ""}</th>
          {c.at.map((a) => {
            if (!a.ran) return <td key={String(a.value)} className="sw-across-cell">{notRunSaid(t, a)}</td>;
            if (!a.holds) return <td key={String(a.value)} className="sw-across-cell fails" data-holds="0">✗ {fmt(a.goal)}<small>{condOf(r, a)}</small></td>;
            const share = Math.max(0, a.lossPct ?? 0) / top;
            return <td key={String(a.value)} className="sw-across-cell" data-holds="1" style={{ background: `color-mix(in srgb, var(--info) ${Math.round(share * 45)}%, transparent)` }}>
              {fmt(a.goal)}<small>{pct(a.lossPct)}</small></td>;
          })}
        </tr>
      ))}</tbody>
    </table></div>
  );
}

const MW = 640, MH = 150, MP = { l: 52, r: 12, t: 8, b: 22 };

/** One small chart per chosen set: each condition's margin (% of its limit) at each value; the limiting one outlined,
 *  a failing one hatched below 0. One scale for all of them, so they compare. */
function Margins({ t, r, lines }: { t: T; r: AcrossAnswer; lines: ReturnType<typeof drawn> }) {
  const k = r.conditions.length, n = r.values.length;
  const all = lines.flatMap((l) => l.c.at.flatMap((a) => (a.conditions ?? []).map((x) => (x.norm ?? 0) * 100)));
  const lo = Math.min(0, ...all), hi = Math.max(0, ...all), span = hi - lo || 1;
  const sy = (v: number) => MP.t + (hi + span * 0.08 - v) / (span * 1.16) * (MH - MP.t - MP.b);
  const band = (MW - MP.l - MP.r) / n, w = (band * 0.8) / k;
  const ticks = niceTicks(lo, hi, 3);
  const MHs = MH + (slantOf(r) ? SLANT : 0);
  const cond = (q: number) => `var(--acc-cond-${(q % 6) + 1})`;     // the conditions' own colours, never a set's
  return (
    <div className="sw-across-margins">
      <div className="sw-across-legend">{r.conditions.map((c, q) => <span key={c.label}><i className="sw-across-key" style={{ background: cond(q) }} />{c.label}</span>)}</div>
      <svg width="0" height="0" aria-hidden="true"><defs><pattern id="sw-across-hatch" patternUnits="userSpaceOnUse" width="6" height="6" patternTransform="rotate(45)">
        <line x1="0" y1="0" x2="0" y2="6" className="sw-across-hatch" /></pattern></defs></svg>
      {lines.map((l) => (
        <figure key={l.name} className="sw-across-fig sm">
          <figcaption><i className="sw-across-key" style={{ background: l.colour }} />{l.name} <span className="mono">({params(l.c.params)})</span></figcaption>
          <svg ref={fitText} viewBox={`0 0 ${MW} ${MHs}`} role="img" aria-label={`${t("swAcMargins")} - ${l.name}`}>
            <XLabels r={r} x={(j) => MP.l + band * (j + 0.5)} y={MH - 6 + (slantOf(r) ? 10 : 0)} label={(v) => `${r.column} = ${fmt(v)}`} />
            {ticks.map((v) => <g key={v}><line className="cp-grid" x1={MP.l} x2={MW - MP.r} y1={sy(v)} y2={sy(v)} />
              <text className="cp-tick" x={MP.l - 6} y={sy(v) + 3} textAnchor="end">{v.toFixed(0)} %</text></g>)}
            {l.c.at.map((a, j) => (
              <g key={j}>
                {(a.conditions ?? []).map((x, q) => {
                  if (x.norm === null) return null;
                  const v = x.norm * 100, x0 = MP.l + band * j + band * 0.1 + w * q;
                  const y = Math.min(sy(v), sy(0)), h = Math.max(1, Math.abs(sy(v) - sy(0)));
                  return <g key={q}>
                    <rect className={`sw-across-col${a.binding === q ? " binding" : ""}`} x={x0 + 1} width={w - 2} y={y} height={h} style={{ fill: cond(q) }} />
                    {!x.ok && <rect x={x0 + 1} width={w - 2} y={y} height={h} fill="url(#sw-across-hatch)" />}
                    <rect x={x0} width={w} y={MP.t} height={MH - MP.t - MP.b} fill="transparent">
                      <title>{`${r.conditions[q].label} · ${r.column} = ${fmt(a.value)}: ${t("swAcMarginTip", { m: v.toFixed(1), w: fmt(x.worst) })}${a.binding === q ? ` - ${t("swAcLimiting")}` : ""}`}</title></rect>
                  </g>;
                })}
              </g>
            ))}
            <line className="sw-across-zero solid" x1={MP.l} x2={MW - MP.r} y1={sy(0)} y2={sy(0)} />
          </svg>
        </figure>
      ))}
    </div>
  );
}
