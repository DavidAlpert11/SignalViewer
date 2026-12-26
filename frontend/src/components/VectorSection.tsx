import { useState } from "react";
import { api } from "../api";
import { actions, useApp } from "../store";
import { useT, type TKey } from "../i18n";
import AttFields, { VecFields } from "./AttFields";
import { attOf, COUNT, emptyAtt, type AttState } from "../attState";
import { useKept } from "../kept";
import { createVectorGroup } from "../frames";
import { announceMade } from "../derivedOps";
import { ORDERS, outLabels, setsOf } from "../vectorOps";
import { setName } from "../vectorSets";

/* ANC C1 / C3 in Create signals: the operations of the quick menu (vectorOps.ts) with every choice - two vectors, one
   vector, an attitude converted, two attitudes compared, a vector rotated by an attitude. One derived signal per
   component (op "vector", svcore/vectors.py), as a group. Conventions: svcore/vectors.py (said under the fields). */

const TWO = ["dot", "cross", "angle", "diff", "diffmag", "along", "across", "proj", "perp"];
const ONE = ["unit", "deriv", "integ"];
const ATT2 = ["attangle", "atterror", "eulerdiff", "attcompose"];
const RATES = ["eulerrates", "bodyrates"];
// by what a person came to do: an attitude, its turning, a velocity or a force, then the arithmetic of vectors
const GROUPS: [string, string[]][] = [["ancGrpAtt", ["attconv", ...ATT2, "rotate"]], ["ancGrpRates", [...RATES, "attrates"]], ["ancGrpMotion", ["course", "nogravity"]], ["ancGrpVec", [...TWO, ...ONE]]];
const SCALAR = new Set(["dot", "angle", "diffmag", "along", "across", "attangle"]);
export default function VectorSection() {
  const t = useT();
  const tr = (k: string) => t(k as TKey);
  const runs = useApp((s) => s.runs);
  const [fn, setFn] = useKept("vec.fn", "attconv");
  const [va, setVa] = useKept("vec.va", ["", "", ""], true);
  const [vb, setVb] = useKept("vec.vb", ["", "", ""], true);
  const [aa, setAa] = useKept<AttState>("vec.aa", emptyAtt(), true);
  const [ab, setAb] = useKept<AttState>("vec.ab", emptyAtt(), true);
  const [out, setOut] = useKept("vec.out", "euler");
  const [outOrder, setOutOrder] = useKept("vec.order", "321");
  const [unit, setUnit] = useKept<"deg" | "rad">("vec.unit", "deg");
  const [frame, setFrame] = useKept<"ned" | "enu" | "body">("vec.frame", "ned");
  const [accUnit, setAccUnit] = useKept<"mps2" | "g">("vec.acc", "mps2");
  const [dir, setDir] = useKept<"b2r" | "r2b">("vec.dir", "b2r");
  const [unwrap, setUnwrap] = useKept("vec.unwrap", false);
  const [name, setName0] = useKept("vec.name", "");
  const [busy, setBusy] = useState(false);

  const bodyForce = fn === "nogravity" && frame === "body";
  const usesA = TWO.includes(fn) || ONE.includes(fn) || RATES.includes(fn) || ["rotate", "course", "nogravity"].includes(fn);
  const usesB = TWO.includes(fn);
  const usesAtt = ["rotate", "attconv", "attrates"].includes(fn) || RATES.includes(fn) || bodyForce || ATT2.includes(fn);
  const usesAttB = ATT2.includes(fn);
  const hasOut = fn === "attconv" || fn === "atterror" || fn === "attcompose";
  const attSrc = (s: AttState) => s.sigs.slice(0, COUNT[s.form]);
  const sources = [...(usesA ? va : []), ...(usesB ? vb : []), ...(usesAtt ? attSrc(aa) : []), ...(usesAttB ? attSrc(ab) : [])];
  const spec = (s: AttState, sfx: string) => ({ [`att${sfx}`]: s.form, [`order${sfx}`]: s.order, ...(s.qlast ? { [`qlast${sfx}`]: true } : {}), ...(s.rev ? { [`rev${sfx}`]: true } : {}) });
  const params: Record<string, unknown> = { fn, unit, ...(usesAtt ? spec(aa, "") : {}), ...(usesAttB ? spec(ab, "_b") : {}),
    ...(hasOut ? { out, out_order: outOrder, ...(unwrap ? { unwrap: true } : {}) } : {}), ...(fn === "eulerdiff" ? { out_order: outOrder } : {}),
    ...(fn === "rotate" ? { dir } : {}), ...(fn === "course" ? { frame: frame === "enu" ? "enu" : "ned" } : {}), ...(fn === "nogravity" ? { frame, ...(accUnit === "g" ? { g: 1 } : {}) } : {}) };
  const ok = sources.length > 0 && sources.every(Boolean);

  /** the list's selection as the inputs: its sets by name, in the order selected */
  const fromSelection = () => {
    const st = useApp.getState();
    const sets = setsOf(st.listSel, runs, st.ws.attDefs) ?? [];
    const vecs = sets.filter((s) => s.kind === "vec" || (!usesAtt && s.kind === "euler"));
    const atts = sets.filter((s) => s.kind !== "vec");
    if (vecs[0]) setVa(vecs[0].ids);
    if (vecs[1]) setVb(vecs[1].ids);
    if (usesAtt && atts[0]) setAa(attOf(atts[0]));
    if (usesAtt && atts[1]) setAb(attOf(atts[1]));
    if (!sets.length) st.toast({ kind: "info", text: t("ancNoSets") });
  };

  const create = async () => {
    if (!ok) return;
    setBusy(true);
    try {
      const nameOf = (ids: string[], fb: string) => {
        const s = setsOf(ids, runs, undefined)?.[0];
        return s ? setName(s, fb) : fb;
      };
      const base = name.trim() || `${fn}_${nameOf(usesA ? va : attSrc(aa), "A")}${usesB ? `_${nameOf(vb, "B")}` : usesAttB ? `_${nameOf(attSrc(ab), "B")}` : ""}`;
      let ids: string[];
      if (SCALAR.has(fn)) {
        const r = await api.createDerived("vector", sources, { ...params, axis: 0 }, base.replace(/\//g, "∕"), "auto");
        useApp.setState({ runs: r.runs });
        ids = [r.id];
      } else ids = await createVectorGroup(sources, params, base, outLabels(params));
      actions.addSignals(ids);
      announceMade(ids);
      // the signs of two quaternions can be opposite all along and the attitude the same: said where one is made, with the way to compare
      if (hasOut && out === "quat") useApp.getState().toast({ kind: "info", ms: 14000, text: t("ancQuatSaid"), action: { label: t("ancQuatCompare"), run: () => {
        setFn("attangle"); setAa({ ...emptyAtt("quat"), sigs: [...ids, ...Array(9).fill("")].slice(0, 9) }); setAb(emptyAtt("quat")); } } });
      setName0("");
    } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
    finally { setBusy(false); }
  };

  const labels = RATES.includes(fn) ? (fn === "eulerrates" ? ["p", "q", "r"] : [t("ancRollRate"), t("ancPitchRate"), t("ancYawRate")])
    : fn === "course" || (fn === "nogravity" && frame !== "body") ? (frame === "enu" ? ["E", "N", "U"] : ["N", "E", "D"]) : ["X", "Y", "Z"];
  const headA = usesB ? t("ancVecA") : fn === "eulerrates" ? t("ancBodyRates") : fn === "bodyrates" ? t("ancEulerRates") : fn === "course" ? t("ancVelocity") : fn === "nogravity" ? t("ancForce") : t("ancVec");

  return (
    <div className="anc-vector">
      <label className="afield"><span>{t("operation")}</span>
        <select className="anc-fn" value={fn} onChange={(e) => setFn(e.target.value)}>
          {GROUPS.map(([g, ops]) => <optgroup key={g} label={tr(g)}>{ops.map((o) => <option key={o} value={o}>{tr(`ancFn_${o}`)}</option>)}</optgroup>)}
        </select></label>
      <button className="btn outline small anc-from-sel" onClick={fromSelection}>{t("fromListSelection")}</button>
      {(fn === "course" || fn === "nogravity") && <label className="afield"><span>{t("ancAxes")}</span>
        <select className="anc-frame" value={fn === "course" && frame === "body" ? "ned" : frame} onChange={(e) => setFrame(e.target.value as typeof frame)}>
          <option value="ned">{t("frameNed")}</option><option value="enu">{t("frameEnu")}</option>{fn === "nogravity" && <option value="body">{t("frameBody")}</option>}</select></label>}
      {usesA && <VecFields value={va} set={setVa} head={headA} labels={labels} />}
      {fn === "nogravity" && <label className="afield"><span>{t("ancForceUnit")}</span>
        <select value={accUnit} onChange={(e) => setAccUnit(e.target.value as typeof accUnit)}><option value="mps2">m/s²</option><option value="g">g</option></select></label>}
      {usesB && <VecFields value={vb} set={setVb} head={t("ancVecB")} />}
      {usesAtt && <AttFields s={aa} set={setAa} head={usesAttB ? t("ancAttA") : t("frameAttitude")} />}
      {usesAttB && <AttFields s={ab} set={setAb} head={t("ancAttB")} />}
      {fn === "rotate" && <label className="afield"><span>{t("ancDirection")}</span>
        <select value={dir} onChange={(e) => setDir(e.target.value as "b2r" | "r2b")}>
          <option value="b2r">{t("ancRotB2R")}</option><option value="r2b">{t("ancRotR2B")}</option></select></label>}
      {hasOut && <label className="afield"><span>{t("ancOut")}</span>
        <select className="anc-out" value={out} onChange={(e) => setOut(e.target.value)}>
          {["euler", "quat", "dcm", "rotvec", "axisangle"].map((o) => <option key={o} value={o}>{tr(`ancOut_${o}`)}</option>)}</select></label>}
      {((hasOut && out === "euler") || fn === "eulerdiff") && <label className="afield"><span>{t("ancOrder")}</span>
        <select value={outOrder} onChange={(e) => setOutOrder(e.target.value)}>{ORDERS.map((o) => <option key={o} value={o}>{o.split("").join("-")}</option>)}</select></label>}
      {hasOut && out === "euler" && <label className="check"><input type="checkbox" checked={unwrap} onChange={(e) => setUnwrap(e.target.checked)} />{t("ancUnwrapOut")}</label>}
      {(usesAtt || fn === "angle" || fn === "course") && <label className="afield"><span>{t("angleUnit")}</span>
        <select value={unit} onChange={(e) => setUnit(e.target.value as "deg" | "rad")}>
          <option value="deg">{t("unitDeg")}</option><option value="rad">{t("unitRad")}</option></select></label>}
      <label className="afield"><span>{t("resultName")}</span>
        <input value={name} onChange={(e) => setName0(e.target.value)} placeholder={t("auto")} /></label>
      <p className="hint anc-help" style={{ fontSize: "var(--fs-s)" }}>{tr(`ancHelpFn_${fn}`)} {usesAtt ? t("ancConvention") : ""} {sources.length > 3 ? t("ancGridHint") : ""}</p>
      <div className="arow" style={{ marginTop: 4 }}>
        <button className="btn primary anc-create" disabled={!ok || busy} onClick={create}>{busy ? t("loading") : t("createSignal")}</button>
      </div>
    </div>
  );
}
