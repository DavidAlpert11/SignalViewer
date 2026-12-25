/* ANC C1 / C3: the quick operations on vectors and attitudes - at the top of the right-click of the selected chips /
   rows (quickOps.ts), named with the sets' own names. One triple: its unit vector, derivative, integral (its
   magnitude is quickOps' "‖…‖"); Euler angles: their quaternion / DCM. Two triples: dot, cross, the angle between,
   the error vector and its length, A along / across B. A quaternion or a rotation matrix: Euler angles (any order),
   rotation vector, axis and angle, DCM / quaternion, its sign made continuous. Two attitude sources of any kind: their
   comparison (through the quaternion) in a new tab. Different sample times: the first set's samples (as Create
   signals). The plan (which items) has no screen: vectorItemKeys, tested in quickOps.test.ts. */
import { api, type RunInfo } from "./api";
import { translate, type TKey } from "./i18n";
import { actions, useApp, type AttDef, type MenuItem } from "./store";
import { angleUnit, createVectorGroup } from "./frames";
import { announceMade } from "./derivedOps";
import { around, known } from "./attState";
import { homeRecording, listRecordings } from "./recordings";
import { linkMade } from "./peers";
import { signalName } from "./pairs";
import { saveCondition } from "./conditions";
import { attSpec, defKey, findSets, guessScalarLast, setName, type VecSet } from "./vectorSets";

export const ORDERS = ["321", "123", "312", "231", "132", "213", "313", "121", "131", "212", "232", "323"];
const TAIT = new Set(ORDERS.slice(0, 6));

/** The component names of a result (as svcore/vectors.py out_labels). */
export function outLabels(p: Record<string, unknown>): string[] {
  const fn = String(p.fn), out = String(p.out ?? "euler"), order = String(p.out_order ?? p.order ?? "321");
  if (["dot", "angle", "diffmag", "along", "across", "attangle"].includes(fn)) return [fn];
  if (fn === "eulerrates") return ["roll_rate", "pitch_rate", "yaw_rate"];
  if (fn === "bodyrates" || fn === "attrates") return ["p", "q", "r"];
  if (fn === "course") return ["ground_speed", "course", "flight_path"];
  if (fn === "eulerdiff") return TAIT.has(order) ? ["droll", "dpitch", "dyaw"] : ["da1", "da2", "da3"];
  if (["attconv", "attcompose", "atterror"].includes(fn)) {
    if (out === "quat") return ["qw", "qx", "qy", "qz"];
    if (out === "dcm") return ["11", "12", "13", "21", "22", "23", "31", "32", "33"].map((x) => `R${x}`);
    if (out === "rotvec") return ["rx", "ry", "rz"];
    if (out === "axisangle") return ["ax", "ay", "az", "angle"];
    return TAIT.has(order) ? ["roll", "pitch", "yaw"] : ["a1", "a2", "a3"];
  }
  return ["x", "y", "z"];
}

/** The selection's sets with the session's definitions applied (C3a: an order, scalar last, the transpose). */
export function setsOf(ids: string[], runs: RunInfo[], defs: Record<string, AttDef> | undefined): VecSet[] | null {
  const nameOf = signalName(runs);
  const sets = findSets(ids, (id) => `${id.slice(0, id.indexOf("/"))}/${nameOf(id)}`);
  if (!sets) return null;
  return sets.map((s) => {
    const d = s.kind === "quat" || s.kind === "dcm" ? defs?.[defKey(s.ids, nameOf)] : undefined;
    if (!d) return s;
    const byName = new Map(s.ids.map((id) => [nameOf(id).replace(/\s*\[(?!\d+\])[^\]]*\]\s*$/, "").trim(), id]));
    const ordered = d.order.map((n) => byName.get(n));
    return { ...s, ids: ordered.every(Boolean) ? ordered as string[] : s.ids, qlast: !!d.qlast, rev: !!d.rev, unsure: false };
  });
}

const isAtt = (s: VecSet) => s.kind === "euler" || s.kind === "quat" || s.kind === "dcm";

/** Which items a selection offers (keys; no screen). */
export function vectorItemKeys(sets: VecSet[] | null): string[] {
  if (!sets?.length) return [];
  if (sets.length === 1) {
    const s = sets[0];
    if (s.kind === "vec") return ["unit", "deriv", "integ"];
    if (s.kind === "euler") return ["unit", "deriv", "integ", "toQuat", "toDcm", "toRotvec"];
    if (s.kind === "quat") return ["toEuler", "toEulerOther", "toRotvec", "toAxisAngle", "toDcm", "qCont", "qPos", "define"];
    return ["toEuler", "toEulerOther", "toQuat", "toRotvec", "define"];
  }
  if (sets.length === 2) {
    const [a, b] = sets;
    if (a.kind === "vec" && b.kind === "vec") return ["dot", "cross", "angle", "diff", "along", "across", "proj"];
    if (isAtt(a) && isAtt(b)) return a.kind === "euler" && b.kind === "euler" ? ["compare", "dot", "cross", "angle", "diff"] : ["compare"];
  }
  return [];
}

