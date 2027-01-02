/* Why did this signal jump here: the backend's answer (svcore/jump_here.py) in words - one place, for the view that lists it and for any other that draws it.
   One jump tells no order (docs/dev/reviews/2_0/spread_trial3.md): *moved before it* is said only of what came before every jump of 3 or more (`movedBefore`); of all else
   what the recording shows, *first seen* before or after it. A word of strength (more often than chance) comes from the backend's rule alone. The command line says the same: signalviewer/investigation.py. */
import type { JumpCandidate, JumpChange, JumpHere } from "./api";
import { fmtNum, type Lang, type useT } from "./i18n";
import { changed, joined, ltrIn, nameIn } from "./i18n/drawn";
import { momentText } from "./moment";

type T = ReturnType<typeof useT>;
export const GROUPS = ["before", "with", "cannotTell", "after"] as const;
export const GROUP_KEY = { before: "whBefore", with: "whWith", after: "whAfter", cannotTell: "whCannotTell" } as const;

/** It came before this jump and before every other like it, 3 or more of them, by more than chance - the backend's own count, and at none of them only seen first by too little to be an order. */
export const movedBefore = (x: JumpCandidate): boolean => x.group === "before" && x.count.every && !x.count.close;

/** A group's heading: what is said of all its rows. */
export const groupKey = (group: (typeof GROUPS)[number], rows: JumpCandidate[]) => (group === "before" && rows.every(movedBefore) ? "whBeforeAll" : GROUP_KEY[group]);

const n3 = (v: number, lang: Lang) => ltrIn(fmtNum(v, lang, 3));
/** A moment, with as many digits as its band leaves it. */
const at = (v: number, lang: Lang) => momentText(v, lang);
const roughly = (x: JumpChange) => x.why !== "sample";

/** A level, with so many digits. */
export const plainLevel = (v: number, lang: Lang, digits: number) => { const a = Math.abs(v); return a >= 1e6 || a && a < 1e-3 ? String(Number(v.toPrecision(digits))) : fmtNum(v, lang, digits); };
/** When a change began: its moment where that is known to its own sample, else the two times it lies between. */
export const whenSaid = (t: T, lang: Lang, x: JumpChange): string => (x.lo === x.hi || x.why === "sample" && x.hi - x.lo < 0.05 ? t("spAt", { t: at(x.t, lang) }) : t("whBetween", { lo: at(x.lo, lang), hi: at(x.hi, lang) }));

/** What the signal did: the headline. */
export function jumpSaid(t: T, lang: Lang, name: string, x: JumpChange, labels?: Record<string, string>): string {
  const p = { name: nameIn(name), t: at(x.t, lang) };
  if (x.kind === "spike") return x.samples === 1 ? t("whSpikeOne", { ...p, size: n3(x.size, lang) }) : t("whSpike", { ...p, n: x.samples, size: n3(x.size, lang) });
  if (x.kind === "state") return t("whState", { ...p, a: nameIn(labels?.[String(x.before)] ?? n3(x.before, lang)), b: nameIn(labels?.[String(x.after)] ?? n3(x.after, lang)) });
  if (x.kind === "ramp") return t(x.size > 0 ? "whRamp" : "whRampDown", { ...p, size: n3(Math.abs(x.size), lang), rise: n3(x.rise, lang) });
  return t("whStep", { ...p, size: n3(x.size, lang) });
}

/** Everything else there is to say of the jump itself. */
export function jumpNotes(t: T, lang: Lang, r: JumpHere): string[] {
  const j = r.jump;
  if (!j) return [];
  const ago = r.looked?.ago;
  return [
    ago ? r.looked?.goesOn ? t(j.size < 0 ? "whGoesOnDown" : "whGoesOn") : t("whOnItsWay", { s: n3(ago, lang) }) : "",
    roughly(j) ? t("whBand", { lo: at(j.lo, lang), hi: at(j.hi, lang) }) : "",
    j.drift ? t("whDrift", { t: at(j.drift.from, lang), by: n3(j.drift.by, lang) }) : "",
    j.cameBack ? t("whCameBack", { t: at(j.cameBack.t, lang) }) : "",
  ].filter(Boolean);
}

/** There is nothing to ask about here, and why. */
export const noneSaid = (t: T, lang: Lang, r: JumpHere): string =>
  t(`whNone_${r.none ?? "none"}`, { name: nameIn(r.about.name), t: at(r.at ?? 0, lang), to: at(r.until ?? 0, lang), x: n3(r.shakes ?? 0, lang) });

