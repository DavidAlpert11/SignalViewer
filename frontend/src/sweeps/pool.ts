/* EV1: the envelope as a pool, as the page sees it - counted by the server (svcore/run_pool.py, /api/sweeps/pool),
   never listed here: Columns' tiles and counts, and what round 1 takes (Next runs). Asked again a moment after the
   envelope, the links, the conditions, the scenarios, the rounds or the pick change. */
import { useEffect, useState } from "react";
import { studyApi } from "./studyApi";
import { useStudyPanel } from "./studyStore";
import type { RoundPick, PoolSummary, Study } from "./studyTypes";

/** What changes the pool's answer (the rest of the study does not). */
const poolKey = (s: Study, pick: RoundPick | null | undefined): string => JSON.stringify([
  s.shared, s.search, s.monte_carlo, s.start?.scenarios, s.start?.ranges, s.demo?.scenarios, s.next?.scenarios, s.tables.map((t) => [t.id, t.rename, t.roles]),
  (s.history ?? []).map((h) => [h.proposals?.length ?? 0, h.proposals?.filter((p) => p.state === "done" || p.state === "failed").length ?? 0]), pick ?? null]);

export function usePool(study: Study | null, path: string | null, pick?: RoundPick | null, preview = 0): { pool: PoolSummary | null; error: string | null } {
  const [out, setOut] = useState<{ pool: PoolSummary | null; error: string | null }>({ pool: null, error: null });
  // (a round that ended: also the runs that wrote nothing ran, and their state in the study stays "sent")
  const ended = useStudyPanel((s) => (s.loopProgress?.running ? "" : `${s.loopProgress?.round ?? 0}/${s.loopProgress?.computed_on?.failed ?? 0}/${s.loopProgress?.computed_on?.not_run ?? 0}`));
  const key = study ? `${poolKey(study, pick)}|${ended}` : "";
  useEffect(() => {
    if (!study || !(study.shared?.length || Object.keys(study.search?.params ?? {}).length)) { setOut({ pool: null, error: null }); return; }
    let live = true;
    const timer = window.setTimeout(() => {
      studyApi.pool({ study, ...(path ? { study_path: path } : {}) }, pick, preview)
        .then((r) => { if (live) setOut({ pool: r, error: null }); })
        .catch((e: unknown) => { if (live) setOut({ pool: null, error: e instanceof Error ? e.message : String(e) }); });
    }, 250);
    return () => { live = false; window.clearTimeout(timer); };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the key holds what the answer depends on
  }, [key, path, preview]);
  return out;
}

/** Over this many runs in one round the card warns (owner's spec, EV1). */
export const MANY_RUNS = 10000;
