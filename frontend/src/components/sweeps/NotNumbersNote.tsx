/* Cells that are not numbers in a column of numbers ("not measured", "ERR"): read as empty, so their rows have no result.
   Said on Columns and on Results until it is answered - a message that passes is not seen by who looks away (RB-1). */
import { joined, marked } from "../../i18n/drawn";
import { useT } from "../../i18n";
import { asksOfText } from "../../sweeps/view";
import { stem } from "../../sweeps/stripText";
import { useSweeps, type Study } from "../../sweeps/state";

const FEW = 4;

export default function NotNumbersNote({ study }: { study: Study }) {
  const t = useT();
  const cells = study.summary.notNumbers ?? [], key = JSON.stringify(cells);
  if (!asksOfText(study)) return null;
  return (
    <p className="sw-warn sw-not-numbers" role="status" data-testid="sw-not-numbers">
      {joined(cells.slice(0, FEW).map((c) => t(c.n === 1 ? "swNotNumbers1" : "swNotNumbers", { n: c.n, column: marked`\u2068${c.column}\u2069${c.table ? marked` (\u2068${stem(c.table)}\u2069)` : ""}`, first: marked`\u2068${c.first}\u2069`, row: c.row })), " ")}
      {cells.length > FEW && ` ${t("swNotNumbersMore", { n: cells.length - FEW })}`}{" "}
      <button className="btn outline sm" data-act="not-numbers-ok" onClick={() => useSweeps.getState().setView({ notNumbersOk: key })}>{t("swNotNumbersOk")}</button></p>
  );
}
