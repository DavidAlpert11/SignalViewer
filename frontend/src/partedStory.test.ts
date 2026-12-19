import { describe, expect, it } from "vitest";
import type { PartedEvent } from "./api";
import { en } from "./i18n/investigate";
import { he } from "./i18n/he/investigate";
import type { TKey } from "./i18n";
import { apart, fmtSec, lineSignals, relabel, shiftNumber, shortName, shortNames, shortNote, Story } from "./partedStory";

/* IV9: the sentences of the account - every kind the backend tells (svcore/divergence_story.py), in both languages, with
   the same facts as the CLI's English (signalviewer/investigation.py); a kind added later said by its name. */

const fill = (dict: Record<string, string>) => (k: TKey, p?: Record<string, string | number>) => {
  const s = dict[k];
  if (s === undefined) throw new Error(`missing ${k}`);
  return s.replace(/\{(\w+)\}/g, (_, x) => (p && x in p ? String(p[x]) : `{${x}}`));
};
const plain = (s: string) => s.replace(/[\u2066\u2068\u2069]/g, "");

const EV: PartedEvent[] = [
  { t: 8.02, kind: "parted", signals: ["ctrl.elevator [deg]", "nav.q [deg/s]"], up: [false, true], first: true, then: [] },
  { t: 8.04, kind: "parted", signals: ["nav.pitch [deg]"], up: [true], then: [{ t: 8.06, signals: ["true.pitch [deg]"] }, { t: 8.4, signals: ["nav.speed [m/s]"] }] },
  { t: 8.02, kind: "relation", signals: ["nav.q [deg/s]", "true.q [deg/s]", "nav.speed [m/s]", "true.speed [m/s]"], run: "B", value: -0.01,
    refRange: [0, 0], pairs: [["nav.q [deg/s]", "true.q [deg/s]"], ["nav.speed [m/s]", "true.speed [m/s]"]] },
  { t: 12.32, kind: "outside", signals: ["true.qx", "true.qw"], run: "B", value: -0.0138, refRange: [-0.0137, 0.0025], extreme: -0.2588, beyond: 15.01,
    back: null, vgroups: [{ label: "true.q (w, x, y, z)", names: ["true.qx", "true.qw"] }], after: { kind: "parted", signals: ["true.qw"], t: 9.04, dt: 3.28 } },
  { t: 14.34, kind: "state", signals: ["nav.status"], run: "B", a: 0, b: 1, textA: "OK", textB: "DEGRADED", otherSwitch: null, lag: null, back: null },
  { t: 19.18, kind: "state", signals: ["ctrl.kq"], run: "B", a: 6, b: 4.5, textA: null, textB: null, otherSwitch: 21.72, lag: 2.54, back: 26.3,
    scheduledBy: { name: "nav.speed [m/s]", levels: [{ from: 6, to: 4.5, at: 26.998 }, { from: 4.5, to: 3, at: 30.002 }] } },
  { t: 26.46, kind: "singular", signals: ["true.roll [deg]", "true.pitch [deg]", "true.yaw [deg]"], run: "B", value: 87.09, margin: 3,
    triple: { roll: "true.roll [deg]", pitch: "true.pitch [deg]", yaw: "true.yaw [deg]" },
    artefacts: [{ t: 26.78, kind: "parted", signals: ["true.roll [deg]", "true.yaw [deg]"] }, { t: 26.78, kind: "jump", signals: ["true.roll [deg]"] }] },
  { t: 26.78, kind: "jump", signals: ["true.roll [deg]", "true.yaw [deg]"], run: "B", from: -0.27, to: 179.7, refMaxStep: 0.0054 },
  { t: 33.28, kind: "limit", signals: ["ctrl.elevator [deg]"], run: "B", value: -25, side: "lower", until: null },
  { t: 33.66, kind: "runaway", signals: ["nav.q [deg/s]"], run: "B", doubling: 0.32 },
  { t: 34, kind: "nodata", signals: ["gps.alt"], run: "B", cause: "nan" },
  { t: 35.44, kind: "cascade", signals: ["a", "b", "c"], count: 7, of: 11, window: 0.74 },
  { t: 37.04, kind: "ends", signals: [], run: "B", by: 2.94 },
  { t: 0, kind: "shift", signals: ["pos", "speed", "cmd"], later: 0.369656, uncertainty: 0.000577, explains: "all", partedWith: 0, partedWithout: 3 },
  { t: 0, kind: "shift", signals: ["speed", "pos"], later: -0.37, uncertainty: 0.002, explains: "some", partedWith: 3, partedWithout: 4,
    first: { name: "x [m]", t: 40.01, tUncertainty: 0 }, groups: [{ later: -0.37, uncertainty: 0.002, signals: ["speed", "pos"], shifted: true },
      { later: 0, uncertainty: 0.001, signals: ["cmd", "o1"], shifted: false }],
    drift: { start: 0.1, end: 0.6, t0: 3, t1: 57, rate: 0.0093, signals: ["speed", "pos"] } },
  { t: 29.99, kind: "nodata", signals: ["RPM"], run: "B", cause: "gap", t0: 29.99, t1: 35.01, count: 1 },
  { t: 12, kind: "nodata", signals: ["rx_byte"], run: "A", cause: "gap", t0: 17.99, t1: 19.5, count: 3 },
];

