/* ANC (owner, 2026-12-16): vectors and attitudes from the NAMES of the signals selected - no vector type. A triple
   (X / Y / Z, [0..2], N / E / D, Roll / Pitch / Yaw), a quaternion (qw qx qy qz, q0..q3, q1..q4, quat[0..3]) or a
   rotation matrix (R11..R33, dcm[0..8], C_bn_11...) is a set of signals that share a name but for the component's
   part. Results are made by the "vector" op (svcore/vectors.py), one derived signal per component, as a group
   (frames.ts createVectorGroup). No screen: tested alone (vectorSets.test.ts). */

export type SetKind = "vec" | "euler" | "quat" | "dcm";
export interface VecSet {
  kind: SetKind;
  ids: string[];          // in component order: x y z / roll pitch yaw / as the quaternion is written / R11 R12 ... R33
  stem: string;           // the shared part of the names ("Acc", "ATT", "q"), for the results' names
  /** quat: the scalar is the last of `ids` (x, y, z, w) */
  qlast?: boolean;
  /** dcm: `ids` are written column by column (or are the transpose) */
  rev?: boolean;
  /** the names did not say for sure (a quaternion's scalar, a matrix's row / column order): ask, or guess from data */
  unsure?: boolean;
}

const UNIT = /\s*\[(?!\d+\])[^\]]*\]\s*$/;            // a unit, not an index ([2])
// (a unit written as the name's ending: "heading_deg", "pos_east_m", "gyro_p_rad_s" - the component stands before it)
const TAIL = /_(?:deg|rad|m|mm|km|g|mps2?|ms2|m_s2?|m_s_2|rad_s|deg_s|dps|radps|degps|rps)$/i;
const bare = (name: string) => name.replace(UNIT, "").trim();

interface Part { stem: string; token: string }
/** A name split into its shared part and its component's part: "IMU.AccX" -> {IMU.Acc, x}, "q[2]" -> {q, 2},
 *  "C_bn_23" -> {C_bn, 23}, "ATT.Roll" -> {ATT., roll}, "x_pos" -> {*_pos, x}. */
export function splitName(name: string): Part[] {
  const whole = bare(name.slice(name.indexOf("/") + 1)), n = whole.replace(TAIL, "") || whole;
  const out: Part[] = [];
  let m = /^(.*?)[[_.\s-]?(\d{1,2})\]?$/.exec(n);
  if (m) out.push({ stem: m[1], token: m[2] });
  m = /^(.*?)[_.\s-]?(roll|pitch|yaw|heading|hdg|phi|theta|psi|north|east|down|up)$/i.exec(n);
  if (m) out.push({ stem: m[1], token: m[2].toLowerCase() });
  m = /^(.*?)[_.\s-]?([xyzwnedu])$/i.exec(n);
  if (m) out.push({ stem: m[1], token: m[2].toLowerCase() });
  m = /^([xyzwned])[_.\s-](.+)$/i.exec(n);
  if (m) out.push({ stem: `*${m[2]}`, token: m[1].toLowerCase() });
  return out;
}

const SYN: Record<string, string> = { phi: "roll", theta: "pitch", psi: "yaw", heading: "yaw", hdg: "yaw", up: "u", north: "n", east: "e", down: "d" };
const TRIPLES: [SetKind, string[]][] = [["vec", ["x", "y", "z"]], ["vec", ["0", "1", "2"]], ["vec", ["1", "2", "3"]],
  ["euler", ["roll", "pitch", "yaw"]], ["vec", ["n", "e", "d"]], ["vec", ["e", "n", "u"]], ["vec", ["p", "q", "r"]]];
const DCM_RC = ["11", "12", "13", "21", "22", "23", "31", "32", "33"];

