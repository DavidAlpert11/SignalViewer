/* IV9: the story of a divergence in words - *Where to look first* and *What happened, in order*, one sentence per line
   of the backend's account (svcore/divergence_story.py: the numbers; the words are made where they live - here from
   i18n, en + he; the CLI's English in signalviewer/investigation.py says the same facts). An order of events, never a
   cause. A kind this screen does not know yet is said by its name with its signals - never dropped.
   Names and numbers are isolated (U+2068 / U+2066 ... U+2069) so a Hebrew sentence keeps them whole. */
import type { PartedEvent } from "./api";
import { fmtNum, type Lang, type TKey } from "./i18n";

export type Tr = (k: TKey, p?: Record<string, string | number>) => string;
type E = PartedEvent & Record<string, unknown>;

/** U1: a moment, whatever its magnitude - `sig` significant digits (as fmtNum), but never fewer decimals than a
 *  moment of 10^(sig-1) s gets: a clock in epoch seconds keeps its hundredths ("1702912345.25", never "1.7e+9"); the
 *  report's and the CLI's `sec` (app/reportparts_investigate.py), the same rule. */
export function fmtSec(t: number, lang: Lang, sig = 4): string {
  // below a thousandth of a second: `sig - 1` decimals, never an exponent ("3.000e-4" - a moment below 1 ms at 4
  // digits is 0, never "-0": the CLI's and the report's `sec`)
  if (Number.isFinite(t) && t !== 0 && Math.abs(t) < 1e-3)
    return (Number(t.toFixed(sig - 1)) || 0).toLocaleString(lang === "he" ? "he-IL" : "en-US", { maximumFractionDigits: sig - 1 });
  if (!Number.isFinite(t) || Math.abs(t) < 10 ** (sig - 1)) return fmtNum(t, lang, sig);
  return t.toLocaleString(lang === "he" ? "he-IL" : "en-US", { maximumFractionDigits: Math.floor(sig / 2), useGrouping: false });
}

/** U2: numbers said together (a value and the range it left, a jump's two ends) - each with `sig` digits, and those
 *  that read like a different one with more, until two different numbers never read the same ("35.64 .. 35.64"); the
 *  report's `nums`. `f` formats one with `d` digits. */
export function apart(vs: number[], f: (v: number, d: number) => string, sig = 4): string[] {
  const ks = vs.map(() => sig);
  for (;;) {
    const out = vs.map((v, i) => f(v, ks[i]));
    const clash = new Set<number>();
    vs.forEach((a, i) => vs.forEach((b, j) => { if (j < i && a !== b && out[i] === out[j]) { clash.add(i); clash.add(j); } }));
    if (!clash.size || Math.max(...ks) >= 17) return out;
    clash.forEach((i) => { ks[i] += 1; });
  }
}

/** a number with `d` significant digits - fmtNum's form, with the digits kept where it writes an exponent */
export function fmtDigits(v: number, lang: Lang, d: number): string {
  const a = Math.abs(v);
  if (a !== 0 && Number.isFinite(v) && (a >= 1e6 || a < 1e-3)) return v.toExponential(Math.max(3, d - 1));
  return fmtNum(v, lang, d);
}

/** a signal's name without its unit, isolated */
export const bare = (n: string) => `\u2068${shortName(unitless(n))}\u2069`;
const unitless = (n: string) => n.replace(/\s*\[[^\]]*\]\s*$/, "");
/** names said together, without their units, shortened and told apart, isolated */
const bares = (list: string[]) => shortNames(list.map(unitless)).map((n) => `\u2068${n}\u2069`);

/** A name in a sentence, a list or a row: at most `most` characters, its middle left out (start … end - the unit at
 *  its end is what tells it); the whole name stays in a tooltip / the report's table (the report's `short_name`). */
export function shortName(name: string, most = TEXT_NAME): string {
  const c = [...name];
  if (c.length <= most) return name;
  const k = most - 1;
  return c.slice(0, Math.ceil(k / 2)).join("") + "…" + c.slice(c.length - Math.floor(k / 2)).join("");
}
export const TEXT_NAME = 48;

/** Names listed together: each as shortName; two different names that would read the same keep more of their END
 *  (where names of one system differ: "…_alpha [A]" / "…_beta [A]") within the same length, else grow (the report's
 *  `short_names`, the same rule). */
