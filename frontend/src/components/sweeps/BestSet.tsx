/* The best set (S10) - in the answer's panel, and at the foot of the Goals step while a goal is
   edited (S22): the set ranked first, its parameters and its goal. */
import { useT } from "../../i18n";
import { labelOf } from "../../sweeps/scales";
import { useSweeps, type Study } from "../../sweeps/state";
import { colLabel, setColumns } from "../../sweeps/view";
import { blockers } from "../../sweeps/limits";

export default function BestSet({ study }: { study: Study }) {
  const t = useT();
  const cols = setColumns(study);
  const rank = cols.get("#rank")?.values;
  if (!rank || !study.question.goal) return null;
  let best = -1;
  for (let i = 0; i < rank.length; i++) if (Number.isFinite(rank[i]) && (best < 0 || rank[i] < rank[best])) best = i;
  if (best < 0) {
    // R48-J2: the count above already says that none holds - said once; this box is the way out
    // R48-A6: not a dead end - the limit that blocks most, and the two places that show the way out: the Goal step's
    // line of what blocks (A3), and Decide's "what it would take"
    const q = study.question, top = blockers(q.goals[q.active], study.answer)[0];
    const st = useSweeps.getState();
    return (
      <div className="sw-hide-box sw-best" data-testid="sw-best-none">
        <b>★ {t("swBestSetTitle")}</b>
        {top && <span className="sw-best-block"><bdi dir="ltr">{top.label}</bdi>: {t("swNoneTopBlock", { n: top.drop.toLocaleString() })}</span>}
        <span className="sw-best-ways">
          {study.view.step !== "goals" && <button className="linklike" data-go="goals" onClick={() => st.setView({ step: "goals" })}>{t("swNoneSeeBlocks")}</button>}
          <button className="linklike" data-go="decide" onClick={() => st.setView({ step: "results", center: "across" })}>{t("swNoneWhatItTakes")}</button>
        </span>
      </div>
    );
  }
  const show = (name: string) => { const c = cols.get(name); return c ? labelOf(c, c.values[best]) : "–"; };
  const params = study.answer!.sets.filter((c) => c.group === "param").map((c) => c.name);
  const extra = ["#robustGoal", "#score"].filter((n) => cols.has(n));
  return (
    <div className="sw-hide-box sw-best">
      <b>★ {t("swBestSetTitle")}</b>
      <div className="sw-best-goal"><span>{colLabel(t, study, "#goal")}</span><b>{show("#goal")}</b></div>
      {extra.map((n) => <div key={n} className="sw-best-goal"><span>{colLabel(t, study, n)}</span><b>{show(n)}</b></div>)}
      <div className="sw-best-params">{params.map((p) => <span key={p}>{p} = <b>{show(p)}</b></span>)}</div>
      <button className="btn outline" onClick={() => useSweeps.getState().setView({ pinned: best, step: "results" })}>{t("swOpenBestSet")}</button>
    </div>
  );
}
