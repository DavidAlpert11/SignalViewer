import { useState } from "react";
import { api } from "../api";
import { actions, useApp } from "../store";
import { useT, type TKey } from "../i18n";
import SignalField from "./SignalField";
import { createVectorGroup } from "../frames";
import { announceMade } from "../derivedOps";
import { ORDERS, outLabels, setsOf } from "../vectorOps";
import { setName, type VecSet } from "../vectorSets";

/* ANC C1 / C3 in Create signals: the operations of the quick menu (vectorOps.ts) with every choice - two vectors, one
   vector, an attitude converted, two attitudes compared, a vector rotated by an attitude. One derived signal per
   component (op "vector", svcore/vectors.py), as a group. Conventions: svcore/vectors.py (said under the fields). */

type Form = "euler" | "quat" | "dcm";
const TWO = ["dot", "cross", "angle", "diff", "diffmag", "along", "across", "proj", "perp"];
const ONE = ["unit", "deriv", "integ"];
const ATT2 = ["attangle", "atterror", "eulerdiff", "attcompose"];
const OPS = [...TWO, ...ONE, "rotate", "attconv", ...ATT2];
const SCALAR = new Set(["dot", "angle", "diffmag", "along", "across", "attangle"]);
const COUNT: Record<Form, number> = { euler: 3, quat: 4, dcm: 9 };
const VEC_KEYS = ["X", "Y", "Z"];
const compLabel = (f: Form, i: number, qlast: boolean) => (f === "euler" ? ["roll", "pitch", "yaw"][i]
  : f === "quat" ? (qlast ? ["x", "y", "z", "w"] : ["w", "x", "y", "z"])[i] : `R${Math.floor(i / 3) + 1}${(i % 3) + 1}`);

interface AttState { form: Form; sigs: string[]; order: string; qlast: boolean; rev: boolean }
const emptyAtt = (): AttState => ({ form: "euler", sigs: Array(9).fill(""), order: "321", qlast: false, rev: false });

