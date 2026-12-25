import { useState } from "react";
import { useApp } from "../store";
import { useT } from "../i18n";
import { Icon } from "../icons";
import { useEscape } from "./Overlays";
import { signalName } from "../pairs";
import { defKey } from "../vectorSets";
import { setsOf } from "../vectorOps";

/** ANC C3a: four signals as a quaternion or nine as a rotation matrix, when the names do not say how - the order of
 *  the components, the scalar first or last, row / column order, which frame to which. Saved in the session for this
 *  group of names (Workspace.attDefs), so it is asked once; one Undo. */
export default function AttDefineDialog() {
  const t = useT();
  const d = useApp((s) => s.attDefine)!;
  const runs = useApp((s) => s.runs);
  const close = () => useApp.setState({ attDefine: null });
  useEscape(close);
  const nameOf = signalName(runs);
  const bareName = (id: string) => nameOf(id).replace(/\s*\[(?!\d+\])[^\]]*\]\s*$/, "").trim();
  const now = setsOf(d.ids, runs, useApp.getState().ws.attDefs)?.[0];
  const [order, setOrder] = useState<string[]>(now?.ids ?? d.ids);
  const [qlast, setQlast] = useState(d.as?.qlast ?? !!now?.qlast);
  const [cols, setCols] = useState(false);                 // a matrix written column by column
  const [r2b, setR2b] = useState(d.as?.rev ?? !!now?.rev);              // given reference -> body (passive)
  const quat = d.kind === "quat";
  const save = () => {
    const key = defKey(d.ids, nameOf);
    useApp.getState().commit((ws) => {
      ws.attDefs = { ...(ws.attDefs ?? {}), [key]: { kind: d.kind, order: order.map(bareName), ...(quat && qlast ? { qlast: true } : {}),
        ...((quat ? r2b : cols !== r2b) ? { rev: true } : {}) } };
      return ws;
    });
    const then = d.then;
    const key0 = key;
    useApp.setState((s) => ({ quatAsk: s.quatAsk.filter((x) => defKey(x.q.names) !== key0) }));
    close();
    then?.();
  };
  const comp = quat ? (qlast ? ["x", "y", "z", "w"] : ["w", "x", "y", "z"]) : ["11", "12", "13", "21", "22", "23", "31", "32", "33"];
  return (
    <div className="scrim" onMouseDown={close}>
      <div className="dialog rt-dialog anc-define" role="dialog" aria-label={t(quat ? "ancDefineQuat" : "ancDefineDcm")} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head">
          <h2>{t(quat ? "ancDefineQuat" : "ancDefineDcm")}</h2>
          <button className="iconbtn" onClick={close} aria-label={t("close")}><Icon.X /></button>
        </div>
        <p className="hint rt-lead">{t(quat ? "ancDefineQuatLead" : "ancDefineDcmLead")}</p>
        <div className="dialog-body rt-rows">
          {order.map((id, i) => (
            <label key={i} className="afield"><span dir="ltr">{quat ? comp[i] : `R${comp[i]}`}</span>
              <select className={`anc-def-${i}`} value={id} onChange={(e) => setOrder(order.map((x, k) => (k === i ? e.target.value : x === e.target.value ? id : x)))}>
                {d.ids.map((o) => <option key={o} value={o}>{nameOf(o)}</option>)}
              </select></label>
          ))}
          {quat && <fieldset className="sw-mode anc-def-scalar"><legend>{t("ancScalar")}</legend>
            <label><input type="radio" checked={!qlast} onChange={() => setQlast(false)} /> {t("ancScalarFirst")}</label>
            <label><input type="radio" checked={qlast} onChange={() => setQlast(true)} /> {t("ancScalarLast")}</label>
          </fieldset>}
          {!quat && <fieldset className="sw-mode anc-def-major"><legend>{t("ancMajor")}</legend>
            <label><input type="radio" checked={!cols} onChange={() => setCols(false)} /> {t("ancRowMajor")}</label>
            <label><input type="radio" checked={cols} onChange={() => setCols(true)} /> {t("ancColMajor")}</label>
          </fieldset>}
          <fieldset className="sw-mode anc-def-dir"><legend>{t("ancDirection")}</legend>
            <label><input type="radio" checked={!r2b} onChange={() => setR2b(false)} /> {t("ancB2R")}</label>
            <label><input type="radio" checked={r2b} onChange={() => setR2b(true)} /> {t("ancR2B")}</label>
          </fieldset>
          <p className="hint">{t("ancConvention")}</p>
        </div>
        <div className="dialog-foot">
          <button className="btn outline" onClick={close}>{t("cancel")}</button>
          <button className="btn primary anc-def-save" onClick={save}>{t("save")}</button>
        </div>
      </div>
    </div>
  );
}
