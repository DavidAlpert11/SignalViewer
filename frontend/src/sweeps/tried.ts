import { numberColumns, planColumns } from "./setup";
import type { Study, TryRun } from "./studyTypes";

/** D6: the columns a tried run wrote that the study does not know: numbers, not the run's own number. */
export function newOutputs(r: TryRun, study: Study): { name: string; value: string }[] {
  const known = new Set([...planColumns(study).map((c) => c.name.toLowerCase()), ...numberColumns(study), "run", "run_id"]);
  return r.columns.map((name, i) => ({ name, value: r.sample[0]?.[i] ?? "" })).filter((c) => !known.has(c.name.toLowerCase()) && c.value.trim() !== "" && Number.isFinite(Number(c.value)));
}