const fail = (e: unknown) => useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
const fix = (s: string) => s.replace(/\//g, "∕").replace(/\./g, "·");

/** The angle unit of a set's Euler angles ("[rad]" in the name, MAVLink's ATTITUDE: radians) - else degrees. */
function unitOf(sets: VecSet[], runs: RunInfo[]): "deg" | "rad" {
  const e = sets.find((s) => s.kind === "euler");
  if (!e) return "deg";
  return angleUnit(signalName(runs)(e.ids[0]));
}

async function makeGroup(sources: string[], params: Record<string, unknown>, group: string): Promise<string[]> {
  const ids = await createVectorGroup(sources, params, fix(group), outLabels(params));
  return ids;
}
async function makeScalar(sources: string[], params: Record<string, unknown>, name: string): Promise<string> {
  const r = await api.createDerived("vector", sources, { ...params, axis: 0 }, fix(name), "auto");
  useApp.setState({ runs: r.runs });
  return r.id;
}
async function done(ids: string[], plotId?: string) {
  const rev = useApp.getState().wsRev;
  if (ids.length) actions.addSignals(ids, plotId);
  useApp.setState({ listSelUsed: true });
  announceMade(ids);
  markGimbal(ids, rev);
  await linkMade(ids);                            // IV3: Link operations - the other files too, one message
}

/** C3d: Euler angles made near gimbal lock (the result's quality says where) - a condition "near gimbal lock" on
 *  the middle angle, shown as a lane (the existing conditions), once per group. */
function markGimbal(ids: string[], rev: number) {
  const st = useApp.getState();
  const made = st.runs.find((r) => r.format === "derived")?.signals.filter((s) => ids.includes(s.id)) ?? [];
  const locked = made.find((s) => (s.quality as { attitude?: { gimbal?: unknown[] } } | undefined)?.attitude?.gimbal?.length);
  if (!locked) return;
  const group = String(locked.params?.group ?? "");
  const mid = made.find((s) => /\.(pitch|a2)$/.test(s.name));
  if (!group || !mid) return;
  const name = translate(st.lang, "ancGimbalCond", { g: group });
  if (st.ws.conditions?.some((c) => c.name === name)) return;
  const text = mid.name.endsWith(".pitch") ? `abs({${mid.name}}) > 87` : `abs({${mid.name}}) < 3 or abs({${mid.name}}) > 177`;
  // UAT: one Undo takes back the angles and their condition (when the angles were a step of their own just now)
  saveCondition({ name, text }, { join: st.wsRev !== rev });
}

/** A quaternion / matrix whose definition the names do not give: guessed from the data, asked when still unsure. */
async function sure(s: VecSet, run: (s: VecSet) => Promise<unknown>) {
  if (!s.unsure) { await run(s); return; }
  if (s.kind === "quat") {
    try {
      const r = await api.stats(s.ids, null, null);
      const g = guessScalarLast(s.ids.map((id) => ({ mean: r.stats[id]?.mean ?? 0, min: r.stats[id]?.min ?? 0 })));
      if (g.sure) {
        const guessed = { ...s, qlast: g.last, unsure: false };
        useApp.getState().toast({ kind: "info", text: translate(useApp.getState().lang, g.last ? "ancGuessLast" : "ancGuessFirst"),
          action: { label: translate(useApp.getState().lang, "ancDefine"), run: () => useApp.setState({ attDefine: { ids: s.ids, kind: "quat" } }) } });
        await run(guessed);
        return;
      }
    } catch { /* ask below */ }
  }
  useApp.setState({ attDefine: { ids: s.ids, kind: s.kind === "dcm" ? "dcm" : "quat", then: () => {
    const again = setsOf(s.ids, useApp.getState().runs, useApp.getState().ws.attDefs)?.[0];
    if (again) run({ ...again, unsure: false }).catch(fail);
  } } });
}

/** Two of these signals are the same number of two quaternions (q1 of one file against q1 of another): the two whole quaternions. A
 *  difference number by number says nothing there: q and −q are one attitude. */
export function quatPair(ids: string[]): [VecSet, VecSet] | null {
  const sets = ids.map((id) => { const s = around(id, "quat"), k = s && known(s); return k && !k.unsure ? { k, at: k.ids.indexOf(id) } : null; });
  for (let i = 0; i < sets.length; i++) for (let j = i + 1; j < sets.length; j++) {
    const a = sets[i], b = sets[j];
    if (a && b && !a.k.ids.includes(b.k.ids[0]) && place(a) === place(b)) return [a.k, b.k];
  }
  return null;
}
/** which of w, x, y, z a member is, wherever its scalar is written */
const place = (s: { k: VecSet; at: number }) => (s.k.qlast ? (s.at + 1) % 4 : s.at);

const pairName = (runs: RunInfo[], A: VecSet, B: VecSet): [string, string] => {
  const of = (s: VecSet) => homeRecording(runs, s.ids[0]), a = setName(A, "A"), b = setName(B, "B"), recs = listRecordings(runs);
  const tag = (s: VecSet) => { const x = recs.find((r) => r.id === of(s))?.tag; return x ? `·${x}` : ""; };
  return of(A) !== of(B) ? [a + tag(A), b + tag(B)] : a === b ? [a, `${b}_2`] : [a, b];
};

/** The error angle of each pair, in one new plot. */
export async function plotErrorAngles(pairs: [VecSet, VecSet][]) {
  const made: string[] = [];
  for (const [A, B] of pairs) {
    const [a, b] = pairName(useApp.getState().runs, A, B);
    made.push(await makeScalar([...A.ids, ...B.ids], { fn: "attangle", ...attSpec(A), ...attSpec(B, "_b"), unit: "deg" }, `∠err(${a}, ${b})`));
  }
  actions.addSignalsToOneNewPlot(made, "time");
  announceMade(made);
  await linkMade(made);
}
export function quatAngleItem(ids: string[]): MenuItem[] {
  const p = quatPair(ids);
  if (!p) return [];
  const st = useApp.getState(), [a, b] = pairName(st.runs, ...p);
  return [{ cmd: "sel-quat-angle", label: translate(st.lang, "ancQuatAngle", { a, b }), title: translate(st.lang, "ancQuatAngleWhy"), run: () => { plotErrorAngles([p]).catch(fail); } }];
}

/** The quick operations on vectors / attitudes for the selection (none when its names are not sets). */
export function vectorOpItems(sel: string[], plotId?: string): MenuItem[] {
  const st = useApp.getState();
  const runs = st.runs;
  const sets = setsOf(sel, runs, st.ws?.attDefs);
  const keys = vectorItemKeys(sets);
  if (!sets || !keys.length) return [];
  const L = st.lang;
  const tr = (k: TKey, p?: Record<string, string | number>) => translate(L, k, p);
  const go = (f: () => Promise<unknown>) => () => { f().catch(fail); };
  const unit = unitOf(sets, runs);
  const out: MenuItem[] = [];
  if (sets.length === 1) {
    const s = sets[0];
    const nm = setName(s, "v");
    const conv = (o: Record<string, unknown>, suffix: string) => go(() => sure(s, async (d) => {
      const p = { fn: "attconv", ...attSpec(d), unit, ...o };
      await done(await makeGroup(d.ids, p, `${nm}_${suffix}`), plotId);
    }));
    const eulerIn = (order: string) => conv({ out: "euler", out_order: order }, `euler${order}`);
    for (const k of keys) {
      if (k === "unit" || k === "deriv" || k === "integ") {
        out.push({ cmd: `vec-${k}`, label: tr(`ancQ_${k}` as TKey, { a: nm }), run: go(async () => done(await makeGroup(s.ids, { fn: k }, `${nm}_${k}`), plotId)) });
      } else if (k === "toEuler") out.push({ cmd: "vec-toEuler", label: tr("ancQ_toEuler", { a: nm }), run: eulerIn("321") });
      else if (k === "toEulerOther") out.push({ cmd: "vec-toEulerOther", label: tr("ancQ_toEulerOther"), run: () => {}, items: ORDERS.slice(1).map((o) => ({ label: o.split("").join("-"), run: eulerIn(o) })) });
      else if (k === "toQuat") out.push({ cmd: "vec-toQuat", label: tr("ancQ_toQuat", { a: nm }), run: conv({ out: "quat" }, "quat") });
      else if (k === "toDcm") out.push({ cmd: "vec-toDcm", label: tr("ancQ_toDcm", { a: nm }), run: conv({ out: "dcm" }, "dcm") });
      else if (k === "toRotvec") out.push({ cmd: "vec-toRotvec", label: tr("ancQ_toRotvec", { a: nm }), run: conv({ out: "rotvec" }, "rotvec") });
      else if (k === "toAxisAngle") out.push({ cmd: "vec-toAxisAngle", label: tr("ancQ_toAxisAngle", { a: nm }), run: conv({ out: "axisangle" }, "axisangle") });
      else if (k === "qCont") out.push({ cmd: "vec-qCont", label: tr("ancQ_qCont"), run: conv({ out: "quat" }, "cont") });
      else if (k === "qPos") out.push({ cmd: "vec-qPos", label: tr("ancQ_qPos"), run: conv({ out: "quat", qsign: "pos" }, "pos") });
      else if (k === "define") out.push({ cmd: "vec-define", label: tr(s.kind === "dcm" ? "ancDefineDcm" : "ancDefineQuat") + "…",
        run: () => useApp.setState({ attDefine: { ids: s.ids, kind: s.kind === "dcm" ? "dcm" : "quat" } }) });
    }
    return out;
  }
  const [A, B] = sets;
  const a = setName(A, "A"), b0 = setName(B, "B");
  const b = b0 === a ? `${b0}_2` : b0;
  const src = [...A.ids, ...B.ids];
  for (const k of keys) {
    if (k === "compare") {
      out.push({ cmd: "vec-compare", label: tr("ancQ_compare", { a, b }), run: go(() => sure(A, (dA) => sure(B, (dB) => compareAttitudes(dA, dB, a, b, unit)))) });
      continue;
    }
    const sym: Record<string, string> = { dot: `${a} · ${b}`, cross: `${a} × ${b}`, angle: `∠(${a}, ${b})`, diff: `${a} − ${b}`,
      along: `${a} ∥ ${b}`, across: `${a} ⊥ ${b}`, proj: `${a} → ${b}` };
    const label = tr(`ancQ_${k}` as TKey, { a, b });
    out.push({ cmd: `vec-${k}`, label, title: tr("ancGridNote", { a }), run: go(async () => {
      if (k === "dot" || k === "angle") return done([await makeScalar(src, { fn: k }, sym[k])], plotId);
      if (k === "along") return done([await makeScalar(src, { fn: "along" }, sym.along)], plotId);
      if (k === "across") return done([await makeScalar(src, { fn: "across" }, sym.across)], plotId);
      if (k === "diff") {                                   // the error vector and its length, together
        const ids = await makeGroup(src, { fn: "diff" }, `${a}−${b}`);
        ids.push(await makeScalar(src, { fn: "diffmag" }, `|${a} − ${b}|`));
        return done(ids, plotId);
      }
      if (k === "proj") return done(await makeGroup(src, { fn: "proj" }, `${a}_along_${b}`), plotId);
      return done(await makeGroup(src, { fn: "cross" }, `${a}×${b}`), plotId);
    }) });
  }
  return out;
}

/** C3c: two attitude sources compared THROUGH the quaternion - the error angle, the error as a rotation vector, the
 *  plain differences of the Euler angles - and both as Euler angles, in a new tab. */
/** UAT2: a comparison of attitudes takes a second or more - the status bar's "Loading…" and a busy pointer meanwhile
 *  (here, after any question about the data was answered) */
async function compareAttitudes(A: VecSet, B: VecSet, a: string, b: string, unit: "deg" | "rad") {
  useApp.setState((st) => ({ busy: st.busy + 1 }));
  document.body.classList.add("sv-working");
  try { await compareAttitudesNow(A, B, a, b, unit); } finally {
    useApp.setState((st) => ({ busy: Math.max(0, st.busy - 1) }));
    document.body.classList.remove("sv-working");
  }
}
async function compareAttitudesNow(A: VecSet, B: VecSet, a: string, b: string, unit: "deg" | "rad") {
  const src = [...A.ids, ...B.ids];
  const both = { ...attSpec(A), ...attSpec(B, "_b"), unit };
  const angle = await makeScalar(src, { fn: "attangle", ...both }, `∠err(${a}, ${b})`);
  const rv = await makeGroup(src, { fn: "atterror", ...both, out: "rotvec" }, `err_${a}_${b}`);
  const diff = await makeGroup(src, { fn: "eulerdiff", ...both }, `Δeuler_${a}_${b}`);
  const euler = async (s: VecSet, nm: string) => (s.kind === "euler" ? s.ids
    : makeGroup(s.ids, { fn: "attconv", ...attSpec(s), unit, out: "euler", out_order: "321" }, `${nm}_euler321`));
  const ea = await euler(A, a), eb = await euler(B, b);
  const L = useApp.getState().lang;
  const tr = (k: TKey) => translate(L, k);
  const rev = useApp.getState().wsRev;
  actions.addTabOfPlots(`${a} ↔ ${b}`, [
    { ids: [ea[0], eb[0]], title: tr("ancCmpRoll") }, { ids: [ea[1], eb[1]], title: tr("ancCmpPitch") }, { ids: [ea[2], eb[2]], title: tr("ancCmpYaw") },
    { ids: [angle, ...rv], title: tr("ancCmpErr") }, { ids: diff, title: tr("ancCmpDiff") },
  ]);
  useApp.setState({ listSelUsed: true });
  const made = [angle, ...rv, ...diff, ...(A.kind === "euler" ? [] : ea), ...(B.kind === "euler" ? [] : eb)];
  announceMade(made);
  markGimbal(made, rev);
  await linkMade(made);
}
