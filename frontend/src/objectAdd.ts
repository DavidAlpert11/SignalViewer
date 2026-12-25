import { translate, type TKey } from "./i18n";
import { ensureInsPosition } from "./objectIns";
import { newObjectLook } from "./mapDefaults";
import { TRACE_COLORS, uid, useApp, type MapObject, type Plot } from "./store";
import { createFrameGroup, frameGroupName } from "./frames";
import { trackOfClass } from "./mapObjects";
import { withDefinedAttitude } from "./quatDefs";
import { ATT_ROLES, QUAT, VEC_ROLES, type Candidate, type DetRole } from "./objectDetect";
import { api, type SignalInfo } from "./api";

/* N5: what the found list adds, and the words of its *Why?* - shared by the dialog and the template. */

type Lang = "en" | "he";
const bare = (id: string) => id.slice(id.indexOf("/") + 1);

/** Can *Add all* add it without asking? A NED / ENU position needs an origin (found or chosen in
 *  Advanced…); a position in metres written in cm / mm / km needs a conversion to metres first (Q6). */
export const addable = (c: Candidate) => !c.badUnit && (c.pos === "lla" || c.pos === "ecef" || !!c.origin
  // N1: posx / posy / posz - offered before their values decide the frame (resolveFrames, at the add: ECEF needs no
  // origin; a local one with no origin is then left out with a note)
  || (!!c.frameGuess && !c.frameBy));

/** N10: which named aim points hold their position between steps (moves at under 5 % of the samples) - drawn as points;
 *  the others (a moving target) stay tracks. Unknown values: taken as points (the names said so). */
export async function heldAims(cands: Candidate[]): Promise<Record<string, boolean>> {
  const ask = cands.filter((c) => c.aim && c.pos === "lla" && c.picks.lat && c.picks.lon);
  if (!ask.length) return {};
  try {
    const r = (await api.objectHeld(ask.map((c) => [c.picks.lat!.id, c.picks.lon!.id]))).objects;
    return Object.fromEntries(ask.map((c, i) => [c.key, !r[i] || r[i]!.n < 2 || r[i]!.changes / r[i]!.n < 0.05]));
  } catch { return Object.fromEntries(ask.map((c) => [c.key, true])); }
}
/** N10: an object as a point aimed at (its kind from the names), when its values hold */
export const asAim = (o: MapObject, c: Candidate, held: Record<string, boolean>): MapObject =>
  (c.aim && held[c.key] ? { ...o, aim: c.aim, trail: false } : o);

/** N1: candidates whose frame was guessed from the names, with the frame their values say (ECEF: the origin dropped).
 *  Unknown values: the names' guess stays. */
export async function resolveFrames<C extends Candidate>(cands: C[]): Promise<C[]> {
  const ask = cands.filter((c) => c.frameGuess && !c.frameBy && VEC_ROLES.every((r) => c.picks[r]));
  if (!ask.length) return cands;
  let got: Awaited<ReturnType<typeof api.objectFrames>>;
  try { got = await api.objectFrames(ask.map((c) => VEC_ROLES.map((r) => c.picks[r]!.id)), ask.map((c) => c.origin?.rule === "site")); } catch { return cands; }
  const by = new Map(ask.map((c, i) => [c.key, [got.frames[i], got.by[i]] as const]));
  return cands.map((c) => {
    const [f, why] = by.get(c.key) ?? [];
    if (!f) return c;
    const out: C = { ...c, pos: f, frameBy: why };
    if (f === "ecef") delete out.origin;                    // from the Earth's centre: nothing to place it by
    return out;
  });
}

/** L4: how an object's lat / lon / alt were made - a chain of "vecsmooth" (smoothing) and "frame"
 *  (ECEF / NED / ENU -> LLA) derived signals, walked back to the recorded signals. One walk, used by the
 *  form (reading an object back) and by "already on the map". */
