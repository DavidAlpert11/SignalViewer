/* The strip's *Details* (L5, M5, O): a row per round or table with its tick (Shift+click: a range; the head: all), when,
   how it was chosen, what came back, its best, what changed; a round's *Merge now* / *Re-run failed* / log; the best
   against the runs; how ready tables go together, the double rows and the join on key columns. */
import { joined } from "../../i18n/drawn";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { fmtInt, useT } from "../../i18n";
import { useApp } from "../../store";
import { canTick, changeTable, count, countThese, inHand, isLast, type Asked } from "../../sweeps/strip";
import { askDoubles, compared, keepDoubles, setCompared, togetherOf } from "../../sweeps/readyTables";
import { useSweeps, type Study } from "../../sweeps/state";
import { goFlow } from "../../sweeps/goFlow";
import { chooseUnmatched, editStudy, followWholeTables, isUnsaved, refreshLoop, rerunRound, useStudyPanel } from "../../sweeps/studyStore";
import { studyApi } from "../../sweeps/studyApi";
import { lookAt } from "../../sweeps/looking";
import { keptSaid } from "../../sweeps/mergeRound";
import { notify, notifyError } from "../../sweeps/notify";
import { goalsText, noStar, partOf, scenarioText } from "../../sweeps/coverage";
import { goalChange, bestNumber, bestOfNew, noneNew, chipKey, chipName, chipState, howText, iso, matchText, stem, noResultSaid } from "../../sweeps/stripText";
import { stripApi, type Chip, type Doubles, type Show, type StripAnswer } from "../../sweeps/stripApi";
import { said } from "../../sweeps/conclusion";
import ConvergenceChart from "./ConvergenceChart";
import { saveStudyDialog } from "./StudyPanel";
import MergeBox from "./MergeBox";
import { TableActs, TableName } from "./TableParts";

