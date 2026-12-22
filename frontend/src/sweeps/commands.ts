/* SM-E3: the commands of a study's first runs, for Run settings (the command) and Columns (the files of its variables). */
import { useEffect, useState } from "react";
import { studyApi } from "./studyApi";
import { useStudyPanel } from "./studyStore";
import type { CommandPreview as Preview, Study } from "./studyTypes";

/** What changes the commands (the rest of the study does not). */
const keyOf = (s: Study): string => JSON.stringify([s.launcher, s.shared, s.search, s.monte_carlo, s.start, s.next?.scenarios, s.next?.folder,
  s.tables.map((t) => [t.id, t.rename, t.roles, t.params_template]), s.history?.length ?? 0]);

/** The commands of the first runs as the server would start them, asked again when what they depend on changes. */
export function useCommands(on = true): { key: string; p: Preview | null; error: string | null } {
  const study = useStudyPanel((x) => x.study);
  const path = useStudyPanel((x) => x.path);
  const [out, setOut] = useState<{ p: Preview | null; error: string | null }>({ p: null, error: null });
  const key = on && study?.launcher?.submit?.length ? keyOf(study) : "";
  useEffect(() => {
    if (!key || !study) { setOut({ p: null, error: null }); return; }
    let live = true;
    const timer = window.setTimeout(() => {
      studyApi.commands({ study, ...(path ? { study_path: path } : {}) })
        .then((p) => { if (live) setOut({ p, error: null }); })
        .catch((e: unknown) => { if (live) setOut({ p: null, error: e instanceof Error ? e.message : String(e) }); });
    }, 300);
    return () => { live = false; window.clearTimeout(timer); };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the key holds what the answer depends on
  }, [key, path]);
  return { key, ...out };
}
