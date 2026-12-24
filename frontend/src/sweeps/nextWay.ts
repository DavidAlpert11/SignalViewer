/* How the next round is chosen, written into the study (NextChoice's list, and *Run all that are left* beside the answer). */
import { aroundBest } from "./around";
import { setNext } from "./setup";
import type { Strategy, Study } from "./studyTypes";

export type Way = Strategy | "typed" | "around" | "star";
/** *All that are left*: every combination typed that no round was sent for (svcore/typed_left.py). */
export const isLeft = (s: Study | null | undefined): boolean => s?.next?.strategy === "left";

/** typed: values were typed since the last round, as the table says. */
export function chooseWay(s: Study, v: Way, typed = false): Study {
  const x = aroundBest(s, v === "around" || v === "star");
  const next = { ...(v === "typed" || v === "around" || v === "star" ? x : setNext(x, { strategy: v })).next };
  delete next.not_typed;
  const last = x.history?.at(-1), values = Object.fromEntries(Object.entries(x.search?.params ?? {}).map(([n, p]) => [n, p.text ?? ""]));
  // chosen after values were typed: the choice holds (values typed after it win again). Known here too when the table
  // has not said yet that they changed
  if (v !== "typed" && last && (typed || (last.typed && Object.keys(values).some((n) => n in last.typed! && last.typed![n] !== values[n])))) next.not_typed = { round: last.round, values };
  return { ...x, next };
}
