/* W4: a round around one combination - its inputs, each with the new values beside it and a tick: an input unticked stays as it is
   ("azimuth 100, 130 · distance 1375 · gain 1.6 ☐"). The values are the server's (svcore/around.py). */
import { joined, marked } from "../../i18n/drawn";
import { useT, type TKey } from "../../i18n";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { setWords, tickInput } from "../../sweeps/around";
import { iso } from "../../sweeps/runWhy";
import type { Around } from "../../sweeps/studyTypes";

export function AroundInputs({ a }: { a: Extract<Around, { mode: "one" }> }) {
  const t = useT();
  const off = (a.inputs ?? []).filter((x) => !x.on).map((x) => x.column);
  const not = useStudyPanel((x) => x.study?.next?.around?.not) ?? off;        // the ticks as the study says them now: the server's answer follows
  const all = a.inputs ?? [], some = all.filter((x) => x.values.length), rest = all.filter((x) => !x.values.length);
  if (!some.length || !a.values) return null;
  const ltr = (x: string) => marked`\u2066${x}\u2069`, on = some.filter((x) => x.on), fresh = on.filter((x) => x.new.length);
  const allNew = on.every((x) => x.new.length === x.values.length);
  const why = (x: (typeof all)[number]) => (x.why ? t(`rvWhy_${x.why}` as TKey) : "");
  return (
    <div className="rn-around" role="group" aria-label={t("rvAroundInputs", { values: "" })}>
      <span className="card-meta">{t(a.best ? "rvAroundInputs" : "rvAroundInputsOf", { values: ltr(setWords(a.values)) })}</span>
      {some.map((x) => (
        <label key={x.column} className="su-check" data-col={x.column} title={joined([...x.beyond.map((v) => t("rvAroundBeyond", { value: iso(v) })), t("rvAroundTick", { column: iso(x.column) })], "\n")}>
          <input type="checkbox" checked={!not.includes(x.column)} onChange={(e) => { const v = e.target.checked; editStudy((s) => tickInput(s, x.column, v, off)); }} /> <bdi dir="ltr">{x.column} {x.values.join(", ")}</bdi></label>))}
      {fresh.length > 0 && <span className="card-meta rn-around-new">{allNew ? t("rvAroundNewAll") : t("rvAroundNew", { values: ltr(fresh.map((x) => `${x.column} ${x.new.join(", ")}`).join("; ")) })}</span>}
      {all.filter((x) => x.failed.length).map((x) => <span key={x.column} className="card-meta">{t("rvAroundFailed", { column: iso(x.column), value: iso(x.failed.join(", ")) })}</span>)}
      {rest.length > 0 && <span className="card-meta" title={rest.map((x) => `${x.column}: ${why(x)}`).join("\n")}>{t("rvAroundStay", { list: ltr(rest.map((x) => x.column).join(", ")) })}</span>}
    </div>);
}
