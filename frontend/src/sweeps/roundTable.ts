/* RN-2: the table of Next runs as the page asks for it - the round about to be sent (made by the server from the study as
   it is now, a page at a time, nothing written) and the last round sent (its runs' states, polled while it runs). */
import { useEffect, useMemo, useState } from "react";
import { studyApi } from "./studyApi";
import { starredOf, useStudyPanel } from "./studyStore";
import type { RoundTable, SentTable, Study } from "./studyTypes";

export const PAGE = 100;
export type View = "next" | "sent";

/** What the round is made of (the rest of the study does not change it). The rounds so far: how many, and what came back. */
const keyOf = (s: Study): string => JSON.stringify([s.shared, s.search, s.options, s.monte_carlo, s.start, s.next, s.combine, s.demo,
  s.tables.map((t) => [t.id, t.paths, t.rename, t.roles, t.drop, t.constraints, t.objective, t.aggregate, t.fill, t.only]),
  s.not_counted, s.by_number, s.left_out, s.gone_on_without,
  s.history?.length ?? 0, s.history?.at(-1)?.proposals.map((p) => p.state[0]).join("")]);

/** The last round sent (0: none). A round just started is in the study's file before the page reads it again. */
export const useSentRound = (): number => useStudyPanel((x) => (x.loopProgress?.running ? x.loopProgress.round : x.study?.history?.at(-1)?.round ?? 0));

export interface NextTable { t: RoundTable | null; busy: boolean; error: string; ask: () => Promise<void> }

/** The round about to be sent. While a new answer is on its way the last one stays shown (`busy`). */
export function useNextTable(page: number, again = 0): NextTable {
  const study = useStudyPanel((x) => x.study);
  const path = useStudyPanel((x) => x.path);
  const at = useStudyPanel((x) => `${x.loopProgress?.running ? 1 : 0}|${x.loopProgress?.points.length ?? 0}|${x.loopProgress?.round ?? 0}`);
  const [out, setOut] = useState<{ id: string; t: RoundTable | null; error: string }>({ id: "", t: null, error: "" });
  const made = useMemo(() => (study ? keyOf(study) : ""), [study]);
  const key = made && `${made}|${path}|${at}|${page}|${again}`;
  const req = (): { study: Study; study_path?: string } => ({ study: study!, ...(path ? { study_path: path } : {}) });
  const load = (ask: boolean) => studyApi.round(req(), { offset: page * PAGE, limit: PAGE }, ask);
  useEffect(() => {
    if (!key || !study) return;
    let live = true;
    const timer = window.setTimeout(() => {
      load(false).then((t) => { if (live) setOut({ id: key, t, error: "" }); })
        .catch((e: unknown) => { if (live) setOut({ id: key, t: null, error: e instanceof Error ? e.message : String(e) }); });
    }, 120);
    return () => { live = false; window.clearTimeout(timer); };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the key holds what the answer depends on
  }, [key]);
  const ask = async () => { const t = await load(true); setOut({ id: key, t, error: "" }); };
  return { t: out.t, busy: out.id !== key, error: out.error, ask };
}

/** The last round sent: read again every 1.5 s while it runs. again: a number that changes when it must be read anew. */
export function useSentTable(on: boolean, page: number, only: "" | "failed" | "starred", again: number): { t: SentTable | null; error: string } {
  const path = useStudyPanel((x) => x.path);
  const running = useStudyPanel((x) => !!x.loopProgress?.running);
  const at = useStudyPanel((x) => `${x.study?.history?.length ?? 0}|${x.loopProgress?.points.length ?? 0}`);
  const [out, setOut] = useState<{ t: SentTable | null; error: string }>({ t: null, error: "" });
  // (the stars are the page's, saved or not: it says which runs)
  const round = out.t?.round ?? 0;
  const stars = useStudyPanel((x) => (only === "starred" ? starredOf(x.study, round).join(",") : ""));
  const live = running || !!out.t?.live;
  useEffect(() => {
    if (!on || !path) return;
    let here = true, timer = 0;
    const tick = async () => {
      try { const t = await studyApi.roundSent(path, { offset: page * PAGE, limit: PAGE }, only === "failed" ? only : "", only === "starred" ? stars.split(",").filter(Boolean).map(Number) : undefined); if (here) setOut({ t, error: "" }); }
      catch (e) { if (here) setOut((o) => ({ t: o.t, error: e instanceof Error ? e.message : String(e) })); }
      if (here && live) timer = window.setTimeout(() => { void tick(); }, 1500);
    };
    void tick();
    return () => { here = false; window.clearTimeout(timer); };
  }, [on, path, page, only, stars, live, at, again]);
  return out;
}
