import type { RunInfo } from "./api";
import type { Role } from "./mapObjects";
import { asWritten, oneSource, otherwise, plain } from "./plainNames";
import { pathCuts } from "./signalGroups";
// L12: the tables live in ONE file, read here at build time and by Python (backend/svcore/objects.py)
import NAMES from "../../backend/svcore/object_names.json";

/*
 * N5: the map objects of a recording, found from the signal names. An object is a PREFIX: every
 * prefix (at any depth, with "." / "/" or "_") that has a latitude and a longitude under it - or a
 * north / east / down, east / north / up or ECEF x / y / z position - is a candidate. Its roles come
 * only from its own prefix and its sub-groups (nav.att.roll, nav.pos.lat), never from another
 * object's, except for the well-known flight-log groups (ArduPilot POS + ATT, PX4, MAVLink), which
 * are paired as before - in any file (owner's decision 5). Every choice carries its reason, as data,
 * for the dialog's *Why?*.
 */

export type ObjClass = "truth" | "navigation" | "receiver" | "other";
export type PosKind = "lla" | "ned" | "enu" | "ecef";
/** px / py / pz: a position in metres (north / east / down for NED, east / north / up for ENU, x / y / z for ECEF). */
export type DetRole = Role | "px" | "py" | "pz" | "vn" | "ve" | "vd";
export const VEC_ROLES: DetRole[] = ["px", "py", "pz"];
export const ATT_ROLES: DetRole[] = ["roll", "pitch", "yaw"];
export const QUAT: DetRole[] = ["qw", "qx", "qy", "qz"];

/** How a signal was chosen for a role. */
export interface RolePick {
  role: DetRole; id: string; name: string;
  /** prefix: a name right under the object's prefix; subgroup: under one of its sub-groups (att, pos...);
   *  known: a well-known flight-log group paired with this one (ATT for POS) */
  rule: "prefix" | "subgroup" | "known" | "names";        // names: the recording's names file (REV-S3)
  word: string;            // the role word as written ("Lng", "phi", "alt_msl")
  exact: boolean;          // the role's own word (lat, lon, alt, roll, pitch, yaw), not an alias
  via?: string;            // the sub-group or the paired group
  unit?: { unit: string; from: "suffix" | "brackets" };
}
/** A name that almost gave a role, and why it did not. */
export interface NearMiss {
  id: string; name: string; role: DetRole;
  why: "spelling" | "suffix" | "glued" | "noframe";
  detail: string;          // the misspelt word, the suffix ("_cmd"), the glued word ("navLat")
}
export interface Candidate {
  key: string;             // runId + "|" + prefix: stable while the file is open
  runId: string; prefix: string;
  name: string;            // the proposed object name: the prefix (the file's name when there is none)
  cls: ObjClass;
  clsWhy: { word?: string; known?: string; names?: boolean };   // the prefix word, the known group or the names file
  pos: PosKind;
  picks: Partial<Record<DetRole, RolePick>>;
  attitude: "angles" | "quaternion" | "none";
  full: boolean;           // position (with altitude) and attitude
  missing: DetRole[];      // alt / roll / pitch / yaw not found
  nearMisses: NearMiss[];
  /** L3: where a NED / ENU position is placed on Earth - three lat / lon / alt signal ids. own: reference
   *  fields of its own prefix (PX4 ref_lat...); known: the flight-log group's origin (XKF1 -> ORGN[0]);
   *  sibling: an origin / ref / home / datum group beside or above it. moves: the log may reset it. */
  /** `ids`: its signals; or (INS-L3) `at`: [lat, lon, alt] - the site file beside the recording says where its metres start */
  origin?: { ids?: [string, string, string]; at?: [number, number, number]; via: string; rule: "own" | "known" | "sibling" | "site"; moves?: boolean };
  /** L1: a position in metres written in another unit (cm, mm, km, ft): not added without a conversion */
  badUnit?: string;
  /** N10: its name says it is a point aimed at (target, impact, waypoint, command) - drawn as points when its values
   *  are held between steps (objectAdd.heldPoints), else a track (a moving target) */
  aim?: AimKind;
  /** MT3: the frame was not written (posx / posy / posz): taken as NED, said in the list and changeable in Advanced… */
  frameGuess?: boolean;
  /** N1: the frame then decided by the values (ECEF near the Earth's radius, ENU with z above 0, else NED),
   *  or by the site file beside the recording (INS-L3) */
  frameBy?: "values" | "site";
  /** XY-1: two axes and no height (car1.x / car1.y): on the ground. Only offered, never added by themselves - an x and a y may be no place.
   *  x to the right and y up, as on paper, unless the names say north and east */
  flat?: true;
  /** L2: an EKF lane of a flight log (XKF1[1] -> EKF3, 1) - for *Why?* */
  lane?: { ekf: string; n: number };
}
/** A prefix with some position but not enough for an object (lat without lon...). */
interface Incomplete { runId: string; prefix: string; has: DetRole[]; missing: DetRole[] }
interface Detection { candidates: Candidate[]; incomplete: Incomplete[]; nearMisses: NearMiss[];
  /** INS-L3: the plain x / y / z that are a position only where the recording is known to be in local metres (withSite) */
  bare: Candidate[];
  /** XY-1: the pairs that may be places on a flat ground */
  flat: Candidate[] }

/* ---- the tables (one place, easy to extend) ---------------------------------------------------- */

const ALIASES = { ...NAMES.aliases, px: [], py: [], pz: [], vn: [], ve: [], vd: [] } as Record<DetRole, string[]>;
const OWN_WORD = NAMES.own_words as Partial<Record<DetRole, string>>;
const WORD_ROLE = new Map<string, DetRole>();
for (const [r, ws] of Object.entries(ALIASES)) for (const w of ws) WORD_ROLE.set(w, r as DetRole);
/** Position in metres: the words, by frame. */
const XYZ: Record<string, DetRole> = { x: "px", y: "py", z: "pz" };
const FRAME_WORDS = new Set(NAMES.frame_words);
/** L1: the axis words of a local position; NED or ENU is decided by the whole group (down -> NED,
 *  up -> ENU), not by each name. Single letters only right under a position / frame sub-group. */
