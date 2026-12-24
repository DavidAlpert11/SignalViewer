/* Each combination ran in one scenario only (T3.8): the runs as points, a colour for each scenario - there is no best over all of
   them to draw a line through. */
import { useEffect, useMemo, useState } from "react";
import { useT } from "../../i18n";
import { category } from "../../sweeps/colors";
import { decodeCol } from "../../sweeps/decode";
import type { Col, Concluded } from "../../sweeps/model";
import { runsPicture } from "../../sweeps/pictureOf";
import { wireQuestion, type Study } from "../../sweeps/state";
import { stripApi } from "../../sweeps/stripApi";
import OnePicture from "./OnePicture";
import SmallTable from "./SmallTable";
import AtPick from "./AtPick";
import { useScreen } from "../../sweeps/screen";
import type { Small } from "../../sweeps/smallTable";

const EVERY = 1_000_000;                     // no sample: every run that counts is in the picture, and no other (the rows of the answer the headline is of)

export function ScenarioPicture({ study, onPick, table, chosen = -1, title }: { /** the picture's title, and by its input what it goes along (W9) */ title?: Concluded[]; /** the chosen one's number: ✓ in the picture */ chosen?: number; study: Study; onPick: (i: number) => void; /** each table at each scenario, under it */ table?: Small | null }) {
  const t = useT();
  const [runs, setRuns] = useState<Map<string, Col> | null>(null), [err, setErr] = useState("");
  const sets = study.answer?.sets, { at = null } = useScreen(study.tableId);
  useEffect(() => {
    let live = true;
    stripApi.shown(study.tableId, wireQuestion(study), "counted", { runs: true, cap: EVERY, over: "sample" })
      .then((r) => { if (live) setRuns(new Map(r.runs.columns.map((c) => [c.name, decodeCol(c, "run")] as [string, Col]))); }).catch((e) => { if (live) setErr((e as Error).message); });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once per answer
  }, [sets]);
  const p = useMemo(() => (runs ? runsPicture(t, study, runs, at, chosen, title) : null), [t, study, runs, at, chosen, title]);
  return (
    <section className="fr-card fr-fig" data-testid="sw-picture" data-points={p && p.picture.kind === "xy" ? Array.from(p.picture.dots.y).filter(Number.isFinite).length : undefined}>
      {table && <SmallTable table={table} onPick={onPick} />}
      {p ? <><div className="fr-figbar"><h2>{p.title}</h2><AtPick study={study} /></div><p className="fr-small op-key">{!p.key.length && <><span><i className="in" aria-hidden="true" /> {t("rvKeyIn")}</span><span><i className="out" aria-hidden="true" /> {t("rvKeyOut")}</span></>}{p.key.map((v, i) => <span key={v}><i style={{ background: category(i) }} aria-hidden="true" /> <bdi dir="ltr">{p.of} {v}</bdi></span>)}</p>
        <OnePicture picture={p.picture} label={p.title} onPick={(i) => { if (i >= 0) onPick(i); }} /></> : <p className="empty-note">{err || t(runs ? "swNoAxes" : "rvReading")}</p>}
    </section>
  );
}
