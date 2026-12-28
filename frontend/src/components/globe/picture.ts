/* The view as a picture (drawn here and read back at once - the drawing buffer is not kept) */
import { useEffect } from "react";
import { api } from "../../api";
import { globeImage, globeShot } from "../../globeBridge";
import { useT } from "../../i18n";
import { horizonOf, withSky } from "../../sky";
import { pickPath, useApp } from "../../store";
import type { GlobeView } from "./view";

/** `note`: what must be said on the picture itself. */
export function usePicture({ widgetRef, plot }: GlobeView, note: string) {
  const t = useT(), theme = useApp((s) => s.theme);
  const shot = () => {
    const w = widgetRef.current;
    if (!w || w.isDestroyed()) return null;
    w.scene.requestRender();
    w.render();
    return withSky(w.scene.canvas, horizonOf(w.camera, w.scene.canvas.clientHeight), theme === "dark", note);
  };
  // scale 2: drawn at twice the pixels for a report, then back to the screen's
  const saveImage = async (scale = 1) => {
    const w = widgetRef.current;
    if (!w) return;
    const path = await pickPath({ mode: "save", title: t("saveImage"), exts: [".png"], defaultName: scale > 1 ? "3d-view_hires.png" : "3d-view.png" });
    if (!path) return;
    const was = w.resolutionScale;
    if (scale > 1) { w.resolutionScale = was * scale; w.resize(); }
    const url = shot()!.toDataURL("image/png");
    if (scale > 1) { w.resolutionScale = was; w.resize(); w.scene.requestRender(); }
    try {
      const r = await api.saveImage(path, url);
      useApp.getState().toast({ kind: "info", text: t("savedTo", { path: r.path }) });
    } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
  };
  // 26.U3: the picture and removing the view are in the plot's ⋯ menu (PlotView), not two more buttons here
  useEffect(() => {
    globeImage.set(plot.id, (scale) => { void saveImage(scale); });
    globeShot.set(plot.id, shot);
    return () => { globeImage.delete(plot.id); globeShot.delete(plot.id); };
  });
}
