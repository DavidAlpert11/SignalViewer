/* How large the models and the rings are drawn now: the camera moves without the time moving */
import { drawnPx, gapOf, isLarger, ringSize } from "../../sceneSize";
import { wholeTint } from "../globe3dParts";
import type { GlobeView } from "./view";

type Widget = import("cesium").CesiumWidget;
type Sized = Pick<GlobeView, "cz" | "scene3" | "live">;

  /** WP: a model is drawn large to be seen - and small again where something else comes closer to it than that: three giants on one spot hid
   *  the miss a person came to see. One vehicle by two sources (its truth and a solution) is not "something else". */
function sizeModels({ cz, scene3, live }: Sized, w: Widget): boolean {
  if (!cz) return false;
  const c = w.camera, H = w.canvas.clientHeight, tan = Math.tan(((c.frustum as import("cesium").PerspectiveFrustum).fovy ?? 0.7) / 2);
  const at = new Map<string, import("cesium").Cartesian2>();
  for (const [id, q] of live.states) { const s = cz.SceneTransforms.worldToWindowCoordinates(w.scene, q.drawn); if (s) at.set(id, s); }
  let changed = false, larger = false;
  for (const [id, m] of scene3.current.models) {
    const base = live.basePx.get(id), q = live.states.get(id), seen = at.has(id);
    if (base === undefined || !q || !seen || !m.show) continue;
    const real = 2 * (live.reaches.get(id) ?? 0) * (H / Math.max(1e-6, 2 * cz.Cartesian3.distance(c.positionWC, q.drawn) * tan));
    const px = base ? Math.round(drawnPx(base, real, gapOf(id, at, live.oneVehicle))) : 0;
    if (Math.abs(m.minimumPixelSize - px) >= 1) { m.minimumPixelSize = px; changed = true; }
    larger ||= isLarger(px, real);
  }
  if (larger !== live.larger) { live.larger = larger; live.onLarger(larger); }
  return changed;
}

/** the rings stand clear of the models as they are drawn now; true: one changed */
export function sizeRings(view: Sized, w: Widget): boolean {
  const { cz, scene3, live } = view;
  const rings = scene3.current.rings, c = w.camera, tan = Math.tan(((c.frustum as import("cesium").PerspectiveFrustum).fovy ?? 0.7) / 2), H = w.canvas.clientHeight, side = Math.min(H, w.canvas.clientWidth);
  let changed = sizeModels(view, w);
  for (const [id, m] of scene3.current.models) {
    if (!cz || !m.ready || !m.show || !m.customShader) continue;
    const px = 2 * m.boundingSphere.radius * (H / Math.max(1e-6, 2 * cz.Cartesian3.distance(c.positionWC, m.boundingSphere.center) * tan)), k = wholeTint(live.still.has(id) ? px : Math.max(px, m.minimumPixelSize));
    const now = m.customShader.uniforms.u_all.value as number;
    if (Math.abs(now - k) > 0.01 || (k !== now && (k === 0 || k === 1))) { m.customShader.setUniform("u_all", k); changed = true; }
  }
  for (let i = 0; cz && rings && i < rings.length; i++) {
    const r = rings.get(i), id = String(r.id).slice(5), m = scene3.current.models.get(id);
    const px = ringSize(m ? live.reaches.get(id) ?? 0 : 0, m?.minimumPixelSize ?? 0, H / Math.max(1e-6, 2 * cz.Cartesian3.distance(c.positionWC, r.position) * tan), side);
    if (r.show !== (px !== null) || (px !== null && Math.abs(r.pixelSize - px) > 1)) { r.show = px !== null; if (px !== null) r.pixelSize = px; changed = true; }
  }
  return changed;
}
