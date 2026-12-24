/* Each combination ran in one scenario only (T3.8): the runs as points, a colour for each scenario - there is no best over all of
   them to draw a line through. */
import { useEffect, useMemo, useState } from "react";
import { useT } from "../../i18n";
import { category } from "../../sweeps/colors";
import { decodeCol } from "../../sweeps/decode";
import type { Col } from "../../sweeps/model";
import { runsPicture } from "../../sweeps/pictureOf";
import { wireQuestion, type Study } from "../../sweeps/state";
import { stripApi } from "../../sweeps/stripApi";
import OnePicture from "./OnePicture";
import SmallTable from "./SmallTable";
import type { Small } from "../../sweeps/smallTable";

const EVERY = 1_000_000;                     // no sample: every run is in the picture

export function ScenarioPicture({ study, onPick, table }: { study: Study; onPick: (i: number) => void; /** each table at each scenario, under it */ table?: Small | null }) {
  const t = useT();
  const [runs, setRuns] = useState<Map<string, Col> | null>(null), [err, setErr] = useState("");
  const at = study.answer?.sets;
  useEffect(() => {
    let live = true;
    stripApi.shown(study.tableId, wireQuestion(study), "all", { runs: true, cap: EVERY, over: "sample" })
      .then((r) => { if (live) setRuns(new Map(r.runs.columns.map((c) => [c.name, decodeCol(c, "run")] as [string, Col]))); }).catch((e) => { if (live) setErr((e as Error).message); });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once per answer
  }, [at]);
  const p = useMemo(() => (runs ? runsPicture(t, study, runs) : null), [t, study, runs]);
  return (
    <section className="fr-card fr-fig" data-testid="sw-picture">
      {table && <SmallTable table={table} onPick={onPick} />}
      {p ? <><h2>{p.title}</h2><p className="fr-small op-key">{p.key.map((v, i) => <span key={v}><i style={{ background: category(i) }} aria-hidden="true" /> <bdi dir="ltr">{p.of} {v}</bdi></span>)}</p>
        <OnePicture picture={p.picture} label={p.title} onPick={(i) => { if (i >= 0) onPick(i); }} /></> : <p className="empty-note">{err || t(runs ? "swNoAxes" : "rvReading")}</p>}
    </section>
  );
}