export default function StripDetails({ s, study, place, onAsk, top }: { s: StripAnswer; study: Study; place: "data" | "results"; onAsk: (a: Asked) => void; /** what it is computed on, and all that is not as it should be */ top?: ReactNode }) {
  const t = useT();
  const lang = useApp((x) => x.lang);
  const [find, setFind] = useState("");
  const [log, setLog] = useState<{ k: number; text: string } | null>(null);
  const from = useRef("");
  const p = useStudyPanel((x) => (inHand(study) ? x.loopProgress : null)), path = useStudyPanel((x) => x.path);
  const all = s.chips.length ? s.chips : s.one ? [s.one] : [], can = canTick(study, s), own = inHand(study);
  const rows = all.filter((c) => !find.trim() || chipName(t, c).toLowerCase().includes(find.trim().toLowerCase()));
  const rounds = rows.filter((c) => c.round !== undefined), tables = rows.filter((c) => c.table !== undefined);
  // ready tables: a row for each that is open, those made of others too - its tick and numbers, and the ways to it, once
  const parts = s.kind === "tables" && study.tables.length > 1 ? study.tables.map((tb, j) => ({ tb, j, c: all.find((c) => c.table === tb.name) })).filter(({ tb }) => !find.trim() || tb.name.toLowerCase().includes(find.trim().toLowerCase())) : [];
  const tickable = all.filter((c) => c.can_count), every = tickable.every((c) => c.counted);
  const n = (v?: number) => fmtInt(v ?? 0, lang);
  const tick = (c: Chip, shift: boolean) => {
    const on = !c.counted, a = all.findIndex((x) => chipKey(x) === from.current), b = all.indexOf(c);
    from.current = chipKey(c);
    if (!shift || a < 0) { if (on || !isLast(s, c)) void count(s, on ? "on" : "off", c).catch(notifyError); else notify(t("tpLast")); return; }
    const range = new Set(all.slice(Math.min(a, b), Math.max(a, b) + 1));
    if (!countThese(s, (x) => (range.has(x) ? on : x.counted))) notify(t("tpLast"));
  };
  const box = (c: Chip) => (!all.length || (all.length < 2 && !s.chips.length) ? null : c.can_count && can
    ? <input type="checkbox" checked={c.counted} aria-label={`${t("tpDtCount")}: ${chipName(t, c)}`} title={t("tpDtRange")} onChange={() => {}} onClick={(e) => tick(c, e.shiftKey)} /> : <span className="hint">{chipState(t, c)}</span>);
  // C4: no set ran in every scenario - the counts and the best are the answer's own, where each was measured (as the chips)
  const limits = study.question.conditions.length > 0, part = (c: Chip) => partOf(study)?.by_table?.find((x) => x.table === c.table);
  const bestText = (c: Chip) => {
    if (noneNew(t, c)) return <span className="hint">{noneNew(t, c)}</span>;
    const own = part(c)?.each;                       // (in each scenario by itself: one best over them would set a calm wind beside a strong one)
    if (own) return <>{own.filter((x) => x.best).map((x) => <div key={scenarioText(x.at)} style={{ whiteSpace: "nowrap" }}><span className="hint">{iso(scenarioText(x.at))}</span> {x.star && <span className="fr-star ok">★</span>}<bdi dir="ltr">{goalsText(x.best)}</bdi></div>)}{!own.some((x) => x.best) && "–"}</>;
    return <>{c.part ? "–" : bestNumber(c.best)}{bestOfNew(t, c) && <span className="hint"> {bestOfNew(t, c)}</span>}</>;
  };
  const act = (f: () => Promise<unknown>) => () => { void f().catch(notifyError); };
  // looking is Data's: a line per run there (what is not counted is no combination of the answer)
  const look = (show: Show) => { lookAt(study.tableId, show); useSweeps.getState().setView({ mode: "runs" }); if (place === "results") goFlow("data"); };
  const merge = (k: number) => act(async () => { const r = await studyApi.merge(path, k); await studyApi.status(path, true, k); await followWholeTables(); await refreshLoop(); notify(t("tpDtMerged", { k, back: r.back, sent: r.sent }) + keptSaid(t, r)); });
  const again = (k: number) => act(async () => { if (isUnsaved() && !(await saveStudyDialog(t))) return; notify(t("tpDtRerunSent", { k, n: await rerunRound(k) })); });
  const readLog = (k: number) => act(async () => {
    const st = await studyApi.status(path, false, k), bad = st.runs.find((x) => x.state === "failed" || x.state === "missing") ?? st.runs[0];
    if (bad) setLog({ k, text: `${bad.run_id}\n${(await studyApi.runLog(path, bad.run_id, k)).text}` });
  });
  const changed = (c: Chip) => joined([c.changed?.added && t("tpDtAdded", { list: iso(c.changed.added.join(", ")) }), c.changed?.removed && t("tpDtRemoved", { list: iso(c.changed.removed.join(", ")) }),
    c.changed?.goal && goalChange(t, c.changed.goal.was, c.changed.goal.now)].filter(Boolean), "; ");
  return (
    <div className="tp-panel tp-details" data-place={place}>
      {top}
      {!!s.checked?.said.length && <p className="hint tp-checked">{t("rvCheckedRows", { list: joined(s.checked.said.map((x) => said(t, x)), ", ") })}</p>}
      {all.length > 6 && s.kind === "tables" && <input className="tp-search" type="search" value={find} placeholder={t("tpSearch")} aria-label={t("tpSearch")} onChange={(e) => setFind(e.target.value)} />}
      {all.length > 0 && !rows.length && !parts.length && <span className="hint">{t("tpNoSuch")}</span>}
      {rounds.length > 0 && <div className="tp-scroll"><table className="sw-table tp-rounds">
        <thead><tr><th>{all.length > 1 && can ? <input type="checkbox" checked={every} aria-label={t("tpAll")} title={t("tpAll")} onChange={() => { if (every) notify(t("tpLast")); else void count(s, "all").catch(notifyError); }} /> : t("tpDtCount")}</th>
          <th>{t("tpDtRound")}</th><th>{t("tpDtWhen")}</th><th>{t("tpDtHow")}</th><th className="num">{t("tpDtSent")}</th><th className="num">{t("tpDtBack")}</th><th className="num">{t("tpDtFailed")}</th><th className="num">{t("tpDtBest")}</th><th>{t("tpDtChanged")}</th><th /></tr></thead>
        <tbody>{rounds.map((c) => { const k = c.round!, bad = (c.failed ?? 0) + (c.not_run ?? 0); return (
          <tr key={k} data-round={k} className={c.counted ? "" : "tp-dim"}>
            <td>{box(c)}</td><td className="num">{k}{c.star && !noStar(study) && " ★"}</td><td><bdi dir="ltr">{(c.when ?? "").replace("T", " ").slice(0, 16)}</bdi></td><td>{c.how === undefined ? "" : howText(t, c.how)}</td>
            <td className="num">{c.written ? <span className="hint">{t("nrOnlyWritten", { n: n(c.written) })}</span> : n(c.runs)}</td><td className="num">{n(c.back)}</td><td className={`num${c.failed ? " sw-error" : ""}`}>{noResultSaid(t, c)}</td><td className="num">{bestNumber(c.best)}</td><td>{changed(c)}{c.why_not && <span className="hint">{said(t, c.why_not.said)}</span>}</td>
            <td className="tp-acts"><button className="linklike" onClick={() => look({ round: k })}>{t("tpDtShow")}</button>
              {own && <><button className="linklike" title={t("tpDtMergeTip")} onClick={merge(k)}>{t("tpDtMerge")}</button>
                {bad > 0 && <><button className="linklike" onClick={again(k)}>{t("tpDtRerun")}</button><button className="linklike" onClick={readLog(k)}>{t("tpDtLog")}</button></>}
                {c.why === "left_out" && <button className="linklike" onClick={act(() => chooseUnmatched(k, null))}>{t("tpDtUndoLeft")}</button>}</>}</td>
          </tr>); })}</tbody></table></div>}
      {log && <div className="tp-log"><div className="tp-panel-head"><b>{t("tpDtLog")} · {t("tpRound", { k: log.k })}</b><button className="iconbtn sm" aria-label={t("close")} onClick={() => setLog(null)}>×</button></div><pre dir="ltr">{log.text}</pre></div>}
      {(tables.length > 0 || parts.length > 0) && <div className="tp-scroll"><table className="sw-table tp-tables">
        <thead><tr><th>{t("tpDtCount")}</th><th>{t("tpDtTable")}</th><th className="num">{t("tpDtRows")}</th><th className="num">{t("tpDtHold")}</th><th className="num">{t("tpDtBest")}</th><th>{t("tpDtOnly")}</th><th /></tr></thead>
        <tbody>{(parts.length ? parts : tables.map((c) => ({ c, tb: undefined, j: -1 }))).map(({ c, tb, j }) => (
          <tr key={c?.table ?? tb!.id} data-table={c?.table ?? tb!.name} className={[c && (c.counted || c.as === "compare") || tb && j === study.use ? "" : "tp-dim", tb && "sw-table-item", tb && j === study.use && "used on"].filter(Boolean).join(" ")}>
            <td>{c && !(tb && s.one) ? box(c) : null}</td><td>{tb ? <TableName study={study} j={j} /> : <bdi>{chipName(t, c!)}</bdi>}{c?.star && " ★"} {c?.as === "join" && <span className="hint">{t("tpJoined")}</span>}</td><td className="num">{n(c?.runs ?? tb!.opened.rows)}</td><td className="num">{!limits || !c ? "–" : n(part(c)?.holding ?? c.holding)}</td>
            <td className="num">{c ? bestText(c) : "–"}</td><td><bdi>{(c?.only ?? []).join(", ")}</bdi></td>
            <td className="tp-acts">{c && c.why !== "compare" && <button className="linklike" onClick={() => look({ table: c.table! })}>{t("tpDtShow")}</button>}
              {tb && <TableActs study={study} j={j} />}
              {own && c && <button className="linklike" onClick={act(() => changeTable(c, { remove: true }, onAsk))}>{t("tpTakeOut")}</button>}</td>
          </tr>))}</tbody></table></div>}
      {own && all.some((c) => c.as === "join") && <StudyDoubles s={s} study={study} />}
      {s.kind === "tables" && togetherOf(study) && <ReadyTogether study={study} />}
      {s.kind === "tables" && study.tables.length > 1 && <details className="tp-side"><summary>{t("tpDtSide")}</summary><MergeBox study={study} /></details>}
      {s.kind === "study" && p && p.points.length > 0 && <div className="tp-chart"><ConvergenceChart p={p} /></div>}
    </div>
  );
}