describe("every kind as a sentence", () => {
  for (const [lang, dict] of [["en", en], ["he", he]] as const) {
    it(`${lang}: no placeholder left, the names and numbers in it`, () => {
      const st = new Story(fill(dict as Record<string, string>), lang, "A");
      for (const e of EV) {
        const s = st.line(e);
        expect(s, e.kind).not.toMatch(/\{\w+\}/);
        expect(s.length, e.kind).toBeGreaterThan(10);
      }
      expect(st.artefacts(EV[6]).length).toBe(2);
    });
  }
  const st = new Story(fill(en as Record<string, string>), "en", "A");
  const say = (i: number) => plain(st.line(EV[i]));
  it("the same facts as the CLI", () => {
    expect(say(0)).toBe("ctrl.elevator, nav.q parted first, together (their order cannot be told)");
    expect(say(1)).toBe("nav.pitch parted (A above B); then true.pitch (8.06 s), nav.speed (8.4 s)");
    expect(say(2)).toContain("nav.q no longer tracks true.q in B: nav.q − true.q = -0.01, where A kept them equal (also nav.speed / true.speed)");
    expect(say(3)).toBe("true.q (w, x, y, z) left everything A did: -0.0138 (A stayed within -0.0137 … 0.0025); at most -0.2588, 1,501 % of A's range beyond it; 3.28 s after true.qw parted");
    expect(say(4)).toBe("nav.status is DEGRADED in B from here, where A has OK (A does not take this value then)");
    expect(say(5)).toBe("ctrl.kq is 4.5 in B from here, where A has 6 (A switches to it at 21.72 s, 2.54 s later); the same again from 26.3 s; it switches when nav.speed crosses 27, 30 in both runs");
    expect(say(6)).toContain("the angles are singular here in B (true.pitch 87.09°, within 3° of 90)");
    expect(say(7)).toBe("true.roll jumps in B only: -0.27 → 179.7 in one sample (A's largest step 0.0054) (true.yaw with it)");
    expect(say(8)).toBe("ctrl.elevator rests on its lower limit -25 in B only (to the end)");
    expect(say(9)).toBe("nav.q: A − B runs away, doubling every 0.32 s (B moves away)");
    expect(say(10)).toBe("gps.alt: not a number in B from here, while A has them");
    expect(say(11)).toBe("7 of 11 signals not yet apart part within 0.74 s: the cascade - what parts after it is a consequence");
    expect(say(12)).toBe("B ends here, 2.94 s before A");
  });
  it("IV10: a shift in time - the same words as the report and the CLI (shift_sentence)", () => {
    expect(say(13)).toBe("B is A, 0.37 s later (3 signals agree): lined up that way nothing parts");
    expect(say(14)).toBe("speed, pos: the same in A as in B, 0.37 s later; the other 2 signals not shifted: lined up that way 3 of 4 "
      + "signals still part - the first then is x (40.01 s); it grows from 0.1 s to 0.6 s through the run (3 s to 57 s): clocks at different rates?");
    expect(plain(st.lookFirst({ parted: EV[0], event: null, shift: EV[13] })[0])).toBe(say(13));
    expect(plain(st.line({ ...EV[13], partedWithout: 40, checked: 16 }))).toMatch(/nothing parts \(judged again: the first 16 that parted\)$/);
  });
  it("IV10: the shift as a reader uses it, and as a row of what differs (the report's shift_number / shift_row)", () => {
    expect(shiftNumber(0.369656, 0.000577)).toBe("0.37");
    expect(shiftNumber(-0.37, 0.004)).toBe("0.37");
    expect(shiftNumber(0.369656, 0.006)).toBe("0.370 ± 0.006");
    expect(shiftNumber(0.0399, 0.00004)).toBe("0.0399");
    expect(shiftNumber(0.0399, 0.0006)).toBe("0.0399 ± 0.0006");
    expect(shiftNumber(12.34, 0.3)).toBe("12.3 ± 0.3");
    expect(shiftNumber(123.4, 0.3)).toBe("123");
    expect(shiftNumber(0.1, 0)).toBe("0.1");
    const e = { t: 0, kind: "shift", signals: ["a", "b"], later: -0.25, uncertainty: 0.001 } as PartedEvent;
    expect(plain(st.shiftRow(e as never))).toBe("Time: A 0.25 s later than B");
    expect(plain(st.shiftRow({ ...e, groups: [{ signals: ["c"], shifted: false }] } as never))).toBe("Time: a, b 0.25 s later in A");
    const he_ = new Story(fill(he as Record<string, string>), "he", "A");
    expect(plain(he_.shiftRow(e as never))).toBe("זמן: A מאוחרת ב-0.25 שנ׳ מ-B");
  });
  it("the reference turns the wording", () => {
    const b = new Story(fill(en as Record<string, string>), "en", "B");
    expect(plain(b.line({ ...EV[3], run: "A" }))).toMatch(/^true\.q \(w, x, y, z\) left everything B did/);
  });
  it("a kind added later is said by its name with its signals - never dropped", () => {
    expect(plain(st.line({ t: 1, kind: "wobble", signals: ["x [m]", "y"] }))).toBe("x, y: wobble");
  });
  it("an uncertain time is the range it lies in, never before the range's start", () => {
    expect(plain(st.when(3.66, 0.74))).toBe("between 2.92 and 4.4 s");
    expect(plain(st.when(1, 2, 0))).toBe("between 0 and 3 s");
    expect(plain(st.when(8.02, 0))).toBe("8.02 s");
  });
  it("where to look first: the first parting, and the first thing the other run did that the reference never did", () => {
    const lf = st.lookFirst({ parted: EV[0], event: EV[2] }).map(plain);
    expect(lf[0]).toBe("ctrl.elevator, nav.q parted first (8.02 s)");
    expect(lf[1]).toBe("The first thing B did that A never did: two signals stopped tracking - nav.q, true.q, nav.speed and 1 more (8.02 s)");
    expect(st.lookFirst(undefined)).toEqual([]);
  });
  it("a line's signals for the plots: a relation's pairs, else its signals", () => {
    expect(lineSignals(EV[2])).toEqual(["nav.q [deg/s]", "true.q [deg/s]", "nav.speed [m/s]", "true.speed [m/s]"]);
    expect(lineSignals(EV[12])).toEqual([]);
  });
});

