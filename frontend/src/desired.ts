/* U4 (owner, 2026-11-07): a setpoint and its measured value in one plot - ArduPilot's DesRoll / Roll
   (and RATE.RDes / RATE.R), PX4's roll_sp / roll and <topic>_setpoint.x / <topic>.x, roll_cmd, AltTarget... - the setpoint is
   drawn dashed and a little faded by itself, so the eye reads "wanted vs got". A style set by hand
   (PlotSignal.dash true / false) wins. */
import { morePairs } from "./plainNames";
import type { LineStyle, PlotSignal } from "./store";

/** A signal id without its file and unit: "a1b2/ATT.DesRoll [deg]" -> "ATT.DesRoll". */
const bare = (sig: string) => sig.slice(sig.indexOf("/") + 1).replace(/ \[[^\]]*\]$/, "");

// P (owner, 2026-11-16): the words that make a name a setpoint - a prefix or a suffix, after a separator or in
// camel case. Longest first, so "Commanded" is not read as "Command" + "ed".
export const SETPOINT_WORDS = ["commanded", "reference", "setpoint", "command", "desired", "demand", "target", "des", "dem", "cmd", "tgt", "ref", "set", "sp"];
const cap = (w: string) => w[0].toUpperCase() + w.slice(1);
const ALT = SETPOINT_WORDS.join("|");
const CAMEL = [...SETPOINT_WORDS.map(cap), "SetPoint", "SP"].sort((a, b) => b.length - a.length).join("|");
const SEP_SUFFIX = new RegExp(`^(.+?)[_\\-. ](?:${ALT})$`, "i");          // roll_sp, Roll_CMD, roll.target
const SEP_PREFIX = new RegExp(`^(?:${ALT})[_\\-. ](.+)$`, "i");           // sp_roll, cmd.roll
const CAMEL_PREFIX = new RegExp(`^(?:${CAMEL}|${ALT})([A-Z].*)$`);        // DesRoll, cmdRoll, TargetAlt
const CAMEL_SUFFIX = new RegExp(`^(.+)(?:${CAMEL})$`);                    // RDes, RollCmd, AltTarget
const LOWER_SUFFIX = /^([a-z][a-z0-9]*?)dem$/;                            // ArduPlane TECS: hdem -> h, spdem -> sp
const TOPIC = new RegExp(`^(.+)_(?:${ALT})(\\[\\d+\\])?\\.$`, "i");     // PX4: vehicle_local_position_setpoint.x -> vehicle_local_position.x
// FI 10: ArduPilot's bare D in front, in its own group (CTUN.DAlt / CTUN.Alt); a stem of 3+ letters (DT is no "T")
const D_PREFIX = /^D([A-Z][A-Za-z0-9]{2,})$/;
// a group that is itself a command (cmd.pos, cmd.pos_cmd): its response may live in another group (plant.pos)
const CMD_GROUP = /(^|\.)(?:commanded|reference|setpoint|command|desired|demand|cmd|ref|des|dem)$/i;
// "reference" is a command's word and a truth's: with a latitude and a longitude it is a place something WAS (a reference
// system, svcore/object_names.json) - reference.p is then no command to ctrl.p (svcore/reportparts.py truth_heads)
const TRUTH_POS = /^((?:.*[._])?reference[._])(?:(?:pos|position|lla|geo)[._])?(lat|latitude|lon|lng|long|longitude)$/i;
function truthHeads(ids: string[]): string[] {
  const got = new Map<string, Set<string>>();
  for (const id of ids) {
    const m = TRUTH_POS.exec(bare(id)), h = m && id.slice(0, id.indexOf("/") + 1) + m[1];
    if (m && h) got.set(h, (got.get(h) ?? new Set()).add(m[2].slice(0, 2).toLowerCase()));
  }
  return [...got].filter(([, axes]) => axes.size === 2).map(([h]) => h);
}
const leafOf = (n: string) => n.slice(n.lastIndexOf(".") + 1);

