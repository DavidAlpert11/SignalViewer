import { useEffect, useState } from "react";
import { studyApi } from "./studyApi";
import { useStudyPanel } from "./studyStore";
import type { LoopProgress, RoundReport } from "./studyTypes";

/** The last round's report, read once when it ends or its choice changes (while it runs, the table under it polls). */
export function useLastReport(p: LoopProgress | null): RoundReport | null {
  const path = useStudyPanel((x) => x.path);
  const last = useStudyPanel((x) => x.study?.history?.at(-1)?.round ?? 0);
  const key = path && last && !p?.running ? `${path}|${last}|${p?.points.length ?? 0}|${p?.computed_on?.back ?? ""}|${(p?.warnings ?? []).map((w) => w.code).join()}` : "";
  const [got, setGot] = useState<{ key: string; r: RoundReport | null }>({ key: "", r: null });
  useEffect(() => {
    if (!key) return;
    let live = true;
    studyApi.status(path, false).then((st) => { if (live) setGot({ key, r: st.report ?? null }); }).catch(() => { /* no report: nothing to say */ });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the key holds the path
  }, [key]);
  return got.key === key ? got.r : null;
}