type Axis = "n" | "e" | "d" | "u";
const AXIS_WORDS: Record<string, Axis> = { north: "n", east: "e", down: "d", up: "u" };
const AXIS_LETTERS: Record<string, Axis> = { n: "n", e: "e", d: "d", u: "u" };
const LOCAL_ROLE: Record<"ned" | "enu", Partial<Record<Axis, DetRole>>> = { ned: { n: "px", e: "py", d: "pz" }, enu: { e: "px", n: "py", u: "pz" } };
/** L1: a position in metres must be in metres to be added as it is (Q6: no silent scaling) */
const GLUED = /^(?:(ecef|ned|enu)([xyz])|([xyz])(ecef|ned|enu))$/i;
/** N10: the words of a point aimed at (a whole segment of the prefix, or after lat / lon / alt: lat_cmd) and its kind */
export type AimKind = "target" | "impact" | "waypoint" | "command";
const AIM_WORDS = NAMES.aim_words as Record<AimKind, string[]>;
const AIM_OF = new Map<string, AimKind>();
for (const [k, ws] of Object.entries(AIM_WORDS)) for (const w of ws) AIM_OF.set(w, k as AimKind);
/** N10: the aim kind of a prefix - the deepest whole segment (or two joined by _: cmd_pos) that is an aim word */
const aimOf = (prefix: string) => aimAsWritten(prefix) ?? aimAsWritten(plain(prefix));
function aimAsWritten(prefix: string): { kind: AimKind; word: string } | undefined {
  const segs = prefix.split(/[./]/).map((s) => s.replace(/\[[^\]]*\]$/, "").toLowerCase()).filter(Boolean);
  for (let i = segs.length - 1; i >= 0; i--) {
    const whole = segs[i].replace(/\d+$/, "");
    if (AIM_OF.has(whole)) return { kind: AIM_OF.get(whole)!, word: segs[i] };
    const toks = segs[i].split("_");
    for (let k = toks.length - 1; k >= 0; k--) {
      const two = k > 0 ? `${toks[k - 1]}_${toks[k]}` : "";
      if (two && AIM_OF.has(two)) return { kind: AIM_OF.get(two)!, word: two };
      const one = toks[k].replace(/\d+$/, "");
      if (AIM_OF.has(one)) return { kind: AIM_OF.get(one)!, word: toks[k] };
    }
  }
  return undefined;
}
/** MT3: x / y / z with a position word and no frame (posx, posX, pos_x, position_y) - taken as NED, said so */
const FRAMELESS = new Set(NAMES.frameless_pos);
const POS_GLUED = new RegExp(`^(${NAMES.frameless_pos.join("|")})([xyz])$`, "i");
const METRES = new Set(NAMES.metres);
const POS_SUB = new Set(NAMES.pos_sub);
/** N7: a velocity sub-group - its north / east / down (vn / ve / vd) compare between objects */
const VEL_SUB = new Set(NAMES.vel_sub);
const VEL_WORDS: Record<string, DetRole> = { north: "vn", east: "ve", down: "vd", n: "vn", e: "ve", d: "vd" };
const VEL_ROLES: DetRole[] = ["vn", "ve", "vd"];
/** NED velocity fields right under an object's prefix (XKF1[0].VN, nav.vel_n) - one table, also used by
 *  frames.ts for its conversion suggestions. Taken only by a prefix that has a position. */
export const NED_VEL: string[][] = NAMES.ned_vel;
const FLAT_VEL = new Map<string, DetRole>();
for (const t of NED_VEL) t.forEach((w, i) => FLAT_VEL.set(w, VEL_ROLES[i]));
const FLAT_VEL_LAST = new Set([...FLAT_VEL.keys()].map((w) => w.split("_").pop()!));   // a quick test before the table
const ATT_SUB = new Set(NAMES.att_sub);
const UNIT_WORDS = new Set(NAMES.unit_words);

/** Class words, matched to WHOLE segments of the prefix (a number may follow: nav2, ekf_3, gps[1]);
 *  the deepest matching segment decides (sim.nav is navigation). "ref" is left out (owner's Q2). */
export const CLASS_WORDS = NAMES.class_words as Record<Exclude<ObjClass, "other">, string[]>;
const CLASS_OF = new Map<string, ObjClass>();
for (const [c, ws] of Object.entries(CLASS_WORDS)) for (const w of ws) CLASS_OF.set(w, c as ObjClass);
/** L9: the class of one whole path segment (nav2, ekf_3, gps[1] - a number may follow), or undefined. */
export const classOfSegment = (seg: string): ObjClass | undefined => CLASS_OF.get(seg.toLowerCase().replace(/\[[^\]]*\]$/, "").replace(/[_-]?\d+$/, ""));
/** L9: the words of an angle (roll / pitch / yaw and their aliases: phi, theta, heading, hdg, psi). */
export const ANGLE_WORDS = new Set([...ALIASES.roll, ...ALIASES.pitch, ...ALIASES.yaw]);

/** Well-known flight-log groups (any file: a CSV exported from a .bin has the same names). The base
 *  name is the prefix without its instance ("GPS[1]" -> "GPS"). attFrom: the attitude group paired
 *  with a position group that has none of its own - for GPS only when the file has no POS (as before:
 *  a log's main object was GPS + ATT). */
/* L2: ned / vel - the group's own field words for a NED position / velocity (lower case); origin - the
 * groups (exact prefixes, in order) that hold its origin (L3); originMoves - the log may reset that
 * origin during the flight (the first value is used, said in *Why?*); skip - fields that are not what
 * their word says (PX4's local "heading" is not the attitude); order - the list order among the known
 * groups of one class (POS, then the EKF lanes, then AHR2); lane - the EKF an instance is a lane of. */
interface Known {
  cls: ObjClass; attFrom?: string[]; unlessAlso?: string;
  ned?: [string, string, string]; vel?: [string, string, string]; origin?: string[]; originMoves?: boolean;
  skip?: string[]; order?: number; lane?: string;
}
const KNOWN_GROUPS = NAMES.known_groups as unknown as Record<string, Known>;
/** The flight-log groups whose plain x / y / z are north / east / down (frames.ts builds its pattern from it). */
export const NED_XYZ_GROUPS = Object.keys(KNOWN_GROUPS).filter((k) => KNOWN_GROUPS[k].ned?.[0] === "x");
const baseOf = (prefix: string) => prefix.replace(/\[[^\]]*\]$/, "");
/** Flight-log groups that only hold an attitude: a top-level "ATT" is that group, not a sub-group.
 *  (XKF1 / NKF1 left it in L2: they are known groups now - a position of their own - and the same
 *  "top-level group" rule protects them through KNOWN_GROUPS.) */
