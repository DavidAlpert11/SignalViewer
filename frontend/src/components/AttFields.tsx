import { useT, type TKey } from "../i18n";
import SignalField from "./SignalField";
import { ORDERS } from "../vectorOps";
import { around, asAtt, compLabel, COUNT, emptyAtt, known, type AttState, type Form } from "../attState";

/* The fields of a vector and of an attitude - one form and one set of words wherever a conversion asks for them (Vectors and
   attitudes, Frames). One pick fills the boxes of the whole set its name belongs to; a quaternion defined or found in the
   recording comes with its scalar's place and its sense. */
export function VecFields({ value, set, head, labels = ["X", "Y", "Z"] }: { value: string[]; set: (x: string[]) => void; head: string; labels?: string[] }) {
  const t = useT();
  const pick = (i: number, id: string) => {
    const others = value.some((x, j) => x && j !== i), s = id && !others ? around(id, "vec") : null;
    set(s && !others ? s.ids : value.map((x, j) => (j === i ? id : x)));
  };
  return <>
    <h3 className="alist-head">{head}</h3>
    {labels.map((k, i) => <div key={k} className="afield"><span>{k}</span>
      <SignalField value={value[i]} ariaLabel={`${head} ${k}`} placeholder={t("chooseOf", { what: k })} onChange={(id) => pick(i, id ?? "")} compact /></div>)}
  </>;
}

export default function AttFields({ s, set, head, forms = ["euler", "quat", "dcm"], order = true }: { s: AttState; set: (x: AttState) => void; head: string; forms?: Form[]; order?: boolean }) {
  const t = useT();
  const n = COUNT[s.form];
  const pick = (i: number, id: string) => {
    const others = s.sigs.slice(0, n).some((x, j) => x && j !== i), got = id && !others ? around(id, s.form) : null;
    set(got ? asAtt(known(got), s) : { ...s, sigs: s.sigs.map((x, j) => (j === i ? id : x)) });
  };
  return <>
    <h3 className="alist-head">{head}</h3>
    <div className="seg wide small" role="group" aria-label={head}>
      {forms.map((f) => <button key={f} className={s.form === f ? "on" : ""} onClick={() => { if (f !== s.form) set({ ...emptyAtt(f), order: s.order }); }}>{t(`ancForm_${f}` as TKey)}</button>)}
    </div>
    {Array.from({ length: n }, (_, i) => { const k = compLabel(s.form, i, s.qlast); return <div key={`${s.form}${i}`} className="afield"><span dir="ltr">{k}</span>
      <SignalField value={s.sigs[i]} ariaLabel={`${head} ${k}`} placeholder={t("chooseOf", { what: k })} onChange={(id) => pick(i, id ?? "")} compact /></div>; })}
    {s.form === "euler" && order && <label className="afield"><span>{t("ancOrder")}</span>
      <select value={s.order} onChange={(e) => set({ ...s, order: e.target.value })}>{ORDERS.map((o) => <option key={o} value={o}>{o.split("").join("-")}</option>)}</select></label>}
    {s.form === "quat" && <label className="check"><input type="checkbox" className="att-qlast" checked={s.qlast} onChange={(e) => set({ ...s, qlast: e.target.checked })} />{t("ancScalarIsLast")}</label>}
    <label className="check"><input type="checkbox" className="att-rev" checked={s.rev} onChange={(e) => set({ ...s, rev: e.target.checked })} />{t(s.form === "dcm" ? "ancRevDcm" : "ancR2B")}</label>
  </>;
}