/** Ready tables: compared with each other, or one pool of runs - and then what is in two of them. */
function ReadyTogether({ study }: { study: Study }) {
  const t = useT();
  const on = compared(study), m = togetherOf(study)!;
  const [d, setD] = useState<Doubles | null>(null);
  const key = JSON.stringify([study.tableId, study.question.sourcesNotCounted]);
  useEffect(() => { let live = true; askDoubles(study).then((r) => { if (live) setD(r); }).catch(() => { if (live) setD(null); }); return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the key holds what is asked
  }, [key]);
  const go = (f: () => Promise<void>) => { void f().catch(notifyError); };
  return (
    <div className="tp-together"><b>{t("tpDtTables")}</b>
      <label className="acheck" title={t("tpDtApartTip")}><input type="radio" name="tp-together" checked={on} onChange={() => go(() => setCompared(true))} /> {t("tpDtApart")} <span className="hint">{t("tpDtApartTip")}</span></label>
      <label className="acheck" title={t("tpDtPoolTip")}><input type="radio" name="tp-together" checked={!on} onChange={() => go(() => setCompared(false))} /> {t("tpDtPool")} <span className="hint">{t("tpDtPoolTip")}</span></label>
      {d && <DoubleRows d={d} choose={!on} once={m.dedupe} onKeep={(k) => go(() => keepDoubles(k))} onOnce={(x) => go(() => keepDoubles(undefined, x))} />}
    </div>
  );
}
/** ... and the tables joined to a study: the choice is among them only (a round's result wins over them all). */
function StudyDoubles({ s, study }: { s: StripAnswer; study: Study }) {
  const cs = useStudyPanel((x) => x.study), path = useStudyPanel((x) => x.path);
  const [d, setD] = useState<Doubles | null>(null);
  const without = s.chips.filter((c) => c.table && !c.counted).map((c) => c.table!);
  const ask = { study: cs!, study_path: path, table: study.studyTable ?? "" };
  const key = JSON.stringify([cs?.ready_tables, cs?.table_doubles, without]);
  useEffect(() => { let live = true; stripApi.tableDoubles(ask, { without }).then((r) => { if (live) setD(r.doubles ?? null); }).catch(() => { if (live) setD(null); }); return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the key holds what is asked
  }, [key]);
  if (!d) return null;
  const put = (what: { keep?: "both" | string[]; equal_once?: boolean }) => { void stripApi.tableDoubles(ask, { without, ...what }).then((r) => { if (r.study) editStudy(() => r.study!); }).catch(notifyError); };
  return <DoubleRows d={d} choose once={!!cs?.table_doubles?.equal_once} onKeep={(keep) => put({ keep })} onOnce={(equal_once) => put({ equal_once })} />;
}
/** Rule O: what is in two tables, in words; one choice, only while some have other results. */
function DoubleRows({ d, choose, once, onKeep, onOnce }: { d: Doubles; choose: boolean; once: boolean; onKeep: (k: "both" | string[]) => void; onOnce: (on: boolean) => void }) {
  const t = useT();
  const now = Array.isArray(d.keep) ? d.keep[0] : "both", many = d.choices.length > 2;
  if (!d.said.length && !once) return null;
  return (
    <div className="tp-double" data-same={d.same} data-other={d.other}>
      {d.said.map((x, i) => <p key={i}>{matchText(t, x, "tpDb")}</p>)}
      {choose && d.choices.length > 0 && <span className="tp-keep"><span>{t("tpDbKeep")}</span>
        <label className="acheck"><input type="radio" name="tp-keep" checked={now === "both"} onChange={() => onKeep("both")} /> {t("tpDbBoth")}</label>
        {many ? <label className="acheck"><input type="radio" name="tp-keep" checked={now !== "both"} onChange={() => onKeep(d.choices)} /> {t("tpDbOrder")}</label>
          : d.choices.map((x) => <label key={x} className="acheck"><input type="radio" name="tp-keep" checked={now === x} onChange={() => onKeep([x, ...d.choices.filter((y) => y !== x)])} /> {t("tpDbOne", { name: iso(stem(x)) })}</label>)}</span>}
      {(!!d.inside?.length || once) && <label className="acheck"><input type="checkbox" checked={once} onChange={(e) => onOnce(e.target.checked)} /> {t("tpDbOnce")}</label>}
    </div>
  );
}
