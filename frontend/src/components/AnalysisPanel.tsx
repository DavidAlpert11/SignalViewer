import TrustBadge from "./TrustBadge";
import { createPairGroup, pairSides, pairSignals, signalName, type PairBy } from "../pairs";
import { useEffect, useMemo, useState } from "react";
import { api, type OperationOption, type RunInfo } from "../api";
import { fileMark, showFileTags, signalName as shownName, actions, activeTab, useApp } from "../store";
import { useT, type TKey } from "../i18n";
import { Icon } from "../icons";
import { announceMade, deleteMadeSignals, deleteAllDerived } from "../derivedOps";
import { canEditHowMade } from "../fxActions";
import { defaultCutoff } from "../filterDefaults";
import SignalPicker from "./SignalPicker";
import { FileTag } from "./FileTag";
import { copyBase, homeRecording } from "../recordings";
import AttFields, { VecFields } from "./AttFields";
import { emptyAtt, type AttState } from "../attState";
import { keep, useKept } from "../kept";
import FormulaInput from "./FormulaInput";
import MultiSignalPicker from "./MultiSignalPicker";
import { resolveFormula } from "../formulaRefs";
import { card, cardsOf, hasRule, inWords, recipeOf, signOf, stepOf } from "../operations";
import OperationFields from "./OperationFields";
import { clearAllEdits, editInPlace } from "../transforms";
import { AXES, createFrameGroup, createSmoothGroup, frameGroupName, smoothGroupName, smoothLabels, suggestFrames, type Frame, type FrameSuggestion, type Qty } from "../frames";
import { groupDerived, memberLabel } from "../signalGroups";
import { rangeKey, type PreviewLine } from "../store";
import { PREVIEW_DASH } from "./chartUtil";
import PyOpsSection, { type PyChoice } from "./PyOpsSection";
import InsSection from "./InsSection";
import VectorSection from "./VectorSection";
import ErrorSegments from "./ErrorSegments";
import { findDerived, homeRun, linkNewDerived } from "../peers";
import { canonX, displayX, sharedSignalOptions } from "../xRefs";
import ExprInput from "./ExprInput";
import { conventionLine } from "../conventions";
import { signalUnit } from "../units";
import { parenProblem, VAR_E, VAR_PI, VAR_T, VAR_X } from "../formulaHelp";

// "Expression in x": the user's own f(x) on one signal or on each of several (x = that signal)
const X_VARS = [VAR_X, VAR_T, VAR_PI, VAR_E];

type Kind = "one" | "two" | "many" | "fx" | "frame" | "vector" | "ins" | "py";   // vector: ANC (VectorSection)   // ins: IMU navigation (svcore/ins.py)   // py: the user's own Python operations (T31)
const KIND_LABEL = { one: "kindOne", two: "kindTwo", many: "kindMany", fx: "formula", frame: "kindFrame", vector: "ancKindVector", ins: "kindIns", py: "kindOne" } as const;
const KIND_DESC = { one: "kindOneDesc", two: "kindTwoDesc", many: "kindManyDesc", fx: "kindFxDesc", frame: "kindFrameDesc", vector: "ancKindVectorDesc", ins: "kindInsDesc", py: "kindPyDesc" } as const;
// US-1: the hint folded into the option - "One signal (derivative, filter…)": the list is "Made from", and "One signal"
// alone read as the result
const KIND_EX = { one: "kindOneEx", two: "kindTwoEx", many: "kindManyEx", fx: "kindFxEx", py: "kindPyEx" } as const;
/** The first operation of a kind: what Create starts from. */
const firstOf = (k: "one" | "two" | "many") => cardsOf(k)[0]?.id ?? "";
// Frame conversion (svcore/analysis.py "frame"): one derived signal per output axis, the three
// made as one nested group (frames.ts). A vector (velocity...) only rotates; a position also moves
// its origin, so the frames differ.
const FRAME_KEYS: Record<Frame, TKey> = { ned: "frameNed", enu: "frameEnu", body: "frameBody", ecef: "frameEcef", lla: "frameLla" };
const FRAMES_OF: Record<Qty, Frame[]> = { vector: ["ned", "enu", "body", "ecef"], position: ["lla", "ecef", "ned", "enu"] };
const LLA_KEYS: TKey[] = ["objRole_lat", "objRole_lon", "objRole_alt"];
const FRAME_SHORT: Record<Frame, string> = { ned: "NED", enu: "ENU", body: "Body", ecef: "ECEF", lla: "LLA" };