export function shortNames(names: string[], most = TEXT_NAME): string[] {
  const tails = names.map(() => Math.floor((most - 1) / 2)), ks = names.map(() => most);
  const cut = (n: string, k: number, tail: number) => {
    const c = [...n];
    return c.length <= k ? n : c.slice(0, Math.max(1, k - 1 - tail)).join("") + "…" + c.slice(c.length - tail).join("");
  };
  for (;;) {
    const out = names.map((n, i) => cut(n, ks[i], tails[i]));
    const clash = new Set<number>();
    out.forEach((a, i) => out.forEach((b, j) => { if (j < i && a === b && names[i] !== names[j]) { clash.add(i); clash.add(j); } }));
    if (!clash.size) return out;
    clash.forEach((i) => { if (tails[i] < ks[i] - 4) tails[i] += 2; else { ks[i] += 8; tails[i] = Math.floor((ks[i] - 1) / 2); } });
  }
}
const iso = (v: string) => `\u2066${v}\u2069`;

/** The words of one line, and how its time is said. */
export class Story {
  private tr: Tr; private lang: Lang; private ref: "A" | "B";
  /** the range asked (`from` .. `to`): every window said lies in it (a shift's first parting started before it) */
  private span: [number, number];
  constructor(tr: Tr, lang: Lang, ref: "A" | "B", span: [number, number] = [-Infinity, Infinity]) {
    this.tr = tr; this.lang = lang; this.ref = ref; this.span = span;
  }
  private n = (v: unknown, d = 4) => iso(typeof v === "number" ? fmtNum(v, this.lang, d) : String(v ?? "–"));
  /** a moment (U1) */
  private s = (v: unknown) => iso(typeof v === "number" ? fmtSec(v, this.lang) : String(v ?? "–"));
  /** numbers said together, told apart (U2) */
  private ns = (vs: unknown[], d = 4) => apart(vs.map(Number), (v, k) => fmtDigits(v, this.lang, k), d).map(iso);
  private other = (run: unknown) => (run === "A" ? "B" : "A");

  /** names for a sentence: at most `most`, "and N more" */
  names(list: string[], most = 6): string {
    const said = bares(list.slice(0, most)).join(", ");
    return list.length > most ? this.tr("stMore", { names: said, n: list.length - most }) : said;
  }
  /** a line's signals: a vector's components by their group's label */
  said(e: { vgroups?: unknown; signals: string[] }, list = e.signals, most = 6): string {
    const groups = (Array.isArray(e.vgroups) ? e.vgroups : []) as { label: string; names: string[] }[];
    const inside = new Set(groups.flatMap((g) => g.names));
    const told = [...groups.map((g) => `\u2068${g.label}\u2069`), ...bares(list.filter((x) => !inside.has(x)))];
    const said = told.slice(0, most).join(", ");
    return told.length > most ? this.tr("stMore", { names: said, n: told.length - most }) : said;
  }

  /** how many things a line names (a vector's components are one: its group) - for a verb's number */
  count(e: { vgroups?: unknown; signals: string[] }): number {
    const groups = (Array.isArray(e.vgroups) ? e.vgroups : []) as { names: string[] }[];
    const inside = new Set(groups.flatMap((g) => g.names));
    return groups.length + e.signals.filter((x) => !inside.has(x)).length;
  }

  /** when: the time, or - uncertain - the range it lies in (within the range looked at: `from` .. `to`) */
  when(t: number, u?: unknown, from = -Infinity, to = Infinity): string {
    const un = typeof u === "number" ? u : 0;
    if (!(un > 0)) return this.tr("stAt", { t: this.s(t) });
    // a moment within a billionth of the other's size of zero is 0 (the float left of t - u) - the report's `moments`
    const ends = [Math.max(from, t - un), Math.min(to, t + un)], big = Math.max(1, ...ends.map(Math.abs));
    const [a, b] = apart(ends.map((v) => (Math.abs(v) < 1e-9 * big ? 0 : v)), (v, k) => fmtSec(v, this.lang, k)).map(iso);
    return this.tr("stBetween", { a, b });
  }