interface ObjectChain {
  smooth: number;                                  // the smoothing window (s), 0 = none
  lat: string; lon: string; alt: string | null;    // after smoothing is undone: the frame's output or the recorded ones
  frame?: { src: string; sources: string[]; params: Record<string, unknown> };   // the conversion, when there is one
}
export function objectSources(o: Pick<MapObject, "lat" | "lon" | "alt">, derived: SignalInfo[]): ObjectChain {
  const of = (id?: string | null) => (id && id.startsWith("derived/") ? derived.find((s) => s.id === id) : undefined);
  const out: ObjectChain = { smooth: 0, lat: o.lat, lon: o.lon, alt: o.alt ?? null };
  const sm = of(o.lat);
  if (sm?.op === "vecsmooth" && sm.params?.kind === "lla" && sm.sources && sm.sources.length >= 2) {
    out.smooth = Number(sm.params.window) || 0;
    [out.lat, out.lon] = sm.sources;
    out.alt = sm.sources[2] ?? null;
  }
  const fr = of(out.lat);
  const p = fr?.params ?? {};
  if (fr?.op === "frame" && p.qty === "position" && p.dst === "lla" && ["ecef", "ned", "enu"].includes(String(p.src)) && fr.sources) {
    out.frame = { src: String(p.src), sources: fr.sources, params: p };
  }
  return out;
}
/** The recorded signal an object's position starts from: its latitude, or the frame's first source (x / north). */
export const firstSource = (o: Pick<MapObject, "lat" | "lon" | "alt">, derived: SignalInfo[]) => {
  const c = objectSources(o, derived);
  return c.frame ? c.frame.sources[0] : c.lat;
};
/** A candidate's identity: its first position source (latitude, or x / north in metres). */
export const candidateSource = (c: Candidate) => (c.pos === "lla" ? c.picks.lat?.id : c.picks.px?.id);
/** L4: already on this plot - an object whose position starts from the same recorded signal, however
 *  it was converted or smoothed. `derived`: the derived file's signals (the chain is read from them). */
export function isAdded(c: Candidate, plot: Plot | undefined, derived: SignalInfo[]): boolean {
  const id = candidateSource(c);
  return !!id && !!plot?.objects?.some((o) => firstSource(o, derived) === id);
}

/** Colours for new objects: the trace colours not yet used by this plot's objects, in order. */
export function objectColors(plot: Plot | undefined): () => string {
  const used = new Set((plot?.objects ?? []).map((o) => o.color.toLowerCase()));
  let i = 0;
  return () => {
    for (let k = 0; k < TRACE_COLORS.length; k++) {
      const c = TRACE_COLORS[(i + k) % TRACE_COLORS.length];
      if (!used.has(c.toLowerCase())) { used.add(c.toLowerCase()); i += k + 1; return c; }
    }
    return TRACE_COLORS[i++ % TRACE_COLORS.length];
  };
}

/** The map object of a candidate. A position in metres is turned into lat / lon / alt by a frame group
 *  first: ECEF by itself, NED / ENU through its origin (the origin's first valid sample, "signals"). */
export async function candidateObject(c: Candidate, color: string, name = c.name): Promise<MapObject> {
  await ensureInsPosition(c);              // TB8: an IMU solution without its LLA position gets it now
  const id = (r: DetRole) => c.picks[r]?.id ?? null;
  let lat = id("lat"), lon = id("lon"), alt = id("alt");
  if (c.pos !== "lla") {
    if (c.pos !== "ecef" && !c.origin) throw new Error(translate(useApp.getState().lang, "objNeedsOriginErr", { name }));
    const vec = VEC_ROLES.map((r) => id(r)!);
    const f = c.pos === "ecef" ? await createFrameGroup(vec, { qty: "position", src: "ecef", dst: "lla" }, frameGroupName("ecef", "lla", "position"))
      : c.origin!.at ? await createFrameGroup(vec, { qty: "position", src: c.pos, dst: "lla", ref: "manual", ref_lat: c.origin!.at[0], ref_lon: c.origin!.at[1], ref_alt: c.origin!.at[2] }, frameGroupName(c.pos, "lla", "position"))
      : await createFrameGroup([...vec, ...c.origin!.ids!], { qty: "position", src: c.pos, dst: "lla", ref: "signals" }, frameGroupName(c.pos, "lla", "position"));
    [lat, lon, alt] = [f[0], f[1], f[2] ?? null];
  }
  return withDefinedAttitude({
    // P8: the icon (and size) a new object of its class gets - Settings > Map and objects
    id: uid("o"), name, ...newObjectLook(c.cls), color, lat: lat!, lon: lon!, alt,
    yaw: id("yaw"), pitch: id("pitch"), roll: id("roll"), qw: id("qw"), qx: id("qx"), qy: id("qy"), qz: id("qz"),
    angleUnit: "auto", trail: true, cls: c.cls,
    ...(c.picks.vn && c.picks.ve ? { vel: [c.picks.vn.id, c.picks.ve.id, c.picks.vd?.id ?? null] as [string, string, string | null] } : {}),
    ...(trackOfClass(c.cls) ? { track: trackOfClass(c.cls) } : {}),
    // N5 (owner's decision 3): no angles of its own - drawn by its motion until another source is chosen
    ...(c.attitude === "none" ? { attitudeSource: "motion" as const } : {}),
  }, c.prefix || c.name);
}

