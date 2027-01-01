/* The objects' 3D models, and the collections everything of theirs is drawn in: made again when the objects change, only moved as time
   passes (moment.ts) */
import { useEffect } from "react";
import { derivedAttitude } from "../../mapObjects";
import { ownGlb } from "../../ownVehicle";
import type { MapObject } from "../../store";
import { bodyTint, HALO, MODEL_PX } from "../globe3dParts";
import { makeHidden } from "./hidden";
import { keepApart } from "./names";
import type { GlobeView } from "./view";

export function useModels(view: GlobeView, { kindOf, setpoints }: { kindOf: (o: MapObject) => string; setpoints: string }) {
  const { cz, widgetRef, scene3, updateRef, live, objects, allObjs, objKey, objLook } = view;
  /* models (one per object; rebuilt when the objects change) */
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w) return;
    const S = scene3.current;
    for (const m of S.models.values()) w.scene.primitives.remove(m);
    S.models.clear();
    if (S.lines) w.scene.primitives.remove(S.lines);
    if (S.parts) w.scene.primitives.remove(S.parts);
    if (S.labels) w.scene.primitives.remove(S.labels);
    for (const c of [S.behind, S.under]) if (c) w.scene.primitives.remove(c);
    makeHidden(cz, w, S);
    S.lines = w.scene.primitives.add(new cz.PolylineCollection());
    S.parts = w.scene.primitives.add(new cz.PolylineCollection());
    if (S.links) w.scene.primitives.remove(S.links);
    if (S.linkLabels) w.scene.primitives.remove(S.linkLabels);
    S.links = w.scene.primitives.add(new cz.PolylineCollection());
    S.linkLabels = w.scene.primitives.add(new cz.LabelCollection());
    S.labels = w.scene.primitives.add(new cz.LabelCollection());
    const offDeclutter = keepApart(view, w);             // removed with the models (one per view)
    if (S.ghosts) w.scene.primitives.remove(S.ghosts);
    S.ghosts = w.scene.primitives.add(new cz.PointPrimitiveCollection());
    if (S.rings) w.scene.primitives.remove(S.rings);
    S.rings = w.scene.primitives.add(new cz.PointPrimitiveCollection());
    // P9: each object reads in space - a drop line to the ground, a soft dark disc under it, its last 10 s
    for (const c of [S.drops, S.discs, S.recent]) if (c) w.scene.primitives.remove(c);
    S.drops = w.scene.primitives.add(new cz.PolylineCollection());
    S.discs = w.scene.primitives.add(new cz.PointPrimitiveCollection());
    S.recent = w.scene.primitives.add(new cz.PolylineCollection());
    let alive = true;
    (async () => {
      for (const o of objects) {
        if (o.aim) continue;                              // N10: a point aimed at has no model - a mark (update)
        let ownUrl = "";                                   // given back when the model is read, or when it will not be
        try {
          const own = o.model ? await ownGlb(o) : null;      // a person's own file; it cannot be read: said once, the kind's model
          ownUrl = own?.url ?? "";
          if (!alive || w.isDestroyed()) return;
          const m = await cz.Model.fromGltfAsync({
            id: o.id,                                       // N7: a click on it picks it (scene.pick)
            url: own?.url ?? `/models/${kindOf(o)}.glb`, minimumPixelSize: Math.round((o.size ?? 26) * MODEL_PX), maximumScale: 50000,
            forwardAxis: cz.Axis.X,
            shadows: cz.ShadowMode.ENABLED,                 // P9
            // N5: an attitude not its own (from motion, borrowed) - see-through
            // (a car or a ship goes where it points: its course is its heading, nothing to doubt)
            ...(derivedAttitude(o, allObjs) && !["vehicle", "ship"].includes(kindOf(o))
              ? { color: cz.Color.fromCssColorString(o.color).withAlpha(0.5), colorBlendMode: cz.ColorBlendMode.MIX, colorBlendAmount: 0.75, silhouetteColor: cz.Color.WHITE.withAlpha(0.85), silhouetteSize: HALO }
              : { customShader: bodyTint(cz, o.color),
                // a light edge, as the track's; not on a solution that flies inside the truth: two edges there were one white blot
                ...(o.track === "dash" ? {} : { silhouetteColor: cz.Color.fromCssColorString(o.color), silhouetteSize: HALO }) }),
          });
          if (!alive || w.isDestroyed()) return;
          m.show = false;
          m.readyEvent.addEventListener(() => updateRef.current());       // its own size is known only now
          if (own) { live.ownModels.set(m, own.parts); ownUrl = ""; m.readyEvent.addEventListener(() => URL.revokeObjectURL(own.url)); }
          w.scene.primitives.add(m);
          S.models.set(o.id, m);
        } catch { /* model file missing: the object shows as its track and name */ } finally { if (ownUrl) URL.revokeObjectURL(ownUrl); }
      }
      if (alive) updateRef.current();
    })();
    return () => { alive = false; if (!w.isDestroyed()) offDeclutter(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, objKey, objLook, setpoints]);
}