/** The measured value's names a setpoint name pairs with (several candidates), or [] if it is none. */
export function actualNames(name: string): string[] {
  const dot = name.lastIndexOf(".");
  const msg = dot >= 0 ? name.slice(0, dot + 1) : "", leaf = dot >= 0 ? name.slice(dot + 1) : name;
  const out: string[] = [];
  for (const re of [SEP_SUFFIX, SEP_PREFIX, CAMEL_PREFIX, CAMEL_SUFFIX, LOWER_SUFFIX]) {
    const m = re.exec(leaf);
    if (!m || !m[1]) continue;
    out.push(msg + m[1]);
    if (re === CAMEL_PREFIX) out.push(msg + m[1][0].toLowerCase() + m[1].slice(1));   // desiredRoll -> roll
  }
  const m = TOPIC.exec(msg);
  if (m) out.push(`${m[1]}${m[2] ?? ""}.${leaf}`);
  const d = D_PREFIX.exec(leaf);
  if (d) out.push(msg + d[1]);
  return out.filter((n) => n !== name);
}

/** The setpoint / measured pairs among signal ids ("<runId>/<name>"), each in the same file, in the order of the
 *  setpoints - the one detector for drawing a setpoint dashed and for *Plot the commanded / measured pairs*. */
// REV-S3: each open run's names file (svcore/names.py apply is the server's twin) - set from the runs' info (main.tsx)
type Corr = { pairs: string[][]; notPairs: string[][]; ignore?: string[]; states?: string[] };
const NAMES = new Map<string, Corr>();
export function setRunNames(runs: { id: string; names?: Corr & { error?: string } }[]): void {
  NAMES.clear();
  for (const r of runs) {
    const n = r.names;
    if (n && !n.error && (n.pairs.length || n.notPairs.length || n.ignore?.length || n.states?.length)) NAMES.set(r.id, n);
  }
}

/** The pairs the names guess, corrected by each file's names file: a "not a pair" left out, a named pair added (both
 *  signals among `ids`) and winning over a guess that used either of its signals. */
export function setpointPairs(ids: string[]): { setpoint: string; measured: string; by?: "names" }[] {
  const guessed = guessedPairs(ids);
  if (!NAMES.size) return guessed;
  // a signal left out of what is found, or a state, is in no pair
  const gone = new Set<string>();
  for (const [rid, n] of NAMES) for (const x of [...(n.ignore ?? []), ...(n.states ?? [])]) gone.add(`${rid}/${x}`);
  const have = new Set(ids.filter((i) => !gone.has(i))), named: { setpoint: string; measured: string; by: "names" }[] = [], nots = new Set<string>();
  const kept0 = guessed.filter((p) => !gone.has(p.setpoint) && !gone.has(p.measured));
  for (const rid of new Set(ids.map((i) => i.slice(0, i.indexOf("/"))))) {
    const n = NAMES.get(rid);
    if (!n) continue;
    for (const [c, m] of n.pairs) if (have.has(`${rid}/${c}`) && have.has(`${rid}/${m}`)) named.push({ setpoint: `${rid}/${c}`, measured: `${rid}/${m}`, by: "names" });
    for (const [c, m] of n.notPairs) nots.add(`${rid}/${c}\n${rid}/${m}`);
  }
  const used = new Set(named.flatMap((p) => [p.setpoint, p.measured]));
  return [...kept0.filter((p) => !nots.has(`${p.setpoint}\n${p.measured}`) && !used.has(p.setpoint) && !used.has(p.measured)),
    ...named.filter((p) => !nots.has(`${p.setpoint}\n${p.measured}`))];
}