const ATT_GROUPS = new Set(NAMES.att_groups);
/** L3: origins and home points belong to the object they are the origin of - never objects themselves. */
const ORIGIN_WORDS = NAMES.origin_words;
const ORIGIN_GROUPS = new Set(NAMES.origin_groups);
const lastWord = (prefix: string) => (prefix.split(/[./_]/).pop() ?? "").replace(/\[[^\]]*\]$/, "").toLowerCase();
const isOriginGroup = (prefix: string) => !!prefix && (ORIGIN_WORDS.includes(lastWord(prefix)) || ORIGIN_GROUPS.has(baseOf(prefix)));

/** INS-L3: words that say a name is another quantity than a place (vel_true_x, nav_err_x) */
const NOT_POSITION = new Set<string>([...NAMES.not_position, ...VEL_SUB, ...ATT_SUB]);

/* ---- parsing one name -------------------------------------------------------------------------- */

const BRACKET_UNIT = /\s*[[(]([^[\]()]*)[\])]\s*$/;
/** frame: the position's frame when the name says it; axis without frame: north / east / down / up whose
 *  frame (NED or ENU) the whole group decides (role is then a placeholder). */
interface Parsed { role: DetRole; word: string; prefix: string; sub?: string; unit?: RolePick["unit"]; frame?: PosKind; axis?: Axis; guess?: boolean }
type Miss = Omit<NearMiss, "id" | "name"> & { prefix: string };

/** The role of a name and the object prefix it belongs to (null when it is no role), or a near miss. `bare` (INS-L3): what
 *  it is when the recording is known to be in local metres (truth_x, nav.x, truth.pos.x). */
export function parseName(name: string): { hit?: Parsed; miss?: Miss; bare?: Parsed } {
  const got = parse(name);
  if (got.hit || got.bare || !otherwise(name)) return got;
  // GEN: where the name as it is written says nothing, what its plain words say (truthLat, a German or a Hebrew name); the
  // object's name stays as it is written
  const p = plain(name);
  if (p === name) return got;
  const more = parse(p);
  if (more.hit) return { ...more, hit: { ...more.hit, prefix: asWritten(name, more.hit.prefix) } };
  if (more.bare) return { ...more, bare: { ...more.bare, prefix: asWritten(name, more.bare.prefix) } };
  return got;
}
function parse(name: string): { hit?: Parsed; miss?: Miss; bare?: Parsed } {
  let br = BRACKET_UNIT.exec(name);
  if (br && /^\d*$/.test(br[1].trim())) br = null;              // "q[0]" is an index, not a unit
  const base = br ? name.slice(0, br.index) : name;
  const p = pathCuts(base);
  // the path's segments ("phys", "att", "roll"); a name with no "." / "/" is one segment, split by "_" below
  const segs = p ? [base.slice(p.start, p.cuts[0] - 1), ...p.cuts.map((c, i) => base.slice(c, i + 1 < p.cuts.length ? p.cuts[i + 1] - 1 : base.length))] : [base];
  const leaf = segs[segs.length - 1];
  let parents = segs.slice(0, -1);
  const toks = leaf.split("_");
  let unit: RolePick["unit"] | undefined = br && br[1].trim() ? { unit: br[1].trim(), from: "brackets" } : undefined;
  if (toks.length > 1 && UNIT_WORDS.has(toks[toks.length - 1].toLowerCase())) unit = { unit: toks.pop()!, from: "suffix" };
  const low = toks.map((x) => x.toLowerCase());
  const join = (ps: string[], extra: string[]) => [ps.join("."), extra.join("_")].filter(Boolean).join(ps.length && extra.length ? "." : "");
  // L2: a known flight-log group's own fields (XKF1[0].PN, vehicle_local_position.x / vx, not its "heading")
  const kn = parents.length === 1 && toks.length === 1 ? KNOWN_GROUPS[baseOf(parents[0])] : undefined;
  if (kn) {
    if (kn.skip?.includes(low[0])) return {};
    const ni = kn.ned?.indexOf(low[0]) ?? -1;
    if (ni >= 0) return { hit: { role: VEC_ROLES[ni], word: toks[0], prefix: parents[0], unit, frame: "ned" } };
    const vi = kn.vel?.indexOf(low[0]) ?? -1;
    if (vi >= 0) return { hit: { role: VEL_ROLES[vi], word: toks[0], prefix: parents[0], unit } };
  }
  // the role word at the end of the leaf: two tokens (alt_msl, q_w) or one; what is before it is prefix
  let role: DetRole | undefined, word = "", n = 0;
  for (const k of [2, 1]) {
    if (low.length < k) continue;
    const w = low.slice(-k).join("_");
    const r = WORD_ROLE.get(w);
    if (r) { role = r; word = toks.slice(-k).join("_"); n = k; break; }
  }
  const before = toks.slice(0, toks.length - n);
  if (role) {
    // a sub-group of the object: nav.att.roll -> nav (att), nav.pos.lat -> nav (pos)
    const last = parents[parents.length - 1]?.toLowerCase();
    let sub: string | undefined;
    const isPos = role === "lat" || role === "lon" || role === "alt";
    const top = parents.length === 1 && (baseOf(parents[0]) in KNOWN_GROUPS || ATT_GROUPS.has(baseOf(parents[0])));   // "ATT.Roll": the log's group
    if (!before.length && last && !top && (isPos ? POS_SUB.has(last) : ATT_SUB.has(last))) { sub = parents[parents.length - 1]; parents = parents.slice(0, -1); }
    else if (parents.length && before.length === 1 && !top && (isPos ? POS_SUB : ATT_SUB).has(before[0].toLowerCase())) sub = before.pop();      // nav.att_yaw as nav.att.yaw
    return { hit: { role, word, prefix: join(parents, before), sub, unit } };
  }
  // N10: lat / lon / alt followed by an aim word (lat_cmd, lon_wp, alt_target): a point of its own, "<prefix>.<word>"
  if (low.length >= 2) {
    const r0 = WORD_ROLE.get(low[low.length - 2]);
    const w = low[low.length - 1];
    if ((r0 === "lat" || r0 === "lon" || r0 === "alt") && AIM_OF.has(w.replace(/\d+$/, ""))) {
      return { hit: { role: r0, word: toks[toks.length - 2], prefix: join([...parents, ...(toks.length > 2 ? [toks.slice(0, -2).join("_")] : []), toks[toks.length - 1]], []), unit } };
    }
  }
  // N7: a velocity: north / east / down under a velocity sub-group (nav.vel.north)
  const lw = low[low.length - 1];
  const lastSeg = parents[parents.length - 1]?.toLowerCase() ?? "";
  if (lw in VEL_WORDS && VEL_SUB.has(lastSeg) && toks.length === 1) {
    return { hit: { role: VEL_WORDS[lw], word: toks[0], prefix: join(parents.slice(0, -1), []), sub: parents[parents.length - 1], unit } };
  }
  // L1: a flat NED velocity right under the prefix (XKF1[0].VN, nav.vel_n); kept only where there is a position
  const lj = FLAT_VEL_LAST.has(lw) ? low.join("_") : "";
  if (lj) for (const [w, r] of FLAT_VEL) {
    if (lj === w || lj.endsWith("_" + w)) {
      const k = w.split("_").length;
      return { hit: { role: r, word: toks.slice(-k).join("_"), prefix: join(parents, toks.slice(0, -k)), unit } };
    }
  }
  // only a leaf ending in an axis or frame word can be a position in metres (most names are not: keep it fast)
  const pos = lw in XYZ || lw in AXIS_WORDS || lw in AXIS_LETTERS || FRAME_WORDS.has(lw) || GLUED.test(lw) || POS_GLUED.test(lw) ? metricPosition(toks, parents, join, unit) : undefined;
  const bare = lw in XYZ && !pos?.hit ? barePosition(toks, parents, join, unit) : undefined;
  if (pos) return bare ? { ...pos, bare } : pos;
  return bare ? { bare } : { miss: nearMiss(toks, low, parents, join) };
}

