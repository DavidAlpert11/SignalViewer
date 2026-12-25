/* What a made attitude, vector or position assumed, in one line: the sense, where the scalar is, the order of the turns, the unit, the
   height's reference, the origin with its numbers. Said on the signal wherever its details are read - two readings of one
   quaternion had the same name and nothing told them apart (2026-12-25). */
import type { SignalInfo } from "./api";
import { fmtNum, translate, type TKey } from "./i18n";

type Lang = "en" | "he";
const ANGLES = new Set(["attconv", "attcompose", "atterror", "eulerdiff"]);
const dashed = (o: unknown) => String(o ?? "321").split("").join("-");

/** One attitude source of an operation: "a quaternion, scalar last, reference → body". */
function source(p: Record<string, unknown>, sfx: "" | "_b", lang: Lang): string {
  const t = (k: TKey, v?: Record<string, string | number>) => translate(lang, k, v);
  const form = String(p[`att${sfx}`] ?? p.att ?? "euler");
  return [form === "quat" ? t(p[`qlast${sfx}`] ? "cvQuatLast" : "cvQuatFirst") : form === "dcm" ? t("cvDcm") : t("cvEuler", { o: dashed(p[`order${sfx}`] ?? p.order) }),
    t(p[`rev${sfx}`] ? "cvR2B" : "cvB2R")].join(", ");
}

export function conventionLine(s: Pick<SignalInfo, "op" | "params" | "quality"> | undefined, lang: Lang): string | null {
  const p = (s?.params ?? {}) as Record<string, unknown>;
  const t = (k: TKey, v?: Record<string, string | number>) => translate(lang, k, v);
  const out: string[] = [];
  if (s?.op === "vector") {
    const fn = String(p.fn);
    if (["rotate", "attconv", "attcompose", "atterror", "attangle", "eulerdiff", "eulerrates", "bodyrates", "attrates"].includes(fn) || (fn === "nogravity" && (p.frame ?? "body") === "body"))
      out.push(t("cvFrom", { a: source(p, "", lang) }));
    if (["attcompose", "atterror", "attangle", "eulerdiff"].includes(fn)) out.push(t("cvAnd", { b: source(p, "_b", lang) }));
    const res = String(p.out ?? "euler");
    if (ANGLES.has(fn) && (res === "euler" || fn === "eulerdiff")) out.push(t("cvOutEuler", { o: dashed(p.out_order), u: p.unit === "rad" ? "rad" : "deg" }));
    if (["attconv", "attcompose", "atterror"].includes(fn) && res === "quat") out.push(t(p.qsign === "pos" ? "cvOutQuatPos" : "cvOutQuat"));
    if (["eulerrates", "bodyrates"].includes(fn)) out.push(t("cvRates"));
    if (fn === "course") out.push(t("cvCourse", { f: String(p.frame ?? "ned").toUpperCase() }));
    if (fn === "nogravity") out.push(t("cvGravity", { g: fmtNum(Number(p.g ?? 9.80665), lang, 6) }));
  }
  if (s?.op === "frame") {
    if (p.qty !== "position" && (p.src === "body" || p.dst === "body")) out.push(t("cvFrom", { a: source({ ...p, order: "321" }, "", lang) }));
    if (p.qty === "position" && p.dst === "lla") out.push(t("cvEllipsoid"));
    const o = s.quality?.origin;
    if (o) out.push(t(p.ref === "signals" ? "cvOriginSignals" : p.ref === "manual" ? "cvOriginManual" : "cvOriginFirst", { lat: o[0].toFixed(6), lon: o[1].toFixed(6), h: fmtNum(o[2], lang, 6) }));
  }
  return out.length ? out.join(" · ") : null;
}

/** What tells two results of one name apart: the words of their conventions that the others of that name do not have. */
export function apart(mine: string | null, others: (string | null)[]): string {
  const have = (x: string | null) => new Set((x ?? "").split(/, | · /).filter(Boolean));
  const m = [...have(mine)], rest = others.filter((o) => o !== mine).map(have);
  return m.filter((w) => rest.some((o) => !o.has(w))).join(", ");
}
