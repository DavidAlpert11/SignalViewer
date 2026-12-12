/* EV0f: a study table's rounds - its `round` column (svcore/launcher.py writes it; older files get it from their folder). */
import type { Study } from "./state";

/** The rounds of a table (its `round` column's values), or none. */
export const roundsOf = (study: Study): number[] => {
  const c = study.columns.find((x) => x.name === "round" && x.kind === "number");
  return [...new Set((c?.values ?? []).map(Number).filter(Number.isFinite))].sort((a, b) => a - b);
};
