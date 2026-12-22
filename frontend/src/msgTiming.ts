/** MS-T: what the time between one message type's messages shows (svcore/bytestream.py timing_shape), in words -
 *  beside the message in the panel's list and on its interval histogram. */
export interface TimingShape {
  n: number; kind: "few" | "one" | "two" | "bursts" | "irregular";
  period?: number; jitter?: number; longest?: number; duration?: number; maxDuration?: number;
  modes?: { at: number; share: number; jitter: number }[];
  burst?: { size: number; inside: number; every: number };
  lost?: { gaps: number; messages: number };
}

type Tr = (k: string, v?: Record<string, string | number>) => string;

/** A time as an engineer reads it: µs, ms or s with 3 significant digits. */
export function fmtDt(s: number): string {
  const a = Math.abs(s);
  const [v, u] = a === 0 ? [0, "ms"] : a < 1e-3 ? [s * 1e6, "µs"] : a < 1 ? [s * 1e3, "ms"] : [s, "s"];
  return `${Number(v.toPrecision(3))} ${u}`;
}

/** The shape in one short line, the losses after it ("" when there are too few messages to tell). */
export function timingWords(sh: TimingShape | undefined, tr: Tr): string {
  if (!sh || sh.kind === "few") return sh ? tr("msgShapeFew") : "";
  let w: string;
  if (sh.kind === "one") w = tr("msgShapeOne", { p: fmtDt(sh.period ?? 0), j: fmtDt(sh.jitter ?? 0) });
  else if (sh.kind === "bursts" && sh.burst)
    w = tr("msgShapeBursts", { n: sh.burst.size, inside: fmtDt(sh.burst.inside), every: fmtDt(sh.burst.every) });
  else if (sh.kind === "two" && sh.modes?.length === 2) {
    const [a, b] = [...sh.modes].sort((x, y) => x.at - y.at);
    w = tr("msgShapeTwo", { a: fmtDt(a.at), b: fmtDt(b.at) });
  } else w = tr("msgShapeIrregular");
  if (sh.lost?.gaps) w += ` · ${nWord(tr, "msgShapeGaps", sh.lost.gaps)}: ${nWord(tr, "msgShapeMissing", sh.lost.messages)}`;
  return w;
}

/** MS6: what a marked sequence counter and device clock say (protocol.field_roles), in words */
export interface CounterInfo { field: string; lost: number; jumps: number; repeats: number }
export interface ClockInfo { field: string; tick: number; delayMax: number; delaySpread: number; driftPpm: number }

export function roleWords(c: CounterInfo | undefined, k: ClockInfo | undefined, tr: Tr): string {
  return [c ? tr("msgCounterWords", { f: c.field, parts: `${nWord(tr, "msgCtrMissing", c.lost)}, ${nWord(tr, "msgCtrRepeated", c.repeats)}` }) : "",
    k ? tr("msgClockWords", { f: k.field, d: fmtDt(k.delayMax), ppm: k.driftPpm }) : ""].filter(Boolean).join(" · ");
}

/* MSG-1 (owner's review, 2026-12-22): one count for one stream, in one wording - the Messages list's row, step 2 and
   step 4 say the same thing the report does: "1,830 found: 1,827 good, 2 bad checksum, 1 broken" (the server:
   svcore/protocol.py counts). */
export interface MsgCounts { found: number; good: number; bad: number; broken: number }

/** A count with its word, the singular when it is one ("1 broken" / "אחת שבורה"): `<key>One` beside `<key>`. */
export const nWord = (tr: Tr, key: string, n: number, num: (n: number) => string = String) => tr(n === 1 ? `${key}One` : key, { n: num(n) });

/** The stream's count in words; `unknown`: how many of the good ones are of a type the structure does not describe. */
export function countWords(c: MsgCounts, tr: Tr, num: (n: number) => string = String, unknown = 0): string {
  if (!c.bad && !c.broken && !unknown) return nWord(tr, "msgCntAllGood", c.found, num);
  const parts = [nWord(tr, "msgCntGood", c.good, num), c.bad ? nWord(tr, "msgCntBad", c.bad, num) : "", c.broken ? nWord(tr, "msgCntBroken", c.broken, num) : ""].filter(Boolean);
  return tr("msgCntFound", { n: num(c.found), parts: parts.join(", ") }) + (unknown ? ` · ${nWord(tr, "msgCntUnknown", unknown, num)}` : "");
}