  /** what an event comes after (an order, never a cause) */
  private after(e: E): string {
    const a = e.after as { kind: string; signals: string[]; dt: number } | undefined;
    if (!a) return "";
    const known = ["parted", "outside", "state", "limit", "runaway", "relation", "jump", "singular", "nodata", "drift", "copy"];
    const what = known.includes(a.kind) ? this.tr(`stW_${a.kind}` as TKey, { ref: this.ref }) : a.kind;
    return this.tr("stAfter", { dt: this.n(a.dt, 3), names: this.names(a.signals, 2), what });
  }

  /** One line of the account as a sentence. */
  line(ev: PartedEvent): string {
    const e = ev as E, k = e.kind, sig = e.signals ?? [];
    const run = (e.run as string) ?? "B", oth = this.other(run);
    switch (k) {
      case "parted": {
        const up = (e.up as boolean[] | undefined) ?? [];
        let text = sig.length === 1
          ? this.tr(e.first ? "stPartedFirst" : "stParted", { names: this.said(e), dir: this.tr(up[0] ? "stAAbove" : "stBAbove") })
          : this.tr(e.first ? "stTogetherFirst" : "stTogether", { names: this.said(e) });
        const art = (e.artefact as string[] | undefined) ?? [];
        if (art.length) text += this.tr("stArtefact", { names: this.names(art) });
        const then = (e.then as { t: number; signals: string[] }[] | undefined) ?? [];
        if (then.length) {
          const items = then.slice(0, 4).map((x) => this.tr("stThenItem", { names: this.said(e, x.signals, 3), t: this.s(x.t) })).join(", ");
          text += this.tr("stThen", { list: items }) + (then.length > 4 ? this.tr("stAndMore", { n: then.length - 4 }) : "");
        }
        return text;
      }
      case "outside": {
        const [lo, hi] = (e.refRange as number[]) ?? [NaN, NaN];
        const [value, l, h, extreme] = this.ns([e.value, lo, hi, e.extreme]);
        return this.tr(this.count(e) === 1 ? "stOutside" : "stOutsideMany", { names: this.said(e), ref: this.ref, value, lo: l, hi: h,
          extreme, pct: this.n(Math.round(100 * Number(e.beyond)), 6) })
          + (typeof e.back === "number" ? this.tr("stBack", { t: this.s(e.back) }) : "") + this.after(e);
      }
      case "limit":
        return this.tr(sig.length === 1 ? "stLimit" : "stLimitMany", { names: this.names(sig), side: this.tr(e.side === "upper" ? "stUpper" : "stLower"), value: this.n(e.value), run,
          until: typeof e.until === "number" ? this.tr("stUntil", { t: this.s(e.until) }) : this.tr("stToEnd") }) + this.after(e);
      case "singular": {
        const tri = (e.triple as { roll: string; pitch: string; yaw: string } | undefined) ?? { roll: sig[0], pitch: sig[1], yaw: sig[2] };
        return this.tr("stSingular", { roll: bare(tri.roll), pitch: bare(tri.pitch), yaw: bare(tri.yaw), run, value: this.n(e.value),
          margin: this.n(e.margin, 3) });
      }
      case "nodata":
        if (e.cause === "gap")                // a hole in one run's samples: no data there, never compared
          return this.tr(Number(e.count ?? 1) > 1 ? "stGaps" : "stGap", { names: this.names(sig), run,
            t0: this.s(e.t0 as number), t1: this.s(e.t1 as number), n: String(e.count ?? 1) });
        return this.tr("stNodata", { names: this.names(sig), what: this.tr(e.cause === "nan" ? "stNan" : "stNoSamples"), run, oth });
      case "ends":
        return this.tr("stEnds", { run, by: this.n(e.by, 3), oth });
      case "state": {
        const known = (["a", "b", "was"] as const).filter((k) => typeof e[k] === "number");
        const said = Object.fromEntries(this.ns(known.map((k) => e[k])).map((x, i) => [known[i], x])) as Record<string, string>;
        const val = (r: string) => (r === "A" ? (e.textA as string) || (said.a ?? "–") : (e.textB as string) || (said.b ?? "–"));
        const say = (v: string) => (/^\u2066/.test(v) ? v : `\u2068${v}\u2069`);
        // a number with few levels steps (each run to its own value, or one run only); a named state switches
        const step = stepped(ev), one = sig.length === 1;
        const p = { names: this.names(sig, 3), v: say(val(run)), run, oth, w: say(val(oth)), was: said.was ?? this.n(e.was) };
        let text = this.tr(step === "both" ? (one ? "stStepBoth" : "stStepBothMany") : step === "one" ? (one ? "stStepOne" : "stStepOneMany")
          : one ? "stStateOne" : "stStateMany", p);
        if (e.first) text += this.tr("stFirstParting");
        if (typeof e.otherSwitch === "number") {
          const lag = Number(e.lag);
          text += this.tr(step ? (lag > 0 ? "stStepOtherLater" : "stStepOtherEarlier") : lag > 0 ? "stOtherLater" : "stOtherEarlier",
            { oth, t: this.s(e.otherSwitch), lag: this.n(Math.abs(lag), 3) });
        } else if (step !== "both") text += this.tr(step ? "stStepOtherNot" : "stOtherNot", { oth });
        if (typeof e.back === "number") text += this.tr("stSameAgain", { t: this.s(e.back) });
        const sch = e.scheduledBy as { name: string; levels: { at: number }[] } | undefined;
        if (sch?.levels?.length) {
          const at = [...new Set(sch.levels.map((l) => Number(l.at.toPrecision(4))))].sort((p, q) => p - q);
          text += this.tr("stScheduled", { name: bare(sch.name), levels: this.ns(at).join(", ") });
        }
        return text + this.after(e);
      }
      case "relation": {
        const [lo, hi] = (e.refRange as number[]) ?? [NaN, NaN];
        const pairs = (e.pairs as string[][] | undefined) ?? [];
        const also = pairs.slice(1).map((p) => `${bare(p[0])} / ${bare(p[1])}`);
        // a range of zero (an estimate equal to its truth) read "within 0 … 0": kept them equal
        return this.tr(lo === 0 && hi === 0 ? "stRelationEq" : "stRelation", { a: bare(sig[0]), b: bare(sig[1] ?? ""), run, value: this.ns([e.value, lo, hi])[0], ref: this.ref,
          lo: this.ns([lo, hi], 3)[0], hi: this.ns([lo, hi], 3)[1] })
          + (also.length ? this.tr("stAlso", { list: also.slice(0, 3).join(", ") + (also.length > 3 ? this.tr("stAndMore", { n: also.length - 3 }) : "") }) : "")
          + this.after(e);
      }
      case "jump":
        return this.tr("stJump", { name: bare(sig[0]), run, from: this.ns([e.from, e.to])[0], to: this.ns([e.from, e.to])[1], ref: this.ref, step: this.n(e.refMaxStep, 3) })
          + (sig.length > 1 ? this.tr("stWithIt", { names: this.names(sig.slice(1), 4) }) : "") + this.after(e);
      case "runaway":
        return this.tr("stRunaway", { name: bare(sig[0]), d: this.n(e.doubling, 2), run }) + this.after(e);
      case "shift":
        return this.shift(e);
      case "drift":
        return this.tr("stDrift", { names: this.names(sig, 4) });
      case "copy":
        return sig.length === 1 ? this.tr("stCopy", { names: this.names(sig) }) : this.tr("stCopyMany", { n: this.n(sig.length, 6), names: this.names(sig, 4) });
      case "cascade":
        return this.tr("stCascade", { count: this.n(e.count, 6), of: this.n(e.of, 6), w: this.n(e.window, 2) });
      default:
        return this.tr("stUnknown", { names: this.names(sig) || "–", kind: k });
    }
  }