export default function AnalysisPanel() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const runs = useApp((s) => s.runs);
  const ws = useApp((s) => s.ws);
  const selected = useApp((s) => s.selected);
  const tab = activeTab(ws);
  const plot = tab.plots[tab.active];
  const plotSigs = plot?.signals.map((s) => s.sig) ?? [];

  const tagged = showFileTags(runs);         // T46: which file a signal is from, at a glance
  const options = useMemo(() => runs.flatMap((r) => r.signals.map((s) => ({
    id: s.id, label: r.format === "derived" ? `ƒ ${shownName(runs, s.id, false)}` : s.name, group: r.format === "derived" ? undefined : r.name,
    ...(tagged ? { tag: fileMark(runs, s.id)?.tag, color: fileMark(runs, s.id)?.color } : {}),
  }))), [runs, tagged]);

  const [kind, setKind] = useKept<Kind>("cr.kind", "one");
  const [py, setPy] = useState<PyChoice | null>(null);
  const [op, setOp] = useKept("cr.op", firstOf("one"));
  const [a, setA] = useKept("cr.a", "", true);
  const [b, setB] = useKept("cr.b", "", true);
  const [many, setManyRaw] = useKept<string[]>("cr.many", []);
  // after an operation ran on the chosen signals, the next pick starts a new choice
  const [manyUsed, setManyUsed] = useState(false);
  const setMany = (ids: string[]) => { setManyRaw(ids); setManyUsed(false); };
  const [xexpr, setXexpr] = useKept("cr.x", "x * 8");
  const [batch, setBatch] = useKept("cr.batch", false);
  // TR19: Two signals - one pair, or pairs: A_i with B_i for every i
  const [paired, setPaired] = useKept("cr.paired", false);
  const [sideA, setSideA] = useKept<string[]>("cr.sideA", []);
  const [sideB, setSideB] = useKept<string[]>("cr.sideB", []);
  const [pairBy, setPairBy] = useState<PairBy>("names");
  // the options typed, by their names in the cards (one window for every operation with a window); none yet: what the card says -
  // its default, or the signal's own (26.A3: a window of about 10 of its samples; a cut-off of 10 Hz, or a tenth of the rate
  // when that is not below half of it)
  const [typed, setTyped] = useState<Record<string, unknown>>({});
  // a derivative / integral of the signal's real updates (owner, 2026-11-03): every sample, its own
  // slower rate, or the samples where another signal (a 0/1 "updated" flag) is 1
  const [upd, setUpd] = useState<"every" | "hz" | "flag">("every");
  const [updHz, setUpdHz] = useState(10);
  const [updFlag, setUpdFlag] = useState("");
  const multi = useApp((s) => s.multi);
  const multiSigs = Array.from(new Set(multi.map((m) => m.sig)));
  const [alignment, setAlignment] = useState("linear");
  // C3b: a missing input - the sample stays missing (default), or the inputs that have a value are used
  const [nanPolicy, setNanPolicy] = useState<"propagate" | "skip" | "bridge">("propagate");
  const [name, setName] = useKept("cr.name", "");
  const [resUnit, setResUnit] = useKept("cr.unit", "");             // M3: empty = followed from the sources
  const sentUnit = resUnit.trim() || "auto";
  const [fx, setFx] = useKept("cr.fx", "");
  const [output, setOutput] = useState<"new" | "edit">("new");
  const [addToPlot, setAddToPlot] = useState(true);
  const [frameAdd, setFrameAdd] = useState<"active" | "each" | "none">("active");   // where the three new signals go
  const [busy, setBusy] = useState(false);
  const [frSrc, setFrSrc] = useKept<Frame>("cr.src", "body");
  const [frDst, setFrDst] = useKept<Frame>("cr.dst", "ned");
  const [unit, setUnit] = useKept<"deg" | "rad">("cr.angle", "deg");
  const [vec, setVec] = useKept<string[]>("cr.vec", ["", "", ""], true);
  const [attS, setAttS] = useKept<AttState>("cr.att", emptyAtt(), true);
  const att = attS.form === "quat" ? "quat" : "euler";
  // (the conversion takes w, x, y, z: a scalar written last is put first here)
  const attSigs = attS.form === "quat" && attS.qlast ? [attS.sigs[3], ...attS.sigs.slice(0, 3)] : attS.sigs;
  const [qty, setQty] = useKept<Qty>("cr.qty", "vector");
  const [geoSigs, setGeoSigs] = useKept<string[]>("cr.geo", ["", ""], true);
  const [refMode, setRefMode] = useKept<"first" | "manual" | "signals">("cr.ref", "first");
  const [refSigs, setRefSigs] = useKept<string[]>("cr.refs", ["", "", ""], true);
  const [refLla, setRefLla] = useKept<string[]>("cr.lla", ["", "", ""]);
  const [pvWhere, setPvWhere] = useState<"plot" | "separate">("plot");      // several outputs: in one plot or a plot each
  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>({});
  const ends = [frSrc, frDst];
  const needsAtt = qty === "vector" && ends.includes("body");
  const needsGeo = qty === "vector" && ends.includes("ecef");
  const needsRef = qty === "position" && ends.some((f) => f === "ned" || f === "enu") && ends.some((f) => f === "lla" || f === "ecef");
  const refFromData = frSrc === "lla" || frSrc === "ecef";       // "first sample" only has a place to start from then
  const refEff = refMode === "first" && !refFromData ? "manual" : refMode;
  const refManual = needsRef && refEff === "manual";
  const refFromSigs = needsRef && refEff === "signals";       // the origin: another position's first valid sample (T17c)
  const refOk = !refManual || refLla.every((x) => x.trim() !== "" && Number.isFinite(Number(x)));
  const frameSources = [...vec, ...(needsAtt ? attSigs.slice(0, att === "quat" ? 4 : 3) : []), ...(needsGeo ? geoSigs : []),
    ...(refFromSigs ? refSigs : [])];
  const pickQty = (q: Qty) => { setQty(q); setFrSrc(q === "vector" ? "body" : "lla"); setFrDst("ned"); };
  const setAt = (arr: string[], set: (v: string[]) => void, i: number) => (v: string) => set(arr.map((x, k) => (k === i ? v : x)));
  const pickSrc = (f: Frame) => { setFrSrc(f); if (f === frDst) setFrDst(f === "ned" ? "enu" : "ned"); };
  // T30: conversions the names suggest (the active plot's file, else the first one), filled in on a click
  const frameRun = useApp((s) => {
    const rid = plotSigs[0]?.split("/")[0];
    return s.runs.find((r) => r.id === rid && r.format !== "derived") ?? s.runs.find((r) => r.format !== "derived");
  });
  const frameSugs = useMemo(() => suggestFrames(frameRun), [frameRun]);
  const applySug = (g: FrameSuggestion) => {
    setQty(g.qty); setFrSrc(g.src); setFrDst(g.dst); setVec(g.vec); setRefMode("first");
    if (g.att) { setAttS({ ...emptyAtt(g.att.kind), sigs: [...g.att.sigs, ...Array(9).fill("")].slice(0, 9), rev: !!g.att.rev }); setUnit(g.att.unit); }
  };
  const sugOn = (g: FrameSuggestion) => g.qty === qty && g.src === frSrc && g.dst === frDst && g.vec.every((x, i) => vec[i] === x);

  // sensible defaults: the selected signal, else the active plot's signals
  useEffect(() => {
    const first = selected?.sig ?? plotSigs[0] ?? options[0]?.id ?? "";
    if (!a || !options.some((o) => o.id === a)) setA(first);
    if (!b || !options.some((o) => o.id === b)) setB(plotSigs[1] ?? options.find((o) => o.id !== first)?.id ?? "");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selected?.sig, plotSigs.join("|"), options.length]);
  // start from the legend selection, else the active plot; the user can then pick any signal by typing
  // Nothing is chosen behind the user's back (that once added the plotted signal to a
  // "select all" of search results). Signals arrive only when the user hands them over.
  const seed = useApp((s) => s.analysisSeed);
  useEffect(() => {
    if (!seed?.length) return;
    setKind("one"); setBatch(true); setMany(seed);
    useApp.setState({ analysisSeed: null });
    // (the setters of kept.ts never change)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [seed]);
  // DS2: a formula function found in Ctrl+K - the formula, written in
  const formulaSeed = useApp((s) => s.analysisFormula);
  useEffect(() => {
    if (!formulaSeed) return;
    setKind("fx"); setFx(formulaSeed);
    useApp.setState({ analysisFormula: null });
    // (the setters of kept.ts never change)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [formulaSeed]);
  const vectorSeed = useApp((s) => s.analysisVector);
  const [vecKey, setVecKey] = useState(0);
  useEffect(() => {
    if (!vectorSeed) return;
    keep("vec.fn", vectorSeed); setVecKey((n) => n + 1); setKind("vector"); setOp("vector");
    useApp.setState({ analysisVector: null });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [vectorSeed]);
  // MT6: a selection's pairs, for an operation other than − / + (the menu's *Other operation on the pairs…*)
  const pairSeed = useApp((s) => s.analysisPairSeed);
  useEffect(() => {
    if (!pairSeed) return;
    setKind("two"); setOp(firstOf("two")); setPaired(true); setSideA(pairSeed.A); setSideB(pairSeed.B); setPairBy(pairSeed.by);
    useApp.setState({ analysisPairSeed: null });
    // (the setters of kept.ts never change)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pairSeed]);
  // MR9: "Edit how it is made…" (fxActions.ts) - this panel filled in with a made signal's operation; saving makes it
  // again under its own name, so every plot and every signal made from it keep it
  const editReq = useApp((s) => s.analysisEdit);
  const [editing, setEditing] = useState<{ id: string; name: string; item: { name: string; op: string; sources: string[]; params?: Record<string, unknown> } } | null>(null);
  useEffect(() => {
    if (!editReq) return;
    useApp.setState({ analysisEdit: null });
    const s = useApp.getState().runs.find((r) => r.format === "derived")?.signals.find((x) => x.id === editReq);
    if (!s || !canEditHowMade(s)) return;
    const p = s.params ?? {}, src = s.sources!, o = s.op!;
    const c = card(o);
    if (o === "expr") { setKind("fx"); setOp("expr"); setFx(typeof p.text === "string" ? p.text : String(p.expr ?? "")); }
    else if (c?.takes === "one") {
      setKind("one"); setOp(o); setBatch(false); setOutput("new"); setA(src[0]);
      setTyped(Object.fromEntries(c.options.filter((x) => typeof p[x.key] === "number").map((x) => [x.key, p[x.key]])));
      const u = p.update as { hz?: number; flag?: boolean } | undefined;
      if (u?.hz) { setUpd("hz"); setUpdHz(u.hz); } else if (u?.flag && src[1]) { setUpd("flag"); setUpdFlag(src[1]); } else setUpd("every");
    } else if (c?.takes === "two") { setKind("two"); setPaired(false); setOp(o); setA(src[0]); setB(src[1]); }
    else { setKind("many"); setOp(o); setMany(src); }
    if (typeof p.alignment === "string") setAlignment(p.alignment);
    setNanPolicy(typeof p.nan === "string" && p.nan !== "propagate" && p.nan !== "legacy" ? "skip" : "propagate");
    setEditing({ id: s.id, name: s.name, item: { name: s.name, op: o, sources: src, params: s.params } });
    // (the setters of kept.ts never change)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [editReq]);
  const editable = !!editing && (kind === "fx" || kind === "one" || kind === "two" || kind === "many") && !card(op)?.components;
  /** the made signal made again with what the fields say (one Undo: the message's, which puts the old one back) */
  const saveEdit = async () => {
    if (!editing || !editable) return;
    let call: [string, Record<string, unknown>, string[]];
    if (kind === "fx") {
      if (!fxRes || fxRes.error) return;
      call = ["expr", { expr: fxRes.expr, text: fx.trim(), alignment, ...(fxRes.pinned ? { pinned: fxRes.pinned } : {}), ...(nanSent !== "propagate" ? { nan: nanSent } : {}) }, fxRes.sources];
    } else call = await derivedCall(kind === "one" ? [a] : kind === "two" ? [a, b] : many);
    const [cOp, cParams, cSources] = call;
    if (!cSources.length || cSources.some((x) => !x)) return;
    const group = editing.item.params?.group;          // a member of a group stays in it
    const old = editing.item;
    setBusy(true);
    try {
      const r = await api.restoreDerived([{ name: editing.name, op: cOp, sources: cSources, params: { ...cParams, ...(group ? { group } : {}) } }]);
      if (r.failed.length) { useApp.getState().toast({ kind: "error", text: r.failed[0].message }); return; }
      const bump = (rr: RunInfo[]) => useApp.setState({ runs: rr, dataVersion: useApp.getState().dataVersion + 1 });
      bump(r.runs);
      warnEmpty(editing.id, r.runs);
      setEditing(null);
      useApp.getState().toast({ kind: "info", text: t("mrfRemade", { name: old.name }),
        action: { label: t("undo"), run: async () => bump((await api.restoreDerived([old])).runs) } });
    } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
    finally { setBusy(false); }
  };
  const listSel = useApp((s) => s.listSel);
  const quick = [
    { label: t("fromActivePlot"), ids: plotSigs },
    { label: t("fromLegendSelection"), ids: multiSigs },
    { label: t("fromListSelection"), ids: listSel },
  ];

  const switchKind = (k: Kind) => {
    setKind(k); setOp(k === "one" || k === "two" || k === "many" ? firstOf(k) : k === "frame" ? "frame" : k === "ins" ? "ins" : k === "vector" ? "vector" : k === "py" ? "py" : "expr");
    if (k === "frame" && vec.every((x) => !x)) {
      if (frameSugs.length) applySug(frameSugs[0]);       // what the names suggest (T30); the user confirms
      else {                                               // else the active plot's signals, in order, as a start
        setVec([0, 1, 2].map((i) => plotSigs[i] ?? ""));
      }
    }
  };
  const tr = (k: string, v?: Record<string, string | number>) => t(k as never, v);
  /** The conversion's parameters without the output axis (one derived signal per axis). */
  const frameParams = (): Record<string, unknown> => {
    const p: Record<string, unknown> = { qty, src: frSrc, dst: frDst, att, unit, alignment, ...(needsAtt && attS.rev ? { rev: true } : {}) };
    if (needsRef) Object.assign(p, refManual
      ? { ref: "manual", ref_lat: Number(refLla[0]), ref_lon: Number(refLla[1]), ref_alt: Number(refLla[2]) }
      : { ref: refFromSigs ? "signals" : "first" });
    return p;
  };
  const fxRes = kind === "fx" && fx.trim() ? resolveFormula(fx, runs, tr) : null;
  const fields = kind === "one" || kind === "two" || kind === "many" ? card(op)?.options ?? [] : [];
  const isX = fields.some((o) => o.kind === "expression");
  // Q89: other names in the expression are signals of each chosen signal's own file ("sin(x) + Speed")
  const xHomes = isX ? Array.from(new Set((batch ? many : [a]).filter(Boolean).map((id) => homeRun(runs, id)))) : [];
  const xCanon = (() => {
    if (!isX || !xexpr.trim()) return null;
    const c = canonX(xexpr.trim(), xHomes.filter((h): h is string => !!h), runs, t as never);
    // a signal made from several files has no file of its own to read other signals from
    const own = c.names.filter((n) => !n.startsWith("@"));          // {file:Name} needs no file of x's own
    return own.length && xHomes.some((h) => !h) ? { ...c, error: t("fxXNoFile", { name: own[0] }) } : c;
  })();
  const rateOf = (id: string) => runs.flatMap((r) => r.signals).find((s) => s.id === id)?.rate ?? 0;
  const autoSec = (() => { const hz = rateOf(batch ? many[0] ?? "" : a); return hz > 0 ? Number((10 / hz).toPrecision(2)) : 0.1; })();
  /** an option as it stands; the angle's unit is one with the frames' */
  const value = (o: OperationOption): unknown => o.key === "angle_unit" ? unit : typed[o.key] ?? (o.auto === "window" ? autoSec : o.auto === "cutoff" ? defaultCutoff(rateOf(batch ? many[0] ?? "" : a)) : o.default);
  const setOption = (key: string, v: unknown) => (key === "angle_unit" ? setUnit(v as "deg" | "rad") : setTyped((was) => ({ ...was, [key]: v })));
  const updOp = fields.some((o) => o.kind === "update");
  const [updOpen, setUpdOpen] = useState(false);
  const update = !updOp || upd === "every" ? undefined : upd === "hz" ? { hz: updHz } : { flag: true };
  // C3b: the operations with a missing-data choice (one of updates has its own samples: none)
  const nanOp = kind === "fx" || ((kind === "many" || (kind === "one" && output === "new" && !update)) && hasRule(op, "nan"));
  const nanRuns = hasRule(op, "running");                // a missing value reaches all after it: its choice is to bridge it
  // REV B1: a formula bridges an input's gap (a straight line) - "skip" does not apply to it
  const nanFx = kind === "fx";
  const nanSent = nanFx && nanPolicy === "skip" ? "bridge" : nanPolicy;
  /** the operation's own options, as they stand */
  const own = () => Object.fromEntries(fields.filter((o) => o.kind !== "update" && o.kind !== "expression").map((o) => [o.key, value(o)]));
  // what is sent, and kept in the recipe: the whole form as up to 1.64, whatever the operation reads - the same signal made
  // before and after is the same to Link operations (investigation.ts leaves out what is not read) - and its own options
  const inForm = (key: string) => { const o = cardsOf("one").flatMap((c) => c.options).find((x) => x.key === key); return o && value(o); };
  const params = { seconds: inForm("seconds"), cutoff: inForm("cutoff"), alignment, gain: inForm("gain"), bias: inForm("bias"), expr: xCanon?.text ?? xexpr, ...(update ? { update } : {}),
    ...(nanOp ? { nan: nanSent } : {}), shift: inForm("shift"), f1: inForm("f1"), f2: inForm("f2"), rad: unit === "rad",
    ...own() };
  const xProblem = !isX ? null : !xexpr.trim() ? "" : (() => {
    const p = parenProblem(xexpr);
    if (p) return t(p);
    return xCanon?.error ?? null;
  })();
  // a result for each source, as a group (a vector's components smoothed: frames.ts)
  const parts = kind === "many" ? card(op)?.components ?? null : null;
  const smoothSec = Number(own().window), smoothKind = own().kind === "lla" ? "lla" as const : "vector" as const;
  const vecSmoothOk = !!parts && many.length >= parts[0] && many.length <= parts[1] && smoothSec > 0;
  const sigName = (id: string) => runs.flatMap((r) => r.signals).find((s) => s.id === id)?.name ?? id;
  /** the operation, its parameters and its sources, for a new signal made from `sources` */
  const derivedCall = async (sources: string[]): Promise<[string, Record<string, unknown>, string[]]> => {
    if (!isX || !xCanon) return recipeOf(op, params, update?.flag ? [...sources, updFlag] : sources);
    // x -> v0, {Name} -> v1.. : the named signals of x's own file are sources too
    const home = homeRun(runs, sources[0]);
    const names = xCanon.names;
    const expr = xCanon.text.replace(/\{([^{}]+)\}/g, (_w, n: string) => `v${names.indexOf(n) + 1}`).replace(/\bx\b/g, "v0");
    // {Name}: x's own file; {@<id>:Name} (Q90): that file
    const srcOf = (n: string) => (n.startsWith("@") && n.includes(":") ? `${n.slice(1, n.indexOf(":"))}/${n.slice(n.indexOf(":") + 1)}` : `${home}/${n}`);
    // Q91: {file:Name} sources stay that file's when the signal is made for another file
    const pinned = names.flatMap((n, i) => (n.startsWith("@") ? [i + 1] : []));
    return ["expr", { expr, text: displayX(xCanon.text, runs).replace(/\bx\b/g, `{${sigName(sources[0])}}`), alignment, ...(pinned.length ? { pinned } : {}) },
      [sources[0], ...names.map(srcOf)]];
  };
  const markUsed = () => {
    if ((kind === "one" && batch) || kind === "many" || (kind === "py" && (py?.op.inputs ?? 0) > 2)) {
      setManyUsed(true);
      useApp.setState({ listSelUsed: true });
    }
  };
  // T31: a Python operation's sources follow how many inputs it takes
  const pySources = !py ? [] : py.op.inputs === 1 ? [a] : py.op.inputs === 2 ? [a, b] : many;
  const pyParams = py ? { op: py.op.id, args: py.args } : {};
  const batchSigs = many;

  const pairing = kind === "two" && paired ? pairSignals(sideA, sideB, pairBy, signalName(runs)) : null;
  /** a made signal whose every sample is missing (x / 0): said at once, not left as an empty plot */
  const warnEmpty = (id: string, rr: RunInfo[]) => {
    const s = rr.flatMap((r) => r.signals).find((x) => x.id === id);
    if (s && s.finite === 0) useApp.getState().toast({ kind: "error", text: t("derivedAllMissing") });
  };
  const create = async () => {
    if (editing) { await saveEdit(); return; }
    if (pairing) {
      if (!pairing.pairs.length) return;
      setBusy(true);
      try {
        const sides = pairSides(pairing.pairs, runs);        // MT6: a file / prefix each, else the names' patterns (v* − v*1)
        await createPairGroup(op, pairing.pairs, sides.label, { alignment, ...own() }, name, addToPlot, sides.members);
        setName(""); setResUnit("");
      } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
      finally { setBusy(false); }
      return;
    }
    if (kind === "one" && output === "edit") {
      const ids = batch ? many : [a];
      if (!ids.length) return;
      setBusy(true);
      try {
        const step = await stepOf(op, { ...params, hz: update?.hz, unit: signalUnit(runs, a) });
        if (step) { await editInPlace(ids, step); markUsed(); }
      }
      catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
      finally { setBusy(false); }
      return;
    }
    if (kind === "frame") {
      if (frameSources.some((x) => !x)) return;
      setBusy(true);
      try {
        const ids = await createFrameGroup(frameSources, frameParams(), name.trim() || frameGroupName(frSrc, frDst, qty));
        if (frameAdd === "active") actions.addSignals(ids);              // one undo step for the three
        else if (frameAdd === "each") actions.addSignalsToNewPlots(ids);
        setName(""); setResUnit("");
      } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
      finally { setBusy(false); }
      return;
    }
    if (parts) {
      if (!vecSmoothOk) return;
      setBusy(true);
      try {
        const ids = await createSmoothGroup(many, smoothSec, smoothKind, name.trim() || undefined, alignment);
        if (addToPlot) actions.addSignals(ids);
        setName(""); setResUnit(""); markUsed();
      } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
      finally { setBusy(false); }
      return;
    }
    if (kind === "fx") {
      if (!fxRes || fxRes.error) return;
      setBusy(true);
      try {
        const r = await api.createDerived("expr", fxRes.sources, { expr: fxRes.expr, text: fx.trim(), alignment, ...(fxRes.pinned ? { pinned: fxRes.pinned } : {}), ...(nanSent !== "propagate" ? { nan: nanSent } : {}) }, name, sentUnit);
        useApp.setState({ runs: r.runs });
        warnEmpty(r.id, r.runs);
        if (addToPlot) actions.addSignal(r.id);
        await linkNewDerived(r.id);                               // Link operations: the other files too
        announceMade([r.id]);
        setName(""); setResUnit("");
      } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
      finally { setBusy(false); }
      return;
    }
    const jobs: string[][] = kind === "py" ? [pySources] : kind === "one" ? (batch ? batchSigs.map((s) => [s]) : [[a]]) : kind === "two" ? [[a, b]] : [many];
    if (!jobs.length || jobs.some((j) => j.some((s) => !s))) return;
    setBusy(true);
    try {
      const madeIds: string[] = [];
      for (const sources of jobs) {
        const [jOp, jParams, jSources] = kind === "py" ? ["py", pyParams, sources] : await derivedCall(sources);
        // Link operations: Speed of run_a and of run_b both chosen - the second was made with the first
        if (useApp.getState().linkEdits && findDerived(useApp.getState().runs, jOp, jParams, jSources)) continue;
        const r = await api.createDerived(jOp, jSources, jParams, jobs.length === 1 ? name : undefined, jobs.length === 1 ? sentUnit : undefined);
        useApp.setState({ runs: r.runs });
        warnEmpty(r.id, r.runs);
        if (addToPlot) actions.addSignal(r.id);
        await linkNewDerived(r.id, false);
        madeIds.push(r.id);
      }
      announceMade(madeIds);
      setName(""); setResUnit("");
      markUsed();
    } catch (e) {
      useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
    } finally { setBusy(false); }
  };

  const previewNow = useApp((s) => s.preview);
  const previewOn = !!previewNow;
  const clearPreviews = () => useApp.setState({ preview: null });
  // a preview is drawn in a time plot: the active one, else the tab's first; with none (a map, XY
  // or XYZ plot active), in plots of its own under the grid
  const timePlot = plot && (plot.mode ?? "time") === "time" ? plot : tab.plots.find((p) => (p.mode ?? "time") === "time");
  const showLines = (lines: PreviewLine[], separate: boolean) => useApp.setState({ preview:
    !separate && timePlot ? { plotId: timePlot.id, lines } : { plotId: "", lines, separate: true } });
  const showPreview = async () => {
    const st = useApp.getState();
    const r = timePlot ? st.ranges[rangeKey(tab, timePlot)] ?? timePlot.xlim ?? null : null;
    if (kind === "frame") {
      // the three axes, computed but not kept: dashed in one plot, or a plot each
      if (frameSources.some((x) => !x)) return;
      const base = name.trim() || frameGroupName(frSrc, frDst, qty);
      try {
        const p = frameParams();
        const lines = await Promise.all(AXES[frDst].map(async (lbl, axis) => {
          const d = await api.previewDerived("frame", frameSources, { ...p, axis }, r?.[0] ?? null, r?.[1] ?? null);
          return { label: `${base}.${lbl}`, x: d.x, y: d.y };
        }));
        showLines(lines, pvWhere === "separate");
      } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
      return;
    }
    if (parts) {
      if (!vecSmoothOk) return;
      const base = name.trim() || smoothGroupName(smoothSec);
      try {
        const lbls = smoothLabels(many, smoothKind);
        const lines = await Promise.all(lbls.map(async (lbl, axis) => {
          const d = await api.previewDerived(op, many, { window: smoothSec, kind: smoothKind, alignment, axis }, r?.[0] ?? null, r?.[1] ?? null);
          return { label: `${base}.${lbl}`, x: d.x, y: d.y };
        }));
        showLines(lines, pvWhere === "separate");
      } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
      return;
    }
    if (kind === "fx" && (!fxRes || fxRes.error)) return;
    const sources0 = kind === "fx" ? fxRes!.sources : kind === "py" ? pySources : kind === "one" ? [a] : kind === "two" ? [a, b] : many;
    const [pOp, pParams, sources] = kind === "fx" ? ["expr", { expr: fxRes!.expr, text: fx, alignment, ...(nanSent !== "propagate" ? { nan: nanSent } : {}) }, sources0] as const
      : kind === "py" ? ["py", pyParams, sources0] as const : await derivedCall(sources0);
    if (kind === "py" && !py) return;
    if (sources.some((x) => !x)) return;
    try {
      const d = await api.previewDerived(pOp, sources, pParams, r?.[0] ?? null, r?.[1] ?? null);
      if (!d.y.some(Number.isFinite)) useApp.getState().toast({ kind: "error", text: t("derivedAllMissing") });
      showLines([{ label: pOp, x: d.x, y: d.y }], false);
    } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
  };
  const derivedRun = runs.find((r) => r.format === "derived");
  const editedCount = runs.reduce((n, r) => n + r.signals.filter((x) => x.transform).length, 0);
  // the same delete as the signal list's: what was made from them too (asked first), one Undo
  const remove = (items: { id: string; name: string }[]) => { deleteMadeSignals(items.map((s) => s.id)); };

  const sigSelect = (value: string, set: (v: string) => void, label: string) => (
    <div className="afield"><span>{label}</span>
      <SignalPicker value={value} options={options} onChange={set} ariaLabel={label} placeholder={t("signal")} />
    </div>
  );

  const canCreate = parts ? vecSmoothOk
    : kind === "frame" ? frSrc !== frDst && frameSources.every((x) => !!x) && refOk
    : kind === "py" ? !!py && pySources.length >= py.op.inputs && pySources.every((x) => !!x)
    : kind === "fx" ? !!fxRes && !fxRes.error
    : kind === "one" ? (batch ? batchSigs.length > 0 : !!a) && (!isX || xProblem === null)
      && !(updOp && upd === "flag" && (!updFlag || output === "edit")) && !(updOp && upd === "hz" && !(updHz > 0))
    : kind === "two" ? (pairing ? pairing.pairs.length > 0 : !!a && !!b) : many.length >= 2;

  const optionFields = <>
    <OperationFields options={fields} value={value} set={setOption} />
    {card(op)?.hint && <p className="hint anc-op-hint">{inWords(card(op)!.hint!)}</p>}
  </>;
  return (
    <aside className="side" aria-label={t("analysis")}>
      <div className="side-head"><h2>{t("analysis")}</h2></div>
      {!options.length ? <p className="empty-note">{t("noFilesHint")}</p> : (
        <div className="tree analysis">
          {/* CC6 (owner, 2026-11-26: not overloaded): what to make - one list with a line each (was six tabs) - then its fields */}
          <label className="afield kind-field"><span>{t("createWhat")}</span>
            <select className="kind-select" value={kind} onChange={(e) => switchKind(e.target.value as Kind)} title={t(KIND_DESC[kind])}>
              {(["one", "two", "many", "fx", "py"] as Kind[]).map((k) => (
                <option key={k} value={k} title={t(KIND_DESC[k])}>{k === "py" ? "Python" : t(KIND_LABEL[k])} ({t(KIND_EX[k as keyof typeof KIND_EX])})</option>))}
              {/* the three navigation kinds as one group at the end: a pump's file reads five plain rows first */}
              <optgroup label={t("kindNavGroup")}>
                {(["frame", "vector", "ins"] as Kind[]).map((k) => <option key={k} value={k} title={t(KIND_DESC[k])}>{t(KIND_LABEL[k])}</option>)}
              </optgroup>
            </select></label>
          {/* RW-1.5: a navigation kind's line under the list (inside the select it was cut at the panel's width); US-1: the
              five plain kinds say theirs in the option itself, short enough to fit */}
          {!(kind in KIND_EX) && <p className="hint kind-desc">{t(KIND_DESC[kind])}</p>}

          {editing && <p className="hint mrf-editing">{t("mrfEditing", { name: editing.name })}{" "}
            <button className="linklike" onClick={() => setEditing(null)}>{t("cancel")}</button></p>}
          {kind === "ins" && <InsSection />}
          {kind === "vector" && <VectorSection key={vecKey} />}
          {kind === "fx" && <FormulaInput value={fx} onChange={setFx} runs={runs} error={fxRes?.error} />}
          {kind === "py" && <>
            <PyOpsSection choice={py} onChange={setPy} />
            {py && py.op.inputs === 1 && sigSelect(a, setA, t("signal"))}
            {py && py.op.inputs === 2 && <>{sigSelect(a, setA, t("anFirst"))}{sigSelect(b, setB, t("anSecond"))}</>}
            {py && py.op.inputs > 2 && <MultiSignalPicker options={options} value={many} onChange={setMany} quick={quick} stale={manyUsed} />}
          </>}
          {kind !== "fx" && kind !== "frame" && kind !== "ins" && kind !== "vector" && kind !== "py" && <label className="afield"><span>{t("operation")}</span>
            <select value={op} onChange={(e) => setOp(e.target.value)}>
              {cardsOf(kind).filter((c) => c.in_place || kind !== "one" || output === "new").map((c) => <option key={c.id} value={c.id}>{inWords(c.label)}</option>)}
            </select>
          </label>}

          {kind === "one" && <>
            {!editing && <><div className="afield"><span>{t("resultLabel")}</span>
              <div className="seg wide small" role="group">
                <button className={output === "new" ? "on" : ""} onClick={() => setOutput("new")} title={t("resultNewHint")}>{t("resultNew")}</button>
                <button className={output === "edit" ? "on" : ""} onClick={() => { setOutput("edit"); if (!card(op)?.in_place) setOp(firstOf("one")); }} title={t("resultEditHint")}>{t("resultEdit")}</button>
              </div>
            </div>
            <div className="seg wide small" role="group">
              <button className={!batch ? "on" : ""} onClick={() => setBatch(false)}>{t("applyToThis")}</button>
              <button className={batch ? "on" : ""} onClick={() => setBatch(true)}>{t("eachOfSeveral")}</button>
            </div></>}
            {!batch && sigSelect(a, setA, t("signal"))}
            {batch && <MultiSignalPicker options={options} value={many} onChange={setMany} quick={quick} stale={manyUsed} />}
            {isX && <div className="afield"><span>{t("tfExpr")}</span>
              <ExprInput value={xexpr} onChange={setXexpr} vars={X_VARS} placeholder="x * 8" ariaLabel={t("tfExpr")} invalid={!!xProblem}
                signals={sharedSignalOptions(xHomes.filter((h): h is string => !!h), runs)}
                onSubmit={() => { if (canCreate && !busy) void create(); }} />
              {xProblem ? <p className="hint err fx-err">{xProblem}</p>
                : <p className="hint fx-help">{batch && many.length > 1 ? t("tfExprHintMany", { n: many.length }) : t("tfExprHint")}</p>}</div>}
            {optionFields}
            {/* RW-1.5: folded - most signals update on every sample; open while another choice is set */}
            {updOp && <details className="upd-more" open={updOpen || upd !== "every"} onToggle={(e) => setUpdOpen((e.target as HTMLDetailsElement).open)}>
              <summary>{t("updMore")}</summary>
              <div className="afield upd-field"><span>{t("updTitle")}</span>
              <select aria-label={t("updTitle")} value={upd} onChange={(e) => setUpd(e.target.value as typeof upd)} title={t("updHint")}>
                <option value="every">{t("updEvery")}</option><option value="hz">{t("updRate")}</option><option value="flag">{t("updFlag")}</option>
              </select>
              {upd === "hz" && <label className="afield"><span>{t("updRateHz")}</span>
                <input type="number" min={0} step="any" aria-label={t("updRateHz")} value={updHz} onChange={(e) => setUpdHz(+e.target.value)} /></label>}
              {upd === "flag" && sigSelect(updFlag, setUpdFlag, t("updFlagSignal"))}
              {upd === "flag" && output === "edit" && <p className="hint err">{t("updFlagNewOnly")}</p>}
              <p className="hint" style={{ fontSize: "var(--fs-s)", margin: "4px 0 0" }}>{t(upd === "every" ? "updHint" : upd === "hz" ? "updRateHint" : "updFlagHint")}</p>
            </div></details>}
          </>}

          {kind === "two" && <>
            {!editing && <div className="seg wide small pair-mode" role="group">
              <button className={!paired ? "on" : ""} onClick={() => setPaired(false)}>{t("pairOne")}</button>
              <button className={paired ? "on" : ""} onClick={() => setPaired(true)} title={t("pairsHint")}>{t("pairMany")}</button>
            </div>}
            {!paired && <>{sigSelect(a, setA, t("anFirst"))}{sigSelect(b, setB, t("anSecond"))}</>}
            {paired && <>
              <div className="afield pair-a"><span>{t("pairA")}</span><MultiSignalPicker options={options} value={sideA} onChange={setSideA} quick={quick} /></div>
              <div className="afield pair-b"><span>{t("pairB")}</span><MultiSignalPicker options={options} value={sideB} onChange={setSideB} quick={quick} /></div>
              <label className="afield"><span>{t("pairBy")}</span>
                <select className="pair-by" value={pairBy} onChange={(e) => setPairBy(e.target.value as PairBy)}>
                  <option value="names">{t("pairByNames")}</option><option value="order">{t("pairByOrder")}</option>
                </select></label>
              {pairing && (sideA.length > 0 || sideB.length > 0) && <div className="hint pair-list">
                <b>{t("pairsFound", { n: pairing.pairs.length })}</b>
                <ul>{pairing.pairs.map(([x, y]) => <li key={x + y}>{signalName(runs)(x)} {signOf(op)} {signalName(runs)(y)}</li>)}</ul>
                {pairing.left.length > 0 && <p className="hint err">{t("pairsLeft", { list: pairing.left.map(signalName(runs)).join(", ") })}</p>}
              </div>}
            </>}
          </>}

          {kind === "many" && <MultiSignalPicker options={options} value={many} onChange={setMany} quick={quick} stale={manyUsed} />}
          {(kind === "two" || kind === "many") && !parts && optionFields}
          {parts && <>
            <OperationFields options={fields} value={value} set={setOption} />
            <p className="hint">{inWords(many.length > 0 && !(many.length >= parts[0] && many.length <= parts[1]) ? card(op)!.needs! : card(op)!.hint!)}</p>
          </>}

          {kind === "frame" && <>
            {frameSugs.length > 0 && <div className="frame-sugs" role="group" aria-label={t("frameSuggested")}>
              <span>{t("frameSuggested")}</span>
              {frameSugs.map((g) => (
                <button key={g.key} className={`chipbtn${sugOn(g) ? " on" : ""}`} onClick={() => applySug(g)}
                  title={g.vec.map((x) => x.split("/").slice(1).join("/")).join(", ")}>
                  {g.group ? `${g.group}: ` : ""}{FRAME_SHORT[g.src]} → {FRAME_SHORT[g.dst]}</button>
              ))}
            </div>}
            <div className="seg wide small" role="group" aria-label={t("frameQty")}>
              <button className={qty === "vector" ? "on" : ""} onClick={() => pickQty("vector")}>{t("qtyVector")}</button>
              <button className={qty === "position" ? "on" : ""} onClick={() => pickQty("position")}>{t("qtyPosition")}</button>
            </div>
            <p className="hint" style={{ fontSize: "var(--fs-s)", margin: "0 0 8px" }}>{t(qty === "vector" ? "qtyVectorHint" : "qtyPositionHint")}</p>
            <label className="afield"><span>{t("frameFrom")}</span>
              <select value={frSrc} onChange={(e) => pickSrc(e.target.value as Frame)}>
                {FRAMES_OF[qty].map((f) => <option key={f} value={f}>{t(FRAME_KEYS[f])}</option>)}
              </select></label>
            <label className="afield"><span>{t("frameTo")}</span>
              <select value={frDst} onChange={(e) => setFrDst(e.target.value as Frame)}>
                {FRAMES_OF[qty].filter((f) => f !== frSrc).map((f) => <option key={f} value={f}>{t(FRAME_KEYS[f])}</option>)}
              </select></label>
            <VecFields value={vec} set={setVec} head={t(qty === "vector" ? "frameVector" : "framePosition")} labels={AXES[frSrc].map((lbl, i) => (frSrc === "lla" ? t(LLA_KEYS[i]) : lbl))} />
            {needsAtt && <>
              <AttFields s={attS} set={setAttS} head={t("frameAttitude")} forms={["euler", "quat"]} order={false} />
              {att === "euler" && <label className="afield"><span>{t("angleUnit")}</span>
                <select value={unit} onChange={(e) => setUnit(e.target.value as "deg" | "rad")}>
                  <option value="deg">{t("unitDeg")}</option>
                  <option value="rad">{t("unitRad")}</option>
                </select></label>}
            </>}
            {needsGeo && <>
              <h3 className="alist-head">{t("frameWhere")}</h3>
              {[0, 1].map((i) => <div key={`g${i}`}>{sigSelect(geoSigs[i], setAt(geoSigs, setGeoSigs, i), t(LLA_KEYS[i]))}</div>)}
            </>}
            {needsRef && <>
              <h3 className="alist-head">{t("frameRef")}</h3>
              <div className="seg wide small" role="group">
                {refFromData && <button className={refEff === "first" ? "on" : ""} onClick={() => setRefMode("first")}>{t("refFirst")}</button>}
                <button className={refEff === "signals" ? "on" : ""} onClick={() => setRefMode("signals")}>{t("refSignalsShort")}</button>
                <button className={refEff === "manual" ? "on" : ""} onClick={() => setRefMode("manual")}>{t("refManual")}</button>
              </div>
              {refFromSigs && LLA_KEYS.map((k, i) => <div key={`r${i}`}>{sigSelect(refSigs[i], setAt(refSigs, setRefSigs, i), t(k))}</div>)}
              {refManual && LLA_KEYS.map((k, i) => (
                <label key={k} className="afield"><span>{t(k)}{i < 2 ? " (°)" : " (m)"}</span>
                  <input type="number" step="any" aria-label={t(k)} value={refLla[i]} onChange={(e) => setAt(refLla, setRefLla, i)(e.target.value)} /></label>))}
              <p className="hint" style={{ fontSize: "var(--fs-s)", margin: "0 0 8px" }}>{t(refManual ? "refManualHint" : refFromSigs ? "refSignalsHint" : "refFirstHint")} {t("refHeightTwice")}</p>
            </>}
            <p className="hint" style={{ fontSize: "var(--fs-s)", margin: "0 0 8px" }}>{t("frameHint", { list: AXES[frDst].map((x) => `name.${x}`).join(", ") })}{qty === "position" && frDst === "lla" ? ` ${t("cvEllipsoid")}.` : ""}</p>
          </>}

          {nanOp && (
            <div className="afield nan-field"><span>{t("nanTitle")}</span>
              <select aria-label={t("nanTitle")} value={nanPolicy} onChange={(e) => setNanPolicy(e.target.value as typeof nanPolicy)}>
                <option value="propagate">{t("nanPropagate")}</option>
                <option value="skip">{t(nanRuns || nanFx ? "nanBridge" : "nanSkip")}</option>
              </select>
              <p className="hint" style={{ fontSize: "var(--fs-s)", margin: "4px 0 0" }}>
                {t(nanPolicy === "propagate" ? (nanRuns ? "nanPropagateHintInt" : "nanPropagateHint") : nanRuns || nanFx ? "nanBridgeHint" : "nanSkipHint")}</p>
            </div>
          )}

          {(kind === "two" || kind === "many" || kind === "frame" || (kind === "fx" && (fxRes?.sources.length ?? 0) > 1)) && (
            <label className="afield"><span>{t("alignment")}</span>
              <select value={alignment} onChange={(e) => setAlignment(e.target.value)}>
                <option value="linear">{t("alignLinear")}</option>
                <option value="nearest">{t("alignNearest")}</option>
              </select></label>
          )}

          {!(kind === "one" && (batch || output === "edit")) && kind !== "ins" && kind !== "vector" && !editing && (
            <label className="afield"><span>{t("resultName")}</span>
              <input value={name} onChange={(e) => setName(e.target.value)}
                placeholder={kind === "frame" ? frameGroupName(frSrc, frDst, qty) : t("auto")} /></label>
          )}
          {!editing && (kind === "fx" || ((kind === "one" || kind === "two" || kind === "many") && !batch && output !== "edit" && !pairing && !parts)) && (
            <label className="afield res-unit"><span>{t("resultUnit")}</span>
              <input value={resUnit} dir="ltr" onChange={(e) => setResUnit(e.target.value)} placeholder={t("resultUnitAuto")} title={t("resultUnitHint")} /></label>
          )}
          {kind === "frame" && (
            <label className="afield"><span>{t("frameAddTo")}</span>
              <select value={frameAdd} onChange={(e) => setFrameAdd(e.target.value as typeof frameAdd)}>
                <option value="active">{t("frameAddActive")}</option>
                <option value="each">{t("frameAddEach")}</option>
                <option value="none">{t("frameAddNone")}</option>
              </select></label>
          )}
          {kind === "two" && !paired && hasRule(op, "error") && a && b && <ErrorSegments a={a} b={b} alignment={alignment} />}
          {!(kind === "one" && output === "edit") && kind !== "frame" && kind !== "ins" && kind !== "vector" && !editing && <label className="acheck"><input type="checkbox" checked={addToPlot} onChange={(e) => setAddToPlot(e.target.checked)} />{t("addToActivePlot")}</label>}
          {kind === "frame" && (
            <div className="afield"><span>{t("previewWhere")}</span>
              <div className="seg wide small" role="group" aria-label={t("previewWhere")}>
                <button className={pvWhere === "plot" ? "on" : ""} onClick={() => setPvWhere("plot")}>{t("previewInPlot")}</button>
                <button className={pvWhere === "separate" ? "on" : ""} onClick={() => setPvWhere("separate")}>{t("previewSeparate")}</button>
              </div></div>
          )}
          {kind !== "ins" && kind !== "vector" && <div className="arow" style={{ marginTop: 4 }}>
            <button className="btn outline" disabled={!canCreate || busy || (kind === "one" && batch) || !!pairing}
              onClick={showPreview}>{t("previewOp")}</button>
            <button className={`btn primary${editing ? " mrf-save" : ""}`} disabled={!canCreate || busy || (!!editing && !editable)} onClick={async () => { await create(); clearPreviews(); }}>
              {busy ? t("loading") : editing ? t("mrfSave") : kind === "one" && output === "edit" ? t("applyEdit") : kind === "frame" ? t("createThree") : t("createSignal")}</button>
          </div>}
          {previewOn && <p className="hint" style={{ fontSize: "var(--fs-m)", margin: "6px 0 0" }}>{t(previewNow?.separate ? "previewShownSeparate" : "previewShown")} ·{" "}
            <button className="linklike" onClick={clearPreviews}>{t("clearPreview")}</button></p>}
          {previewNow && !previewNow.separate && previewNow.lines.length > 1 && <PreviewKey lines={previewNow.lines} />}

          {(editedCount > 0 || (derivedRun?.signals.length ?? 0) > 0) && (
            <div className="bulk-undo">
              <h3 className="alist-head">{t("undoAllTitle")}</h3>
              <div className="arow wrap">
                <button className="btn outline" disabled={!editedCount} onClick={() => clearAllEdits()}>{t("removeAllEdits", { n: editedCount })}</button>
                <button className="btn outline" disabled={!derivedRun?.signals.length} onClick={() => deleteAllDerived()}>{t("deleteAllDerived", { n: derivedRun?.signals.length ?? 0 })}</button>
              </div>
            </div>
          )}
          <h3 className="alist-head">{t("derivedSignals")}{!!derivedRun?.signals.length && <> <span className="ph-count">{derivedRun.signals.length}</span></>}</h3>
          {!derivedRun?.signals.length && <div className="empty-state" title={t("noDerived")}><p>{t("noDerivedShort")}</p></div>}
          {groupDerived(derivedRun?.signals ?? [], (s) => homeRecording(runs, s.id)).map((g) => {
            const row = (s: NonNullable<typeof derivedRun>["signals"][number], deep: boolean) => (
              <div key={s.id} className={`dsig${deep ? " deep" : ""}${s.valid === false ? " broken" : ""}`}>
                <div className="dsig-main">
                  <button className="dsig-name" onClick={() => actions.toggleSignal(s.id)} title={`${s.name}\n${t("addToActivePlot")}`}>{!deep && <FileTag runs={runs} sig={s.id} />}{deep ? memberLabel(copyBase(runs, s.name), g.key) : shownName(runs, s.id, false)}</button>
                  {!deep && conventionLine(s, lang) && <span className="dsig-formula dsig-conv">{conventionLine(s, lang)}</span>}
                  {!deep && s.formula && s.formula !== s.name && <span className="dsig-formula">{s.formula}</span>}
                  {s.valid === false && <span className="dsig-formula">{t("derivedBroken")}</span>}
                  {/* C3 / 26.U6: what was assumed (missing values, interpolation, a filter by stretch) */}
                  <TrustBadge q={s.quality} className="dsig-quality" />
                </div>
                <button className="iconbtn" onClick={() => remove([s])} aria-label={t("remove")} title={t("remove")}><Icon.Trash /></button>
              </div>
            );
            if (!g.key) return row(g.items[0], false);
            const gk = g.items[0].id, open = openGroups[gk] ?? false;                 // (two files' groups have one name)
            const ids = g.items.map((s) => s.id);
            // "N pos LLA→NED(lat, lon, alt)" -> "pos LLA→NED(lat, lon, alt)": the conversion, not one axis
            const f0 = g.items[0].formula ?? "", a0 = memberLabel(g.items[0].name, g.key);
            const groupFormula = f0.startsWith(a0 + " ") ? f0.slice(a0.length + 1) : f0;
            return (
              <div key={`g:${gk}`} className="dsig-group">
                <div className={`dsig grp${open ? "" : " closed"}${g.items.some((s) => s.valid === false) ? " broken" : ""}`}>
                  <button className="iconbtn chev-btn" aria-expanded={open} aria-label={g.key} onClick={() => setOpenGroups({ ...openGroups, [gk]: !open })}>
                    <Icon.Chevron className="chev" /></button>
                  <div className="dsig-main">
                    <button className="dsig-name" onClick={() => actions.addSignals(ids)} title={t("addGroupToPlot")}>
                      <FileTag runs={runs} sig={gk} />{g.key} <span className="dsig-axes">{g.items.map((s) => memberLabel(copyBase(runs, s.name), g.key)).join(", ")}</span></button>
                    {groupFormula && <span className="dsig-formula">{groupFormula}</span>}
                    {conventionLine(g.items[0], lang) && <span className="dsig-formula dsig-conv">{conventionLine(g.items[0], lang)}</span>}
                  </div>
                  <button className="iconbtn" onClick={() => remove(g.items)} aria-label={t("removeGroup")} title={t("removeGroup")}><Icon.Trash /></button>
                </div>
                {open && g.items.map((s) => row(s, true))}
              </div>
            );
          })}
        </div>
      )}
    </aside>
  );
}

/** Which dashed line is which, when a preview puts several in the active plot. */
function PreviewKey({ lines }: { lines: PreviewLine[] }) {
  return (
    <div className="pv-key">
      {lines.map((l, k) => (
        <span key={k} className="pv-key-item">
          <svg width="28" height="8" aria-hidden="true"><line x1="0" y1="4" x2="28" y2="4" stroke="currentColor" strokeWidth="1.5"
            strokeDasharray={PREVIEW_DASH[k % PREVIEW_DASH.length].join(" ")} /></svg>
          {l.label}
        </span>
      ))}
    </div>
  );
}