export default function VectorSection() {
  const t = useT();
  const tr = (k: string) => t(k as TKey);
  const runs = useApp((s) => s.runs);
  const [fn, setFn] = useState("cross");
  const [va, setVa] = useState(["", "", ""]);
  const [vb, setVb] = useState(["", "", ""]);
  const [aa, setAa] = useState<AttState>(emptyAtt());
  const [ab, setAb] = useState<AttState>(emptyAtt());
  const [out, setOut] = useState("euler");
  const [outOrder, setOutOrder] = useState("321");
  const [unit, setUnit] = useState<"deg" | "rad">("deg");
  const [dir, setDir] = useState<"b2r" | "r2b">("b2r");
  const [unwrap, setUnwrap] = useState(false);
  const [name, setName0] = useState("");
  const [busy, setBusy] = useState(false);

  const usesA = TWO.includes(fn) || ONE.includes(fn) || fn === "rotate";
  const usesB = TWO.includes(fn);
  const usesAtt = fn === "rotate" || fn === "attconv" || ATT2.includes(fn);
  const usesAttB = ATT2.includes(fn);
  const hasOut = fn === "attconv" || fn === "atterror" || fn === "attcompose";
  const attSrc = (s: AttState) => s.sigs.slice(0, COUNT[s.form]);
  const sources = [...(usesA ? va : []), ...(usesB ? vb : []), ...(usesAtt ? attSrc(aa) : []), ...(usesAttB ? attSrc(ab) : [])];
  const spec = (s: AttState, sfx: string) => ({ [`att${sfx}`]: s.form, [`order${sfx}`]: s.order, ...(s.qlast ? { [`qlast${sfx}`]: true } : {}), ...(s.rev ? { [`rev${sfx}`]: true } : {}) });
  const params: Record<string, unknown> = { fn, unit, ...(usesAtt ? spec(aa, "") : {}), ...(usesAttB ? spec(ab, "_b") : {}),
    ...(hasOut ? { out, out_order: outOrder, ...(unwrap ? { unwrap: true } : {}) } : {}), ...(fn === "eulerdiff" ? { out_order: outOrder } : {}),
    ...(fn === "rotate" ? { dir } : {}) };
  const ok = sources.length > 0 && sources.every(Boolean);

  /** the list's selection as the inputs: its sets by name, in the order selected */
  const fromSelection = () => {
    const st = useApp.getState();
    const sets = setsOf(st.listSel, runs, st.ws.attDefs) ?? [];
    const asAtt = (s: VecSet): AttState => ({ ...emptyAtt(), form: s.kind === "quat" ? "quat" : s.kind === "dcm" ? "dcm" : "euler",
      sigs: [...s.ids, ...Array(9).fill("")].slice(0, 9), qlast: !!s.qlast, rev: !!s.rev });
    const vecs = sets.filter((s) => s.kind === "vec" || (!usesAtt && s.kind === "euler"));
    const atts = sets.filter((s) => s.kind !== "vec");
    if (vecs[0]) setVa(vecs[0].ids);
    if (vecs[1]) setVb(vecs[1].ids);
    if (usesAtt && atts[0]) setAa(asAtt(atts[0]));
    if (usesAtt && atts[1]) setAb(asAtt(atts[1]));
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
      setName0("");
    } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
    finally { setBusy(false); }
  };

  const vecFields = (v: string[], set: (x: string[]) => void, head: string) => <>
    <h3 className="alist-head">{head}</h3>
    {VEC_KEYS.map((k, i) => <div key={k} className="afield"><span>{k}</span>
      <SignalField value={v[i]} ariaLabel={`${head} ${k}`} onChange={(id) => set(v.map((x, j) => (j === i ? id ?? "" : x)))} compact /></div>)}
  </>;
  const attFields = (s: AttState, set: (x: AttState) => void, head: string) => <>
    <h3 className="alist-head">{head}</h3>
    <div className="seg wide small" role="group" aria-label={head}>
      {(["euler", "quat", "dcm"] as Form[]).map((f) => <button key={f} className={s.form === f ? "on" : ""} onClick={() => set({ ...s, form: f })}>{tr(`ancForm_${f}`)}</button>)}
    </div>
    {Array.from({ length: COUNT[s.form] }, (_, i) => <div key={`${s.form}${i}`} className="afield"><span dir="ltr">{compLabel(s.form, i, s.qlast)}</span>
      <SignalField value={s.sigs[i]} ariaLabel={`${head} ${compLabel(s.form, i, s.qlast)}`} onChange={(id) => set({ ...s, sigs: s.sigs.map((x, j) => (j === i ? id ?? "" : x)) })} compact /></div>)}
    {s.form === "euler" && <label className="afield"><span>{t("ancOrder")}</span>
      <select value={s.order} onChange={(e) => set({ ...s, order: e.target.value })}>{ORDERS.map((o) => <option key={o} value={o}>{o.split("").join("-")}</option>)}</select></label>}
    {s.form === "quat" && <label className="check"><input type="checkbox" checked={s.qlast} onChange={(e) => set({ ...s, qlast: e.target.checked })} />{t("ancScalarLast")}</label>}
    <label className="check"><input type="checkbox" checked={s.rev} onChange={(e) => set({ ...s, rev: e.target.checked })} />{t(s.form === "dcm" ? "ancRevDcm" : "ancR2B")}</label>
  </>;

  return (
    <div className="anc-vector">
      <label className="afield"><span>{t("operation")}</span>
        <select className="anc-fn" value={fn} onChange={(e) => setFn(e.target.value)}>
          {OPS.map((o) => <option key={o} value={o}>{tr(`ancFn_${o}`)}</option>)}
        </select></label>
      <button className="btn outline small anc-from-sel" onClick={fromSelection}>{t("fromListSelection")}</button>
      {usesA && vecFields(va, setVa, usesB ? t("ancVecA") : t("ancVec"))}
      {usesB && vecFields(vb, setVb, t("ancVecB"))}
      {usesAtt && attFields(aa, setAa, usesAttB ? t("ancAttA") : t("frameAttitude"))}
      {usesAttB && attFields(ab, setAb, t("ancAttB"))}
      {fn === "rotate" && <label className="afield"><span>{t("ancDirection")}</span>
        <select value={dir} onChange={(e) => setDir(e.target.value as "b2r" | "r2b")}>
          <option value="b2r">{t("ancRotB2R")}</option><option value="r2b">{t("ancRotR2B")}</option></select></label>}
      {hasOut && <label className="afield"><span>{t("ancOut")}</span>
        <select className="anc-out" value={out} onChange={(e) => setOut(e.target.value)}>
          {["euler", "quat", "dcm", "rotvec", "axisangle"].map((o) => <option key={o} value={o}>{tr(`ancOut_${o}`)}</option>)}</select></label>}
      {((hasOut && out === "euler") || fn === "eulerdiff") && <label className="afield"><span>{t("ancOrder")}</span>
        <select value={outOrder} onChange={(e) => setOutOrder(e.target.value)}>{ORDERS.map((o) => <option key={o} value={o}>{o.split("").join("-")}</option>)}</select></label>}
      {hasOut && out === "euler" && <label className="check"><input type="checkbox" checked={unwrap} onChange={(e) => setUnwrap(e.target.checked)} />{t("ancUnwrapOut")}</label>}
      {(usesAtt || fn === "angle") && <label className="afield"><span>{t("angleUnit")}</span>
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