  /** IV10: the runs differ by a shift in time - which is later, by how much, what lining them up that way leaves
   *  (the report's and the CLI's wording: app/reportparts_investigate.py shift_sentence) */
  shift(e: E): string {
    const later = Number(e.later), late = later >= 0 ? "B" : "A", early = later >= 0 ? "A" : "B";
    const s = iso(shiftNumber(later, Number(e.uncertainty)));
    const groups = (e.groups as { signals: string[]; shifted: boolean }[] | undefined) ?? [];
    const rest = groups.filter((g) => !g.shifted).flatMap((g) => g.signals);
    const one = (e.signals ?? []).length === 1;           // a verb agrees with one signal or several
    let text = rest.length
      ? this.tr(one ? "stShiftPartOne" : "stShiftPart", { names: this.names(e.signals ?? []), late, early, s,
        rest: this.tr(rest.length === 1 ? "stShiftRestOne" : "stShiftRest", { n: this.n(rest.length, 6) }) })
      : this.tr(one ? "stShiftOne" : "stShift", { late, early, s, n: this.n((e.signals ?? []).length, 6) });
    const first = e.first as { name: string; t: number; tUncertainty?: number } | undefined;
    const checked = typeof e.checked === "number" ? e.checked : undefined;
    if (e.explains === "all") text += this.tr("stShiftAll");
    else if (e.explains === "some" && first)
      text += this.tr(Number(e.partedWith) === 1 ? "stShiftSomeOne" : "stShiftSome", { k: this.n(e.partedWith, 6), m: this.n(Math.min(Number(e.partedWithout), checked ?? Infinity), 6),
        name: bare(first.name), at: this.when(first.t, first.tUncertainty, ...this.span) });
    if (checked && (e.explains === "all" || e.explains === "some")) text += this.tr("stShiftChecked", { n: this.n(checked, 6) });
    const d = e.drift as { start: number; end: number; t0: number; t1: number } | undefined;
    if (d) text += this.tr("stShiftDrift", { a: iso(shiftNumber(d.start, 0)), b: iso(shiftNumber(d.end, 0)),
      t0: this.s(d.t0), t1: this.s(d.t1) });
    return text;
  }