/** N5: the objects of a found list with their attitude sources: a row borrowing from another row
 *  (`from`: that row's candidate key) takes that row's new object, or the object already on the plot for it. */
export function linkAttitudes(pairs: { c: Candidate; o: MapObject; from?: string }[], all: Candidate[], plot: Plot | undefined, derived: SignalInfo[] = []) {
  for (const p of pairs) {
    if (!p.from) continue;
    const c = all.find((x) => x.key === p.from);
    const first = c && candidateSource(c);
    const src = pairs.find((x) => x.c.key === p.from)?.o ?? plot?.objects?.find((x) => !!first && firstSource(x, derived) === first);
    if (src) p.o.attitudeSource = { object: src.id };
  }
  return pairs.map((p) => p.o);
}

/** P2: how many of a candidate's samples are positions (the backend's one rule: 0, 0 / out of range /
 *  not finite is no position). Only latitude / longitude candidates are asked; a position in metres
 *  (made into lat / lon by a frame group) is taken as having positions. Detection itself stays by names. */
export type PositionCounts = Record<string, { valid: number; total: number }>;
export async function positionCounts(cands: Candidate[]): Promise<PositionCounts> {
  const ask = cands.filter((c) => c.pos === "lla" && c.picks.lat && c.picks.lon);
  if (!ask.length) return {};
  try {
    const r = await api.objectPositions(ask.map((c) => ({ lat: c.picks.lat!.id, lon: c.picks.lon!.id })));
    return Object.fromEntries(ask.map((c, i) => [c.key, r.objects[i]]));
  } catch { return {}; }                          // not known: nothing is held back
}

/** P2: the candidates split by their positions: none (not added), few (< 2 % valid: added, with a
 *  note), the rest. Unknown counts are kept. */
export function byPosition<C extends { key: string }>(cands: C[], counts: PositionCounts) {
  const none: C[] = [], few: C[] = [], keep: C[] = [];
  for (const c of cands) {
    const n = counts[c.key];
    if (n && n.valid === 0) none.push(c);
    else {
      keep.push(c);
      if (n && n.total > 0 && n.valid / n.total < 0.02) few.push(c);
    }
  }
  return { keep, none, few };
}

/** P2: the toast's note on the objects left out / added with few positions ("" when none). */
export function positionNote(none: { name: string }[], few: { name: string }[], lang: Lang): string {
  const out: string[] = [];
  if (none.length) out.push(translate(lang, none.length === 1 ? "objNoPositionOne" : "objNoPositionN", { list: none.map((c) => c.name).join(", ") }));
  if (few.length) out.push(translate(lang, "objFewPositions", { list: few.map((c) => c.name).join(", ") }));
  return out.join(" ");
}

/** "phys (truth), nav (navigation), gps (receiver)" - for a toast. */
export function addedSummary(cs: { name: string; cls: Candidate["cls"] }[], lang: Lang): string {
  const list = cs.map((c) => `${c.name} (${translate(lang, `objCls_${c.cls}` as TKey)})`).join(", ");
  return translate(lang, cs.length === 1 ? "objAddedOne" : "objAddedN", { n: cs.length, list });
}