describe("a number with few levels steps; a named state switches (the report's and the CLI's rule)", () => {
  const torque: PartedEvent = { t: 3, kind: "state", signals: ["motor.torque [N*m]"], run: "B", a: 1, b: 1.1, was: 0, textA: null, textB: null,
    otherSwitch: null, lag: null, back: null, first: true };
  const gain: PartedEvent = { t: 19.18, kind: "state", signals: ["ctrl.kq"], run: "B", a: 6, b: 4.5, was: 6, textA: null, textB: null,
    otherSwitch: 21.72, lag: 2.54, back: null };
  const flag: PartedEvent = { t: 33.28, kind: "state", signals: ["ctrl.limited"], run: "B", a: 0, b: 1, was: 0, textA: null, textB: null,
    otherSwitch: null, lag: null, back: null };
  const named: PartedEvent = { t: 14.34, kind: "state", signals: ["nav.status"], run: "B", a: 0, b: 1, was: 0, textA: "OK", textB: "DEGRADED",
    otherSwitch: null, lag: null, back: null, first: true };
  const st = new Story(fill(en as Record<string, string>), "en", "A");
  it("both runs stepped at once: each to its own value, no 'does not take this value'", () => {
    expect(plain(st.line(torque))).toBe("motor.torque steps to 1.1 in B, where A steps to 1 - the first parting");
  });
  it("one run stepped: from what, and when the other makes the same step", () => {
    expect(plain(st.line(gain))).toBe("ctrl.kq steps from 6 to 4.5 in B, where A stays at 6 (A steps to it at 21.72 s, 2.54 s later)");
    expect(plain(st.line(flag))).toBe("ctrl.limited steps from 0 to 1 in B, where A stays at 0 (A does not reach it then)");
  });
  it("a named state still switches", () => {
    expect(plain(st.line(named))).toBe("nav.status is DEGRADED in B from here, where A has OK - the first parting (A does not take this value then)");
  });
  it("where to look first: a stepped number parted, a named state switched; plural in Hebrew", () => {
    const lf = (p: PartedEvent) => plain(st.lookFirst({ parted: { t: p.t, kind: "state", signals: p.signals, run: "B" } }, 0, 40, [p])[0]);
    expect(lf(torque)).toBe("motor.torque parted first (3 s)");
    expect(lf(named)).toBe("nav.status switched first (14.34 s)");
    const sh = new Story(fill(he as Record<string, string>), "he", "A");
    const two = plain(sh.lookFirst({ parted: { t: 8.02, kind: "parted", signals: ["a", "b"] } })[0]);
    expect(two).toContain("נפרדו ראשונים");
    for (const e of [torque, gain, flag]) expect(sh.line(e)).not.toMatch(/\{\w+\}/);
  });
});

