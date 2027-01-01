import { useEffect, useMemo, useState, useRef } from "react";
import { momentText } from "../moment";
import type { RunOverview } from "../api";
import { actions, activeTab, rangeKey, fileLabel, useApp, type Condition, type CondResult, type MenuItem } from "../store";
import { fmtNum, useT, type TKey } from "../i18n";
import { Icon } from "../icons";
import { openMenu } from "./Overlays";
import ExprInput, { type SigOption } from "./ExprInput";
import WhatChanged from "./WhatChanged";
import WhyHere from "./WhyHere";
import { wantsCases, wantsMatrix } from "../fewer";
import WhereParted from "./WhereParted";
import { askReady, openWhatChanged, record, restoreView } from "../investigation";
import { openWhereTheyParted } from "../compareRuns";
import CaseList from "./CaseList";
import { openCase } from "../cases";
import { combineConditions, condSignals, deleteCondition, evaluateOne, intervalsByRun, overlayInNewTab, saveCondition, stepOccurrence, updateCondition, usedBy } from "../conditions";
import { api } from "../api";
import { myConditionsMenu, saveToMine } from "../myConditions";
import { copyText } from "../errorReport";
import PanelFrame from "../shell/PanelFrame";

/** NC-4: with no stretch between two cursors, the finding on the screen: the automatic flag of the recording the active
 *  plot shows, inside what it shows - the largest first. A moment is given a little room on each side. */
function useFindingInView(ask: boolean): { a: number; b: number } | null {
  const tab = useApp((s) => activeTab(s.ws));
  const ranges = useApp((s) => s.ranges);
  const plot = tab.plots[tab.active] ?? tab.plots[0];
  const rid = plot?.signals.map((s) => s.sig).find((x) => !x.startsWith("derived/"))?.split("/")[0];
  const [got, setOv] = useState<{ rid: string; ov: RunOverview } | null>(null);
  const ov = got && got.rid === rid ? got.ov : null;
  useEffect(() => {
    if (!ask || !rid) return;
    let gone = false;
    api.overview(rid, []).then((r) => { if (!gone) setOv({ rid, ov: r }); }).catch(() => { /* no offer */ });
    return () => { gone = true; };
  }, [ask, rid]);
  if (!ask || !ov || !plot) return null;
  const [lo, hi] = ranges[rangeKey(tab, plot)] ?? [ov.start, ov.end];
  const f = ov.flags.filter((x) => x.b >= lo && x.a <= hi).sort((x, y) => (x.event ?? 0) - (y.event ?? 0) || Number(!!x.end) - Number(!!y.end))[0];
  if (!f) return null;
  const room = Math.max(0, 0.002 * (ov.end - ov.start) - (f.b - f.a) / 2);
  return { a: Math.max(ov.start, f.a - room), b: Math.min(ov.end, f.b + room) };
}

/** Investigation spec, step 2: the session's named conditions - shown or hidden, stepped through,
 *  edited in place with a live count, combined, deleted (one undo). */
