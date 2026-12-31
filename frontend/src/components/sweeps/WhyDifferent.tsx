/* *Why are they different?* - in the picture's place, never a dialog: the two runs and what differs, one button that runs
   the mixtures of the two, and the answer: a sentence, the share of each input, the two runs that prove it. */
import { useEffect, useState } from "react";
import { fmtInt, useT } from "../../i18n";
import { useApp } from "../../store";
import { openRecordings } from "../../folderSummary";
import { val } from "../../sweeps/conclusion";
import { notifyError } from "../../sweeps/notify";
import { fullPath, recordRuns } from "../../sweeps/record";
import { howLong } from "../../sweeps/roundNow";
import { setScreen, useScreen } from "../../sweeps/screen";
import type { Study } from "../../sweeps/state";
import { useStudyPanel } from "../../sweeps/studyStore";
import { findWhich, refusalText, useWhy, apart, samePair, whyApi, type WhyAnswer, type WhyPlan } from "../../sweeps/whyDifferent";
import { BackToPicture } from "./Recorded";
import { saveStudyDialog } from "./StudyPanel";

export default function WhyDifferent({ study }: { study: Study }) {
  const t = useT(), lang = useApp((s) => s.lang);
  const asked = useScreen(study.tableId).differ;
  const got = useWhy(true);
  const now = got?.now ?? null;
  // a kept answer asked for by name; else the two ticked - and what was found of them since they were asked
  const answer = asked?.id ? got?.answers.find((x) => x.id === asked.id) ?? null : null;
  const [output, setOutput] = useState("");
  const [scenario, setScenario] = useState("");                             // (one of the plan's, as JSON; "": where they differ most)
  const chosen = scenario ? (JSON.parse(scenario) as Record<string, string | number>) : {};
  const [plan, setPlan] = useState<WhyPlan | null>(null);
  const [fresh, setFresh] = useState(""), [busy, setBusy] = useState(false);
  const sets = asked?.sets ?? (answer ? [answer.a.set, answer.b.set] : undefined);
  const file = useStudyPanel((s) => s.study), key = JSON.stringify([sets, output, scenario, file?.launcher, file?.history?.length]);
  useEffect(() => {
    if (!sets) return;
    let live = true;
    whyApi.plan(sets, output, study.studyTable ?? "", chosen).then((p) => { if (live) setPlan(p); }).catch(notifyError);
    return () => { live = false; };
  }, [key]);   // eslint-disable-line react-hooks/exhaustive-deps
  const mine = samePair(sets, now), pairKey = JSON.stringify(sets);
  const running = !!now?.running && mine, other = now?.running && !mine ? now : null;
  if (running && fresh !== pairKey) setFresh(pairKey);                      // (back on the panel while it runs: its answer is shown)
  const failed = now?.error ? now.problem ? refusalText(t, now.problem) : now.error : "";
  const done = fresh === pairKey && mine && !now?.running ? now?.record ?? null : null;
  const shown = answer ?? done;
  const find = async () => {
    if (!sets) return;
    setBusy(true);
    try { if (await findWhich(t, sets, plan?.output ?? output, study.studyTable ?? "", chosen, () => saveStudyDialog(t))) { setFresh(pairKey); setScreen(study.tableId, { differ: { sets } }); } } catch (e) { notifyError(e); } finally { setBusy(false); }
  };
  const time = plan?.seconds && plan.seconds >= 10 ? howLong(t, plan.seconds) : "";
  return (
    <section className="fr-card fr-list wd" data-testid="sw-differ" data-state={running ? "running" : shown ? shown.state : plan ? "plan" : "reading"}>
      <div className="fr-bar"><h2>{t("wdTitle")}</h2><span className="fr-gap" /><BackToPicture study={study} /></div>
      {running ? <div className="wd-running" role="status"><progress max={now.count} value={now.done} aria-label={t("wdRunning", { done: fmtInt(now.done, lang), count: fmtInt(now.count, lang) })} />
          <span>{t("wdRunning", { done: fmtInt(now.done, lang), count: fmtInt(now.count, lang) })}</span><button className="btn outline sm wd-stop" onClick={() => { void whyApi.stop().catch(notifyError); }}>{t("wdStop")}</button></div>
        : shown ? <><Answer study={study} x={shown} again={() => { setFresh(""); setScreen(study.tableId, { differ: { sets: [shown.a.set, shown.b.set] } }); }} />{shown.state === "only" && plan && !plan.error && <Spread study={study} plan={plan} main />}</>
        : !plan ? <span className="hint">{(mine && failed) || t("swReading")}</span>
        : plan.error ? <p className="sw-error">{refusalText(t, plan.error)}</p>
        : <>
          {failed && mine && fresh === pairKey && <p className="sw-error">{failed}</p>}
          <label className="wd-output">{t("wdOutput")}<select data-act="wd-output" value={plan.output} onChange={(e) => setOutput(e.target.value)}>{plan.outputs.map((x) => <option key={x} value={x}>{x}</option>)}</select></label>
          {plan.scenarios.length > 1 && <label className="wd-output">{t("wdScenario")}<select data-act="wd-scenario" value={scenario || JSON.stringify(Object.fromEntries(Object.keys(plan.scenarios[0]).map((k) => [k, plan.a.scenario[k]])))} onChange={(e) => setScenario(e.target.value)}>
            {plan.scenarios.map((x) => <option key={JSON.stringify(x)} value={JSON.stringify(x)}>{Object.entries(x).map(([k, v]) => `${k} ${val(v)}`).join(", ")}</option>)}</select></label>}
          <table className="sw-table wd-inputs"><thead><tr><th>{t("wdInput")}</th><th>{plan.a.run_index === null ? "A" : t("wdRun", { s: "A", n: plan.a.run_index })}</th><th>{plan.b.run_index === null ? "B" : t("wdRun", { s: "B", n: plan.b.run_index })}</th></tr></thead>
            <tbody>{plan.inputs.map((i) => <tr key={i.id}><td><bdi>{i.chance ? t("wdChance") : i.label}</bdi></td>{[0, 1].map((k) => <td key={k} className="mono"><bdi dir="ltr">{i.a.map((x, j) => apart(x, i.b[j])[k]).join(", ")}</bdi></td>)}</tr>)}
              <tr className="wd-result"><td><b><bdi>{plan.output}</bdi></b></td>{apart(plan.a.value, plan.b.value).map((v, k) => <td key={k} className="mono"><b>{v}</b></td>)}</tr></tbody></table>
          {plan.said ? <>
            <p className="wd-head">{plan.said[lang === "he" ? "he" : "en"].head}</p>
            {plan.said[lang === "he" ? "he" : "en"].lines.map((x) => <p key={x}>{x}</p>)}
            {plan.refused && <p className="sw-error">{refusalText(t, plan.refused)}</p>}
            {plan.count > 0 && !plan.refused && !other && <div className="fr-bar"><button className="btn primary sw-main-act wd-find" disabled={busy} onClick={() => { void find(); }}>{t("wdCheck", { n: fmtInt(plan.count, lang) })}</button>{time && <span className="hint">{time}</span>}</div>}
            <Spread study={study} plan={plan} main={!plan.count || !!plan.refused || !!other} />
          </> : other ? <div className="fr-bar wd-other" role="status"><span>{t("wdOther", { a: other.a.run_index ?? "–", b: other.b.run_index ?? "–" })}</span>
            <button className="btn outline sm wd-stop" onClick={() => { void whyApi.stop().catch(notifyError); }}>{t("wdStop")}</button></div>
          : plan.refused ? <p className="sw-error">{refusalText(t, plan.refused)}</p>
            : <div className="fr-bar"><button className="btn primary sw-main-act wd-find" disabled={busy} onClick={() => { void find(); }}>{t("wdFind", { n: fmtInt(plan.count, lang) })}</button>{time && <span className="hint">{time}</span>}
              {plan.more > 0 && <span className="hint wd-more">{t(plan.random ? "wdMoreScatter" : "wdMoreCheck", { m: fmtInt(plan.more, lang) })}</span>}</div>}
        </>}
    </section>
  );
}

