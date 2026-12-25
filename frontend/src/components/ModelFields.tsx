import { useEffect, useRef, useState, type ReactNode } from "react";
import { api, type MeshData, type VehicleModel } from "../api";
import { useT } from "../i18n";
import { MODEL_EXTS, modelFileName } from "../placeModel";
import { frontOf, frontsOf, turnOf, type Front } from "../ownVehicle";
import { pickPath, useApp, type MapObject } from "../store";

/* A 3D file of a person's own (OBJ, STL, glTF) in a dialog: the file, its scale with the size it gives in metres, its axis up -
   the same fields for a model that stands at a place (PlaceDialog) and for the model of a vehicle that moves (ObjectDialog). */

/** The file as the backend reads it, at scale 1 and turned by `heading`; or why it cannot be read. */
export function useModelFile(file: string, up: "y" | "z", heading = 0): MeshData | { error: string } | null {
  const [got, setGot] = useState<MeshData | { error: string } | null>(null);
  useEffect(() => {
    if (!file) return;
    let live = true;
    api.mesh({ file, heading, scale: 1, up }, 0, 0, 0).then((m) => { if (live) setGot(m); }, (e: unknown) => { if (live) setGot({ error: String((e as Error).message ?? e) }); });
    return () => { live = false; };
  }, [file, up, heading]);
  return got;
}
/** metres to the east, north and up at scale 1 */
export const sizeOf = (m: MeshData): number[] => m.bounds.max.map((v, k) => v - m.bounds.min[k]);
export const pickModelFile = (title: string) => pickPath({ mode: "open", title, exts: MODEL_EXTS });
const metres = (size: number[], scale: number) => `\u2066${size.map((v) => Number((v * scale).toPrecision(3)).toLocaleString("en")).join(" × ")}\u2069`;

export function ModelFileFields({ file, onFile, scale, onScale, up, onUp, size, error, children, extra }: { file: string; onFile: (f: string) => void; scale: string; onScale: (s: string) => void;
  up: "y" | "z"; onUp: (u: "y" | "z") => void; size: number[] | null; error?: string; children?: ReactNode; extra?: ReactNode }) {
  const t = useT();
  const choose = async () => { const path = await pickModelFile(t("plModelPick")); if (path) onFile(path); };
  return <>
    <label><span>{t("plModelFile")}</span>
      <div className="place-model-file"><bdi dir="ltr" className="place-model-name" title={file}>{modelFileName(file)}</bdi>
        <button type="button" className="btn sm place-model-choose" onClick={() => void choose()}>{t("plModelChoose")}</button>{extra}</div></label>
    {children}
    <label><span>{t("plScale")}</span>
      <input className="place-scale" dir="ltr" inputMode="decimal" value={scale} title={t("plScaleHint")} onChange={(e) => onScale(e.target.value)} /></label>
    <p className="hint">{t("plScaleHint")}</p>
    {error ? <p className="hint warn place-model-bad" role="alert">{error}</p>
      : size && <p className="hint place-model-size">{t("plModelSize", { size: metres(size, Number(scale) > 0 ? Number(scale) : 1) })}</p>}
    <div className="seg place-up" role="radiogroup" aria-label={t("plUp")} title={t("plUpHint")}>
      <span className="seg-label">{t("plUp")}</span>
      {(["z", "y"] as const).map((k) => <button key={k} type="button" role="radio" aria-checked={up === k} className={up === k ? "on" : ""} onClick={() => onUp(k)}>{k.toUpperCase()}</button>)}
    </div>
  </>;
}

/** A vehicle's own model in the object's window: those fields, which axis is its front - with a picture that shows it - and what of
 *  it will turn and take the object's colour. */
export function VehicleModelFields({ value, onChange, onRemove, color, run, kindName }: { value: NonNullable<MapObject["model"]>; onChange: (m: NonNullable<MapObject["model"]>) => void;
  onRemove: () => void; color: string; run?: string | null; kindName: string }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const up = value.up ?? "z", heading = value.heading ?? 0, scale = value.scale ?? 1;
  const [typed, setTyped] = useState(String(scale));
  const [info, setInfo] = useState<VehicleModel | { error: string } | null>(null);
  useEffect(() => {
    let live = true;
    api.vehicleModel({ file: value.file, heading, scale: 1, up }, run).then((r) => { if (live) setInfo(r); }, (e: unknown) => { if (live) setInfo({ error: String((e as Error).message ?? e) }); });
    return () => { live = false; };
  }, [value.file, heading, up, run]);
  const mesh = useModelFile(value.file, up, heading);
  const front = frontOf(up, heading), good = info && !("error" in info) ? info : null;
  return (
    <div className="obj-own" data-own-model={good ? "ready" : info ? "bad" : "loading"}>
      <div className="place-form obj-own-fields">
        <ModelFileFields file={value.file} onFile={(file) => onChange({ ...value, file })} scale={typed} up={up}
          onScale={(s) => { setTyped(s); if (Number(s) > 0) onChange({ ...value, scale: Number(s) }); }}
          onUp={(u) => onChange({ ...value, up: u, heading: turnOf(u, u === up && front ? front : "+X") })}
          size={good ? [...good.size] : null} error={info && "error" in info ? info.error : undefined}
          extra={<button type="button" className="btn sm obj-own-remove" title={t("objOwnRemoveHint", { kind: kindName })} onClick={onRemove}>{t("remove")}</button>} />
        <div className="seg obj-own-front" role="radiogroup" aria-label={t("objOwnFront")} title={t("objOwnFrontHint")}>
          <span className="seg-label">{t("objOwnFront")}</span>
          {frontsOf(up).map((k: Front) => <button key={k} type="button" role="radio" dir="ltr" aria-checked={front === k} className={front === k ? "on" : ""} onClick={() => onChange({ ...value, heading: turnOf(up, k) })}>{k.replace("-", "−")}</button>)}
        </div>
      </div>
      <div className="obj-own-side">
        {mesh && !("error" in mesh) && <Preview mesh={mesh} color={color} label={t("objOwnFrontHere")} rtl={lang === "he"} />}
      </div>
      {good && <p className="hint obj-own-facts">{[
        good.parts.length ? t("objOwnParts", { parts: `\u2066${good.parts.join(", ")}\u2069` }) : t("objOwnNoParts"),
        t(good.accent ? "objOwnAccent" : "objOwnColours"),
        ...(good.centred ? [t("objOwnCentred")] : []),
        ...(good.drawn < good.triangles ? [t("objOwnLighter", { n: good.drawn.toLocaleString("en"), of: good.triangles.toLocaleString("en") })] : [])].join(" ")}</p>}
    </div>
  );
}