/** INS-L3: x / y / z right after a word that says whose place it is - a class word (truth_x, nav.x), a point aimed at
 *  (target_x) - or after a position word (truth.pos.x), and nothing in the name that says another quantity. */
function barePosition(toks: string[], parents: string[], join: (ps: string[], extra: string[]) => string, unit: RolePick["unit"] | undefined): Parsed | undefined {
  let ps = parents, sub: string | undefined;
  const pre = toks.slice(0, -1);
  if (!pre.length && POS_SUB.has(ps[ps.length - 1]?.toLowerCase() ?? "")) { sub = ps[ps.length - 1]; ps = ps.slice(0, -1); }
  // the word right before the axis first: most names end here
  const near = (pre[pre.length - 1] ?? ps[ps.length - 1] ?? "").toLowerCase().replace(/\[[^\]]*\]$/, ""), end = near.slice(near.lastIndexOf("_") + 1), last = end.replace(/\d+$/, "");
  if (!sub && !CLASS_OF.has(last) && !CLASS_OF.has(end) && !near.endsWith("six_dof") && !(end === "dof" && pre[pre.length - 2]?.toLowerCase() === "six")
    && (AIM_OF.get(last) ?? "command") === "command") return undefined;
  const words = [...ps, ...pre].join("_").toLowerCase().split("_").map((w) => w.replace(/\[[^\]]*\]$/, ""));
  if (words.some((w) => NOT_POSITION.has(w))) return undefined;
  const word = toks[toks.length - 1];
  return { role: XYZ[word.toLowerCase()], word, prefix: join(ps, pre), sub, unit };
}

/** L1: a position in metres. The frame from a frame word in any form - a sub-group (ned.x, pos.ned.x),
 *  a token (ecef_x, x_ecef, pos_ned_x) or glued to the axis (ecefX) - or, for north / east / down / up
 *  under a position sub-group (pos.north), decided later by the whole group. x / y / z need a frame word. */
function metricPosition(toks: string[], parents: string[], join: (ps: string[], extra: string[]) => string, unit: RolePick["unit"] | undefined): { hit?: Parsed; miss?: Miss } | undefined {
  // ecefX / Xecef: a frame word glued to its axis (only with a frame word: never a bare posX)
  const tk = toks.flatMap((x) => {
    const m = GLUED.exec(x) ?? POS_GLUED.exec(x);
    return m ? (m[1] && m[2] ? [m[1], m[2]] : [m[3], m[4]]) : [x];
  });
  const lo = tk.map((x) => x.toLowerCase());
  const isAxis = (w: string) => w in XYZ || w in AXIS_WORDS;
  let fw = "", aw = "", word = "", pre: string[] = [], ps = parents;
  const subs: string[] = [];
  const last = lo[lo.length - 1], prev = lo[lo.length - 2] ?? "";
  if (lo.length >= 2 && isAxis(last) && FRAME_WORDS.has(prev)) { fw = prev; aw = last; word = tk[tk.length - 1]; pre = tk.slice(0, -2); }
  else if (lo.length >= 2 && FRAME_WORDS.has(last) && isAxis(prev)) { fw = last; aw = prev; word = tk[tk.length - 2]; pre = tk.slice(0, -2); }
  else if (lo.length >= 2 && last in XYZ && FRAMELESS.has(prev)) {          // MT3: posx / pos_x - no frame word
    return { hit: { role: XYZ[last], word: tk[tk.length - 1], prefix: join(ps, tk.slice(0, -2)), unit, frame: "ned", guess: true } };
  }
  else if (lo.length >= 2 && (last in AXIS_WORDS || last in AXIS_LETTERS) && POS_SUB.has(prev)) {          // GEN: true_pos_n, est_pos_up - a flat pos.n
    return { hit: { role: "px", word: tk[tk.length - 1], prefix: join(ps, tk.slice(0, -2)), sub: tk[tk.length - 2], unit, axis: AXIS_WORDS[last] ?? AXIS_LETTERS[last] } };
  }
  else if (lo.length === 1 && (isAxis(last) || last in AXIS_LETTERS)) {
    aw = last; word = tk[0];
    const seg = (i: number) => ps[ps.length - i]?.toLowerCase() ?? "";
    if (FRAME_WORDS.has(seg(1))) { fw = seg(1); subs.unshift(ps[ps.length - 1]); ps = ps.slice(0, -1); }
    else if (!POS_SUB.has(seg(1))) return undefined;                    // nav.x, nav.n: not a position
  } else return undefined;
  if (pre.length && POS_SUB.has(pre[pre.length - 1].toLowerCase())) pre = pre.slice(0, -1);        // nav.pos_ned_x
  if (!pre.length && POS_SUB.has(ps[ps.length - 1]?.toLowerCase() ?? "")) { subs.unshift(ps[ps.length - 1]); ps = ps.slice(0, -1); }   // nav.pos.ned.x
  const prefix = join(ps, pre);
  const sub = subs.length ? subs.join(".") : undefined;
  if (fw === "ecef") return aw in XYZ ? { hit: { role: XYZ[aw], word, prefix, sub, unit, frame: "ecef" } } : {};
  if (fw === "ned" || fw === "enu") {
    const r = aw in XYZ ? XYZ[aw] : LOCAL_ROLE[fw][AXIS_WORDS[aw] ?? AXIS_LETTERS[aw]];
    return r ? { hit: { role: r, word, prefix, sub, unit, frame: fw } } : {};
  }
  // under a position sub-group with no frame word
  if (aw in XYZ) return { miss: { role: "px", why: "noframe", detail: tk.join("_"), prefix } };
  return { hit: { role: "px", word, prefix, sub, unit, axis: AXIS_WORDS[aw] ?? AXIS_LETTERS[aw] } };
}