export default function InvestigatePanel() {
  const t = useT();
  const conds = useApp((s) => s.ws.conditions) ?? [];
  const results = useApp((s) => s.condResults);
  const focus = useApp((s) => s.condFocus);
  const edit = useApp((s) => s.condEdit);
  const runs = useApp((s) => s.runs);
  const lang = useApp((s) => s.lang);
  const files = runs.filter((r) => r.format !== "derived");
  const whatChanged = useApp((s) => s.whatChanged);
  const parted = useApp((s) => s.parted);
  const ask = useApp((s) => s.wcAsk);
  // IV2: one What changed?, always in the head - the span between the cursors (the one shown goes to the earlier ones),
  // or greyed with what to do first. IV5: it opens What changed, whose two modes are chosen inside (WcModes): the span
  // when there is a new one, else where two runs parted (two runs open, no cursors needed); greyed only when neither
  const cursor = useApp((s) => s.cursor);
  const ws = useApp((s) => s.ws);
  const ready = askReady({ cursor, whatChanged, ws, runs, parted });
  const shown = !!whatChanged || !!parted;
  const near = useFindingInView(!shown && "why" in ready && ready.why === "wcWhyCursors");

  const count = (id: string) => {
    const r = results[id] ?? {};
    const vals = Object.values(r);
    return { n: vals.reduce((s, x) => s + (x.count ?? 0), 0), missing: vals.length > 0 && vals.every((x) => x.missing?.length || x.error),
      tip: files.map((f) => { const x = r[f.id]; return `${f.name}: ${x?.missing?.length ? t("condMissing", { names: x.missing.join(", ") }) : x?.error ?? (x?.count ?? 0)}`; }).join("\n") };
  };
  const rowMenu = (e: React.MouseEvent, c: Condition) => {
    e.stopPropagation();
    const others = conds.filter((x) => x.id !== c.id);
    const items: MenuItem[] = [
      ...(c.combine ? [] : [{ label: t("condEdit"), run: () => useApp.setState({ condEdit: { id: c.id } }) }]),
      { label: t("condDuplicate"), run: () => saveCondition({ ...c, id: undefined, name: `${c.name} (2)`, color: undefined } as unknown as Condition) },
      ...(c.combine ? [] : [{ label: t("myCondSaveOne"), run: () => { void saveToMine([c]); } }]),
      ...(others.length ? [{ label: "", run: () => {}, sep: true },
        ...others.map((o) => ({ label: t("condAndWith", { name: o.name }), run: () => combineConditions(c, o, "and") })),
        ...others.map((o) => ({ label: t("condOrWith", { name: o.name }), run: () => combineConditions(c, o, "or") }))] : []),
      { label: "", run: () => {}, sep: true },
      { label: usedBy(c.id).length ? t("condDeleteUsed", { n: usedBy(c.id).length }) : t("condDelete"), run: () => deleteCondition(c.id) },
    ];
    openMenu(e, items);
  };

  // the answer worked on (What changed, or how to start) and what there is (earlier spans, conditions, the journal):
  // one frame places them beside the plots or as a page (shell/PanelFrame.tsx)
  const why = "why" in ready ? t(ready.why) : "";
  const head = (
    <button className={`btn ${!("why" in ready) && !shown ? "primary" : "outline"} sm inv-wc`} aria-disabled={!!why || undefined}
      data-why={"why" in ready ? ready.why : ""} data-mode={"span" in ready ? "span" : "parted" in ready ? "parted" : ""}
      aria-describedby={why && !shown ? "inv-wc-why" : undefined}
      title={"span" in ready ? t("wcAskHint", { a: momentText(ready.span.a, lang), b: momentText(ready.span.b, lang) }) : "parted" in ready ? t("pvModeParted") : why}
      onClick={() => ("span" in ready ? openWhatChanged(ready.span) : "parted" in ready ? openWhereTheyParted()
        : useApp.getState().toast({ kind: "info", key: "inv-wc-why", text: why }))}>
      {/* NC-4: the question says its stretch - two cursors left from an hour ago were used without a word */}
      {"span" in ready ? t("wcAskSpan", { a: momentText(ready.span.a, lang), b: momentText(ready.span.b, lang) }) : t("wcAsk")}</button>
  );
  // H: both ask about several runs - with one, they are in Ctrl+K
  const cases = useApp(wantsCases), matrix = useApp(wantsMatrix);
  const main = <>
    {/* IV6: each opening starts the answer again (a case opened again runs again) */}
    {whatChanged && (whatChanged.about ? <WhyHere key={`wh${ask}`} /> : <WhatChanged key={`wc${ask}`} />)}
    {parted && <WhereParted key={`pv${ask}`} />}
    {/* how to start: what to do first, in words, while no answer is shown */}
    {!shown && why && <p className="hint inv-wc-why" id="inv-wc-why">{why}</p>}
    {!shown && near && <button className="btn outline sm inv-wc-near" onClick={() => openWhatChanged(near)}>
      {t("wcAskFinding", { a: momentText(near.a, lang), b: momentText(near.b, lang) })}</button>}
  </>;
  const index = <>
    {cases && <CaseList />}
    <div className="cond-head">
      <h3 className="eyebrow">{t("conditions")}</h3>
      <button className="btn outline sm cond-new" onClick={() => useApp.setState({ condEdit: { id: "new" } })} disabled={!files.length}>
        <Icon.Plus /> {t("condNew")}
      </button>
      <button className="btn outline sm cond-mine caret" data-testid="cond-mine" title={t("myCondHint")}
        onClick={(e) => { const x = e.clientX, y = e.clientY; e.stopPropagation();
          void myConditionsMenu().then((items) => useApp.setState({ menu: { x, y, items } })); }}>{t("myCond")}</button>
    </div>
    {!files.length && <p className="empty-state">{t("condNoFiles")}</p>}
    {edit?.id === "new" && <CondEditor key="new" />}
    {!conds.length && edit?.id !== "new" && files.length > 0 && <p className="empty-state" title={t("condEmpty")}>{t("condEmptyShort")}</p>}
    <ul className="cond-list">
      {conds.map((c) => {
        const k = count(c.id);
        return (
          <li key={c.id} className={`cond-row${focus === c.id ? " focus" : ""}${c.visible ? "" : " hidden"}`}>
            <div className="cond-line">
              <button className="iconbtn cond-eye" aria-pressed={c.visible} title={t(c.visible ? "condHide" : "condShow")}
                onClick={() => updateCondition(c.id, { visible: !c.visible })}>{c.visible ? "◉" : "○"}</button>
              <span className="cond-swatch" style={{ background: c.color }} />
              <button className="linklike cond-name" title={t("condStepHint")}
                onClick={() => stepOccurrence(c.id, 1)}>{c.name}</button>
              <span className="cond-count" title={k.tip}>{k.missing ? "–" : fmtNum(k.n, lang, 6)}</span>
              <button className="iconbtn cond-more" aria-label={t("condMenu")} onClick={(e) => rowMenu(e, c)}><Icon.More /></button>
            </div>
            {edit?.id === c.id ? <CondEditor key={c.id} cond={c} before={k.n} /> : (
              <div className="cond-text">{c.combine ? c.combine.ids.map((id) => conds.find((x) => x.id === id)?.name ?? "?").join(c.combine.op === "and" ? " ∧ " : " ∨ ") : c.text}</div>
            )}
          </li>
        );
      })}
    </ul>
    {conds.length > 0 && <p className="hint">{t("condKeysHint")}</p>}
    {matrix && files.length > 0 && <button className="btn outline sm cond-matrix" onClick={() => useApp.setState({ matrixOpen: true })}>{t("mxOpen", { n: files.length })}</button>}
    {focus && conds.some((c) => c.id === focus) && <OccSection key={focus} cond={conds.find((c) => c.id === focus)!} />}
    <Journal />
  </>;
  return <PanelFrame id="investigate" title={t("investigate")} className="investigate" bodyClass="inv-body" actions={head} main={main} index={index} />;
}

