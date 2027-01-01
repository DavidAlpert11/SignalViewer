/* The words of "Why did this jump here?": what is said of a time that is not known, of a count, of one jump - in both languages, and never that one did it. */
import { describe, expect, it } from "vitest";
import type { JumpCandidate, JumpChange, JumpHere } from "./api";
import { translate, type Lang, type TKey } from "./i18n";
import { en } from "./i18n/investigate";
import { he } from "./i18n/he/investigate";
import { alsoSaid, countSaid, jumpNotes, jumpSaid, noneSaid, relSaid, togetherSaid, whySaid } from "./jumpHere";

const tr = (lang: Lang) => ((k: TKey, p?: Record<string, string | number>) => translate(lang, k, p)) as Parameters<typeof countSaid>[0];
const t = tr("en");
const change = (o: Partial<JumpChange> = {}): JumpChange => ({ t: 30, lo: 29.99, hi: 30, kind: "step", size: 5, before: 0, after: 5, rise: 0, why: "sample", samples: 0, ...o });
const cand = (o: Partial<JumpCandidate> = {}, c: Partial<JumpCandidate["count"]> = {}): JumpCandidate => ({ id: "r/P", name: "P", group: "before", why: "", change: change({ t: 29.7 }),
  rel: -0.3, relLo: -0.31, relHi: -0.29, times: 1, together: [], also: [], count: { k: 3, n: 3, without: 0, cover: 0.01, chance: 0.001, every: true, more: true, steady: false, said: "every", ...c }, ...o });
const answer = (o: Partial<JumpHere> = {}): JumpHere => ({ about: { id: "r/S", name: "S" }, stretch: [29, 31], looked: { from: 29, to: 31, seconds: 1, begins: 0, cut: false },
  jump: { ...change(), noise: 0.1, times: 50, drift: null, cameBack: null }, none: null, before: [], with: [], after: [], cannotTell: [], busy: [], madeFrom: [], still: 0, noData: [], looked_at: 1, made: null, others: null, ...o });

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
    expect(jumpNotes(t, "en", answer({ jump: j }))).toEqual(["Known only roughly: between 29.5 and 31 s.", "It had been drifting since 20 s, by 3, before it jumped.", "It came back to the level it had before 28 s."]);
  });
  it("says there is no jump, and why", () => {
    expect(noneSaid(t, "en", answer({ jump: null, none: "none" }))).toBe("There is no jump in S here.");
    expect(noneSaid(t, "en", answer({ jump: null, none: "wrap", at: 12 }))).toBe("There is no jump here: S is an angle that passed the end of its turn at 12 s.");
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
    expect(countSaid(t, cand())).toBe("Before all 3 of its jumps, more often than chance; never without one");
    expect(countSaid(t, cand({}, { said: "count", every: false, more: false, without: 2 }))).toBe("Before 3 of its 3 jumps; 2 times with no jump after");
    expect(countSaid(t, cand({}, { said: "both", n: 2, k: 2, without: 1 }))).toBe("Before both of its jumps; once with no jump after");
    // (none before, and "never without one", contradict each other)
    expect(countSaid(t, cand({}, { said: "none", n: 2, k: 0, without: 0 }))).toBe("");
    expect(relSaid(t, "en", cand({ group: "with", rel: 0, relLo: -0.02, relHi: 0.03 }))).toBe("within 0.03 s of it");
    expect(relSaid(t, "en", cand({ group: "with", rel: 0, relLo: 0, relHi: 0 }))).toBe("at the same moment");
    expect(relSaid(t, "en", cand({ group: "cannotTell", why: "noise", rel: 0, relLo: -0.12, relHi: 0.04 }))).toBe("within 0.12 s of it");
    expect(alsoSaid(t, "en", cand({ also: [{ t: 30.1, rel: 0.1, size: -3, group: "after" }] }))).toBe("It also moved by -3, 0.1 s after.");
    // what is at one time with the jump is said to be with it, never before or after by 0 s
    expect(alsoSaid(t, "en", cand({ also: [{ t: 30, rel: 0, size: 2, group: "cannotTell" }, { t: 29.96, rel: -0.04, size: 1, group: "with" }] }))).toBe("It also moved by 2, with it; by 1, with it.");
    expect(togetherSaid(t, cand({ together: ["Q", "R"] }))).toBe("Together with Q, R: which of them came first cannot be told.");
  });
  it("never says that one did it", () => {
    for (const [k, v] of Object.entries(en).filter(([x]) => x.startsWith("wh"))) if (k !== "whUnseen") expect(v, k).not.toMatch(/\b(caused?|because|led|leads|due to)\b/i);
    for (const [k, v] of Object.entries(he).filter(([x]) => x.startsWith("wh"))) if (k !== "whUnseen") expect(v, k).not.toMatch(/גרם|בגלל|הוביל/);
    expect(countSaid(tr("he"), cand())).toContain("יותר מאשר במקרה");
  });
});
