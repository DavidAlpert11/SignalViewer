/* A recording opened on the empty plot (Settings - the default) costs nothing more than the file itself: what is heavy
   for it - the chain, what stands out, the health check, "since the last one", the timeline of a big file - waits until it
   is asked for: a suggestion pressed, Checks opened, a report (owner, 2026-12-31: many times one opens a file only for a
   small look). Held by run id, in the page only: a session or a view that is restored or opened by name is not held. */
import { useApp } from "./store";

const waiting: (() => void)[] = [];

/** Hold what is heavy for these files - not where Checks is open already: that is asking. */
export function holdBack(runIds: string[]) {
  if (useApp.getState().panel !== "log") useApp.setState((s) => ({ held: [...s.held, ...runIds] }));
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
  if (s.held.length && ((s.panel === "log" && was.panel !== "log") || (s.panel === "report" && was.panel !== "report") || checks(s.ws.tabs) > checks(was.ws.tabs))) askNow();
});