function guessedPairs(ids: string[]): { setpoint: string; measured: string }[] {
  const file = (id: string) => id.slice(0, id.indexOf("/"));
  const byKey = new Map<string, string>();
  const byLeaf = new Map<string, string[]>();
  for (const id of ids) {
    const k = file(id) + "/" + bare(id), l = file(id) + "/" + leafOf(bare(id));
    if (!byKey.has(k)) byKey.set(k, id);
    byLeaf.set(l, [...(byLeaf.get(l) ?? []), id]);
  }
  const groupOf = (n: string) => n.slice(0, Math.max(0, n.lastIndexOf(".")));
  const out: { setpoint: string; measured: string }[] = [];
  const was = truthHeads(ids);
  for (const id of ids) {
    if (was.some((h) => id.startsWith(h))) continue;
    const name = bare(id), cands = actualNames(name);
    let measured = cands.map((n) => byKey.get(file(id) + "/" + n)).find((x) => x && x !== id);
    if (!measured && name.lastIndexOf(".") > 0 && CMD_GROUP.test(groupOf(name))) {
      // FI 10: a command group's signal pairs with the one signal of the file, in another group, named as its stem
      // (Simulink's cmd.pos_cmd / plant.pos) - never two candidates, never a look-alike in a plain group
      const stems = [...(D_PREFIX.test(leafOf(name)) ? [] : cands.map(leafOf)), leafOf(name)];
      for (const stem of stems) {
        const hits = (byLeaf.get(file(id) + "/" + stem) ?? []).filter((x) => x !== id && !CMD_GROUP.test(groupOf(bare(x))));
        if (hits.length === 1) { measured = hits[0]; break; }
      }
    }
    if (measured) out.push({ setpoint: id, measured });
  }
  // GEN: a pair written another way (steerAngleCmdDeg, Rollwinkel_Soll_deg, motor1_cmd / motor1_out): plainNames.ts
  const files = [...new Set(ids.map(file))], used = new Set(out.flatMap((p) => [p.setpoint, p.measured]));
  const more = files.flatMap((f) => {
    const mine = ids.filter((i) => file(i) === f), cut = f.length + 1;
    return morePairs(mine.filter((i) => !was.some((h) => i.startsWith(h))).map((i) => i.slice(cut)), new Set(mine.filter((i) => used.has(i)).map((i) => i.slice(cut))))
      .map(([c, a]) => ({ setpoint: `${f}/${c}`, measured: `${f}/${a}` }));
  });
  if (!more.length) return out;
  const at = new Map(ids.map((id, k) => [id, k]));
  return [...out, ...more].sort((a, b) => at.get(a.setpoint)! - at.get(b.setpoint)!);
}

/** The setpoints among a plot's signals: those whose measured partner (same file) is in it too. */
export function setpointsIn(signals: PlotSignal[]): Set<string> {
  return new Set(setpointPairs(signals.map((s) => s.sig)).map((p) => p.setpoint));
}

/** How a line is drawn (N3: `lineStyle` by hand > the old `dash` by hand > automatic - a setpoint
 *  beside its measured value dashed and faded > MR2's style by signal in a plot of several recordings).
 *  dashed: any style but solid. */
export function lineLook(s: PlotSignal, setpoints: Set<string>): { dashed: boolean; faded: boolean; style: LineStyle } {
  if (s.lineStyle) return { dashed: s.lineStyle !== "solid", faded: false, style: s.lineStyle };
  if (s.dash === true || s.dash === false) return { dashed: s.dash, faded: false, style: s.dash ? "dash" : "solid" };
  const auto = setpoints.has(s.sig);
  if (!auto && s.autoStyle && s.autoStyle !== "solid") return { dashed: true, faded: false, style: s.autoStyle };
  return { dashed: auto, faded: auto, style: auto ? "dash" : "solid" };
}
/** The dash pattern of a style, in CSS px (scale by the device pixel ratio for a canvas). */
export const DASH: Record<LineStyle, number[]> = { solid: [], dash: [6, 4], dot: [1.5, 3], dashdot: [6, 3, 1.5, 3], longdash: [12, 4] };

/** A #rrggbb colour at this opacity (rgba); anything else as it is. */
export function fade(color: string, alpha: number): string {
  const m = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(color);
  return m ? `rgba(${parseInt(m[1], 16)}, ${parseInt(m[2], 16)}, ${parseInt(m[3], 16)}, ${alpha})` : color;
}