/** When it moved, beside the jump. */
export function relSaid(t: T, lang: Lang, x: JumpCandidate): string {
  const s = n3(Math.abs(x.rel), lang);
  if (x.group === "before" || x.group === "after") return t(x.group === "after" ? "whRelAfter" : movedBefore(x) ? "whRelMoved" : "whRelBefore", { s });
  if (x.why === "clock") return "";
  // the two at one time, as far as it is known: never "0 s away", which would say that it is known
  const apart = Math.max(Math.abs(x.relLo), Math.abs(x.relHi));
  // (one sample earlier, and no order: said, for over many jumps it is counted)
  if (x.earlier) return t("whRelEarlier");
  return x.group === "with" || x.rel === 0 ? (apart ? t("whRelWith", { s: n3(apart, lang) }) : t("whRelSame")) : t("whRelNear", { s });
}

/** Of one that is shown because nothing can be ordered: the band between the two times, and never a side it may not be on. */
export function bandSaid(t: T, lang: Lang, x: JumpCandidate): string {
  const before = -x.relLo, after = x.relHi, most = Math.max(Math.abs(before), Math.abs(after));
  // (all of it on one side, and yet no order: no more than two samples lie between the two - to say the side would be to say the order; and as much on both is *within*)
  if (!(Math.min(before, after) > 0.01 * most) || Math.abs(before - after) < 0.1 * most) return relSaid(t, lang, { ...x, group: "with", earlier: false });
  return t("whRelBetween", { b: n3(before, lang), a: n3(after, lang) });
}

/** Of the two times the candidate's is known the worst: that its place cannot be told is its own doing, not the jump's. */
const ownBand = (r: JumpHere, x: JumpCandidate) => !!r.jump && x.change.hi - x.change.lo >= r.jump.hi - r.jump.lo;

/** Why its place cannot be told: said of whichever of the two times is known the worst. */
export function whySaid(t: T, lang: Lang, r: JumpHere, x: JumpCandidate): string {
  if (x.group !== "cannotTell" || !x.why || !r.jump) return "";
  if (x.why === "clock") return t("whWhy_clock");
  if (x.why === "smoothed") return t("whWhy_smoothed", { name: nameIn(r.about.name) });
  if (x.why === "near") return t("whWhy_near");
  const own = ownBand(r, x);
  const c = own ? x.change : r.jump;
  return t(`whWhy_${x.why}`, { name: nameIn(own ? x.name : r.about.name), s: n3(c.hi - c.lo, lang), lo: at(c.lo, lang), hi: at(c.hi, lang) });
}

/** Before how many of the jumps, and how often without one; with one jump there is nothing to say of it. `none`: also that it was before none of them
 *  (on a line that is shown first; in a list, where it stands says it). */
export function countSaid(t: T, x: JumpCandidate, none = false): string {
  const { k, n, without, said } = x.count;
  if (said === "one" || n < 2) return "";
  const often = without === 0 ? t("whNever") : without === 1 ? t("whWithoutOne") : t("whWithout", { w: without });
  // a state or a set value: with how many it changed, and before how many more - the first sentence's numbers
  const { same = 0, either = 0, more, steady } = x.count;
  if (same && !more) return `${t("whSame", { same, n })}${either > same ? `, ${t("whSameFirst", { extra: either - same })}` : ""}; ${steady ? t("whSameSteady") : often}`;
  // (before none of them: "never without one" would contradict it)
  if (!k) return none ? `${t("whSeenFirst", { k, n })}${without ? `; ${without === 1 ? t("whWithoutOne") : t("whWithout", { w: without })}` : ""}` : "";
  // ("before all of its jumps" is an order, and said of no other)
  const head = t(said === "steady" ? "whSteady" : movedBefore(x) ? "whEvery" : said === "both" ? "whBoth" : more ? "whSeenFirstMore" : "whSeenFirst", { k, n });
  return `${head}; ${often}`;
}

const ALSO_KEY = { before: "whAlsoBefore", with: "whAlsoWith", after: "whAlsoAfter", cannotTell: "whAlsoNear" } as const;
/** What else the same signal did near the jump (its way back after a rise), how much and which way: not hidden behind the one it is listed by. */
export const alsoSaid = (t: T, lang: Lang, x: JumpCandidate): string => (x.also.length && x.why !== "clock"
  ? t("whAlso", { list: x.also.map((a) => t(a.rel === 0 ? "whAlsoWith" : ALSO_KEY[a.group], { size: n3(a.size, lang), s: n3(Math.abs(a.rel), lang) })).join("; ") }) : "");