const LENGTHS = new Set([...METRES, "ft", "feet", "cm", "mm", "km"]);
/** XY-1: an axis of a position on a flat ground - x / y (car1.x, car1_x_m, posx, or x alone), north / east (car1.north, car1.pos_n), with a frame
 *  word or without - and whose; null: another quantity, or no axis. `z`: a height is there, so it is no pair. */
export function flatAxis(name: string): { prefix: string; axis: "x" | "y" | "n" | "e" | "z"; ned: boolean; unit?: string } | null {
  const br = BRACKET_UNIT.exec(name), base = br ? name.slice(0, br.index) : name;
  const p = pathCuts(base), segs = p ? [base.slice(p.start, p.cuts[0] - 1), ...p.cuts.map((c, i) => base.slice(c, i + 1 < p.cuts.length ? p.cuts[i + 1] - 1 : base.length))] : [base];
  const toks = segs[segs.length - 1].split("_").flatMap((x) => { const m = POS_GLUED.exec(x) ?? GLUED.exec(x); return m ? (m[1] && m[2] ? [m[1], m[2]] : [m[4], m[3]]) : [x]; });
  let unit = br?.[1].trim() || undefined;
  if (toks.length > 1 && UNIT_WORDS.has(toks[toks.length - 1].toLowerCase())) unit = toks.pop();
  if (unit && !LENGTHS.has(unit.toLowerCase())) return null;                    // m/s, rad: no place
  // the words before the axis, each with what joins it to the next
  const words: { w: string; sep: string }[] = [...segs.slice(0, -1).map((w) => ({ w, sep: "." })), ...toks.slice(0, -1).map((w) => ({ w, sep: "_" }))];
  const low = (i: number) => words[words.length - i]?.w.toLowerCase() ?? "", last = toks[toks.length - 1].toLowerCase();
  let ned = false, placed = false;
  for (;;) {
    if (FRAME_WORDS.has(low(1))) { if (low(1) === "ecef") return null; ned = low(1) === "ned"; placed = true; words.pop(); }
    else if (POS_SUB.has(low(1))) { placed = true; words.pop(); } else break;
  }
  const letter = AXIS_LETTERS[last], axis = last in XYZ ? (last as "x" | "y" | "z") : AXIS_WORDS[last] ?? (placed ? letter : undefined);
  if (!axis || words.some(({ w }) => w.toLowerCase().split("_").some((q) => NOT_POSITION.has(q.replace(/\[[^\]]*\]$/, ""))))) return null;
  if (words.length && baseOf(words[0].w) in KNOWN_GROUPS) return null;            // (a flight log's own groups are read by their own tables)
  return { prefix: words.map(({ w, sep }, i) => w + (i < words.length - 1 ? sep : "")).join(""), axis: axis === "d" || axis === "u" ? "z" : axis, ned, unit };
}

/** The pairs of one file: two axes of one prefix, no third, and no object found there already. */
function flatPairs(run: Pick<RunInfo, "id" | "name" | "signals">, taken: Set<string>): Candidate[] {
  const by = new Map<string, Partial<Record<string, { s: RunInfo["signals"][number]; ned: boolean; unit?: string }>>>();
  for (const s of run.signals) {
    const a = s.labels ? null : flatAxis(s.name);
    if (!a) continue;
    const g = by.get(a.prefix) ?? {};
    g[a.axis] ??= { s, ned: a.ned, unit: a.unit };
    by.set(a.prefix, g);
  }
  const out: Candidate[] = [];
  for (const [prefix, g] of by) {
    const north = !!(g.n && g.e), a = north ? g.n : g.x, b = north ? g.e : g.y;
    if (!a || !b || g.z || taken.has(prefix) || isOriginGroup(prefix)) continue;
    const ned = north || a.ned, cls = classify(prefix), aim = aimOf(prefix), bad = [a.unit, b.unit].find((u) => u && !METRES.has(u.toLowerCase()));
    const pick = (role: DetRole, x: typeof a): RolePick => ({ role, id: x.s.id, name: x.s.name, rule: "prefix", word: x.s.name.slice(x.s.name.search(/[^._/]*$/)), exact: false });
    out.push({ key: `${run.id}|flat:${prefix}`, runId: run.id, prefix, name: prefix || run.name.replace(/\.[^.]+$/, ""), cls: cls.cls, clsWhy: { ...(cls.word ? { word: cls.word } : {}) },
      pos: ned ? "ned" : "enu", picks: { px: pick("px", a), py: pick("py", b) }, attitude: "none", full: false, missing: [...ATT_ROLES], nearMisses: [], flat: true,
      ...(bad ? { badUnit: bad } : {}), ...(aim ? { aim: aim.kind } : {}) });
  }
  return out;
}

/** Why a leaf almost gave a role: a suffix after the role word (yaw_cmd), a misspelling (lattitude),
 *  a role word glued to another (navLat, latDeg). */