/** One set from the signals of one stem, by their tokens (null: not a known set). */
function asSet(byTok: Map<string, string>, stem: string): VecSet | null {
  const toks = [...byTok.keys()].map((k) => SYN[k] ?? k);
  const has = (want: string[]) => want.length === toks.length && want.every((w) => toks.includes(w));
  const get = (want: string[]) => want.map((w) => byTok.get(w) ?? byTok.get(Object.keys(SYN).find((k) => SYN[k] === w && byTok.has(k)) ?? w)!);
  const st = stem.replace(/[_.\s-]+$/, "");
  if (toks.length === 3) {
    for (const [kind, want] of TRIPLES) if (has(want)) return { kind, ids: get(want), stem: st };
  }
  if (toks.length === 4) {
    if (has(["w", "x", "y", "z"])) return { kind: "quat", ids: get(["w", "x", "y", "z"]), stem: st };
    // q0..q3: q0 is the scalar by the usual convention; q1..q4 (ArduPilot's AHR2 / XKQ: Q1 the scalar, but q4 in
    // other conventions) and quat[0..3]: the names do not say - the data is asked
    if (has(["0", "1", "2", "3"])) return { kind: "quat", ids: get(["0", "1", "2", "3"]), stem: st, unsure: !/q$/i.test(st) };
    if (has(["1", "2", "3", "4"])) return { kind: "quat", ids: get(["1", "2", "3", "4"]), stem: st, unsure: true };
  }
  if (toks.length === 9) {
    if (has(DCM_RC)) return { kind: "dcm", ids: get(DCM_RC), stem: st };            // R_ij: row i, column j
    const idx = ["0", "1", "2", "3", "4", "5", "6", "7", "8"];
    if (has(idx)) return { kind: "dcm", ids: get(idx), stem: st, unsure: true };      // dcm[0..8]: row by row assumed
  }
  return null;
}

/** The set a signal belongs to, of the kind asked for, among all the signals of its recording: one pick fills a form's boxes. Null
 *  when its name is no component of a whole set. */
export function setAround(id: string, all: string[], kind: SetKind, nameOf: (id: string) => string = (x) => x): VecSet | null {
  const rec = recOf(id), mine = [...splitName(nameOf(id)), ...rates(nameOf(id))];
  for (const p of mine) {
    const toks = new Map<string, string>();
    for (const x of all) {
      if (recOf(x) !== rec) continue;
      for (const q of [...splitName(nameOf(x)), ...rates(nameOf(x))]) if (q.stem.toLowerCase() === p.stem.toLowerCase() && !toks.has(q.token)) toks.set(q.token, x);
    }
    const wants = kind === "quat" ? [["w", "x", "y", "z"], ["0", "1", "2", "3"], ["1", "2", "3", "4"]] : kind === "dcm" ? [DCM_RC, ["0", "1", "2", "3", "4", "5", "6", "7", "8"]]
      : TRIPLES.filter(([k]) => k === kind).map(([, w]) => w);
    for (const want of wants) {
      const got = want.map((w) => [w, ...Object.keys(SYN).filter((k) => SYN[k] === w)].find((k) => toks.has(k)));
      if (got.some((k) => !k) || !got.some((k) => toks.get(k!) === id)) continue;
      const s = asSet(new Map(got.map((k) => [k!, toks.get(k!)!])), p.stem);
      if (s?.kind === kind) return s;
    }
  }
  return null;
}
/** Body rates are named p, q, r - only looked for by a form (a lone "q" is more often a quaternion's stem). */
const rates = (name: string): Part[] => { const n = bare(name.slice(name.indexOf("/") + 1)).replace(TAIL, ""), m = /^(.*?)[_.\s-]?([pqr])$/i.exec(n); return m ? [{ stem: m[1], token: m[2].toLowerCase() }] : []; };

/** The selection as vectors / attitudes, in the order first selected: null unless every signal is in exactly one
 *  recognised set. Each name is tried with each way it splits (a stem shared by a whole set wins). */