const BESIDE = 4;
/** The names it cannot be told apart from (where the order is not told at all, or it is the same moment, it goes without saying): a few by name, those in `first` before the others, and how many more. */
export function togetherSaid(t: T, x: JumpCandidate, first: string[] = []): string {
  if (!x.together.length || x.group !== "before" && x.group !== "after") return "";
  const all = [...x.together.filter((n) => first.includes(n)), ...x.together.filter((n) => !first.includes(n))];
  const names = (all.length > BESIDE ? all.slice(0, BESIDE - 1) : all).map(nameIn).join(", ");
  return all.length > BESIDE ? t("whTogetherMore", { names, n: all.length - BESIDE + 1 }) : t("whTogether", { names });
}

/* ---- what to look at first: the lines the backend marked (svcore/jump_short.py), the rest folded with its counts, a repeated reason once ---- */

/** The jump's old headline, what else is known of it and what was looked at: one quiet line. */
export function factSaid(t: T, lang: Lang, r: JumpHere, name: string, labels?: Record<string, string>): string {
  const j = r.jump!, k = r.looked!;
  return joined([changed(jumpSaid(t, lang, name, j, labels), (s) => `${s}.`), ...jumpNotes(t, lang, r),
    ...(k.cut ? [t("whLookedCut", { name: nameIn(name), s: n3(j.t - k.begins, lang) })] : []),
    t("whLooked", { from: at(k.from, lang), s: n3(k.seconds, lang), to: at(k.to, lang) })], " ");
}

/** The one sentence (svcore/jump_short.py chose which). */
export function firstSaid(t: T, lang: Lang, r: JumpHere): string {
  if (!r.jump || !r.short) return noneSaid(t, lang, r);
  const { said, name, s, k, n, same, extra, none } = r.short;
  // (pointed at on its way: the time that was looked at ended as it began, before the place that was asked about)
  const early = !!r.looked?.ago;
  if (said === "nothing") return t(early ? "whNothingEarly" : "whNothing");
  if (said === "moving" && early) return t("whMovingEarly");
  // (before it here, but not before each of the others)
  const key = said === "more" && k !== n ? "moreSeen" : said;
  return t(`whFirst_${key}`, name === null ? {} : { name: nameIn(name), s: n3(s!, lang), k: k!, n: n!, same: same!, extra: extra!, none: none! });
}

export interface TopLine { head: JumpCandidate; more: JumpCandidate[] }
/** The lines shown in full, in their order, each with the others of the same entry. */
export function topLines(r: JumpHere): TopLine[] {
  const marked = GROUPS.flatMap((g) => r[g]).filter((x) => x.line);
  return marked.filter((x) => x.lead).sort((a, b) => a.line - b.line).map((head) => ({ head, more: marked.filter((x) => !x.lead && x.line === head.line) }));
}

/** The lines are the nearest of what cannot be ordered: nothing was surely before the jump or with it. */
export const nearOnly = (r: JumpHere): boolean => { const top = topLines(r); return top.length > 0 && /^(untold|chance)$/.test(r.short?.said ?? "") && top.some(({ head }) => head.group === "cannotTell") && top.every(({ head }) => (head.group === "cannotTell" || head.itself) && head.tier !== 1); };

/** Why none of these could be ordered, where it is the jump's own time that is not known: once for all of them, and not where its headline has said it
 *  (`jumpNotes`: known only roughly); the others say it on their own line. */
export function nearWhy(t: T, lang: Lang, r: JumpHere): { notes: string[]; on: (x: JumpCandidate) => string } {
  const jumps = (x: JumpCandidate) => x.why === "near" || x.why !== "smoothed" && !ownBand(r, x);
  return { notes: !r.jump ? [] : [...new Set(topLines(r).map((l) => l.head).filter((x) => jumps(x) && (x.why === "near" || !roughly(r.jump!))).map((x) => whySaid(t, lang, r, x)))], on: (x) => (jumps(x) ? "" : whySaid(t, lang, r, x)) };
}

/** What the lines are, by what the first sentence says. */
export const topKey = (r: JumpHere) => (nearOnly(r) ? "whTopNear" : r.short?.said === "chance" ? "whTopSize" : /^more|^(with|before)$/.test(r.short?.said ?? "") ? "whTop" : "whTopBeside");

/** Everything that is on no line, by group: what the fold opens. */
export const folded = (r: JumpHere) => GROUPS.map((group) => ({ group, rows: r[group].filter((x) => !x.line) })).filter((g) => g.rows.length);

const FOLD_KEY = { before: "whFoldBefore", beforeAll: "whFoldBeforeAll", with: "whFoldWith", cannotTell: "whFoldCannotTell", after: "whFoldAfter" } as const;
export const foldSaid = (t: T, groups: ReturnType<typeof folded>): string => t("whFold", { list: joined(groups.map(({ group, rows }) => {
  const key = FOLD_KEY[groupKey(group, rows) === "whBeforeAll" ? "beforeAll" : group];
  return rows.length === 1 ? t(`${key}One`) : t(key, { n: rows.length });
}), ", ") });

