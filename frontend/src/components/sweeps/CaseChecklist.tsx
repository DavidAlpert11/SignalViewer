/* SX8: the checklist of a guided example of Run from the app (sweeps/cases.ts) - four short lines above the step:
   what to press, what you should see, what to press next, and where your own program goes. Each line's button does
   what it says; a line is ticked when its result is on screen (the rounds run, the stop reached). Shown while the
   case's own study is the one open; closed with its ×. */
import { useEffect, useRef, useState } from "react";
import { useT, type TKey } from "../../i18n";
import { useApp, type MenuItem } from "../../store";
import { Icon } from "../../icons";
import { isUnsaved, loopAction, showStudyTable, useStudyPanel } from "../../sweeps/studyStore";
import { confirmAsk } from "../Overlays";
import { notifyError } from "../../sweeps/notify";
import { useFlowStep, goFlow } from "./FlowNav";
import { useSweeps } from "../../sweeps/state";
import { CASES, CASE_GROUPS, isTableCase, openCase, type CaseId } from "../../sweeps/cases";
import { askClean } from "../../sweeps/askClean";
import { ltrRuns } from "../../sweeps/ltrRuns";

const STOPPED = ["converged", "target", "max_rounds", "max_runs", "exhausted", "time"];

export default function CaseChecklist() {
  const t = useT();
  const c = useApp((s) => s.sweepCase);
  const path = useStudyPanel((s) => s.path);
  const p = useStudyPanel((s) => s.loopProgress);
  const step = useFlowStep();
  const tablePath = useSweeps((s) => s.studies[s.active]?.path ?? "");
  // SM-E20: the tables open in the area that are this case's own (under its folder) - another table open before the
  // case must not stand in for it (its Results were shown as the example's, and the steps ticked)
  const ownAt = useSweeps((s) => (c ? s.studies.findIndex((x) => norm(x.path).startsWith(dir(c.path))) : -1));
  const others = useSweeps((s) => s.studies.length > 0);
  const firstTable = useStudyPanel((s) => s.study?.tables[0]?.id ?? "");
  const back = !!c && !isTableCase(c.id) && path !== "" && norm(path) === norm(c.path) && (p?.points.length ?? 0) > 0 && !p?.running;
  // round 1 is back and a table of someone else is open: the store shows a study's first results only into an empty
  // area, so the checklist opens the case's own table (and Results, as SR11 does)
  const opened = useRef("");                                // the case whose table was opened this way (once per round 1)
  useEffect(() => {
    if (!back) { opened.current = ""; return; }                     // the case opened again: round 1 again
    if (!c || ownAt >= 0 || !others || !firstTable || opened.current === c.path) return;
    opened.current = c.path;
    void showStudyTable(firstTable).then(() => goFlow("results")).catch(notifyError);
  }, [c, back, ownAt, others, firstTable]);
  const found = useSweeps((s) => !!s.studies[s.active]?.question.options);
  // both kept for the case open now (another case, or the same written again, starts unseen and unfolded)
  const [seenAt, setSeenAt] = useState("");
  const [fold, setFold] = useState<{ path: string; on: boolean } | null>(null);     // the user's (or the auto-fold's) choice
  const [autoAt, setAutoAt] = useState("");                 // the case whose checklist folded by itself (once)
  const table = !!c && isTableCase(c.id);
  if (!c || !(table ? tablePath && norm(tablePath).startsWith(dir(c.path)) : path && norm(path) === norm(c.path))) return null;
  // seen: of this case's rounds (opened again, round 1 again - SR11 shows round 1 in Results by itself)
  const seen = seenAt === c.path && (table || (p?.points.length ?? 0) > 0), 
    // SM-E20: on a short window (a 720 px laptop) Results needs the room - the checklist starts folded there
    folded = fold?.path === c.path ? fold.on : step === "results" && window.innerHeight < 800;
  const setSeen = () => setSeenAt(c.path);
  const setFolded = (on: boolean) => setFold({ path: c.path, on });
  const running = !!p?.running;
  // a round counts once its table is open (the first results are read in the background: Open Results before that
  // would have nothing to show)
  const rounds = ownAt >= 0 ? p?.points.length ?? 0 : 0;
  const ownShown = table || (ownAt >= 0 && norm(tablePath).startsWith(dir(c.path)));
  if (step === "results" && ownShown && (table ? found : rounds > 0) && !seen) setSeen();     // Results opened by hand: seen as well
  // Open Results: of the case's own table, whichever table is shown now
  const openResults = () => {
    if (!table && !ownShown && ownAt >= 0) useSweeps.setState({ active: ownAt, part: "table" });
    setSeen(); goFlow("results");
  };
  const ended = rounds > 1 && !running && STOPPED.includes(p?.state ?? "");
  // the case that shows the emptying asks as a study of yours would (the others: their own folder, emptied)
  const run = (a: "next" | "run") => () => {
    void (async () => {
      const clean = c.id === "clean_ask" ? await askClean(t, true) : true;
      if (clean !== null) await loopAction(a, clean ?? undefined);
    })().catch(notifyError);
  };
  type Line = { done: boolean; text: TKey; act?: { label: TKey; go: () => void; off?: boolean; cls: string } };
  const results: Line = { done: seen, text: `csSee_${c.id}` as TKey, act: { label: "csOpenResults", go: openResults, off: !table && rounds === 0, cls: "cs-results" } };
  const steps: Line[] = table ? [
    { done: found, text: "csTableFound", act: { label: "csOpenColumns", go: () => goFlow("columns"), cls: "cs-columns" } },
    { ...results, done: seen && found },
    { done: false, text: `csYours_${c.id}` as TKey },
  ] : [
    { done: rounds > 0, text: "csPress", act: { label: "suSend", go: run("next"), off: running || (p?.points.length ?? 0) > 0, cls: "cs-send" } },
    results,
    { done: ended, text: `csUntil_${c.id}` as TKey, act: { label: "lpRunUntil", go: () => { goFlow("next"); run("run")(); }, off: running || rounds === 0 || ended, cls: "cs-until" } },
    { done: false, text: `csYours_${c.id}` as TKey },
  ];
  const name = c.program.replace(/\\/g, "/").split("/").pop() ?? "";
  // SM-E20: every step that has something to press is ticked - the checklist folds by itself, once, to its ticks and
  // the one line that still matters (where the user's own program goes); opened again (round 1 again) it unfolds
  const allDone = steps.filter((s) => s.act).every((s) => s.done);
  if (allDone && autoAt !== c.path) { setAutoAt(c.path); setFolded(true); }
  if (!allDone && autoAt === c.path) { setAutoAt(""); setFold(null); }
  return (
    <section className={`sw-case${folded ? " folded" : ""}`} data-case={c.id} aria-label={t("csTitle", { name: t(`csT_${c.id}` as TKey) })}
      data-done={steps.filter((s) => s.done).length}>
      <header className="sw-case-head">
        <b>{t("csTitle", { name: t(`csT_${c.id}` as TKey) })}</b>
        {folded ? allDone && <span className="hint sw-case-state">{t("csAllDone")}</span>
          : <span className="hint sw-case-what"><Tech text={t(`csD_${c.id}` as TKey)} /></span>}
        <span className="spacer" />
        <button className="linklike sw-case-fold" onClick={() => setFolded(!folded)} aria-expanded={!folded}>
          {t(folded ? "csUnfold" : "csFold")} <Icon.Chevron width={12} height={12} /></button>
        <button className="iconbtn sm sw-case-close" onClick={() => useApp.setState({ sweepCase: null })} aria-label={t("close")} title={t("close")}><Icon.X width={12} height={12} /></button>
      </header>
      <ol className="sw-case-steps">
        {steps.map((s, i) => {
          // folded: a step is its tick; the last line (your own program) stays once the rest is done
          const whole = !folded || (allDone && i === steps.length - 1);
          return (
            <li key={i} className={`${s.done ? "done" : ""}${whole ? "" : " mini"}`} data-step={i + 1} title={whole ? undefined : t(s.text)}>
              <span className="sw-case-num" aria-hidden="true">{s.done ? "✓" : i + 1}</span>
              {whole && <div>
                <p dir="auto"><Tech text={t(s.text)} /></p>
                {s.act && <button className={`btn ${i === steps.findIndex((x) => !x.done) ? "primary" : "outline"} sm ${s.act.cls}`} disabled={s.act.off}
                  onClick={s.act.go}>{t(s.act.label)}</button>}
                {i === steps.length - 1 && <details className="sw-case-src">
                  <summary>{t("csProgram", { name })}</summary>
                  <pre dir="ltr" tabIndex={0}>{c.source}</pre>
                  <p className="hint" dir="ltr">{c.program}</p>
                </details>}
              </div>}
            </li>
          );
        })}
      </ol>
    </section>
  );
}