export function findSets(ids: string[], nameOf: (id: string) => string = (id) => id): VecSet[] | null {
  const uniq = Array.from(new Set(ids));
  if (uniq.length < 3) return null;
  const parts = uniq.map((id) => splitName(nameOf(id)));
  // try each split choice per name greedily: group by stem on the first choice, then let names that did not fit
  // move to their next choice
  const choice = uniq.map(() => 0);
  for (let round = 0; round < 4; round++) {
    const groups = new Map<string, Map<string, string>>();
    let clash = false;
    uniq.forEach((id, k) => {
      const p = parts[k][choice[k]];
      if (!p) { clash = true; return; }
      const key = `${recOf(id)}|${p.stem.toLowerCase()}`;
      if (!groups.has(key)) groups.set(key, new Map());
      const g = groups.get(key)!;
      if (g.has(p.token)) clash = true;
      g.set(p.token, id);
    });
    const sets: VecSet[] = [];
    const bad = new Set<string>();
    for (const g of groups.values()) {
      const s = asSet(g, stemOf(g, parts, uniq, choice));
      if (s) sets.push(s); else for (const id of g.values()) bad.add(id);
    }
    if (!bad.size && !clash) return sets.sort((a, b) => firstAt(a, uniq) - firstAt(b, uniq));
    let moved = false;
    uniq.forEach((id, k) => { if (bad.has(id) && choice[k] + 1 < parts[k].length) { choice[k]++; moved = true; } });
    if (!moved) break;
  }
  return null;
}
const recOf = (id: string) => (id.includes("/") ? id.slice(0, id.indexOf("/")) : "");
const firstAt = (s: VecSet, order: string[]) => Math.min(...s.ids.map((i) => order.indexOf(i)));
function stemOf(g: Map<string, string>, parts: Part[][], uniq: string[], choice: number[]): string {
  const id = g.values().next().value as string;
  const k = uniq.indexOf(id);
  return parts[k][choice[k]].stem;
}

/** Scalar first or last, from the data when the names do not say (C3a): the scalar of an attitude near level is the
 *  component that stays largest and keeps one sign (loggers usually keep it positive). Per component: its mean and
 *  its lowest value over the record (svcore stats). */
export function guessScalarLast(stats: { mean: number; min: number }[]): { last: boolean; sure: boolean } {
  if (stats.length !== 4) return { last: false, sure: false };
  const score = (s: { mean: number; min: number }) => Math.abs(s.mean) + (s.min >= 0 ? 0.5 : 0);
  const first = score(stats[0]), last = score(stats[3]);
  return { last: last > first, sure: Math.abs(last - first) > 0.3 };
}

/** The key a definition is remembered under in the session: the names without their recordings, sorted. */
export const defKey = (ids: string[], nameOf: (id: string) => string = (id) => id) =>
  ids.map((id) => bare(nameOf(id).slice(nameOf(id).indexOf("/") + 1))).sort().join("|");

/** "Acc", else "A" / "B": a set's name for the results. */
// UAT2: a matrix's stem keeps the letter of its entries ("q_dcm.R" of R11…R33) - "q_dcm", not "q_dcm_R", names what is made of it
export const setName = (s: VecSet, fallback: string) => (s.kind === "dcm" ? s.stem.replace(/(?<=.)[._\s]?[RrCcMm]$/, "") : s.stem)
  .replace(/^\*/, "").replace(/[\s/.]+/g, "_").replace(/^_+|_+$/g, "") || fallback;

/** The attitude spec of a set for the "vector" op (params att / qlast / rev, with `suffix` "" or "_b"). */
export function attSpec(s: VecSet, suffix = ""): Record<string, unknown> {
  const form = s.kind === "euler" ? "euler" : s.kind === "quat" ? "quat" : "dcm";
  return { [`att${suffix}`]: form, ...(s.qlast ? { [`qlast${suffix}`]: true } : {}), ...(s.rev ? { [`rev${suffix}`]: true } : {}) };
}