  /** IV10: the same fact as a row of *what differs between the runs*, short (report / CLI: shift_row) */
  shiftRow(e: E): string {
    const later = Number(e.later), late = later >= 0 ? "B" : "A", early = later >= 0 ? "A" : "B";
    const s = iso(shiftNumber(later, Number(e.uncertainty)));
    const rest = ((e.groups as { signals: string[]; shifted: boolean }[] | undefined) ?? []).some((g) => !g.shifted);
    let text = rest ? this.tr((e.signals ?? []).length === 1 ? "stShiftRowPartOne" : "stShiftRowPart", { names: this.names(e.signals ?? []), s, late }) : this.tr("stShiftRow", { late, early, s });
    const d = e.drift as { start: number; end: number } | undefined;
    if (d) text += this.tr("stShiftRowDrift", { a: iso(shiftNumber(d.start, 0)), b: iso(shiftNumber(d.end, 0)) });
    return text;
  }

  /** the folded lines under a singular line: the other two angles' partings and jumps from there */
  artefacts(ev: PartedEvent): string[] {
    const xs = ((ev as E).artefacts as { t: number; kind: string; signals: string[] }[] | undefined) ?? [];
    const one = (x: { signals: string[] }) => x.signals.length === 1;
    return xs.map((x) => this.tr(x.kind === "jump" ? (one(x) ? "stArtJumpedOne" : "stArtJumped") : one(x) ? "stArtPartedOne" : "stArtParted",
      { names: this.names(x.signals), t: this.s(x.t) }));
  }

  /** *Where to look first*: the first parting; the first thing the other run did that the reference never did. */
  lookFirst(lf: { parted?: PartedEvent | null; event?: PartedEvent | null; shift?: PartedEvent } | undefined, from = -Infinity, to = Infinity,
    story: PartedEvent[] = []): string[] {
    if (lf?.shift) return [this.shift(lf.shift as E)];     // IV10: one shift in time explains every parting - that first
    const out: string[] = [];
    const p = lf?.parted;
    if (p?.kind === "copy") out.push(this.tr((p.signals?.length ?? 0) > 1 ? "stLookCopyMany" : "stLookCopy",
      { names: this.names(p.signals, 3), at: this.when(p.t, p.tUncertainty, from, to) }));
    else if (p?.kind === "drift") out.push(this.tr("stLookDrift", { names: this.names(p.signals, 3), at: this.when(p.t, p.tUncertainty, from, to) }));
    else if (p) {
      // the account's own line says whether it switched (a named state) or parted (a number that stepped)
      const full = story.find((e) => e.kind === p.kind && e.t === p.t && e.signals?.join("|") === p.signals?.join("|")) ?? p;
      const sw = p.kind === "state" && !stepped(full), many = (p.signals?.length ?? 0) > 1;
      out.push(this.tr(sw ? (many ? "stLookSwitchedMany" : "stLookSwitched") : many ? "stLookPartedMany" : "stLookParted",
        { names: this.names(p.signals, 3), at: this.when(p.t, p.tUncertainty, from, to) }));
    }
    const e = lf?.event;
    if (e) {
      const known = ["outside", "relation", "jump", "limit", "state", "runaway", "nodata", "ends", "singular", "cascade", "parted", "drift", "copy"];
      out.push(this.tr("stLookEvent", { run: e.run ?? this.other(this.ref), ref: this.ref,
        what: known.includes(e.kind) ? this.tr(`stK_${e.kind}` as TKey) : e.kind,
        names: e.signals?.length ? this.names(e.signals, 3) : "–", at: this.when(e.t, e.tUncertainty, from, to) }));
    }
    return out;
  }
}

