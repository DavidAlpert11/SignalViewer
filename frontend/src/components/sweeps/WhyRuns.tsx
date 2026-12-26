/* C3: the runs with no result, each once by its newest send - its number, its table when there are several, its values and the reason (svcore/whole.no_result):
   as many as the sentence it stands under counts. */
import { useEffect, useState } from "react";
import { useT } from "../../i18n";
import { useStudyPanel } from "../../sweeps/studyStore";
import { notifyError } from "../../sweeps/notify";
import { studyApi } from "../../sweeps/studyApi";
import { useRunWhy } from "../../sweeps/runWhy";
import type { NoResult } from "../../sweeps/studyTypes";
import { setText } from "../../sweeps/stripText";

const MOST = 50;
export default function WhyRuns({ rounds, table, onClose }: { rounds: number[]; /** of this table of the study alone */ table?: string; onClose: () => void }) {
  const t = useT();
  const path = useStudyPanel((x) => x.path), tables = useStudyPanel((x) => x.study?.tables);
  const why = useRunWhy();
  const key = rounds.join();
  const [got, setGot] = useState<NoResult[] | null>(null);
  useEffect(() => {
    let live = true;
    studyApi.noResult(path, key.split(",").map(Number), table).then((x) => { if (live) setGot(x.runs); }).catch((e) => { if (live) { setGot([]); notifyError(e); } });
    return () => { live = false; };
  }, [key, path, table]);
  const many = !table && (tables?.length ?? 0) > 1, name = (id: string) => tables?.find((x) => x.id === id)?.name || id;
  return (
    <div className="tp-panel tp-why-runs" role="region" aria-label={t("tpWhyTitle")}>
      <div className="tp-panel-head"><b>{t("tpWhyTitle")}</b><button className="iconbtn sm" aria-label={t("close")} onClick={onClose}>×</button></div>
      {!got ? <span className="hint">{t("swReading")}</span> : !got.length ? <span className="hint">{t("tpWhyNone")}</span> : (
        <div className="tp-scroll"><table className="sw-table"><thead><tr><th>{t("tpWhyRun")}</th><th>{t("tpDtRound")}</th>{many && <th>{t("nrTable")}</th>}<th /><th>{t("tpWhyReason")}</th></tr></thead>
          <tbody>{got.slice(0, MOST).map((x) => <tr key={`${x.table}/${x.round}/${x.run_index}`}><td className="num">{x.run_index}</td><td className="num">{x.round}</td>{many && <td><bdi>{name(x.table)}</bdi></td>}
            <td><bdi dir="ltr">{setText(x.values)}</bdi></td><td>{why(x)}</td></tr>)}</tbody></table>
          {got.length > MOST && <span className="hint">{t("tpWhyMore", { n: got.length - MOST })}</span>}</div>)}
    </div>
  );
}