/** *Why?* in plain words, one line per point: position, attitude, units, class, what is missing, near misses. */
export function whyLines(c: Candidate, lang: Lang, borrowedFrom?: string): string[] {
  const tr = (k: string, v: Record<string, string | number> = {}) => translate(lang, k as TKey, v);
  const how = (roles: DetRole[]) => {
    const p = c.picks[roles.find((r) => c.picks[r])!]!;
    if (p.rule === "known") return tr("objWhyHowKnown", { via: p.via ?? "" });
    if (p.rule === "names") return tr("objWhyHowNames");
    if (p.rule === "subgroup") return tr("objWhyHowSub", { sub: p.via ?? "", prefix: c.prefix });
    return c.prefix ? tr("objWhyHowPrefix", { prefix: c.prefix }) : tr("objWhyHowRoot");
  };
  const names = (roles: DetRole[]) => roles.filter((r) => c.picks[r]).map((r) => {
    const p = c.picks[r]!;
    return p.exact || p.word.toLowerCase() === r ? bare(p.id) : `${bare(p.id)} (${tr("objWhyAlias", { word: p.word, role: tr(`objRoleName_${r}`) })})`;
  }).join(" / ");
  const out: string[] = [];
  const posRoles: DetRole[] = c.pos === "lla" ? ["lat", "lon", "alt"] : VEC_ROLES;
  out.push(c.pos === "lla" ? tr("objWhyPos", { list: names(posRoles), how: how(posRoles) })
    : tr("objWhyPosVec", { frame: c.pos.toUpperCase(), list: names(posRoles), how: how(posRoles) }));
  // MT3 / N1: posx / posy / posz - the frame not written: by the values once read, else NED
  if (c.frameGuess) out.push(c.frameBy === "site" ? tr(c.pos === "ned" ? "objWhyFrameSiteNed" : "objWhyFrameSiteEnu", { via: c.origin?.via ?? "" })
    : c.frameBy ? tr("objWhyFrameValues", { frame: c.pos.toUpperCase() }) : tr("objWhyFrameGuess"));
  // L3: where a local position is placed on Earth
  if (c.pos === "ned" || c.pos === "enu") {
    const o = c.origin;
    const fields = o?.ids ? o.ids.map(bare).map((n) => n.slice(n.lastIndexOf(".") + 1)).join(" / ") : "";
    out.push(!o ? tr("objWhyOriginNone")
      : o.via.replace(/\[\d+\]$/, "") === "ORGN" ? tr("objWhyOriginOrgn", { via: o.via, fields })
      : tr(`objWhyOrigin_${o.rule}`, { via: o.via, fields, at: (o.at ?? []).join(", ") }) + (o.moves ? " " + tr("objWhyOriginMoves") : ""));
  }
  if (c.badUnit) out.push(tr("objWhyBadUnit", { unit: c.badUnit }));
  const att = c.attitude === "quaternion" ? QUAT : ATT_ROLES;
  out.push(c.attitude !== "none" ? tr("objWhyAtt", { list: names(att), how: how(att) })
    : borrowedFrom ? tr("objAttBorrowed", { name: borrowedFrom }) + "." : tr("objWhyNoAtt", { prefix: c.prefix || c.name }));
  const u = Object.values(c.picks).find((p) => p?.unit);
  if (u?.unit) out.push(tr("objWhyUnit", { unit: u.unit.unit, from: tr(u.unit.from === "suffix" ? "objWhyUnitSuffix" : "objWhyUnitBrackets") }));
  const cls = tr(`objCls_${c.cls}`);
  out.push(c.clsWhy.names ? tr("objWhyClsNames", { cls }) : c.clsWhy.known ? tr("objWhyClsKnown", { cls, known: c.clsWhy.known }) : c.clsWhy.word ? tr("objWhyCls", { cls, word: c.clsWhy.word }) : tr("objWhyClsOther"));
  if (c.lane) out.push(tr("objWhyLane", { ekf: c.lane.ekf, n: c.lane.n }));
  if (c.missing.length) out.push(tr("objWhyMissing", { list: c.missing.map((r) => tr(`objRoleName_${r}`)).join(", ") }));
  for (const m of c.nearMisses) out.push(tr("objWhyNear", { name: m.name, why: tr(`objNear_${m.why}`, { detail: m.detail }) }));
  return out;
}

/** The copyable example of the naming convention: three objects. */
export const NAMING_EXAMPLE = [
  "time, truth.lat, truth.lon, truth.alt, truth.att.roll, truth.att.pitch, truth.att.yaw,",
  "nav.lat, nav.lon, nav.alt, nav.att.roll, nav.att.pitch, nav.att.yaw,",
  "gps.lat, gps.lon, gps.alt",
].join("\n");
