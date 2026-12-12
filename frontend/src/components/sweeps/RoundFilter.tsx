/* EV0f (owner, 2026-12-12: "rounds filter / colour Data and Results"): a study table's runs of every round are one table
   with a `round` column - *Round: All ▾* keeps one round's runs (the table's row filter, `round == k`: one Undo, and
   Data and Results both follow). Shown only when the table has rounds; a row filter typed by hand that is not a round's
   is left alone (the select then says so). */
import { useT } from "../../i18n";
import { useSweeps, type Study } from "../../sweeps/state";
import { roundsOf } from "../../sweeps/rounds";

const ROUND = /^\s*round\s*==\s*(\d+)\s*$/;

export default function RoundFilter({ study }: { study: Study }) {
  const t = useT();
  const rounds = roundsOf(study);
  if (rounds.length < 2) return null;
  const f = study.question.rowFilter ?? "";
  const m = ROUND.exec(f);
  const value = !f ? "" : m ? m[1] : "own";
  return (
    <label className="sw-round-filter">{t("rfRound")}
      <select value={value} aria-label={t("rfRound")} data-round={value}
        onChange={(e) => useSweeps.getState().editTable({ rowFilter: e.target.value ? `round == ${e.target.value}` : undefined })}>
        <option value="">{t("rfAll", { n: rounds.length })}</option>
        {rounds.map((k) => <option key={k} value={String(k)}>{t("rfK", { k })}</option>)}
        {value === "own" && <option value="own" disabled>{t("rfOwn")}</option>}
      </select>
    </label>
  );
}
