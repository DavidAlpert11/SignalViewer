/* MS-1 (owner, 2026-12-22: "what happens if in the middle of the rounds one changes the optimization or the
   constraints... what if columns are changed or added?"): the next round goes on - and here, above the round's
   button, is what the change does to the earlier rounds, with the one thing each case needs from the user:
   the goal changed (earlier rounds ranked again), a stop target typed for another goal, an input added (the value
   the earlier runs had), an input removed (which of its runs to keep), an input the command does not send, an output
   some rounds have no value for. Everything is worked out by the server (svcore/loop.py progress / changes). */
import { marked } from "../../i18n/drawn";
import { fmtNum, useT } from "../../i18n";
import { useApp } from "../../store";
import type { LoopProgress } from "../../sweeps/studyTypes";
import { editStudy } from "../../sweeps/studyStore";
import { retarget, setFill, setOnly } from "../../sweeps/setup";
import { Field } from "./Field";
import { roundsText, typed } from "../../sweeps/midStudy";

export default function MidStudyNotes({ p }: { p: LoopProgress }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const ch = p.changes;
  const goal = !!p.goal_changed;                       // (till the next round is judged by it: it stood there for rounds)
  const any = goal || p.target_ignored || ch?.added.length || ch?.removed.length || ch?.empty.length || ch?.unsent.length;
  if (!any) return null;
  const val = (v: number | string) => (typeof v === "number" ? fmtNum(v, "en", 6) : v);
  return (
    <div className="ms-notes" role="note" data-goal-changed={p.goal_changed ? "1" : undefined}>
      {goal && <p className="ms-note ms-goal" title={p.goal_was ? t("msGoalWas", { n: p.goal_since!, g: marked`\u2068${p.goal_was}\u2069` }) : undefined}>{t("msGoalChanged")}</p>}
      {p.target_ignored && <p className="ms-note ms-target">
        {t("msTargetIgnored", { v: fmtNum(p.target_ignored.target, lang, 6), g: marked`\u2068${p.target_ignored.goal}\u2069` })}{" "}
        <button className="linklike ms-target-keep" onClick={() => editStudy(retarget)}>{t("msTargetKeep", { v: fmtNum(p.target_ignored.target, lang, 6) })}</button></p>}
      {ch?.unsent.length ? <p className="ms-note ms-unsent sw-error">{t("msUnsent", { list: ch.unsent.join(", "), ph: marked`\u2068{{${ch.unsent[0]}}}\u2069` })}</p> : null}
      {ch?.added.map((a) => (
        <p key={a.column} className="ms-note ms-added" data-col={a.column}>
          {a.fill === null ? t("msAdded", { c: a.column, n: a.rounds[a.rounds.length - 1] }) : t("msAddedSet", { c: a.column, r: roundsText(a.rounds), v: val(a.fill) })}{" "}
          <label className="ms-ask">{t("msAddedAsk", { c: a.column })}{" "}
            <Field num value={a.fill === null ? "" : String(a.fill)} label={t("msAddedAsk", { c: a.column })} className="ms-fill" ph={t("msAddedPh")}
              onDone={(v) => editStudy((s) => setFill(s, a.column, typed(v)))} /></label></p>))}
      {ch?.removed.map((r) => (
        <p key={r.column} className="ms-note ms-removed" data-col={r.column}>
          {r.only === null ? t("msRemoved", { c: r.column, r: roundsText(r.rounds) }) : t("msRemovedOnly", { c: r.column, v: val(r.only) })}{" "}
          <label className="ms-ask">{t("msRemovedAsk", { c: r.column })}{" "}
            <select className="ms-only" value={r.only === null ? "" : String(r.only)} aria-label={t("msRemovedAsk", { c: r.column })}
              onChange={(e) => { const v = r.values.find((x) => String(x) === e.target.value); editStudy((s) => setOnly(s, r.column, v ?? null)); }}>
              <option value="">{t("msRemovedAll")}</option>
              {r.values.map((v) => <option key={String(v)} value={String(v)}>{val(v)}</option>)}
            </select></label></p>))}
      {ch?.empty.map((e) => (
        <p key={e.column} className="ms-note ms-empty" data-col={e.column}>
          {e.rounds.length ? t("msEmpty", { c: e.column, n: e.runs, r: roundsText(e.rounds) }) : t("msEmptySome", { c: e.column, n: e.runs })}</p>))}
    </div>
  );
}
