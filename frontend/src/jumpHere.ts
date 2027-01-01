/* Why did this signal jump here: the backend's answer (svcore/jump_here.py) in words - one place, for the view that lists it and for any other that draws it.
   "Before" is all that is ever said. A word of strength (more often than chance) comes from the backend's rule alone. */
import type { JumpCandidate, JumpChange, JumpHere } from "./api";
import { fmtNum, type Lang, type useT } from "./i18n";
import { ltrIn, nameIn } from "./i18n/drawn";
import { momentText } from "./moment";

type T = ReturnType<typeof useT>;
export const GROUPS = ["before", "with", "cannotTell", "after"] as const;
export const GROUP_KEY = { before: "whBefore", with: "whWith", after: "whAfter", cannotTell: "whCannotTell" } as const;

const n3 = (v: number, lang: Lang) => ltrIn(fmtNum(v, lang, 3));
/** A moment, with as many digits as its band leaves it. */
const at = (v: number, lang: Lang) => momentText(v, lang);
const roughly = (x: JumpChange) => x.why !== "sample";

/** What the signal did: the headline. */
export function jumpSaid(t: T, lang: Lang, name: string, x: JumpChange): string {
  const p = { name: nameIn(name), t: at(x.t, lang) };
  if (x.kind === "spike") return x.samples === 1 ? t("whSpikeOne", { ...p, size: n3(x.size, lang) }) : t("whSpike", { ...p, n: x.samples, size: n3(x.size, lang) });
  if (x.kind === "state") return t("whState", { ...p, a: n3(x.before, lang), b: n3(x.after, lang) });
  if (x.kind === "ramp") return t(x.size > 0 ? "whRamp" : "whRampDown", { ...p, size: n3(Math.abs(x.size), lang), rise: n3(x.rise, lang) });
  return t("whStep", { ...p, size: n3(x.size, lang) });
}

/** Everything else there is to say of the jump itself. */
export function jumpNotes(t: T, lang: Lang, r: JumpHere): string[] {
  const j = r.jump;
  if (!j) return [];
  return [
    roughly(j) ? t("whBand", { lo: at(j.lo, lang), hi: at(j.hi, lang) }) : "",
    j.drift ? t("whDrift", { t: at(j.drift.from, lang), by: n3(j.drift.by, lang) }) : "",
    j.cameBack ? t("whCameBack", { t: at(j.cameBack.t, lang) }) : "",
  ].filter(Boolean);
}

/** There is nothing to ask about here, and why. */
export const noneSaid = (t: T, lang: Lang, r: JumpHere): string =>
  t(`whNone_${r.none ?? "none"}`, { name: nameIn(r.about.name), t: at(r.at ?? 0, lang) });

/** When it moved, beside the jump. */
export function relSaid(t: T, lang: Lang, x: JumpCandidate): string {
  const s = n3(Math.abs(x.rel), lang);
  if (x.group === "before" || x.group === "after") return t(x.group === "before" ? "whRelBefore" : "whRelAfter", { s });
  if (x.why === "clock") return "";
  // the two at one time, as far as it is known: never "0 s away", which would say that it is known
  const apart = Math.max(Math.abs(x.relLo), Math.abs(x.relHi));
  return x.group === "with" || x.rel === 0 ? (apart ? t("whRelWith", { s: n3(apart, lang) }) : t("whRelSame")) : t("whRelNear", { s });
}

/** Why its place cannot be told: said of whichever of the two times is known the worst. */
export function whySaid(t: T, lang: Lang, r: JumpHere, x: JumpCandidate): string {
  if (x.group !== "cannotTell" || !x.why || !r.jump) return "";
  if (x.why === "clock") return t("whWhy_clock");
  if (x.why === "smoothed") return t("whWhy_smoothed", { name: nameIn(r.about.name) });
  const own = x.change.hi - x.change.lo >= r.jump.hi - r.jump.lo;
  const c = own ? x.change : r.jump;
  return t(`whWhy_${x.why}`, { name: nameIn(own ? x.name : r.about.name), s: n3(c.hi - c.lo, lang), lo: at(c.lo, lang), hi: at(c.hi, lang) });
}

/** Before how many of the jumps, and how often without one; with one jump there is nothing to say of it. */
export function countSaid(t: T, x: JumpCandidate): string {
  const { k, n, without, said } = x.count;
  if (said === "one" || n < 2) return "";
  if (!k) return "";                                     // (before none of them: where it stands says it, and "never without one" would contradict it)
  const head = t(({ both: "whBoth", count: "whCount", more: "whMore", every: "whEvery", steady: "whSteady" } as const)[said as "both"], { k, n });
  return `${head}; ${without === 0 ? t("whNever") : without === 1 ? t("whWithoutOne") : t("whWithout", { w: without })}`;
}

const ALSO_KEY = { before: "whAlsoBefore", with: "whAlsoWith", after: "whAlsoAfter", cannotTell: "whAlsoNear" } as const;
/** What else the same signal did near the jump (its way back after a rise), how much and which way: not hidden behind the one it is listed by. */
export const alsoSaid = (t: T, lang: Lang, x: JumpCandidate): string => (x.also.length && x.why !== "clock"
  ? t("whAlso", { list: x.also.map((a) => t(a.rel === 0 ? "whAlsoWith" : ALSO_KEY[a.group], { size: n3(a.size, lang), s: n3(Math.abs(a.rel), lang) })).join("; ") }) : "");

/** The names it cannot be told apart from (where the order is not told at all, or it is the same moment, it goes without saying). */
export const togetherSaid = (t: T, x: JumpCandidate): string => (x.together.length && (x.group === "before" || x.group === "after") ? t("whTogether", { names: x.together.map(nameIn).join(", ") }) : "");
