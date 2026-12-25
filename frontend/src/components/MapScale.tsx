import { useEffect, useRef, useState } from "react";
import { scaleOf } from "../mapDefaults";
import { useApp } from "../store";
import type { C } from "./globe3dParts";

/** Seen from above the 3D map is read as a map on paper: a scale bar and where north is (only then - at an angle every metre
 *  has its own length). `onAbove`: the camera came to look straight down, or level from the side, or no longer does. */
export default function MapScale({ cz, widget, onAbove }: { cz: C; widget: import("cesium").CesiumWidget; onAbove: (down: boolean, level: boolean) => void }) {
  const imperial = useApp((s) => s.mapPrefs.units === "imperial");
  const lang = useApp((s) => s.lang);
  const [bar, setBar] = useState<{ w: number; text: string; north: number } | null>(null);
  const told = useRef("");
  useEffect(() => {
    told.current = "";
    const look = () => {
      const c = widget.camera, at = c.positionCartographic, h = widget.canvas.clientHeight;
      const pitch = cz.Math.toDegrees(c.pitch), down = !!at && pitch < -80, level = !!at && pitch > -14;
      let next: typeof bar = null;
      if (down && h) {
        const dist = Math.max(1, at.height - (widget.scene.globe.getHeight(at) ?? 0));
        const fovy = (c.frustum as import("cesium").PerspectiveFrustum).fovy ?? 0.7;
        next = { ...scaleOf((2 * dist * Math.tan(fovy / 2)) / h, imperial, lang), north: Math.round(-cz.Math.toDegrees(c.heading)) };
      }
      const key = JSON.stringify([down, level, next]);
      if (key === told.current) return;                     // (after every frame: React hears only a change)
      told.current = key;
      setBar(next);
      onAbove(down, level);
    };
    look();
    return widget.scene.postRender.addEventListener(look);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, widget, imperial]);
  if (!bar) return null;
  return (
    <div className="map-scale" dir="ltr">
      <span className="map-north" aria-hidden="true"><i style={{ transform: `rotate(${bar.north}deg)` }}>▲</i>N</span>
      <span className="map-scale-bar" style={{ width: bar.w }}>{bar.text}</span>
    </div>
  );
}