/** IV10: a shift as a reader uses it - three significant digits, its uncertainty (one digit) only where it matters at
 *  the precision shown: "0.37", "0.370 ± 0.006" (the report's and the CLI's shift_number, the same rule). */
export function shiftNumber(later: number, unc: number): string {
  const v = Math.abs(later);
  const dec = v > 0 ? Math.max(0, 2 - Math.floor(Math.log10(v))) : 0;
  const shown = dec ? v.toFixed(dec).replace(/0+$/, "").replace(/\.$/, "") : v.toFixed(0);
  const places = shown.includes(".") ? shown.split(".")[1].length : 0;
  const u = unc > 0 ? Number(unc.toPrecision(1)) : 0;
  if (u < 0.5 * 10 ** -places) return shown;
  const ud = Math.max(0, -Math.floor(Math.log10(u)));
  return `${v.toFixed(ud)} ± ${u.toFixed(ud)}`;
}

/** A state line of a NUMBER (no names for its values) said as a step - the same rule as the report's
 *  (app/reportparts_investigate.py `stepped`): "both" - both runs stepped at the parting, each to its own value (just
 *  before it they held one value, `was`); "one" - only the run that switched; null - a named state, or too little known. */
export function stepped(ev: PartedEvent): "both" | "one" | null {
  const e = ev as E;
  if (e.kind !== "state" || e.textA || e.textB || typeof e.was !== "number") return null;
  const mine = e.run === "A" ? e.a : e.b, theirs = e.run === "A" ? e.b : e.a;
  if (typeof mine !== "number" || typeof theirs !== "number") return null;
  return theirs !== e.was ? "both" : "one";
}

/** The runs' letters as the recordings' own tags (the plots, the lists, the selects show them): the analysis says "A" and
 *  "B" for its two roles; after Swap role A is the recording tagged B. Each standalone letter outside a name or a number
 *  (those are isolated, U+2066 / U+2068 ... U+2069) is put once, all at the same time - never swapped back. No change
 *  when the tags are A and B, missing or the same. */
export function relabel(text: string, tags: { A: string; B: string } | null | undefined): string {
  if (!tags || !tags.A || !tags.B || tags.A === tags.B || (tags.A === "A" && tags.B === "B")) return text;
  return text.split(/([\u2066\u2068][^\u2069]*\u2069)/).map((part) => (/^[\u2066\u2068]/.test(part) ? part
    : part.replace(/(^|[^\p{L}\p{N}_])([AB])(?![\p{L}\p{N}_])/gu, (_m, pre: string, x: "A" | "B") => pre + tags[x]))).join("");
}

/** The signals a line puts on the plots: a relation's pairs (both signals of each), else its signals; the folded
 *  partings of a singular line add nothing (its triple is its signals). */
export function lineSignals(ev: PartedEvent): string[] {
  const pairs = (ev as E).pairs as string[][] | undefined;
  const names = pairs?.length ? pairs.flat() : ev.signals ?? [];
  return [...new Set(names)];
}

/** The core's `short` on an item: beyond the threshold for 1 - 2 samples, before any parting - a quiet note (the
 *  report's `short_said`). */
export function shortNote(tr: Tr, lang: Lang, x: { short?: { count: number; t: number } }): string {
  const sh = x.short;
  if (!sh) return "";
  return tr(sh.count === 1 ? "pvNoteShortOnce" : "pvNoteShort", { n: sh.count, t: `\u2066${fmtSec(sh.t, lang)}\u2069` });
}
