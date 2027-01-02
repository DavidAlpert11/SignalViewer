/* The words of "Why did this jump here?": what is said of a time that is not known, of a count, of one jump - in both languages, and never that one did it. */
import { describe, expect, it } from "vitest";
import type { JumpCandidate, JumpChange, JumpHere } from "./api";
import { translate, type Lang, type TKey } from "./i18n";
import { en } from "./i18n/investigate";
import { he } from "./i18n/he/investigate";
import { alsoSaid, bandSaid, countSaid, factSaid, firstSaid, folded, foldSaid, groupKey, groupSaid, joinedSaid, jumpBefore, jumpNotes, jumpSaid, lineSaid, lookedSaid, movingSaid, nearBeside, nearOnly, nearWhy, noneSaid, reasonSaid, relSaid, stillSaid, togetherSaid, topKey, topLines, whenSaid, whySaid } from "./jumpHere";

const tr = (lang: Lang) => ((k: TKey, p?: Record<string, string | number>) => translate(lang, k, p)) as Parameters<typeof countSaid>[0];
const t = tr("en");
const change = (o: Partial<JumpChange> = {}): JumpChange => ({ t: 30, lo: 29.99, hi: 30, kind: "step", size: 5, before: 0, after: 5, rise: 0, why: "sample", samples: 0, ...o });
const cand = (o: Partial<JumpCandidate> = {}, c: Partial<JumpCandidate["count"]> = {}): JumpCandidate => ({ id: "r/P", name: "P", group: "before", why: "", change: change({ t: 29.7 }),
  rel: -0.3, relLo: -0.31, relHi: -0.29, times: 1, together: [], also: [], scatter: 10, written: false, line: 0, lead: false, tier: 0, count: { k: 3, n: 3, without: 0, cover: 0.01, chance: 0.001, every: true, more: true, steady: false, said: "every", ...c }, ...o });
const answer = (o: Partial<JumpHere> = {}): JumpHere => ({ about: { id: "r/S", name: "S" }, stretch: [29, 31], looked: { from: 29, to: 31, seconds: 1, begins: 0, cut: false },
  jump: { ...change(), noise: 0.1, times: 50, drift: null, cameBack: null }, none: null, before: [], with: [], after: [], cannotTell: [], busy: [], madeFrom: [], still: 0, noData: [], looked_at: 1, made: null, others: null, short: null, ...o });