function nearMiss(toks: string[], low: string[], parents: string[], join: (ps: string[], extra: string[]) => string): Miss | undefined {
  for (let i = 0; i < low.length - 1; i++) {                          // role word, then something else
    const r = WORD_ROLE.get(low[i]);
    if (r && OWN_WORD[r] !== undefined) return { role: r, why: "suffix", detail: "_" + toks.slice(i + 1).join("_"), prefix: join(parents, toks.slice(0, i)) };
  }
  const leaf = toks.join("_");
  const g = /^(.*[a-z0-9])(Lat|Lon|Lng|Alt|Roll|Pitch|Yaw|Heading|Latitude|Longitude|Altitude)$/.exec(leaf)
    ?? /^([Ll]at|[Ll]on|[Ll]ng|[Aa]lt|[Rr]oll|[Pp]itch|[Yy]aw|[Hh]eading|[Ll]atitude|[Ll]ongitude|[Aa]ltitude)([A-Z0-9].*)$/.exec(leaf);
  if (g) {
    const w = (WORD_ROLE.has(g[2].toLowerCase()) ? g[2] : g[1]).toLowerCase();
    const r = WORD_ROLE.get(w);
    if (r) return { role: r, why: "glued", detail: leaf, prefix: join(parents, []) };
  }
  const l = leaf.toLowerCase();
  if (l.length >= 5 && l.length <= 11 && /^[a-z]+$/.test(l)) {
    for (const [w, r] of WORD_ROLE) if (w.length >= 5 && Math.abs(w.length - l.length) <= 1 && edit1(l, w)) return { role: r, why: "spelling", detail: `${leaf} ≈ ${w}`, prefix: join(parents, []) };
  }
  return undefined;
}
/** Exactly one insertion, deletion or substitution apart. */
function edit1(a: string, b: string): boolean {
  if (a === b) return false;
  if (a.length > b.length) [a, b] = [b, a];
  let i = 0;
  while (i < a.length && a[i] === b[i]) i++;
  return a.length === b.length ? a.slice(i + 1) === b.slice(i + 1) : a.slice(i) === b.slice(i + 1);
}

/** The class of a prefix: the known group, else the deepest whole segment that is a class word. */
export function classify(prefix: string): { cls: ObjClass; word?: string; known?: string } {
  const got = classOf(prefix);
  return got.cls === "other" ? classOf(plain(prefix)) : got;            // as written, else in plain words
}
function classOf(prefix: string): { cls: ObjClass; word?: string; known?: string } {
  const k = KNOWN_GROUPS[baseOf(prefix)];
  if (k) return { cls: k.cls, known: baseOf(prefix) };
  const segs = prefix.toLowerCase().replace("six_dof", "sixdof").split(/[./_]/).map((s) => s.replace(/\[[^\]]*\]$/, "").toLowerCase()).filter(Boolean);
  for (let i = segs.length - 1; i >= 0; i--) {
    const m = /^([a-z]+?)(\d+)?$/.exec(segs[i]);
    const c = CLASS_OF.get(segs[i]) ?? (m ? CLASS_OF.get(m[1]) : undefined);     // AU2: "6dof" is a word as it is
    if (c) return { cls: c, word: segs[i] };
  }
  return { cls: "other" };
}

/* ---- the objects of a file --------------------------------------------------------------------- */

const RANK: Record<ObjClass, number> = { truth: 0, navigation: 1, receiver: 2, other: 3 };
const cache = new WeakMap<RunInfo["signals"], Detection>();

/** The candidates of one file, worked out once per signal list (a 5000-signal file in a few ms). */
export function detectObjects(run: Pick<RunInfo, "id" | "name" | "signals"> & { names?: RunInfo["names"]; siteOrigin?: RunInfo["siteOrigin"] }): Detection {
  let d = cache.get(run.signals);
  if (!d) { d = detectNow(run); cache.set(run.signals, d); }
  return applyNames(withSite(d, run.siteOrigin), run);
}

/** INS-L3: in a recording whose site file gives an origin, a position in local metres with none of its own starts there,
 *  and the plain x / y / z of a named object are positions (svcore/objects.with_site) */
function withSite(d: Detection, o: RunInfo["siteOrigin"]): Detection {
  if (!o || (!d.bare.length && !d.flat.length && !d.candidates.some((c) => (c.pos === "ned" || c.pos === "enu") && !c.origin))) return d;
  const put = (c: Candidate): Candidate => ((c.pos === "ned" || c.pos === "enu") && !c.origin ? { ...c, origin: { at: o.at, via: o.via, rule: "site" } } : c);
  const used = new Set(d.bare.flatMap((c) => Object.values(c.picks).map((p) => p!.id)));
  return { ...d, bare: [], flat: d.flat.map(put), candidates: bestFirst([...d.candidates, ...d.bare].map(put)), nearMisses: d.nearMisses.filter((m) => !used.has(m.id)) };
}

/** REV-S3: the recording's names file over what the names told (as svcore/objects.apply_names): `roles` sets a found
 *  object's class, `objects` adds the objects defined by their signals' names (a found one of the same name gives way) */
function applyNames(d: Detection, run: Pick<RunInfo, "id" | "signals"> & { names?: RunInfo["names"] }): Detection {
  const n = run.names;
  if (!n || (!n.objects?.length && !Object.keys(n.roles ?? {}).length)) return d;
  const have = new Map(run.signals.map((s) => [s.name, s.id]));
  const role = (name: string) => (n.roles ?? {})[name] as ObjClass | undefined;
  const added: Candidate[] = [];
  for (const o of n.objects ?? []) {
    if (!have.has(o.lat) || !have.has(o.lon)) continue;           // a names file for other recordings
    const picks: Candidate["picks"] = {};
    for (const r of ["lat", "lon", "alt", "roll", "pitch", "yaw"] as const) {
      const nm = o[r];
      if (nm && have.has(nm)) picks[r] = { role: r, id: have.get(nm)!, name: nm, rule: "names", word: "", exact: true };
    }
    const angles = !!(picks.roll && picks.pitch && picks.yaw);
    if (!angles) { delete picks.roll; delete picks.pitch; delete picks.yaw; }
    added.push({ key: `${run.id}|names:${o.name}`, runId: run.id, prefix: o.name, name: o.name,
      cls: (o.cls as ObjClass | undefined) ?? role(o.name) ?? classify(o.name).cls, clsWhy: { names: true },
      pos: "lla", picks, attitude: angles ? "angles" : "none", full: angles && !!picks.alt,
      missing: (["alt", "roll", "pitch", "yaw"] as const).filter((r) => !picks[r]), nearMisses: [], by: "names" } as Candidate);
  }
  const gone = new Set(added.map((a) => a.name));
  const found = d.candidates.filter((c) => !gone.has(c.name)).map((c) => (role(c.name) ? { ...c, cls: role(c.name)!, clsWhy: { names: true } } : c));
  return { ...d, candidates: [...added, ...found] };
}

