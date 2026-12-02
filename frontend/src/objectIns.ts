/* TB8 (owner, 2026-12-02: "after such a solution was computed, Add an object should offer it too"): the IMU -> track
   solutions (derived signals of op "ins", svcore/ins.py) as candidates of the object dialog, beside the objects found in
   the files. One candidate per solution name - its groups "<name>_pos_<frame>", "<name>_vel_<frame>", "<name>_att"
   (frames.ts insGroupName): its position on Earth (LLA), its NED velocity and, from the gyros (6DOF), its attitude.
   A solution made without its LLA position gets one when it is added (createInsGroup, the same sources and settings) -
   only one placed on Earth (aided by a GPS, or with a starting point); one in its own frame only cannot be on a map. */
import type { SignalInfo } from "./api";
import type { Candidate, RolePick } from "./objectDetect";
import type { DetRole } from "./objectDetect";
import { createInsGroup, insGroupName } from "./frames";

/** How to make the solution's missing groups again: its sources and settings (the group's own keys left out). */
export interface InsRecipe { sources: string[]; params: Record<string, unknown> }

const KEEP_OUT = new Set(["axis", "group", "out", "frame"]);

function placed(p: Record<string, unknown>): boolean {
  return (p.aid !== undefined && p.aid !== "none") || p.ref === "manual" || p.ref === "signals";
}

/** The IMU solutions among the derived signals, as candidates (newest last, as made). */
export function insCandidates(derivedRunId: string | undefined, derived: SignalInfo[]): (Candidate & { ins?: InsRecipe })[] {
  if (!derivedRunId) return [];
  const sols = new Map<string, { sigs: Record<string, SignalInfo>; recipe: InsRecipe }>();
  for (const s of derived) {
    const p = s.params as Record<string, unknown> | undefined;
    if (s.op !== "ins" || !p || typeof p.group !== "string") continue;
    const g = p.group, out = String(p.out ?? "pos"), frame = String(p.frame ?? "");
    const suffix = out === "att" ? "_att" : `_${out}_${frame}`;
    if (!g.endsWith(suffix)) continue;
    const name = g.slice(0, -suffix.length);
    let sol = sols.get(name);
    if (!sol) {
      sol = { sigs: {}, recipe: { sources: s.sources ?? [], params: Object.fromEntries(Object.entries(p).filter(([k]) => !KEEP_OUT.has(k))) } };
      sols.set(name, sol);
    }
    sol.sigs[`${out}:${out === "att" ? "euler" : frame}:${String(p.axis)}`] = s;
  }
  const out: (Candidate & { ins?: InsRecipe })[] = [];
  for (const [name, { sigs, recipe }] of sols) {
    const pick = (role: DetRole, key: string): RolePick | undefined => {
      const s = sigs[key];
      return s ? { role, id: s.id, name: s.name, rule: "prefix", word: role, exact: true } as RolePick : undefined;
    };
    const lla = { lat: pick("lat", "pos:lla:0"), lon: pick("lon", "pos:lla:1"), alt: pick("alt", "pos:lla:2") };
    if (!(lla.lat && lla.lon) && !placed(recipe.params)) continue;          // not on Earth: no map can show it
    const att = { roll: pick("roll", "att:euler:0"), pitch: pick("pitch", "att:euler:1"), yaw: pick("yaw", "att:euler:2") };
    const vel = { vn: pick("vn", "vel:ned:0"), ve: pick("ve", "vel:ned:1"), vd: pick("vd", "vel:ned:2") };
    const picks = Object.fromEntries(Object.entries({ ...lla, ...att, ...vel }).filter(([, v]) => !!v)) as Candidate["picks"];
    const angles = !!(att.roll && att.pitch && att.yaw);
    out.push({
      key: `${derivedRunId}|ins:${name}`, runId: derivedRunId, prefix: name, name, cls: "navigation", clsWhy: { word: "IMU" },
      pos: "lla", picks, attitude: angles ? "angles" : "none", full: !!(lla.lat && lla.lon && lla.alt) && angles,
      missing: [], nearMisses: [],
      ...(lla.lat && lla.lon ? {} : { ins: recipe }),
    });
  }
  return out;
}

/** The candidate's LLA position (and NED velocity) made now when the solution has none yet - its picks filled in. */
export async function ensureInsPosition(c: Candidate & { ins?: InsRecipe }): Promise<void> {
  if (!c.ins || (c.picks.lat && c.picks.lon)) return;
  const ll = await createInsGroup(c.ins.sources, { ...c.ins.params, out: "pos", frame: "lla" }, insGroupName(c.name, "pos", "lla"));
  const mk = (role: DetRole, id: string) => ({ role, id, name: id.slice(id.indexOf("/") + 1), rule: "prefix", word: role, exact: true }) as RolePick;
  c.picks.lat = mk("lat", ll[0]); c.picks.lon = mk("lon", ll[1]); c.picks.alt = mk("alt", ll[2]);
  if (!c.picks.vn) {
    const v = await createInsGroup(c.ins.sources, { ...c.ins.params, out: "vel", frame: "ned" }, insGroupName(c.name, "vel", "ned"));
    c.picks.vn = mk("vn", v[0]); c.picks.ve = mk("ve", v[1]); c.picks.vd = mk("vd", v[2]);
  }
  delete c.ins;
}
