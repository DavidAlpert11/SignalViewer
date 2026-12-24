import { useEffect, useRef, useState } from "react";
import { useApp } from "../store";
import type { C } from "./globe3dParts";

/** Seen from above the 3D map is read as a map on paper: a scale bar and where north is (only then - at an angle every metre
 *  has its own length). `onAbove`: the camera came to look straight down, or no longer does. */
export default function MapScale({ cz, widget, onAbove }: { cz: C; widget: import("cesium").CesiumWidget; onAbove: (on: boolean) => void }) {
  const imperial = useApp((s) => s.mapPrefs.units === "imperial");
  const [bar, setBar] = useState<{ w: number; text: string; north: number } | null>(null);
  const told = useRef("");
  useEffect(() => {
    told.current = "";
    const look = () => {
      const c = widget.camera, at = c.positionCartographic, h = widget.canvas.clientHeight;
      const down = !!at && cz.Math.toDegrees(c.pitch) < -80;
      let next: typeof bar = null;
      if (down && h) {
        const dist = Math.max(1, at.height - (widget.scene.globe.getHeight(at) ?? 0));
        const fovy = (c.frustum as import("cesium").PerspectiveFrustum).fovy ?? 0.7;
        next = { ...scaleOf((2 * dist * Math.tan(fovy / 2)) / h, imperial), north: Math.round(-cz.Math.toDegrees(c.heading)) };
      }
      const key = JSON.stringify([down, next]);
      if (key === told.current) return;                     // (after every frame: React hears only a change)
      told.current = key;
      setBar(next);
      onAbove(down);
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

/** The longest round length (1, 2, 5 x 10^k) of at most 110 px, at `mpp` metres a pixel. */
export function scaleOf(mpp: number, imperial: boolean): { w: number; text: string } {
  const [small, big] = imperial ? [["ft", 0.3048], ["NM", 1852]] as const : [["m", 1], ["km", 1000]] as const;
  const [name, unit] = mpp * 110 >= big[1] ? big : small;
  const most = (mpp * 110) / unit, k = 10 ** Math.floor(Math.log10(most)), n = [5, 2, 1].map((f) => f * k).find((v) => v <= most * (1 + 1e-9)) ?? k;
  return { w: Math.round((n * unit) / mpp), text: `${Number(n.toPrecision(1))} ${name}` };
}