describe("Hebrew: a verb agrees with one signal and with several (the manager's sceptical pass)", () => {
  const sh = new Story(fill(he as Record<string, string>), "he", "A");
  it("left the range: one / several; a vector's components are one", () => {
    const one: PartedEvent = { t: 2, kind: "outside", signals: ["x"], run: "B", value: 3, refRange: [0, 1], extreme: 5, beyond: 4 };
    const two: PartedEvent = { ...one, signals: ["x", "y"] };
    const vec: PartedEvent = { ...one, signals: ["q.x", "q.w"], vgroups: [{ label: "q (w, x)", names: ["q.x", "q.w"] }] };
    expect(plain(sh.line(one))).toContain("x יצא מכל");
    expect(plain(sh.line(two))).toContain("x, y יצאו מכל");
    expect(plain(sh.line(vec))).toContain("q (w, x) יצא מכל");
  });
  it("what a singular attitude explains: one name, one verb", () => {
    const sg = { ...EV[6], artefacts: [{ t: 1, kind: "jump", signals: ["r"] }, { t: 1, kind: "parted", signals: ["r", "y"] }] } as PartedEvent;
    expect(sh.artefacts(sg).map(plain)).toEqual(["r קפץ ב-1 שנ׳: אותו תוצר", "r, y נפרדו ב-1 שנ׳: אותו תוצר"]);
  });
});


describe("the account names the runs by the recordings' own letters (finding 21)", () => {
  const sw = { A: "B", B: "A" };
  it("after Swap each role letter becomes its recording's tag once - never swapped back; names and numbers kept", () => {
    expect(relabel("motor.torque steps to 1 in B, where A steps to 1.1", sw)).toBe("motor.torque steps to 1 in A, where B steps to 1.1");
    expect(relabel("\u2068A.speed\u2069 parted (B above A)", sw)).toBe("\u2068A.speed\u2069 parted (A above B)");
    expect(relabel("\u2068x\u2069 הוא 1 ב-B מכאן, כשב-A \u20660\u2069", sw)).toBe("\u2068x\u2069 הוא 1 ב-A מכאן, כשב-B \u20660\u2069");
    expect(relabel("A − B runs away", { A: "C", B: "A" })).toBe("C − A runs away");
  });
  it("nothing to do: tags A and B, missing or the same", () => {
    for (const tags of [{ A: "A", B: "B" }, { A: "", B: "B" }, { A: "A", B: "A" }, null]) expect(relabel("A above B", tags)).toBe("A above B");
  });
  it("a whole swapped story line: its letters equal the tags", () => {
    const st = new Story(fill(en as Record<string, string>), "en", "B");
    const line = relabel(st.line({ t: 3, kind: "state", signals: ["motor.torque [N*m]"], run: "B", a: 1.1, b: 1, was: 0, first: true } as PartedEvent), sw);
    expect(plain(line)).toBe("motor.torque steps to 1 in A, where B steps to 1.1 - the first parting");
  });
});

