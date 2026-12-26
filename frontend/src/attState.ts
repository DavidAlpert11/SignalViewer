/* What an attitude is in a conversion's form, and the set a picked signal belongs to (components/AttFields.tsx draws it). */
import { useApp } from "./store";
import { signalName } from "./pairs";
import { setsOf } from "./vectorOps";
import { setAround, type VecSet } from "./vectorSets";

export type Form = "euler" | "quat" | "dcm";
export const COUNT: Record<Form, number> = { euler: 3, quat: 4, dcm: 9 };
export interface AttState { form: Form; sigs: string[]; order: string; qlast: boolean; rev: boolean }
export const emptyAtt = (form: Form = "euler"): AttState => ({ form, sigs: Array(9).fill(""), order: "321", qlast: false, rev: false });
export const compLabel = (f: Form, i: number, qlast: boolean) => (f === "euler" ? ["roll", "pitch", "yaw"][i]
  : f === "quat" ? (qlast ? ["x", "y", "z", "w"] : ["w", "x", "y", "z"])[i] : `R${Math.floor(i / 3) + 1}${(i % 3) + 1}`);

export const asAtt = (s: VecSet, was: AttState = emptyAtt()): AttState => ({ ...was, form: s.kind === "quat" ? "quat" : s.kind === "dcm" ? "dcm" : "euler",
  sigs: [...s.ids, ...Array(9).fill("")].slice(0, 9), qlast: !!s.qlast, rev: !!s.rev });

/** The set with what is known of it: defined in the session, else what the recording showed (not answered yet: still said on the form). */
export function known(s: VecSet): VecSet {
  const st = useApp.getState();
  const mine = setsOf(s.ids, st.runs, st.ws.attDefs)?.[0] ?? s;
  if (mine.kind !== "quat" || !mine.unsure) return mine;
  const rid = s.ids[0].slice(0, s.ids[0].indexOf("/")), q = st.quatFound[rid]?.find((x) => x.names.every((n) => s.ids.includes(`${rid}/${n}`)));
  return q ? { ...mine, ids: q.names.map((n) => `${rid}/${n}`), qlast: !!q.qlast, rev: !!q.rev } : mine;
}
export const around = (id: string, kind: VecSet["kind"]): VecSet | null => {
  const st = useApp.getState(), rid = id.slice(0, id.indexOf("/")), nameOf = signalName(st.runs);
  return setAround(id, st.runs.find((r) => r.id === rid)?.signals.map((s) => s.id) ?? [], kind, (x) => `${x.slice(0, x.indexOf("/"))}/${nameOf(x)}`);
};
export const attOf = (s: VecSet) => asAtt(known(s));
