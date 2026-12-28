/* WA (1.58.0): a readable name for a vector / attitude result. The quick operations name their results for formulas
   ("q_euler321.roll", "q_dcm_quat.qw", "q_euler321_2.yaw" - a second one) - odd to read. The label is made here from
   what the op knows (its params and the sets of its sources, found as when it was made) and shown wherever a person
   reads the name; the signal's id and name stay as they are (formulas, sessions). A name the user changed is shown
   as it is (the label only stands for the name the op gave). */
import type { RunInfo, SignalInfo } from "./api";
import { translate, type TKey } from "./i18n";
import { findSets, setName, type VecSet } from "./vectorSets";
import { copyBase, madeTag, shortMade } from "./recordings";
import { nameShown } from "./units";
import { apart, conventionLine } from "./conventions";

type Lang = "en" | "he";
const SIZE: Record<string, number> = { euler: 3, quat: 4, dcm: 9 };
const ANGLE: Record<string, TKey> = { roll: "dlRoll", pitch: "dlPitch", yaw: "dlYaw", droll: "dlRoll", dpitch: "dlPitch", dyaw: "dlYaw" };

/** The sets of a result's sources, in their order (null when the names are not sets any more). */
function setsIn(runs: RunInfo[], sources: string[], sizes: number[]): VecSet[] | null {
  const nameOf = (id: string) => {
    const rid = id.slice(0, id.indexOf("/"));
    return `${rid}/${runs.find((r) => r.id === rid)?.signals.find((s) => s.id === id)?.name ?? id.slice(id.indexOf("/") + 1)}`;
  };
  const out: VecSet[] = [];
  let at = 0;
  for (const n of sizes) {
    const s = findSets(sources.slice(at, at + n), nameOf);
    if (s?.length !== 1) return null;
    out.push(s[0]);
    at += n;
  }
  return out;
}

/** The label of a derived signal with its recording's tag, for a place with no badge: "q → Euler 3-2-1 · roll · A",
 *  "derivative(Speed) · B" (IV3: two or more recordings open). Null: its stored name reads as it is. */
export function derivedLabel(runs: RunInfo[], s: SignalInfo | undefined, lang: Lang): string | null {
  if (!s) return null;
  const own = madeShort(runs, s, lang), tag = madeTag(runs, s.id);
  return tag ? `${own} · ${tag}` : own === s.name ? null : own;
}
/** DRV-1: the short name, beside the file's badge: a "vector" op's readable label, else the name without its files. */
export function madeShort(runs: RunInfo[], s: SignalInfo, lang: Lang): string {
  return told(runs, s, lang, build(runs, s, lang)) ?? shortMade(runs, s.transform?.unit ? { ...s, name: nameShown(s) } : s);
}
/** Two results that would read alike and were not made alike (a quaternion read in one sense and in the other): each says its own. */
function told(runs: RunInfo[], s: SignalInfo | undefined, lang: Lang, own: string | null): string | null {
  if (!own || !s) return own;
  const alike = (runs.find((r) => r.format === "derived")?.signals ?? []).filter((x) => x.id !== s.id && x.op === s.op && x.params?.fn === s.params?.fn && x.params?.axis === s.params?.axis
    && x.sources?.length === s.sources?.length && build(runs, x, lang) === own);
  const why = alike.length ? apart(conventionLine(s, lang), alike.map((x) => conventionLine(x, lang))) : "";
  return why ? `${own} (${why})` : own;
}
const CUT = "\u0000";
/** The label in two parts - the group's ("q → Euler 3-2-1") and the component's ("roll") - for the signal list. */
export function derivedParts(runs: RunInfo[], s: SignalInfo | undefined, lang: Lang): { group: string; comp: string } | null {
  const whole = build(runs, s, lang, CUT);
  if (!whole) return null;
  const [group, comp] = whole.split(` · ${CUT}`);
  return { group, comp: madeShort(runs, s!, lang).slice(group.length + 3) || comp };
}

function build(runs: RunInfo[], s: SignalInfo | undefined, lang: Lang, cut?: string): string | null {
  const p = s?.params;
  if (!s || s.op !== "vector" || !p || typeof p.group !== "string" || !s.sources?.length) return null;
  const name = copyBase(runs, s.name);                                  // IV3: a copy for another file reads as its original
  if (!name.startsWith(`${p.group}.`)) return null;                     // renamed: the user's name wins
  const comp = name.slice(p.group.length + 1);
  if (!comp) return null;
  const c = cut ?? (ANGLE[comp] ? translate(lang, ANGLE[comp]) : comp);
  const fn = String(p.fn), out = String(p.out ?? "euler");
  const tr = (k: TKey, v: Record<string, string>) => translate(lang, k, { c, ...v });
  const two = ["cross", "diff", "proj", "atterror", "eulerdiff", "attcompose"].includes(fn);
  const withAtt = ["eulerrates", "bodyrates", "nogravity"].includes(fn) && s.sources.length > 3;
  const sizes = withAtt ? [3, s.sources.length - 3] : !two ? [s.sources.length]
    : ["atterror", "eulerdiff", "attcompose"].includes(fn) ? [SIZE[String(p.att)] ?? 0, SIZE[String(p.att_b)] ?? 0]
      : [s.sources.length / 2, s.sources.length / 2];
  if (sizes.some((n) => !n || n !== Math.floor(n))) return null;
  const sets = setsIn(runs, s.sources, sizes);
  if (!sets) return null;
  const a = setName(sets[0], "A");
  const b0 = sets[1] ? setName(sets[1], "B") : "", b = b0 === a ? `${b0}_2` : b0;
  if (fn === "attconv") {
    if (out === "euler") return tr("dlEuler", { a, o: String(p.out_order ?? "321").split("").join("-") });
    if (out === "quat") return tr(sets[0].kind !== "quat" ? "dlQuat" : p.qsign === "pos" ? "dlPos" : "dlCont", { a });
    if (out === "dcm") return tr("dlDcm", { a });
    if (out === "rotvec") return tr("dlRotvec", { a });
    if (out === "axisangle") return tr("dlAxisAngle", { a });
    return null;
  }
  const keys: Record<string, TKey> = { unit: "dlUnit", deriv: "dlDeriv", integ: "dlInteg", cross: "dlCross", diff: "dlDiff",
    proj: "dlProj", eulerrates: "dlEulerRates", bodyrates: "dlBodyRates", attrates: "dlAttRates", course: "dlCourse", nogravity: "dlNoGravity", atterror: "dlErr", eulerdiff: "dlEulerDiff" };
  return keys[fn] ? tr(keys[fn], { a, b }) : null;
}

/** The label of a signal id when it has one (a derived vector / attitude result), else null. */
export function labelOfId(runs: RunInfo[], id: string, lang: Lang): string | null {
  if (!id.startsWith("derived/")) return null;
  return derivedLabel(runs, runs.find((r) => r.id === "derived")?.signals.find((x) => x.id === id), lang);
}