describe("the shift's sentences agree in number (Hebrew), as the report's do", () => {
  const sh = new Story(fill(he as Record<string, string>), "he", "A");
  const base = { t: 0, kind: "shift", later: 0.37, uncertainty: 0, signals: ["x"], groups: [{ signals: ["x"], shifted: true }] } as unknown as PartedEvent;
  it("one signal agrees; one not shifted; one still parts", () => {
    expect(plain(sh.line(base))).toContain("(סיגנל אחד מסכים)");
    const part = { ...base, groups: [{ signals: ["x"], shifted: true }, { signals: ["y"], shifted: false }] } as unknown as PartedEvent;
    expect(plain(sh.line(part))).toContain("x: זהה ב-B");
    expect(plain(sh.line(part))).toContain("הסיגנל האחר אינו מוזז");
    const some = { ...base, signals: ["x", "z"], explains: "some", partedWith: 1, partedWithout: 4, first: { name: "y", t: 2 } } as unknown as PartedEvent;
    expect(plain(sh.line(some))).toContain("סיגנל אחד מתוך 4 עדיין נפרד");
  });
});

describe("two sums of noise drifting apart (M1): one quiet line, and where to look first only when nothing else parted", () => {
  const dr: PartedEvent = { t: 0.4, kind: "drift", signals: ["BAT.CurrTot [Ah]", "BAT.EnrgTot [Wh]"], tUncertainty: 0 };
  it("the line and where to look first, in English and Hebrew", () => {
    const se = new Story(fill(en as Record<string, string>), "en", "A"), sh = new Story(fill(he as Record<string, string>), "he", "A");
    expect(plain(se.line(dr))).toBe("BAT.CurrTot, BAT.EnrgTot: A and B drift apart as two sums of independent noise do - the difference grows like a random walk, with no event");
    expect(plain(se.lookFirst({ parted: dr })[0])).toContain("Only BAT.CurrTot, BAT.EnrgTot parted (0.4 s)");
    expect(plain(sh.line(dr))).toContain("כמו הילוך מקרי");
    expect(plain(sh.lookFirst({ parted: dr })[0])).toContain("רק ב-BAT.CurrTot, BAT.EnrgTot");
  });
});

describe("numbers a reader can use (U1, U2): the report's and the CLI's sec / nums", () => {
  const se = new Story(fill(en as Record<string, string>), "en", "A");
  it("a moment on an epoch clock keeps its hundredths; small ones as before", () => {
    expect(fmtSec(1702912345.25, "en")).toBe("1702912345.25");
    expect(fmtSec(8.02, "en")).toBe("8.02");
    // the header's "A moved by" (WhereParted): two epoch clocks apart, either sign, six digits as the CLI's
    expect(fmtSec(-1702912345.25, "en", 6)).toBe("-1702912345.25");
    expect(fmtSec(864000.5, "en", 6)).toBe("864000.5");          // ten days: fmtNum wrote 8.640e+5
    expect(fmtSec(0.3725, "en", 6)).toBe("0.3725");
    expect(plain(se.when(1700000012.34, 0))).toBe("1700000012.34 s");
    expect(plain(se.when(1700000012.34, 2.5))).toBe("between 1700000009.84 and 1700000014.84 s");
    expect(plain(se.when(0.38, 0.38 - 6.384e-15))).toBe("between 0 and 0.76 s");
  });
  it("two different numbers never read the same", () => {
    expect(apart([35.6401, 35.6412], (v, d) => v.toPrecision(d))).toEqual(["35.640", "35.641"]);
    const out: PartedEvent = { t: 2, kind: "outside", signals: ["lng"], run: "B", value: 35.6412, refRange: [35.6371, 35.6402], extreme: 35.6431, beyond: 1 };
    expect(plain(se.line(out))).toContain("35.641 (A stayed within 35.637 … 35.64)");
    const jump: PartedEvent = { t: 2, kind: "jump", signals: ["lon"], run: "B", from: 34.8712, to: 34.8743, refMaxStep: 0.0001 };
    expect(plain(se.line(jump))).toContain("34.871 → 34.874");
  });
});

describe("a hole in one run's samples (svcore/divergence.py gaps)", () => {
  it("says where, or how many and the longest - as the CLI", () => {
    const st = new Story(fill(en as Record<string, string>), "en", "A");
    expect(plain(st.line(EV[EV.length - 2]))).toBe("RPM: no samples in B from 29.99 to 35.01 s - not compared there");
    expect(plain(st.line(EV[EV.length - 1]))).toBe("rx_byte: no samples in A 3 times - the longest from 17.99 to 19.5 s; not compared there");
  });
});