/** A sentence with its commands, paths and flags isolated left to right (a Hebrew line scrambled them). */
function Tech({ text }: { text: string }) {
  return <>{ltrRuns(text).map((p, i) => (p.ltr ? <bdi key={i} dir="ltr" className="sw-tech">{p.text}</bdi> : p.text))}</>;
}

const norm = (x: string) => x.replace(/\\/g, "/").toLowerCase();
const dir = (x: string) => norm(x).replace(/\/[^/]*$/, "/");

/** SX8: *Try it with an example* in Run from the app - the button in the column, and the cases by group in a panel
 *  under the three columns (each a click that opens it fresh). */
export function CaseChooser({ open, toggle }: { open: boolean; toggle: () => void }) {
  const t = useT();
  return <button className={`btn outline sm sw-cases-open${open ? " on" : ""}`} aria-expanded={open} aria-controls="sw-cases" onClick={toggle}>{t("csTry")} {open ? "▴" : "▾"}</button>;
}

export function CasePanel({ before, close, more = [] }: { before?: () => void; close: () => void;
  /** the area's other run-from-the-app examples (the smart sweep demo, the PID envelope study): one place for all */
  more?: MenuItem[] }) {
  const t = useT();
  const [busy, setBusy] = useState(false);
  const open = (id: CaseId) => async () => {
    setBusy(true);
    before?.();
    try { await openCase(id); } catch (e) { notifyError(e); } finally { setBusy(false); }
  };
  return (
    <section className="sw-cases" id="sw-cases" aria-label={t("csTry")}>
      <header className="sw-cases-head"><b>{t("csTry")}</b><span className="hint">{t("csTryHint")}</span><span className="spacer" />
        <button className="iconbtn sm" onClick={close} aria-label={t("close")} title={t("close")}><Icon.X width={12} height={12} /></button></header>
      <div className="sw-cases-groups">
        {CASE_GROUPS.map((g) => (
          <div key={g} className="sw-cases-group" role="group" aria-label={t(`csGroup_${g}` as TKey)}>
            <h3 className="eyebrow">{t(`csGroup_${g}` as TKey)}</h3>
            {CASES.filter((c) => c.group === g).map((c) => (
              <button key={c.id} className="sw-case-pick" data-case={c.id} disabled={busy} onClick={open(c.id)} title={t(`csD_${c.id}` as TKey)}>
                <b>{t(`csT_${c.id}` as TKey)}</b><span className="hint">{t(`csD_${c.id}` as TKey)}</span>
              </button>
            ))}
          </div>
        ))}
        {more.length > 0 && <div className="sw-cases-group" role="group" aria-label={t("csGroup_more")}>
          <h3 className="eyebrow">{t("csGroup_more")}</h3>
          {more.map((m, i) => <button key={i} className="sw-case-pick sw-case-more" disabled={busy} onClick={m.run}><b>{m.label}</b></button>)}
        </div>}
      </div>
    </section>
  );
}

/** SX9: *Try it* beside a choice of Next runs / Run settings - the guided example of that choice (sweeps/cases.ts),
 *  opened fresh; an unsaved study of yours is asked about first. */
export function TryIt({ id }: { id: CaseId }) {
  const t = useT();
  const he = useApp((s) => s.lang === "he");
  const go = async () => {
    if (isUnsaved() && !(await confirmAsk(t("csTryLeaveTitle"), t("csTryLeave", { name: t(`csT_${id}` as TKey) }), t("csTryLeaveOk")))) return;
    try { await openCase(id); } catch (e) { notifyError(e); }
  };
  return <button className="linklike sw-try" data-try={id} title={t(`csD_${id}` as TKey)} onClick={() => { void go(); }}>{t("csTryIt")} {he ? "◂" : "▸"}</button>;
}
