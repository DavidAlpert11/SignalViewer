/* SWP-2 (the owner, 2026-12-28): before the best is chosen - is another place better, and is it steady? Two rounds of their own beside the
   search, offered in one line, and their answers in words (svcore/steady.py, loop.checked). */
import { fmtInt, fmtNum, useT } from "../../i18n";
import { marked } from "../../i18n/drawn";
import { useApp } from "../../store";
import { loopAct } from "../../sweeps/loopAct";
import { useStudyPanel } from "../../sweeps/studyStore";
import { changeSaid, setSaid } from "../../sweeps/steadySaid";
import type { LoopProgress } from "../../sweeps/studyTypes";

export default function BestChecks({ p, stopped }: { p: LoopProgress; stopped: boolean }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const o = p.offer, s = p.steady?.best ? p.steady : null;
  const goal = useStudyPanel((x) => x.study?.tables[0]?.objective?.expr ?? "");
  if (p.running || (!o && !s)) return null;
  const n = (x: number) => fmtInt(x, lang);
  const ask = (manual: { steady: true } | { elsewhere: true }) => () => { void loopAct(t, "next", undefined, manual); };
  return (
    <div className="rn-checks" data-steady={s ? (s.steady ? "1" : "0") : ""}>
      {!!p.checked && <p className="rn-checked">{t("bcChecked", { n: n(p.checked.sets) })}</p>}
      {s && <div className={`rn-steady${s.steady ? "" : " sw-warn-txt"}`} role="status">
        <p>{t(s.steady ? "bcSteady" : "bcNotSteady", { n: n(s.holds), of: n(s.of) })}{s.unknown > 0 && ` ${t("bcUnknown", { n: n(s.unknown) })}`}</p>
        {s.sent !== undefined && s.of < s.sent && <p>{t("rvBack", { n: n(s.of), of: n(s.sent) })}</p>}
        {s.goal && <p className="rn-steady-goal">{t("bcGoalThere", { goal: marked`\u2068${goal}\u2069`, here: marked`\u2066${fmtNum(s.goal.here, lang, 5)}\u2069`, worst: marked`\u2066${fmtNum(s.goal.worst, lang, 5)}\u2069` })}</p>}
        {s.breaks.length > 0 && <ul>{s.breaks.slice(0, 3).map((b) => <li key={`${b.column}${b.by}`} data-col={b.column}>
          {t(b.limit ? "bcBreaks" : "bcFails", { col: marked`\u2068${b.column}\u2069`, by: marked`\u2066${changeSaid(b.by, Number(s.values[b.column]))}\u2069`, limit: marked`\u2066${b.limit ?? ""}\u2069` })}</li>)}</ul>}
        {!s.steady && s.instead && <p className="rn-instead">{t("bcInstead", { set: marked`\u2066${setSaid(s.instead.values)}\u2069`, v: marked`\u2066${fmtNum(s.instead.score, lang, 5)}\u2069`, best: marked`\u2066${fmtNum(s.score ?? NaN, lang, 5)}\u2069` })}</p>}
        {!s.steady && !s.instead && <p className="card-meta">{t("bcNoInstead")}</p>}
      </div>}
      {o && !stopped && <p className="rn-offer"><span className="card-meta">{t("bcBefore")}</span>{" "}
        {!s && o.steady > 0 && <button className="btn outline sm rn-check-steady" title={t("bcSteadyTip", { list: Object.entries(o.change).map(([k, v]) => `${k} ±${fmtNum(v, "en", 3)}`).join(", ") })} onClick={ask({ steady: true })}>{t("bcAskSteady", { n: n(o.steady) })}</button>}{" "}
        <button className="btn outline sm rn-check-elsewhere" title={t("bcElsewhereTip")} onClick={ask({ elsewhere: true })}>{t("bcAskElsewhere", { n: n(o.elsewhere) })}</button></p>}
    </div>
  );
}