/** The model from the front, a little above and to its right, with an arrow where its front is: a wrong axis is seen at once. */
function Preview({ mesh, color, label, rtl }: { mesh: MeshData; color: string; label: string; rtl: boolean }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const c = ref.current, g = c?.getContext("2d");
    if (!c || !g) return;
    const W = 220, H = 170, dpr = window.devicePixelRatio || 1;
    c.width = W * dpr; c.height = H * dpr; g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
    const lo = mesh.bounds.min, hi = mesh.bounds.max, mid = lo.map((v, k) => (v + hi[k]) / 2), half = Math.max(1e-9, Math.hypot(...hi.map((v, k) => v - lo[k])) / 2);
    // the view: turned 35 degrees round from the front, 25 degrees down
    const a = (35 * Math.PI) / 180, b = (25 * Math.PI) / 180, k = (H / 2 - 22) / half;
    const see = (e: number, n: number, u: number): [number, number, number] => {
      const x = -(e * Math.cos(a) - n * Math.sin(a)), y = e * Math.sin(a) + n * Math.cos(a);        // (y: towards the eye)
      return [W / 2 + x * k, H / 2 - (u * Math.cos(b) - y * Math.sin(b)) * k, y * Math.cos(b) + u * Math.sin(b)];
    };
    const V = mesh.vertices, P: [number, number, number][] = [];
    for (let i = 0; i < V.length; i += 3) P.push(see(V[i] - mid[0], V[i + 1] - mid[1], V[i + 2] - mid[2]));
    const paint = (at: number) => mesh.parts?.find((p) => at >= p.start && at < p.start + p.count)?.color ?? color;
    const tris: { p: number[]; z: number; at: number }[] = [];
    for (let i = 0; i < mesh.indices.length; i += 3) { const p = [mesh.indices[i], mesh.indices[i + 1], mesh.indices[i + 2]]; tris.push({ p, z: P[p[0]][2] + P[p[1]][2] + P[p[2]][2], at: i }); }
    tris.sort((p, q) => p.z - q.z);
    for (const q of tris) {
      const [A, B, C] = q.p.map((i) => P[i]);
      const u = [B[0] - A[0], B[1] - A[1], (B[2] - A[2]) * k], v = [C[0] - A[0], C[1] - A[1], (C[2] - A[2]) * k];
      const n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]], len = Math.hypot(...n) || 1;
      const lit = 0.45 + 0.55 * Math.abs((n[0] * 0.3 - n[1] * 0.75 + n[2] * 0.6) / len);
      const col = paint(q.at), rgb = [1, 3, 5].map((s) => Math.round(parseInt(col.slice(s, s + 2), 16) * lit));
      g.fillStyle = g.strokeStyle = `rgb(${rgb.join()})`; g.lineWidth = 0.5;
      g.beginPath(); g.moveTo(A[0], A[1]); g.lineTo(B[0], B[1]); g.lineTo(C[0], C[1]); g.closePath(); g.fill(); g.stroke();
    }
    const s0 = see(0, (hi[1] - lo[1]) / 2, 0), s1 = see(0, (hi[1] - lo[1]) / 2 + half * 0.55, 0), dx = s1[0] - s0[0], dy = s1[1] - s0[1], l = Math.hypot(dx, dy) || 1;
    const css = getComputedStyle(c);
    g.strokeStyle = g.fillStyle = css.color; g.lineWidth = 2;
    g.beginPath(); g.moveTo(s0[0], s0[1]); g.lineTo(s1[0], s1[1]); g.stroke();
    g.beginPath(); g.moveTo(s1[0] + (dx / l) * 7, s1[1] + (dy / l) * 7); g.lineTo(s1[0] - (dy / l) * 5, s1[1] + (dx / l) * 5); g.lineTo(s1[0] + (dy / l) * 5, s1[1] - (dx / l) * 5); g.fill();
    g.font = `12px ${css.fontFamily}`; g.direction = rtl ? "rtl" : "ltr"; g.textAlign = "center";
    g.fillText(label, Math.min(W - 26, Math.max(26, s1[0])), Math.min(H - 4, s1[1] + 20));
  }, [mesh, color, label, rtl]);
  return <canvas ref={ref} className="obj-own-preview" style={{ width: 220, height: 170 }} role="img" aria-label={label} />;
}