/** One input differs: it is the cause; how the change spread is *Where they parted*, of the two recordings. */
function Spread({ study, plan, main }: { study: Study; plan: WhyPlan; main: boolean }) {
  const t = useT();
  const both = plan.a.recording && plan.b.recording ? [plan.a.recording, plan.b.recording] : null;
  const open = () => { void openRecordings(both!, ["A", "B"]).then(() => import("../../compareRuns")).then((m) => m.openWhereTheyParted()).catch(notifyError); };
  const cls = main ? "btn primary sw-main-act" : "btn outline";                 // (one black button on the screen)
  return <div className="fr-bar">{both ? <button className={`${cls} wd-parted`} onClick={open}>{t("wdParted")}</button>
    : <button className={`${cls} wd-record`} onClick={() => { void recordRuns(t, study, [plan.a.set, plan.b.set], "worst", () => saveStudyDialog(t)).catch(notifyError); }}>{t("wdRecord")}</button>}</div>;
}

function Answer({ study, x, again }: { study: Study; x: WhyAnswer; again: () => void }) {
  const t = useT(), lang = useApp((s) => s.lang), w = x.said[lang === "he" ? "he" : "en"];
  // (what is left over means something only where the shares add up)
  const unexplained = x.state === "done" && x.answer && ["one", "part", "oneside", "several", "none"].includes(x.answer.verdict) ? Math.round(100 * x.answer.unexplained) : null;
  const bar = (label: React.ReactNode, percent: number | null, text: string, cls: string, k: string) => (
    <tr key={k} className={`${cls}${(percent ?? 0) < 0 ? " wd-neg" : ""}`} data-share={k}><td>{label}</td><td className="wd-bar"><span style={{ inlineSize: `${Math.min(100, Math.abs(percent ?? 0))}%` }} /></td>
      <td className="num">{percent === null ? t("wdNotTried") : <bdi>{text}</bdi>}</td></tr>);
  return (
    <div className="wd-answer fr-scroll">
      <p className="wd-head" data-testid="wd-head">{w.head}</p>
      <p className="hint wd-whose">{w.whose}</p>
      {w.stale && <p className="sw-error wd-stale" role="status">{w.stale}</p>}
      {w.lines.map((line) => <p key={line}>{line}</p>)}
      {w.shares.length > 0 && <table className="wd-shares"><tbody>{w.shares.map((s) => bar(<bdi>{s.label}</bdi>, s.percent, s.text, s.named ? "wd-named" : "", s.input))}
        {unexplained !== null && bar(t("wdNotExplained"), unexplained, x.answer!.unexplained_noise && Math.abs(x.answer!.unexplained) <= 3 * x.answer!.unexplained_noise ? t("wdWithin") : `${unexplained}%`, "wd-unexplained", "unexplained")}</tbody></table>}
      {x.proofs.length > 0 && <ul className="wd-proofs">{x.proofs.map((p) => { const f = p.files.find((y) => !y.gone); return (
        <li key={p.role} data-proof={p.role}><span>{w.proofs[p.role]}</span> <bdi dir="ltr" className="mono">{x.output} = {p.value === null ? "–" : val(p.value)}</bdi>
          {f && <button className="btn outline sm wd-open" onClick={() => { void openRecordings([fullPath(f.path)], [w.proofs[p.role]]).catch(notifyError); }}>{t("wdOpen")}</button>}</li>); })}</ul>}
      <p className="hint">{w.facts.join(" · ")}</p>
      <div className="fr-bar"><button className="linklike wd-again" onClick={again}>{t("wdAgain")}</button>
        <button className="linklike" onClick={() => setScreen(study.tableId, { panel: "picture", differ: null })}>{t("wdClose")}</button></div>
    </div>
  );
}

/** The answers the study keeps, one press away - beside what is worth knowing. */
export function WhyKept({ study }: { study: Study }) {
  const t = useT(), lang = useApp((s) => s.lang);
  const has = useStudyPanel((s) => !!s.study?.why_different?.length);
  const got = useWhy(has);
  if (!has || !got?.answers.length) return null;
  return <div className="fr-card wd-kept" data-testid="sw-why-kept"><h2>{t("wdKept")}</h2>
    {[...got.answers].reverse().slice(0, 3).map((x) => <p key={x.id}><button className="linklike" onClick={() => setScreen(study.tableId, { panel: "differ", differ: { id: x.id } })}>{x.said[lang === "he" ? "he" : "en"].head}</button></p>)}</div>;
}
