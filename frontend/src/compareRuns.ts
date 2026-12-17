/* IV4: two (or more) runs of one system need no join to be compared (owner, 2026-12-17) - the Join question's
   *Runs of one system* answer points here. One place for the comparison of runs to open from. */
import { useApp } from "./store";

/** Open the comparison of the runs `a` with the runs `b` (run ids). IV5 screen: opens the divergence mode ("where they
 *  parted") of What changed with these runs; until it exists, the Investigate panel, where What changed starts. */
export function openWhereTheyParted(a: string[], b: string[]) {
  void a; void b;          // IV5 screen: hand these to the divergence mode
  useApp.setState({ panel: "investigate" });
}