describe("N-M8: in Hebrew a jump's two values read a → b (one left-to-right isolate), as in the report", () => {
  it("the arrow points from the old value to the new one", () => {
    const sh = new Story(fill(he as Record<string, string>), "he", "A");
    const jump: PartedEvent = { t: 2, kind: "jump", signals: ["x"], run: "B", from: -0.0013, to: 0.0473, refMaxStep: 0.0001 };
    expect(sh.line(jump)).toMatch(/\u2066\u2066\u200e?-0.0013\u2069 → \u20660.0473\u2069\u2069/);
  });
});

describe("copies until a moment, and differences of single samples (the report's words)", () => {
  const se = new Story(fill(en as Record<string, string>), "en", "A"), sh = new Story(fill(he as Record<string, string>), "he", "A");
  const one: PartedEvent = { t: 40.01, kind: "copy", signals: ["s0"], first: true };
  const many: PartedEvent = { ...one, signals: ["s0", "s1", "s2", "s3"] };
  it("one line; where to look first: one recording until then", () => {
    expect(plain(se.line(one))).toBe("s0: A and B are copies of each other until here - from here each has its own values");
    expect(plain(se.line(many))).toContain("4 signals (s0, s1, s2, s3): A and B are copies");
    expect(plain(se.lookFirst({ parted: many })[0])).toContain("The runs are one recording until 40.01 s");
    expect(plain(sh.line(one))).toContain("העתקים זו של זו עד כאן");
    expect(plain(sh.lookFirst({ parted: many })[0])).toContain("הריצות הן הקלטה אחת עד");
  });
  it("a single sample is a quiet note", () => {
    const tr = fill(en as Record<string, string>);
    expect(plain(shortNote(tr, "en", { short: { count: 1, t: 20.01 } }))).toBe("differs for a single sample at 20.01 s - too short to count as a parting");
    expect(plain(shortNote(tr, "en", { short: { count: 7, t: 3.0008 } }))).toBe("differs for single samples 7 times, first at 3.001 s - too short to count as a parting");
    expect(shortNote(tr, "en", {})).toBe("");
  });
});

describe("N-M2: a shift's first parting is said within the range asked", () => {
  it("never before the range's start", () => {
    const st = new Story(fill(en as Record<string, string>), "en", "A", [12.345, 200]);
    const e = { t: 12.345, kind: "shift", later: 12.36, uncertainty: 0, signals: ["a", "b"], explains: "some", partedWith: 2,
      partedWithout: 9, first: { name: "ins.lat", t: 12.36, tUncertainty: 6.78 }, groups: [{ signals: ["a", "b"], shifted: true }] } as unknown as PartedEvent;
    expect(plain(st.line(e))).toContain("between 12.35 and 19.14 s");
  });
});

describe("names a reader can tell apart, and moments without an exponent (third pass)", () => {
  it("a long name keeps its start and its end; two that would read alike get longer", () => {
    const a = "vehicle.propulsion." + "motor_controller_left_front_".repeat(6) + "phase_current_alpha [A]";
    expect(shortName(a)).toHaveLength(48);
    expect(shortName(a).startsWith("vehicle.propulsion.motor") && shortName(a).endsWith("current_alpha [A]")).toBe(true);
    const b = a.replace("left_front_motor_controller_left_front_motor", "left_frXnt_motor_controller_left_front_motor");
    const [x, y] = shortNames([a, b]);
    expect(x).not.toBe(y);
    expect(shortName("short")).toBe("short");
  });
  it("a moment below a millisecond is never an exponent", () => {
    expect(fmtSec(3e-4, "en", 6)).toBe("0.0003");
    expect(fmtSec(3e-4, "en")).toBe("0");
  });
  it("T3-U2: the range header and the heat map's ticks read as the CLI and the report write them (`sec`)", () => {
    // the header (6 digits): "3.000e-4 – 23.9911 s" before; the CLI: 0.0003 - 23.9911
    expect([fmtSec(3e-4, "en", 6), fmtSec(23.9911, "en", 6)]).toEqual(["0.0003", "23.9911"]);
    expect(fmtSec(3e-4, "he", 6)).toBe("0.0003");
    // the heat map's first tick (5 digits)
    expect(fmtSec(3e-4, "en", 5)).toBe("0.0003");
    expect(fmtSec(-3e-4, "en", 6)).toBe("-0.0003");
    // rounded away: "0", never "-0" (sec's round(t) == 0)
    expect(fmtSec(-1e-5, "en")).toBe("0");
    expect(fmtSec(1e-5, "en")).toBe("0");
  });
});
