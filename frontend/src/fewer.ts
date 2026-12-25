/* H (decided 2026-12-25, after five people who saw only the screen): a tool stands on the screen when it works on the
   data open NOW, or is needed in the first minute; what is ON and alters the picture always stays; the rest comes with
   its data, or is found in a fold and in Ctrl+K under its own name. One place says which data calls for what.
   `unfolded` (ui state): asked for by name in this session - it stays then. */
import { useApp, type AppState } from "./store";
import type { RunInfo } from "./api";
import { isMessageLog } from "./messages";
import { detectObjects } from "./objectDetect";
import { dataRuns } from "./names";

export type Tool = "messages" | "cases" | "matrix" | "instruments" | "instrumentsNow" | "step" | "lane" | "rates";

export const unfold = (tool: Tool) => useApp.setState((s) => (s.unfolded[tool] ? s : { unfolded: { ...s.unfolded, [tool]: true } }));

/** Messages: a log or a recording made of messages, a byte stream found in a file (`msgFound`, shell/DataCalls.tsx), a
 *  stream defined in this work, or a link. */
export const wantsMessages = (s: Pick<AppState, "runs" | "ws" | "msgFound" | "mavlink" | "rawlink" | "unfolded" | "panel">): boolean =>
  s.panel === "messages" || !!s.unfolded.messages || s.msgFound || !!s.ws.messageStreams?.length || !!s.mavlink?.running || !!s.rawlink?.running
  || s.runs.some((r) => isMessageLog(r));

/** Cases and the runs matrix: with a second run - or a case already kept in this work. */
export const manyRuns = (s: Pick<AppState, "runs">): boolean => dataRuns(s.runs).length > 1;
export const wantsCases = (s: Pick<AppState, "runs" | "ws" | "unfolded" | "caseOpen">): boolean =>
  manyRuns(s) || !!s.ws.cases?.length || !!s.caseOpen || !!s.unfolded.cases;
export const wantsMatrix = (s: Pick<AppState, "runs" | "unfolded">): boolean => manyRuns(s) || !!s.unfolded.matrix;

const SPEED = /(^|[^a-z])(airspeed|groundspeed|speed|spd|ias|tas|velocity|vel)([^a-z]|$)/i;
/** Instruments: an attitude or a speed the app recognises in the file, tiles the user chose, or data arriving live. */
export const wantsInstruments = (run: RunInfo, s: Pick<AppState, "ws" | "streaming" | "unfolded">): boolean =>
  s.streaming || !!s.unfolded.instruments || !!s.ws.instruments?.length || !!s.ws.glance?.length
  || run.signals.some((x) => !x.labels && SPEED.test(x.name.replace(/([a-z])([A-Z])/g, "$1 $2")))
  || detectObjects(run).candidates.some((c) => c.attitude !== "none");