const NAMED = 8;
/** Those that moved in this time and did not set off in it: the first of them by name, the others counted. */
export function movingSaid(t: T, r: JumpHere): string {
  const names = (r.moving ?? []).map((x) => nameIn(x.name));
  if (!names.length) return "";
  const list = names.slice(0, NAMED).join(", ");
  if (r.looked?.ago) return t("whMovingNamesEarly", { names: names.length > NAMED ? `${list} +${names.length - NAMED}` : list });
  return names.length > NAMED ? t("whMovingMore", { names: list, n: names.length - NAMED }) : t("whMoving", { names: list });
}

/** How many stood, in the time that was looked at. */
export const stillSaid = (t: T, r: JumpHere): string => (!r.still ? "" : r.looked?.ago ? t(r.still === 1 ? "whStillOneEarly" : "whStillEarly", { n: r.still }) : t(r.still === 1 ? "whStillOne" : "whStill", { n: r.still }));

/** The others written in the same entry: how many, and of which record. */
export function joinedSaid(t: T, n: number, name: string): string {
  const record = nameIn(name.replace(/\s*\[[^\]]*\]$/, "").replace(/\.[^.]*$/, ""));
  return n === 1 ? t("whJoinedOne", { record }) : t("whJoined", { n, record });
}

/** The one reason a line is there, by the rule that put it there. */
export function reasonSaid(t: T, lang: Lang, x: JumpCandidate): string {
  if (x.tier === 1) return countSaid(t, x);
  if (x.itself) return t("whReasonItself");
  if (x.tier === 2) return t(x.change.kind === "state" ? "whReasonState" : "whReasonWritten");
  if (x.scatter === null) return t("whReasonNoScatter");
  return x.scatter > 1000 ? t("whReasonScatterBig") : t("whReasonScatter", { x: ltrIn(fmtNum(Math.round(x.scatter), lang, 4)) });
}

/** Of one group: what would be said on line after line, said once; and what is left for each row (why it cannot be told, by its id). */
export function groupSaid(t: T, lang: Lang, r: JumpHere, rows: JumpCandidate[]): { notes: string[]; why: Record<string, string> } {
  const why: Record<string, string> = {};
  const notes: string[] = [];
  const kind = (x: JumpCandidate) => (x.group === "cannotTell" && x.why ? `${x.why}/${x.why === "clock" || x.why === "smoothed" || x.why === "near" || !ownBand(r, x) ? "S" : "own"}` : "");
  for (const k of new Set(rows.map(kind).filter(Boolean))) {
    const xs = rows.filter((x) => kind(x) === k);
    if (xs.length === 1) why[xs[0].id] = whySaid(t, lang, r, xs[0]);
    else if (k.endsWith("/S")) notes.push(whySaid(t, lang, r, xs[0]));       // (of the signal asked about, or of no time: the same words for each)
    else {
      notes.push(t(({ noise: "whGroupNoise", gap: "whGroupGap", sample: "whGroupSample" } as const)[xs[0].why as "noise"]));
      for (const x of xs) why[x.id] = t("whBetween", { lo: at(x.change.lo, lang), hi: at(x.change.hi, lang) });
    }
  }
  // those whose bands overlap, as one list each: A with B and B with C are one
  const sets: Set<string>[] = [];
  for (const x of rows.filter((y) => y.together.length && (y.group === "before" || y.group === "after"))) {
    const mine = new Set([x.name, ...x.together]);
    for (let i = sets.length - 1; i >= 0; i--) if ([...sets[i]].some((n) => mine.has(n))) for (const n of sets.splice(i, 1)[0]) mine.add(n);
    sets.push(mine);
  }
  const place = (n: string) => { const i = rows.findIndex((x) => x.name === n); return i < 0 ? rows.length : i; };   // (as the rows are listed)
  // (A is not told from B, nor B from C, and yet A may surely be before C: then only that some of them are too near)
  const by = new Map(rows.map((x) => [x.name, x.together]));
  const all = (s: Set<string>) => [...s].every((a) => [...s].every((b) => a === b || !by.has(a) || by.get(a)!.includes(b)));
  for (const s of sets) notes.push(t(all(s) ? "whGroupTogether" : "whGroupSomeTogether", { names: joined([...s].sort((a, b) => place(a) - place(b)).map(nameIn), ", ") }));
  return { notes, why };
}
