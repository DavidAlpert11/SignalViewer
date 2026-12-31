/* The rule (owner, 2026-12-31: many times one opens a file only for a small look). A recording opened on the empty plot
   (Settings - the default) costs nothing more than the file itself:
   - what the PERSON put there is an ask: a checks file beside the recording and limits on its signals are judged by
     themselves (a file too big to judge at once: the Checks mark says "not checked yet");
   - the app's own search - what stands out, the chain, the health check, "since the last one", the timeline of a big file -
     waits until it is asked for: a suggestion or a chip pressed; Checks, Compare, Investigate or the report opened;
   - plotting a signal by hand is work, not an ask (a commanded / measured pair plotted still has its own marks).
   Held by run id, in the page only: a session or a view that is restored or opened by name is not held. */
import { useApp } from "./store";

const waiting: (() => void)[] = [];

const ASKING = new Set(["log", "compare", "investigate", "report"]);

/** Hold what is heavy for these files - not where Checks and its like are open already: that is asking. */
export function holdBack(runIds: string[]) {
  if (!ASKING.has(useApp.getState().panel ?? "")) useApp.setState((s) => ({ held: [...s.held, ...runIds] }));
}
/** Runs `work` now, or once the file is asked about. */
export function whenAsked(runId: string, work: () => void) {
  if (useApp.getState().held.includes(runId)) waiting.push(work);
  else work();
}
/** A person asked: everything held comes, for every file (each place asks only for the file it shows). */
export function askNow() {
  if (!useApp.getState().held.length) return;
  useApp.setState({ held: [] });
  for (const work of waiting.splice(0)) work();
}

const checks = (tabs: { check?: unknown }[]) => tabs.filter((t) => t.check).length;
useApp.subscribe((s, was) => {
  if (s.held.length && ((s.panel !== was.panel && ASKING.has(s.panel ?? "")) || checks(s.ws.tabs) > checks(was.ws.tabs))) askNow();
});