/** The editor of one condition (or a new one): what it says, its options, and - while it is being
 *  written - how many stretches it finds, before anything is saved. */
function CondEditor({ cond, before }: { cond?: Condition; before?: number }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const runs = useApp((s) => s.runs);
  const draft = useApp((s) => s.condEdit?.draft);
  const [name, setName] = useState(cond?.name ?? draft?.name ?? "");
  const [text, setText] = useState(cond?.text ?? draft?.text ?? "");
  const [exit, setExit] = useState(cond?.exit ?? "");
  const [minDur, setMinDur] = useState(String(cond?.minDur ?? 0));
  const [gap, setGap] = useState(String(cond?.mergeGap ?? 0));
  const [more, setMore] = useState(!!(cond?.exit || cond?.minDur || cond?.mergeGap));
  const [preview, setPreview] = useState<{ n: number; err?: string; hint?: string } | null>(null);
  const signals: SigOption[] = useMemo(() => {
    const seen = new Set<string>();
    return runs.filter((r) => r.format !== "derived").flatMap((r) => r.signals).filter((s) => !seen.has(s.name) && seen.add(s.name))
      .map((s) => ({ label: s.name, sub: "", insert: /^[A-Za-z_][\w.]*$/.test(s.name) ? s.name : `{${s.name}}` }));
  }, [runs]);
  const opts = { text, exit, minDur: Number(minDur) || 0, mergeGap: Number(gap) || 0 };
  // the editor may open under a long What-changed card: brought into sight, so the click shows
  // something (review 2026-11-13: it opened below the fold and seemed to do nothing)
  const boxRef = useRef<HTMLDivElement>(null);
  useEffect(() => { boxRef.current?.scrollIntoView({ block: "nearest", behavior: "smooth" }); }, []);

  // the count while typing (a short pause first: one request per thought, not per key)
  useEffect(() => {
    if (!text.trim()) { setPreview(null); return; }
    const id = setTimeout(async () => {
      try {
        const r = await evaluateOne(opts);
        const vals: CondResult[] = Object.values(r);
        const err = vals.find((x) => x.error)?.error;
        const n = vals.reduce((s, x) => s + (x.count ?? 0), 0);
        const missingAll = vals.length > 0 && vals.every((x) => x.missing?.length);
        let hint: string | undefined;
        if (missingAll) hint = t("condMissing", { names: [...new Set(vals.flatMap((x) => x.missing ?? []))].join(", ") });
        else if (!n && !err) {
          // never: say the range of what it reads, so a wrong threshold shows at once
          const ranges = vals.flatMap((x) => Object.entries(x.ranges ?? {}));
          hint = ranges.length ? t("condNever", { ranges: ranges.slice(0, 3).map(([k, [a, b]]) => `${k} ${fmtNum(a, lang, 4)} … ${fmtNum(b, lang, 4)}`).join("; ") }) : undefined;
        }
        setPreview({ n, err, hint });
      } catch (e) { setPreview({ n: 0, err: String((e as Error).message) }); }
    }, 300);
    return () => clearTimeout(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [text, exit, minDur, gap]);

  const close = () => useApp.setState({ condEdit: null });
  const ok = !!name.trim() && !!text.trim() && !preview?.err;
  const save = () => {
    if (!ok) return;
    saveCondition({ ...(cond ? { id: cond.id } : {}), name: name.trim(), text: text.trim(), exit: exit.trim() || undefined,
      minDur: Number(minDur) || undefined, mergeGap: Number(gap) || undefined });
    close();
  };
  return (
    <div ref={boxRef} className="cond-editor" onKeyDown={(e) => { if (e.key === "Escape") { e.stopPropagation(); close(); } }}>
      <label className="afield"><span>{t("condName")}</span>
        <input className="cond-name-in" value={name} onChange={(e) => setName(e.target.value)} placeholder={t("condNamePh")} autoFocus={!cond} /></label>
      <label className="afield"><span>{t("condWhen")}</span></label>
      <ExprInput value={text} onChange={setText} vars={[]} signals={signals} ariaLabel={t("condWhen")} placeholder='{Speed} > 12 and Mode == "AUTO"'
        invalid={!!preview?.err} onSubmit={save} />
      <button className="linklike cond-more-toggle fold" aria-expanded={more} onClick={() => setMore(!more)}>{t("condMore")}</button>
      {more && <>
        <label className="afield"><span>{t("condExit")}</span></label>
        <ExprInput value={exit} onChange={setExit} vars={[]} signals={signals} ariaLabel={t("condExit")} placeholder="{RPM} < 1900" />
        <label className="afield"><span>{t("condMinDur")}</span>
          <input className="cond-min" type="number" min={0} step="any" value={minDur} onChange={(e) => setMinDur(e.target.value)} /></label>
        <label className="afield"><span>{t("condMergeGap")}</span>
          <input className="cond-gap" type="number" min={0} step="any" value={gap} onChange={(e) => setGap(e.target.value)} /></label>
      </>}
      <p className={`hint cond-preview${preview?.err ? " err" : ""}`}>
        {preview?.err ? preview.err
          : preview ? (cond && before !== undefined && before !== preview.n ? t("condCountChange", { a: before, b: preview.n }) : t(preview.n === 1 ? "condCountOne" : "condCount", { n: preview.n }))
            + (preview.hint ? ` ${preview.hint}` : "")
          : t("condHint")}
      </p>
      <div className="cond-actions">
        <button className="btn outline sm" onClick={close}>{t("cancel")}</button>
        <button className="btn primary sm cond-save" disabled={!ok} onClick={save}>{t("save")}</button>
      </div>
    </div>
  );
}

/** Investigation step 3, for the condition in focus: its stretches as a table (one value of one
 *  signal per stretch, sortable, a click goes there), the overlay of them in a new tab, and which
 *  signals differ most inside them from outside. */
function OccSection({ cond }: { cond: Condition }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const runs = useApp((s) => s.runs);
  const results = useApp((s) => s.condResults[cond.id]);
  const names = useMemo(() => condSignals(cond.id), [results, cond.id]);   // eslint-disable-line react-hooks/exhaustive-deps
  const [sig, setSig] = useState("");
  const [stat, setStat] = useState<"max" | "min" | "mean">("max");
  const [sort, setSort] = useState<{ k: "a" | "d" | "v"; up: boolean }>({ k: "a", up: true });
  const [rows, setRows] = useState<{ rid: string; a: number; b: number; v: number | null }[]>([]);
  const [differ, setDiffer] = useState<Awaited<ReturnType<typeof api.occDiffer>>["items"] | null>(null);
  const [busy, setBusy] = useState(false);
  const name = sig || names[0] || "";
  const multi = new Set(rows.map((r) => r.rid)).size > 1;

  useEffect(() => {
    const iv = intervalsByRun(cond.id);
    if (!Object.keys(iv).length) { setRows([]); return; }
    let gone = false;
    api.occTable(iv, name ? [name] : []).then((r) => {
      if (!gone) setRows(r.rows.map((x) => ({ rid: x.rid, a: x.a, b: x.b, v: x.values[name]?.[stat] ?? null })));
    }).catch(() => { if (!gone) setRows([]); });
    return () => { gone = true; };
  }, [results, name, stat, cond.id]);
  useEffect(() => { setDiffer(null); }, [results]);

  const sorted = [...rows].sort((p, q) => {
    const f = (r: typeof p) => (sort.k === "a" ? r.a : sort.k === "d" ? r.b - r.a : r.v ?? -Infinity);
    return (f(p) - f(q)) * (sort.up ? 1 : -1);
  });
  const head = (k: "a" | "d" | "v", label: string) => (
    <th><button className="linklike" onClick={() => setSort({ k, up: sort.k === k ? !sort.up : k === "a" })}>
      {label}{sort.k === k && <span className={`caret-mark${sort.up ? " up" : ""}`} aria-hidden="true" />}</button></th>
  );
  const go = (r: { a: number; b: number }) => {
    const pad = Math.max((r.b - r.a) * 0.5, 0.5);
    actions.showSpan(r.a - pad, r.b + pad);
    useApp.setState({ condFocus: cond.id, cursor: { ...useApp.getState().cursor, on: true, dual: true, t1: r.a, t2: r.b, active: 1 } });
  };
  const copy = () => {
    const lines = [[...(multi ? ["file"] : []), "start_s", "duration_s", `${name}_${stat}`].join("\t"),
      ...sorted.map((r) => [...(multi ? [fileLabel(runs, r.rid)] : []), r.a, r.b - r.a, r.v ?? ""].join("\t"))];
    void copyText(lines.join("\n")).then((ok) => useApp.getState().toast(ok ? { kind: "info", text: t("occCopied") } : { kind: "error", text: t("copyTextFailed") }));
  };
  const findDiffer = async () => {
    setBusy(true);
    try {
      const items = (await api.occDiffer(intervalsByRun(cond.id))).items;
      setDiffer(items);
      record(t("jDiffer", { name: cond.name, list: items.slice(0, 4).map((d) => `${d.name} ${d.up ? "↑" : "↓"}`).join(", ") || "–" }), false, "differ");
    }
    catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
    finally { setBusy(false); }
  };
  // a click: a plot of its own (the signal in every file it is in); Ctrl+click: into the active plot
  const addSignal = (n: string, files: string[], toActive: boolean) => {
    const ids = files.map((rid) => `${rid}/${n}`).filter((id) => runs.some((r) => r.signals.some((s) => s.id === id)));
    const tb = activeTab(useApp.getState().ws);
    if (toActive && tb.plots[tb.active]) actions.addSignals(ids);
    else actions.addSignalsToOneNewPlot(ids);
  };
  if (!rows.length) return null;
  return (
    <section className="occ-section">
      <h3>{t("occTitle", { name: cond.name })}</h3>
      <div className="occ-controls">
        <select className="occ-sig" value={name} onChange={(e) => setSig(e.target.value)} aria-label={t("occSignal")}>
          {names.map((n) => <option key={n} value={n}>{n}</option>)}
        </select>
        <select className="occ-stat" value={stat} onChange={(e) => setStat(e.target.value as "max" | "min" | "mean")} aria-label={t("occStat")}>
          <option value="max">{t("maximal")}</option><option value="min">{t("minimal")}</option><option value="mean">{t("occMean")}</option>
        </select>
      </div>
      <div className="occ-table-wrap">
        <table className="data occ-table">
          <thead><tr>{multi && <th>{t("occFile")}</th>}{head("a", t("occStartS"))}{head("d", t("occDurS"))}{head("v", stat === "max" ? t("maximal") : stat === "min" ? t("minimal") : t("occMean"))}</tr></thead>
          <tbody>
            {sorted.map((r, i) => (
              <tr key={i} onClick={() => go(r)} tabIndex={0} onKeyDown={(e) => { if (e.key === "Enter") go(r); }}>
                {multi && <td>{fileLabel(runs, r.rid)}</td>}
                <td className="num">{momentText(r.a, lang, 5)}</td><td className="num">{fmtNum(r.b - r.a, lang, 4)}</td><td className="num">{r.v === null ? "–" : fmtNum(r.v, lang, 5)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="occ-actions">
        <button className="btn outline sm occ-overlay" disabled={!name} onClick={() => { overlayInNewTab(cond.id, name); record(t("jOverlay", { name: cond.name, sig: name }), false, "overlay"); }}>{t("occOverlay")}</button>
        <button className="btn outline sm occ-differ" disabled={busy} onClick={findDiffer}>{t("occDiffer")}</button>
        <button className="btn outline sm" onClick={copy}>{t("copyTable")}</button>
      </div>
      {differ && (
        <div className="occ-differ-list">
          <p className="hint">{t("occDifferHint")}</p>
          {!differ.length ? <p className="hint">{t("occDifferNone")}</p> : (
            <ol>
              {differ.map((d) => (
                <li key={d.name}>
                  <button className="linklike" title={t("occDifferAdd")} onClick={(e) => addSignal(d.name, d.files, e.ctrlKey || e.metaKey)}>{d.name}</button>
                  {" "}<bdi dir="ltr"><span className={d.up ? "up" : "down"}>{d.up ? "↑" : "↓"}</span>
                  {" "}{t("occTimes", { x: fmtNum(d.effect, lang, 2) })}</bdi>
                  <span className="muted"> · <bdi dir="ltr">{fmtNum(d.meanOut, lang, 4)} → {fmtNum(d.meanIn, lang, 4)}</bdi></span>
                </li>
              ))}
            </ol>
          )}
        </div>
      )}
    </section>
  );
}

/** Investigation step 6: the steps recorded as they happened - each can go into the report (ticked)
 *  and, where it kept the view, bring it back. Grouped by kind (conditions, what changed first,
 *  lags, findings...), each group ticked, closed or removed at once; a filter for a long list. */
const KINDS = ["finding", "condition", "changed", "lag", "differ", "overlay", "error", "other"] as const;
function Journal() {
  const t = useT();
  const steps = useApp((s) => s.journal);
  const cases = useApp((s) => s.ws.cases) ?? [];
  const [open, setOpen] = useState(false);
  const [filter, setFilter] = useState("");
  const [closed, setClosed] = useState<string[]>([]);
  if (!steps.length) return null;
  const put = (ids: string[], include: boolean) =>
    useApp.setState({ journal: useApp.getState().journal.map((j) => (ids.includes(j.id) ? { ...j, include } : j)) });
  const drop = (ids: string[]) => useApp.setState({ journal: useApp.getState().journal.filter((j) => !ids.includes(j.id)) });
  const words = filter.toLowerCase().split(/\s+/).filter(Boolean);
  const shown = steps.filter((j) => words.every((w) => j.text.toLowerCase().includes(w)));
  const groups = KINDS.map((k) => ({ k, items: shown.filter((j) => (j.kind ?? "other") === k) })).filter((g) => g.items.length);
  const inReport = steps.filter((j) => j.include).length;
  return (
    <section className="occ-section journal">
      <button className="linklike jr-toggle" aria-expanded={open} onClick={() => setOpen(!open)}><h3 className="fold" aria-expanded={open}>{t("jTitle", { n: steps.length })}</h3></button>
      {open && <>
        <p className="hint">{t("jHint")}</p>
        <div className="jr-tools">
          {steps.length > 5 && <input className="jr-filter" type="search" value={filter} placeholder={t("jFilter")} aria-label={t("jFilter")}
            onChange={(e) => setFilter(e.target.value)} onKeyDown={(e) => { if (e.key === "Escape" && filter) { e.stopPropagation(); setFilter(""); } }} />}
          <span className="muted jr-count">{t("jInReport", { n: inReport, m: steps.length })}</span>
          <button className="linklike jr-all" onClick={() => put(shown.map((j) => j.id), true)}>{t("jAllIn")}</button>
          <button className="linklike jr-none" onClick={() => put(shown.map((j) => j.id), false)}>{t("jNoneIn")}</button>
        </div>
        {groups.map(({ k, items }) => {
          const on = items.filter((j) => j.include).length;
          const isOpen = !closed.includes(k);
          return (
            <div key={k} className="jr-group" data-kind={k}>
              <div className="jr-ghead">
                <input type="checkbox" checked={on === items.length} aria-label={t("jGroupAll")} title={t("jGroupAll")}
                  ref={(el) => { if (el) el.indeterminate = on > 0 && on < items.length; }}
                  onChange={(e) => put(items.map((j) => j.id), e.target.checked)} />
                <button className="linklike jr-gtoggle fold" aria-expanded={isOpen}
                  onClick={() => setClosed((c) => (c.includes(k) ? c.filter((x) => x !== k) : [...c, k]))}>
                  {t(`jk_${k}` as TKey)} <span className="muted">({items.length})</span>
                </button>
                <button className="iconbtn sm jr-gremove" aria-label={t("jGroupRemove")} title={t("jGroupRemove")} onClick={() => drop(items.map((j) => j.id))}><Icon.X /></button>
              </div>
              {isOpen && (
                <ol className="jr-list">
                  {items.map((j) => (
                    <li key={j.id} className={j.include ? "" : "off"}>
                      <input type="checkbox" checked={j.include} onChange={(e) => put([j.id], e.target.checked)} aria-label={t("jInclude")} title={t("jInclude")} />
                      {j.view ? <button className="linklike jr-text" title={t("jGoTo")} onClick={() => restoreView(j.view!)}>{j.text}</button> : <span className="jr-text">{j.text}</span>}
                      {/* IV6: the answer's case - opened again from here */}
                      {j.caseId && cases.some((c) => c.id === j.caseId) && (
                        <button className="linklike jr-case" title={t("csOpenHint")} onClick={() => openCase(j.caseId!)}>{t("csJournalOpen")}</button>)}
                      <button className="iconbtn sm" aria-label={t("remove")} onClick={() => drop([j.id])}><Icon.X /></button>
                    </li>
                  ))}
                </ol>
              )}
            </div>
          );
        })}
        {!shown.length && <p className="hint">{t("wcNoMatch")}</p>}
      </>}
    </section>
  );
}