function detectNow(run: Pick<RunInfo, "id" | "name" | "signals">): Detection {
  interface Group { prefix: string; picks: Partial<Record<DetRole, RolePick>>; frames: Partial<Record<PosKind, Partial<Record<DetRole, RolePick>>>>;
    loose: Partial<Record<Axis, RolePick>>; misses: NearMiss[]; guess?: Partial<Record<DetRole, RolePick>>; bare?: Partial<Record<DetRole, RolePick>> }
  const groups = new Map<string, Group>();
  const order: string[] = [];
  const get = (prefix: string) => {
    let g = groups.get(prefix);
    if (!g) { g = { prefix, picks: {}, frames: {}, loose: {}, misses: [] }; groups.set(prefix, g); order.push(prefix); }
    return g;
  };
  // the role's own word first (alt over alt_msl), then right under the prefix, then the shorter name
  const score = (x: RolePick) => (x.exact ? 0 : 2) + (x.rule === "prefix" ? 0 : 1);
  const better = (a: RolePick | undefined, b: RolePick) => !a || score(b) < score(a) || (score(b) === score(a) && b.name.length < a.name.length);
  const misses: (NearMiss & { prefix: string })[] = [];
  const whole = oneSource(run.signals.map((s) => s.name));               // phys, phys_1, phys_2: one source in several frames
  for (const s of run.signals) {
    const { hit, miss, bare } = parseName(whole.get(s.name) ?? s.name);
    if (bare) (get(bare.prefix).bare ??= {})[bare.role] ??= { role: bare.role, id: s.id, name: s.name, rule: bare.sub ? "subgroup" : "prefix", word: bare.word,
      exact: false, ...(bare.sub ? { via: bare.sub } : {}), ...(bare.unit ? { unit: bare.unit } : {}) };
    if (miss) { misses.push({ id: s.id, name: s.name, role: miss.role, why: miss.why, detail: miss.detail, prefix: miss.prefix }); continue; }
    if (!hit) continue;
    const g = get(hit.prefix);
    const pick: RolePick = { role: hit.role, id: s.id, name: s.name, rule: hit.sub ? "subgroup" : "prefix", word: hit.word,
      exact: OWN_WORD[hit.role] === hit.word.toLowerCase(), ...(hit.sub ? { via: hit.sub } : {}), ...(hit.unit ? { unit: hit.unit } : {}) };
    if (hit.axis && !hit.frame) { if (better(g.loose[hit.axis], pick)) g.loose[hit.axis] = pick; continue; }
    const into = hit.guess ? (g.guess ??= {}) : hit.frame ? (g.frames[hit.frame] ??= {}) : g.picks;
    if (better(into[hit.role], pick)) into[hit.role] = pick;
  }
  // L1: north / east with down is NED, with up ENU - decided once per group (pos.north / east / up is ENU)
  for (const g of groups.values()) {
    const l = g.loose;
    if (!l.n || !l.e || !(l.d || l.u)) continue;
    const fr = l.d ? "ned" : "enu";
    const into = (g.frames[fr] ??= {});
    for (const [a, r] of Object.entries(LOCAL_ROLE[fr]) as [Axis, DetRole][]) {
      const p = l[a];
      if (p && better(into[r], { ...p, role: r })) into[r] = { ...p, role: r };
    }
  }

  const candidates: Candidate[] = [], bare: Candidate[] = [];
  const incomplete: Incomplete[] = [];
  const full = (f?: Partial<Record<DetRole, RolePick>>) => !!f && VEC_ROLES.every((r) => f[r]);
  const hasPos = (g: Group) => !!(g.picks.lat && g.picks.lon) || Object.values(g.frames).some(full) || full(g.guess);
  const prefixes = new Set(order.filter((p) => hasPos(groups.get(p)!) && !isOriginGroup(p)));
  const lla = (p: string) => { const g = groups.get(p); return g?.picks.lat && g.picks.lon && g.picks.alt ? g : undefined; };
  const parentOf = (p: string) => { const i = Math.max(p.lastIndexOf("."), p.lastIndexOf("_")); return i < 0 ? "" : p.slice(0, i); };
  const origins = order.filter((p) => isOriginGroup(p) && !ORIGIN_GROUPS.has(baseOf(p)) && lla(p)).map((p) => ({ p, owner: parentOf(p) }));
  /** L3: the origin of a local position: its own reference fields, the known group's origin, an origin group beside or above */
  const originOf = (prefix: string, kn: Known | undefined): Candidate["origin"] => {
    const make = (p: string, rule: "own" | "known" | "sibling") => { const g = lla(p)!; return { ids: [g.picks.lat!.id, g.picks.lon!.id, g.picks.alt!.id] as [string, string, string], via: p, rule, ...(kn?.originMoves ? { moves: true } : {}) }; };
    for (const w of ORIGIN_WORDS) for (const sep of [".", "_"]) { const p = prefix ? prefix + sep + w : w; if (lla(p)) return make(p, "own"); }
    for (const p of kn?.origin ?? []) if (lla(p)) return make(p, "known");
    // an origin group whose owner (the path before its last word) is above the prefix, or beside it with a
    // class word (nav.origin, nav_ref beside nav.tgt); the nearest (deepest owner) wins
    const above = (a: string) => a === "" || prefix.startsWith(a + ".") || prefix.startsWith(a + "_");
    let best: { p: string; depth: number } | undefined;
    for (const { p, owner } of origins) {
      if (owner === prefix) continue;
      const ok = above(owner) || (owner !== "" && parentOf(owner) === parentOf(prefix) && CLASS_OF.has(lastWord(owner).replace(/\d+$/, "")));
      if (ok && (!best || owner.length > best.depth)) best = { p, depth: owner.length };
    }
    return best ? make(best.p, "sibling") : undefined;
  };
  for (const prefix of order) {
    let g = groups.get(prefix)!;
    if (isOriginGroup(prefix)) continue;              // L3: an origin / home point is not an object
    const isBare = !hasPos(g) && full(g.bare);
    // INS-L3: east, north, up until its values or the site file say otherwise
    if (isBare) g = { ...g, frames: {}, guess: g.bare, picks: { ...g.picks, lat: undefined, lon: undefined, alt: undefined } };
    else if (!hasPos(g)) {
      const has = (Object.keys(g.picks) as DetRole[]).filter((r) => r === "lat" || r === "lon");
      if (has.length) incomplete.push({ runId: run.id, prefix, has, missing: (["lat", "lon"] as DetRole[]).filter((r) => !g.picks[r]) });
      continue;
    }
    const picks: Partial<Record<DetRole, RolePick>> = {};
    let pos: PosKind = "lla";
    let frameGuess = false;
    if (g.picks.lat && g.picks.lon) { picks.lat = g.picks.lat; picks.lon = g.picks.lon; if (g.picks.alt) picks.alt = g.picks.alt; }
    else {
      const named = (["ned", "enu", "ecef"] as PosKind[]).find((f) => full(g.frames[f]));
      // MT3: a written frame first; else posx / posy / posz, taken as NED
      if (named) { pos = named; Object.assign(picks, g.frames[pos]); }
      else { pos = isBare ? "enu" : "ned"; frameGuess = true; Object.assign(picks, g.guess); }
    }
    for (const r of [...ATT_ROLES, ...QUAT]) if (g.picks[r]) picks[r] = g.picks[r];
    if (g.picks.vn && g.picks.ve) for (const r of VEL_ROLES) if (g.picks[r]) picks[r] = g.picks[r];   // N7: north and east at least
    // a known flight-log group with no attitude of its own: the paired attitude group, as before
    const kn = KNOWN_GROUPS[baseOf(prefix)];
    if (kn?.attFrom && !ATT_ROLES.some((r) => picks[r]) && !QUAT.every((r) => picks[r])
      && !(kn.unlessAlso && order.some((p) => baseOf(p) === kn.unlessAlso && prefixes.has(p)))) {
      for (const a of kn.attFrom) {
        const src = order.map((p) => groups.get(p)!).find((x) => baseOf(x.prefix) === a && (ATT_ROLES.some((r) => x.picks[r]) || QUAT.every((r) => x.picks[r])));
        if (!src) continue;
        for (const r of [...ATT_ROLES, ...QUAT]) { const p = src.picks[r]; if (p) picks[r] = { ...p, rule: "known", via: src.prefix }; }
        break;
      }
    }
    const angles = ATT_ROLES.some((r) => picks[r]);
    if (!angles) for (const r of ATT_ROLES) delete picks[r];
    if (angles || !QUAT.every((r) => picks[r])) for (const r of QUAT) delete picks[r];
    const attitude = angles ? "angles" : picks.qw ? "quaternion" : "none";
    const missing = [...(pos === "lla" && !picks.alt ? ["alt" as DetRole] : []), ...(attitude === "none" ? ATT_ROLES : attitude === "angles" ? ATT_ROLES.filter((r) => !picks[r]) : [])];
    const c = classify(prefix);
    const origin = pos === "ned" || pos === "enu" ? originOf(prefix, kn) : undefined;
    const u = pos === "lla" ? undefined : VEC_ROLES.map((r) => picks[r]?.unit?.unit).find((x) => x && !METRES.has(x.toLowerCase()));
    const inst = /\[(\d+)\]$/.exec(prefix);
    (isBare ? bare : candidates).push({
      key: `${run.id}|${prefix}`, runId: run.id, prefix, name: prefix || run.name.replace(/\.[^.]+$/, ""),
      cls: c.cls, clsWhy: { ...(c.word ? { word: c.word } : {}), ...(c.known ? { known: c.known } : {}) },
      pos, picks, attitude, full: attitude !== "none" && (pos !== "lla" || !!picks.alt), missing, nearMisses: [],
      ...(origin ? { origin } : {}), ...(u ? { badUnit: u } : {}), ...(frameGuess ? { frameGuess: true } : {}),
      ...((() => { const a = aimOf(prefix); return a ? { aim: a.kind } : {}; })()),
      ...(kn?.lane ? { lane: { ekf: kn.lane, n: inst ? Number(inst[1]) : 0 } } : {}),
    });
  }
  // a near miss belongs to the candidate of its prefix (or of the prefix above a sub-group)
  const byPrefix = new Map(candidates.map((c) => [c.prefix, c]));
  const loose: NearMiss[] = [];
  for (const m of misses) {
    const up = m.prefix.includes(".") ? m.prefix.slice(0, m.prefix.lastIndexOf(".")) : "";
    const c = byPrefix.get(m.prefix) ?? byPrefix.get(up);
    const { prefix: _p, ...nm } = m;
    if (c) { if (c.nearMisses.length < 8) c.nearMisses.push(nm); } else if (loose.length < 20) loose.push(nm);
  }
  return { candidates: bestFirst(candidates), incomplete, nearMisses: loose, bare: bestFirst(bare), flat: flatPairs(run, new Set([...candidates, ...bare].map((c) => c.prefix))) };
}
/** Full objects first, then truth, navigation, receiver, other; among the known groups of a class their order (POS, the
 *  EKF lanes, AHR2); otherwise as they came (the file's order). */
function bestFirst(cands: Candidate[]): Candidate[] {
  const ko = (c: Candidate) => KNOWN_GROUPS[baseOf(c.prefix)]?.order ?? 50;
  return [...cands].sort((a, b) => Number(b.full) - Number(a.full) || RANK[a.cls] - RANK[b.cls] || ko(a) - ko(b));
}

/** The candidates of several files (the dialog's list), in the files' order; after a file's own, the plain x / y / z that
 *  only a person can place (INS-L3), and the pairs of x and y that may be places (XY-1). */
export const detectAll = (runs: (Pick<RunInfo, "id" | "name" | "signals"> & { names?: RunInfo["names"]; siteOrigin?: RunInfo["siteOrigin"] })[]) =>
  runs.flatMap((r) => { const d = detectObjects(r); return [...d.candidates, ...d.bare, ...d.flat]; });