describe("why did this jump here, in words", () => {
  it("says the jump by its kind", () => {
    expect(jumpSaid(t, "en", "S", change())).toBe("S jumped by 5 at 30 s");
    expect(jumpSaid(t, "en", "S", change({ kind: "ramp", size: -4, rise: 0.5 }))).toBe("S fell by 4 in 0.5 s, from 30 s");
    expect(jumpSaid(t, "en", "S", change({ kind: "spike", samples: 2, size: 10 }))).toBe("A spike of 2 samples in S, 10 high, at 30 s");
    expect(jumpSaid(t, "en", "Mode", change({ kind: "state", before: 0, after: 1 }))).toBe("Mode went from 0 to 1 at 30 s");
  });
  it("says a band only when the time is known worse than by its sample, and what came before the jump itself", () => {
    expect(jumpNotes(t, "en", answer())).toEqual([]);
    const j = { ...answer().jump!, lo: 29.5, hi: 31, why: "gap" as const, drift: { from: 20, by: 3 }, cameBack: { t: 28, lo: 28, hi: 28, level: 0 } };
    expect(jumpNotes(t, "en", answer({ jump: j }))).toEqual(["Known only roughly: between 30 and 31 s."]);
    expect(jumpBefore(t, "en", answer({ jump: j }))).toEqual(["It had been drifting since 20 s, by 3, before it jumped.", "It came back to the level it had before 28 s."]);
  });
  it("says there is no jump, and why", () => {
    expect(noneSaid(t, "en", answer({ jump: null, none: "none" }))).toBe("There is no jump in S here.");
    expect(noneSaid(t, "en", answer({ jump: null, none: "wrap", at: 12 }))).toBe("There is no jump here: S is an angle that passed the end of its turn at 12 s.");
    expect(noneSaid(t, "en", answer({ jump: null, none: "shakes", at: 60, until: 65, shakes: 11.3 }))).toBe("There is no jump in S here: from about 60 to 65 s it shakes, up to 11.3 times more than elsewhere. Which sample of a shaking came first says nothing.");
  });
  it("blames the worse known of the two times when the order cannot be told", () => {
    const slow = cand({ group: "cannotTell", why: "sample", change: change({ t: 30, lo: 29.8, hi: 30 }) });
    expect(whySaid(t, "en", answer(), slow)).toBe("P is recorded only every 0.2 s: it moved between 29.8 and 30 s.");
    const r = answer({ jump: { ...answer().jump!, lo: 29, hi: 31, why: "noise" } });
    expect(whySaid(t, "en", r, cand({ group: "cannotTell", why: "noise" }))).toBe("Its noise and its slow rise hide when S began: between 29 and 31 s.");
    expect(relSaid(t, "en", cand({ group: "cannotTell", why: "clock" }))).toBe("");
    expect(whySaid(t, "en", answer(), cand())).toBe("");
  });
  it("counts, and says nothing of one jump", () => {
    expect(countSaid(t, cand({}, { n: 1, k: 1, said: "one" }))).toBe("");
    expect(countSaid(t, cand({ group: "with", earlier: true }))).toBe("Seen first at 3 of its 3 jumps, more often than chance; never without one");
    expect(countSaid(t, cand())).toBe("Before all 3 of its jumps, more often than chance; never without one");
    expect(countSaid(t, cand({}, { said: "count", every: false, more: false, without: 2 }))).toBe("Seen first at 3 of its 3 jumps; 2 times with no jump after");
    expect(countSaid(t, cand({}, { said: "both", n: 2, k: 2, without: 1, every: false, more: false }))).toBe("Seen first at both of its jumps; once with no jump after");
    // (none before, and "never without one", contradict each other)
    expect(countSaid(t, cand({}, { said: "none", n: 2, k: 0, without: 0 }))).toBe("");
    expect(relSaid(t, "en", cand({ group: "with", rel: 0, relLo: -0.02, relHi: 0.03 }))).toBe("within 0.03 s of it");
    expect(relSaid(t, "en", cand({ group: "with", rel: 0, relLo: 0, relHi: 0 }))).toBe("at the same moment");
    expect(relSaid(t, "en", cand({ group: "cannotTell", why: "noise", rel: 0, relLo: -0.12, relHi: 0.04 }))).toBe("within 0.12 s of it");
    expect(alsoSaid(t, "en", cand({ also: [{ t: 30.1, rel: 0.1, size: -3, group: "after" }] }))).toBe("It also moved by -3, first seen 0.1 s after it.");
    // what is at one time with the jump is said to be with it, never before or after by 0 s
    expect(alsoSaid(t, "en", cand({ also: [{ t: 30, rel: 0, size: 2, group: "cannotTell" }, { t: 29.96, rel: -0.04, size: 1, group: "with" }] }))).toBe("It also moved by 2, with it; by 1, with it.");
    expect(togetherSaid(t, cand({ together: ["Q", "R"] }))).toBe("Whether it came before Q, R or after cannot be told.");
  });
  it("says first what was found, and nothing it does not know", () => {
    const said = (s: NonNullable<JumpHere["short"]>["said"], name: string | null = "MODE", k = 1, n = 10) => firstSaid(t, "en", answer({ short: { said: s, name, s: 0.5, k, n, same: 3, extra: 2, none: 9 } }));
    expect(said("more", "P", 3, 3)).toBe("Most likely worth a look: P moved before it, more often than chance.");
    expect(said("withFew")).toBe("MODE changed in the same moment; in 9 of 10 jumps like this it was not seen to change before or with it.");
    expect(said("moreWith")).toBe("Most likely worth a look: MODE moved with it, and was seen first at 1 of 10 jumps like this, more often than chance.");
    expect(said("withManyMore")).toBe("MODE changed in the same moment, as in 3 of 10 jumps like this, and it was seen first at 2 more.");
    expect(countSaid(t, cand({}, { said: "none", more: false, k: 0, n: 10, same: 10, either: 10 }))).toBe("With 10 of its 10 jumps; never without one");
    expect(countSaid(t, cand({}, { said: "count", more: false, k: 2, n: 10, same: 3, either: 5, without: 1 }))).toBe("With 3 of its 10 jumps, seen first at 2 more; once with no jump after");
    expect(countSaid(t, cand({}, { said: "count", more: false, k: 2, n: 10, same: 3, either: 5, without: 1, close: 1 }))).toBe("With 3 of its 10 jumps, seen first at 2 more; once with no jump after");
    expect(said("before")).toBe("Most likely worth a look: MODE changed, first seen 0.5 s before it; one jump only, so it may be chance.");
    expect(said("withSteady")).not.toContain("worth a look");
    expect(said("untold", null)).toBe("Whether anything came before it cannot be told.");
    expect(said("alone", null)).toBe("Nothing else to set beside it.");
    expect(firstSaid(t, "en", answer({ jump: null, none: "none" }))).toBe("There is no jump in S here.");
  });
  it("says how much and when in one line, and apart from it where was looked", () => {
    expect(lookedSaid(t, "en", answer(), "S")).toBe("Looked from 29 s, 1 s before the jump, to 31 s.");
    expect(factSaid(t, "en", answer(), "S")).toBe("S jumped by 5 at 30 s.");
  });
  it("shows the marked lines in their order, each with the rest of its entry, and counts every other one once", () => {
    const at = (name: string, line: number, lead: boolean, group: JumpCandidate["group"] = "with") => cand({ id: `r/${name}`, name, line, lead, group });
    const r = answer({ with: [at("b", 2, true), at("a", 1, true), at("a2", 1, false), at("a3", 1, false), at("x", 0, false), at("y", 0, false)],
      cannotTell: [at("c", 3, true, "cannotTell"), at("u", 0, false, "cannotTell")], after: [at("v", 0, false, "after"), at("w", 0, false, "after")] });
    expect(topLines(r).map((l) => [l.head.name, l.more.map((x) => x.name)])).toEqual([["a", ["a2", "a3"]], ["b", []], ["c", []]]);
    expect(foldSaid(t, folded(r))).toBe("Show the rest: 2 more moved with it, 1 cannot be told, 2 first seen after it");
    expect(foldSaid(tr("he"), folded(r))).toContain("לגבי אחד אי אפשר לדעת");
    // every candidate is on a line or in the fold, once
    const shown = [...topLines(r).flatMap((l) => [l.head, ...l.more]), ...folded(r).flatMap((g) => g.rows)].map((x) => x.name);
    expect(shown.sort()).toEqual(["a", "a2", "a3", "b", "c", "u", "v", "w", "x", "y"]);
    expect([joinedSaid(t, 1, "MODE.Mode"), joinedSaid(t, 2, "MODE.Mode [x]")]).toEqual(["1 more from MODE", "2 more from MODE"]);
    expect(countSaid(t, cand({}, { said: "none", k: 0, n: 10, without: 12 }), true)).toBe("Seen first at 0 of its 10 jumps; 12 times with no jump after");
  });
  it("shows the nearest of what cannot be ordered with the band between the two, and never says a side that would be an order", () => {
    const near = (relLo: number, relHi: number, o: Partial<JumpCandidate> = {}) => cand({ group: "cannotTell", why: "noise", rel: 0, relLo, relHi, line: 1, lead: true, tier: 3, ...o });
    expect(bandSaid(t, "en", near(-0.4, 0.1))).toBe("between 0.4 s before and 0.1 s after");
    expect(bandSaid(tr("he"), "he", near(-0.4, 0.1))).toMatch(/בין .*0\.4.* לפני הקפיצה ל-.*0\.1.* אחריה/);
    // as much on both sides; and all of it on one, by less than a sample: to say which would be to say the order
    for (const x of [near(-0.2, 0.2), near(-0.2, -0.01), near(0.01, 0.2), near(-0.2, 1e-13)]) expect(bandSaid(t, "en", x)).toBe("within 0.2 s of it");
    const r = (...xs: JumpCandidate[]) => answer({ jump: { ...answer().jump!, lo: 29, hi: 31, why: "noise" }, cannotTell: xs, short: { said: "untold", name: null, s: null, k: null, n: null, same: null, extra: null, none: null } });
    expect(t(topKey(r(near(-1, 1))))).toBe("Moved about the same time; which came first cannot be told");
    // that the jump's own time hides it is said once at the most; what another's own time hides, on its line
    const own = near(-9, 1, { id: "r/Q", name: "Q", line: 2, change: change({ lo: 22, hi: 30 }) });
    const why = nearWhy(t, "en", r(near(-1, 1), near(-1, 1, { id: "r/R", line: 3 }), own));
    expect(why.notes).toEqual([]);                                         // (the headline's fact has said *known only roughly: between 29 and 31 s*)
    const slow = { ...r(near(-1, 1, { why: "sample" }), near(-1, 1, { id: "r/R", line: 3, why: "sample" })), jump: { ...answer().jump!, lo: 29, hi: 31 } };
    expect(nearWhy(t, "en", slow).notes).toEqual(["S is recorded only every 2 s: it moved between 29 and 31 s."]);
    expect([why.on(near(-1, 1)), why.on(own)]).toEqual(["", "Its noise and its slow rise hide when Q began: between 22 and 30 s."]);
    // the signal itself, turned over, is at the same moment and takes nothing away from that
    const twin = near(0, 0, { id: "r/T", group: "with", why: "", itself: true });
    expect([bandSaid(t, "en", twin), reasonSaid(t, "en", twin), topKey({ ...r(near(-1, 1)), with: [twin] })]).toEqual(["at the same moment", "The same course as the signal you asked about: as it is, turned over or in another scale.", "whTopNear"]);
    expect(topKey({ ...r(), with: [twin], short: { ...r().short!, said: "chance" } })).toBe("whTopSize");
    // one that is more than chance keeps its own heading
    expect(topKey({ ...r(near(-1, 1, { tier: 1 })), short: { said: "moreUntold", name: "P", s: 0, k: 3, n: 3, same: 0, extra: 3, none: 0 } })).toBe("whTop");
  });
  it("says of two that are too near that they are, once, and counts one that was only seen first as that", () => {
    const near = (name: string, line: number) => cand({ id: name, name, group: "cannotTell", why: "near", rel: -0.3, relLo: -0.4, relHi: -0.1, line, lead: true, tier: 3 }, { n: 1, k: 1, said: "one" });
    const r = answer({ cannotTell: [near("P", 1), near("Q", 2)], short: { said: "untold", name: null, s: null, k: null, n: null, same: null, extra: null, none: null } });
    const said = "Too near to order for how they were recorded there: a beginning is often seen a sample or two late.";
    expect([nearOnly(r), nearWhy(t, "en", r).notes, nearWhy(t, "en", r).on(r.cannotTell[0])]).toEqual([true, [said], ""]);
    expect(groupSaid(t, "en", r, r.cannotTell)).toEqual({ notes: [said], why: {} });
    expect(bandSaid(t, "en", r.cannotTell[0])).toBe("within 0.4 s of it");
    expect(countSaid(t, cand({ group: "cannotTell", why: "near" }, { close: 1 }))).toBe("Seen first at 3 of its 3 jumps, more often than chance; never without one");
    expect(countSaid(t, cand({}, { close: 0 }))).toBe("Before all 3 of its jumps, more often than chance; never without one");
    // a command that surely moved 1 s before, and again in what may be the jump's moment: what its headline says is an order, and no heading denies it
    expect(nearOnly({ ...r, short: { ...r.short!, said: "before", name: "P", s: 1 } })).toBe(false);
  });
  it("tells of one pointed at on its way from where it began, and never as the person's own stretch", () => {
    const r = (goesOn: boolean, o: Partial<JumpHere> = {}) => answer({ looked: { from: 29, to: 31, seconds: 1, begins: 0, cut: false, ago: 5, goesOn }, still: 2, moving: [{ id: "r/m", name: "m" }], ...o });
    expect(jumpNotes(t, "en", r(false))).toEqual(["You pointed partway along it: it began 5 s before the place you asked about."]);
    expect(jumpNotes(t, "en", r(true))).toEqual(["The first part of a climb that goes on to the place you asked about."]);
    expect(jumpNotes(t, "en", r(true, { jump: { ...r(true).jump!, size: -5 } }))[0]).toContain("of a fall");
    expect([stillSaid(t, r(true)), stillSaid(t, answer({ still: 2 })), movingSaid(t, r(true))]).toEqual(["2 signals did not move just before it began.", "2 signals did not move.", "Moved just before it began, but did not set off then: m"]);
    for (const said of ["nothing", "moving"] as const) expect(firstSaid(t, "en", r(true, { short: { said, name: null, s: null, k: null, n: null, same: null, extra: null, none: null } }))).toContain("just before it began");
    expect(firstSaid(t, "en", answer({ short: { said: "moreSeen", name: "P", s: 1, k: 3, n: 3, same: 0, extra: 3, none: 0 } }))).toBe("Most likely worth a look: P was first seen before it, here and at 3 of 3 jumps like this in all, more often than chance.");
  });
  it("says no other moved only where none did, and names the ones that were on their way", () => {
    const moving = (n: number) => answer({ moving: Array.from({ length: n }, (_, i) => ({ id: `r/m${i}`, name: `m${i}` })) });
    expect(movingSaid(t, answer())).toBe("");
    expect(movingSaid(t, moving(2))).toBe("Moved in this time, but did not set off in it: m0, m1");
    expect(movingSaid(t, moving(10))).toMatch(/m7 and 2 more$/);
    expect(firstSaid(t, "en", { ...moving(1), short: { said: "moving", name: null, s: null, k: null, n: null, same: null, extra: null, none: null } })).toMatch(/^No other signal set off in this time;/);
  });
  it("gives each line the one reason of its rule", () => {
    expect(reasonSaid(t, "en", cand({ tier: 1 }))).toBe(countSaid(t, cand()));
    expect(reasonSaid(t, "en", cand({ tier: 2, change: change({ kind: "state" }) }))).toBe("A mode or a state changed.");
    expect(reasonSaid(t, "en", cand({ tier: 2 }))).toBe("A value that is set: it stands still but for its steps.");
    expect(reasonSaid(t, "en", cand({ tier: 3, scatter: 81.14 }))).toBe("It moved 81 times its usual scatter.");
    expect(reasonSaid(t, "en", cand({ tier: 3, scatter: 394380 }))).toBe("It moved more than 1000 times its usual scatter.");
    expect(reasonSaid(t, "en", cand({ tier: 3, scatter: null }))).toBe("It has no scatter to set its move against.");
  });
  it("says a reason that repeats once for its group, and keeps each row's own times", () => {
    const slow = (name: string, lo: number) => cand({ id: name, name, group: "cannotTell", why: "noise", change: change({ t: 30, lo, hi: 30 }) });
    const g = groupSaid(t, "en", answer(), [slow("P", 29), slow("Q", 28), cand({ id: "c", group: "cannotTell", why: "clock" }), cand({ id: "d", group: "cannotTell", why: "clock" })]);
    expect(g.notes).toEqual(["Noise or a slow rise hides when these began: each is known only between the two times beside it.", "It is in another file, whose clock may differ."]);
    expect(g.why).toEqual({ P: "between 29 and 30 s", Q: "between 28 and 30 s" });
    // of the signal asked about: the same words, once, and nothing under a row
    const r = answer({ jump: { ...answer().jump!, lo: 29, hi: 31, why: "noise" } });
    const mine = groupSaid(t, "en", r, [cand({ id: "P", group: "cannotTell", why: "noise" }), cand({ id: "Q", group: "cannotTell", why: "noise" })]);
    expect([mine.notes.length, mine.why]).toEqual([1, {}]);
    // overlapping bands: one list for those that are joined by them
    const o = groupSaid(t, "en", answer(), [cand({ id: "A", name: "A", together: ["B"] }), cand({ id: "B", name: "B", together: ["A", "C"] }), cand({ id: "C", name: "C", together: ["B"] }), cand({ id: "D", name: "D", together: ["E"] }), cand({ id: "E", name: "E", together: ["D"] })]);
    expect(o.notes).toEqual(["Some of these are too near each other to be ordered: A, B, C", "Which of these came first cannot be told: D, E"]);
  });
  it("says that one moved before it only of what came before every one of 3 jumps or more", () => {
    const at = (o: Partial<JumpCandidate>, c: Partial<JumpCandidate["count"]> = {}) => relSaid(t, "en", cand(o, c));
    expect([at({}), at({}, { close: 0 })]).toEqual(["moved 0.3 s before it", "moved 0.3 s before it"]);
    // one jump; two of two; four of five, more than chance; three of three that may be chance; every one of them, at one only seen first
    for (const c of [{ k: 1, n: 1, every: false, more: false, said: "one" }, { k: 2, n: 2, every: false, more: false, said: "both" }, { k: 4, n: 5, every: false, said: "more" }, { every: false, more: false, said: "count" }, { close: 1 }] as Partial<JumpCandidate["count"]>[])
      expect(at({}, c)).toBe("first seen 0.3 s before it");
    expect(at({ group: "after", rel: 0.3 })).toBe("first seen 0.3 s after it");
    expect(relSaid(tr("he"), "he", cand({}, { every: false }))).toMatch(/^נראה לראשונה .* ש׳ לפני הקפיצה$/);
    // the heading says what is true of all its rows; the headline too
    const one = cand({ id: "r/Q" }, { k: 1, n: 1, every: false, more: false, said: "one" });
    expect([t(groupKey("before", [cand()])), t(groupKey("before", [cand(), one])), t(groupKey("after", [one])), foldSaid(t, [{ group: "before", rows: [cand(), one] }]), foldSaid(t, [{ group: "before", rows: [cand(), cand()] }])])
      .toEqual(["Moved before it", "First seen before it", "First seen after it", "Show the rest: 2 more first seen before it", "Show the rest: 2 more moved before it"]);
    expect(firstSaid(t, "en", answer({ short: { said: "more", name: "P", s: 1, k: 4, n: 5, same: 0, extra: 4, none: 1 } }))).toBe("Most likely worth a look: P was first seen before it, here and at 4 of 5 jumps like this in all, more often than chance.");
  });
  it("never says of one jump that something moved before it: every sentence the page can make of it, in both languages", () => {
    const ORDER = { en: /moved (\S+ s )?before/i, he: /(?<![א-ת])זזו? (\S+ ש׳ )?לפני/ };
    // (the words this test is about are caught where they are allowed)
    for (const lang of ["en", "he"] as const) expect(relSaid(tr(lang), lang, cand()).replace(/[\u2066-\u2069\u200e\u200f]/g, "")).toMatch(ORDER[lang]);
    const SAID = Object.keys(en).filter((k) => k.startsWith("whFirst_")).map((k) => k.slice(8)).filter((k) => !/^more|Few|Many|Same|Steady/.test(k)) as NonNullable<JumpHere["short"]>["said"][];
    const HOW: Partial<JumpCandidate>[] = [{}, { earlier: true }, { itself: true }, { scatter: null }, { together: ["Z"] }, { rel: 0 }];
    const counts: Record<string, number> = {};
    for (const lang of ["en", "he"] as const) {
      const T = tr(lang), said = new Set<string>(), say = (...xs: string[]) => { for (const x of xs) said.add(x); };
      const one = (group: JumpCandidate["group"], why: JumpCandidate["why"], o: Partial<JumpCandidate> = {}, same?: number) => cand({ group, why, tier: 3, line: 1, lead: true,
        also: [{ t: 29, rel: -1, size: 2, group: "before" }, { t: 31, rel: 1, size: 2, group: "after" }], ...o }, { k: group === "after" ? 0 : 1, n: 1, every: false, more: false, said: "one", ...(same === undefined ? {} : { same, either: 1 }) });
      for (const group of ["before", "with", "cannotTell", "after"] as const) for (const why of (group === "cannotTell" ? ["", "sample", "gap", "noise", "clock", "smoothed", "near"] : [""]) as JumpCandidate["why"][]) {
        // what is said of a row: of its group, why it cannot be told, what is particular to it, its tally
        for (const o of HOW) for (const same of [undefined, 0, 1]) {
          const x = one(group, why, o, same);
          say(relSaid(T, lang, x), bandSaid(T, lang, x), whySaid(T, lang, answer(), x), countSaid(T, x), countSaid(T, x, true), alsoSaid(T, lang, x), togetherSaid(T, x), nearBeside(T, answer({ [group]: [x] }), x));
        }
        // ... and of the whole: the first sentence by its key, the headings by the group and the key
        for (const o of [{}, { itself: true }, { together: ["Z"] }]) for (const key of SAID) {
          const x = one(group, why, o), y = { ...x, id: "r/Y", name: "Y", line: 0, lead: false };
          const r = answer({ [group]: [x, y], still: 1, moving: [{ id: "r/m", name: "m" }], short: { said: key, name: /^(with|before)$/.test(key) ? "P" : null, s: 0.3, k: 1, n: 1, same: 0, extra: 1, none: 0 } });
          const near = nearWhy(T, lang, r), g = groupSaid(T, lang, r, [x, y]);
          say(firstSaid(T, lang, r), T(topKey(r)), T(groupKey(group, [x, y])), foldSaid(T, folded(r)), ...near.notes, near.on(x), ...g.notes, ...Object.values(g.why), factSaid(T, lang, r, "S"), lookedSaid(T, lang, r, "S"), movingSaid(T, r), stillSaid(T, r));
        }
      }
      // what a row is there by, and its one line: of its kind and its rule
      for (const kind of ["step", "ramp", "spike", "state"] as const) for (const tier of [2, 3] as const) for (const scatter of [10, 2000, null]) {
        const x = one("before", "", { tier, scatter, change: change({ kind, t: 29.7 }) }), l = lineSaid(T, lang, x, true);
        say(reasonSaid(T, lang, x), l.line, ...l.rest, whenSaid(T, lang, x.change), factSaid(T, lang, answer({ jump: { ...answer().jump!, kind, drift: { from: 20, by: 3 }, cameBack: { t: 28, lo: 28, hi: 28, level: 0 } } }), "S"));
      }
      say(reasonSaid(T, lang, one("with", "", { itself: true })), ...jumpBefore(T, lang, answer({ jump: { ...answer().jump!, drift: { from: 20, by: 3 }, cameBack: { t: 28, lo: 28, hi: 28, level: 0 } } })));
      // ... and what the page says of one jump with no function of its own
      for (const k of ["whAskHint", "whOnly", "whByChance", "whUnseen", "whOthersOne", "whTitle"] as const) say(T(k, { p: 1, s: 1, name: "S" }));
      for (const s of said) expect(s.replace(/[\u2066-\u2069\u200e\u200f]/g, "")).not.toMatch(ORDER[lang]);
      counts[lang] = said.size;
    }
    expect(Math.min(counts.en, counts.he)).toBeGreaterThan(50);                 // (60 and more: were it a few, this would be a test of nothing)
    // the words stand nowhere but where every one of 3 jumps or more is spoken of
    const where = (words: Record<string, unknown>, re: RegExp) => Object.entries(words).filter(([k, v]) => /^wh[A-Z]/.test(k) && typeof v === "string" && re.test(v)).map(([k]) => k).sort();
    const ALLOWED = ["whBeforeAll", "whFirst_more", "whFoldBeforeAll", "whFoldBeforeAllOne", "whRelMoved"];
    expect([where(en, ORDER.en), where(he, ORDER.he)]).toEqual([ALLOWED, ALLOWED]);
  });
  it("gives a time as many digits as its band leaves it", () => {
    const c = change({ t: 38.44, lo: 38.3774, hi: 38.44, why: "noise" });
    expect(whenSaid(t, "en", c)).toBe("between 38.38 and 38.44 s");
    expect(whenSaid(t, "en", change({ t: 30.12345, lo: 30.12345, hi: 30.12345 }))).toBe("at 30.1235 s");
    expect(whenSaid(t, "en", change({ t: 1e6, lo: 1e6 - 3, hi: 1e6 + 4, why: "gap" }))).toBe("between 999997 and 1000004 s");
    expect(bandSaid(t, "en", cand({ group: "cannotTell", why: "noise", relLo: -0.16, relHi: 0.0722 }))).toBe("between 0.16 s before and 0.07 s after");
    // (never two that read the same, nor a nothing)
    for (const w of [1e-6, 0.0099, 0.1, 0.99, 7]) expect(whenSaid(t, "en", change({ t: 5, lo: 5, hi: 5 + w, why: "gap" }))).not.toMatch(/between (\S+) and \1 s/);
    expect(bandSaid(t, "en", cand({ group: "cannotTell", why: "noise", relLo: -0.001, relHi: 0.02 }))).toBe("between 0.001 s before and 0.02 s after");
  });
  it("says one line under a row's bold one, the rest of it apart, and nothing of it is lost", () => {
    const one = { k: 1, n: 1, every: false, more: false, said: "one" as const }, none = { k: 0, n: 10, without: 29, every: false, more: false, said: "none" as const };
    expect(lineSaid(t, "en", cand({ tier: 1 }), true)).toEqual({ line: "Before all 3 of its jumps, more often than chance; never without one", rest: [] });
    expect(lineSaid(t, "en", cand({ tier: 3 }, one), true)).toEqual({ line: "It moved 10 times its usual scatter.", rest: [] });
    expect(lineSaid(t, "en", cand({ tier: 3 }, none), true)).toEqual({ line: "It moved 10 times its usual scatter.", rest: ["Seen first at 0 of its 10 jumps; 29 times with no jump after"] });
    expect(lineSaid(t, "en", cand({ tier: 2, change: change({ kind: "state" }) }, { ...none, same: 2, either: 2 }), true)).toEqual({ line: "With 2 of its 10 jumps; 29 times with no jump after", rest: ["A mode or a state changed."] });
  });
  it("names a few of those it cannot be told from, those on the picture first, and says why where the bands do not touch", () => {
    const p = cand({ together: ["a", "b", "c", "Q", "d"] }), q = (lo: number, hi: number) => cand({ id: "r/Q", name: "Q", change: change({ lo, hi }) });
    expect(togetherSaid(t, p, ["Q"])).toBe("Whether it came before Q, a, b and 2 more or after cannot be told.");
    const mine = { ...p, change: change({ t: 29.7, lo: 29.6, hi: 29.7 }) };
    expect(nearBeside(t, answer({ before: [mine, q(29.72, 29.8)] }), mine)).toMatch(/^Too near to order for how they were recorded there/);
    expect(nearBeside(t, answer({ before: [mine, q(29.65, 29.8)] }), mine)).toBe("");
  });
  it("counts in the fold's own button all that it holds", () => {
    const r = answer({ still: 7, busy: [{ id: "r/b", name: "b", n: 9, seconds: 40 }], moving: [{ id: "r/m", name: "m" }, { id: "r/n", name: "n" }], noData: ["x"] });
    expect(foldSaid(t, folded(r), r)).toBe("Show the rest: 1 changes all the time, 2 did not set off here, 7 did not move, 1 could not be read");
    expect(foldSaid(t, [], answer())).toBe("Show what was looked at");
  });
  it("never says that one did it", () => {
    for (const [k, v] of Object.entries(en).filter(([x]) => x.startsWith("wh"))) if (k !== "whUnseen") expect(v, k).not.toMatch(/\b(caused?|because|led|leads|due to)\b/i);
    for (const [k, v] of Object.entries(he).filter(([x]) => x.startsWith("wh"))) if (k !== "whUnseen") expect(v, k).not.toMatch(/גרם|בגלל|הוביל/);
    expect(countSaid(tr("he"), cand())).toContain("יותר מאשר במקרה");
  });
});
