/* The places of the session and the person's own */
import { type MutableRefObject, useEffect, useRef } from "react";
import { visualOrder } from "../../mapObjects";
import { cornerNormals, requestMesh } from "../../placeModel";
import { placeIconSvg } from "../../places";
import { poleOf } from "../../sceneSize";
import type { Place } from "../../store";
import { terrainAt } from "../globe3dParts";
import type { GlobeView } from "./view";

export function usePlacesDrawn({ cz, widgetRef, clean, lightMode }: GlobeView, { placesRef, placesKey, meshVer, pole, near }: { placesRef: MutableRefObject<Place[]>; placesKey: string; meshVer: number; pole: number; near: (p: Place) => boolean }) {
  /* P7: the places - a point is its icon on a thin pole from the ground, with its name; a line / an area is
     draped on the ground (ground primitives; in the light mode, for the frame rate, plain lines 2 m over the
     ground the terrain has under each vertex) */
  const placeGfx = useRef<{ bills: import("cesium").BillboardCollection | null; labels: import("cesium").LabelCollection | null;
    poles: import("cesium").PolylineCollection | null; ground: (import("cesium").Primitive | import("cesium").GroundPrimitive | import("cesium").GroundPolylinePrimitive)[] }>({ bills: null, labels: null, poles: null, ground: [] });
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w) return;
    const G = placeGfx.current;
    for (const c of [G.bills, G.labels, G.poles]) if (c) w.scene.primitives.remove(c);
    for (const g of G.ground) w.scene.primitives.remove(g);
    G.ground = [];
    G.bills = w.scene.primitives.add(new cz.BillboardCollection());
    G.labels = w.scene.primitives.add(new cz.LabelCollection());
    G.poles = w.scene.primitives.add(new cz.PolylineCollection());
    const font = `600 12px ${getComputedStyle(document.body).fontFamily}`;
    const ground = (lat: number, lon: number) => terrainAt(cz, w, lat, lon) ?? 0;
    const bodies: string[] = [];
    const models: string[] = [];
    for (const p of placesRef.current) {
      const col = cz.Color.fromCssColorString(p.color || "#d29922");
      if (p.kind === "point") {
        const h = p.alt ?? ground(p.lat, p.lon);
        const ms = requestMesh(p);
        if (ms?.status === "ready") {
          // a 3D model: one primitive, vertices in local east-north-up metres about the origin (both faces drawn -
          // CAD normals are unreliable; the normals are computed here, faced to the camera for the light)
          try {
            const { mesh } = ms;
            const pos = new Float64Array(mesh.vertices);
            const sphere = cz.BoundingSphere.fromVertices(mesh.vertices);
            // IN6: a model with colours (its materials) - a geometry instance per colour; else one in the place's colour
            const parts = mesh.parts?.length ? mesh.parts : [{ color: "", start: 0, count: mesh.indices.length }];
            const corners = (pt: (typeof parts)[number]) => {
              const c = cornerNormals(mesh, pt.start, pt.count);
              return c && new cz.Geometry({ attributes: { position: new cz.GeometryAttribute({ componentDatatype: cz.ComponentDatatype.DOUBLE, componentsPerAttribute: 3, values: c.positions }),
                normal: new cz.GeometryAttribute({ componentDatatype: cz.ComponentDatatype.FLOAT, componentsPerAttribute: 3, values: c.normals }) } as unknown as import("cesium").GeometryAttributes,
                indices: Uint32Array.from({ length: pt.count }, (_, i) => i), primitiveType: cz.PrimitiveType.TRIANGLES, boundingSphere: sphere });
            };
            const instances = parts.map((pt) => new cz.GeometryInstance({
              geometry: corners(pt) ?? cz.GeometryPipeline.computeNormal(new cz.Geometry({
                attributes: { position: new cz.GeometryAttribute({ componentDatatype: cz.ComponentDatatype.DOUBLE, componentsPerAttribute: 3, values: pos }) } as unknown as import("cesium").GeometryAttributes,
                indices: new Uint32Array(mesh.indices.slice(pt.start, pt.start + pt.count)), primitiveType: cz.PrimitiveType.TRIANGLES, boundingSphere: sphere })),
              attributes: { color: cz.ColorGeometryInstanceAttribute.fromColor(pt.color ? cz.Color.fromCssColorString(pt.color) : col) } }));
            G.ground.push(w.scene.primitives.add(new cz.Primitive({
              geometryInstances: instances,
              appearance: new cz.PerInstanceColorAppearance({ translucent: false, closed: false, faceForward: true }),
              modelMatrix: cz.Transforms.eastNorthUpToFixedFrame(cz.Cartesian3.fromDegrees(p.lon, p.lat, h)),
              asynchronous: false, compressVertices: false })));
            models.push(p.name);
            ((window as unknown as { __svModelParts?: Record<string, number> }).__svModelParts ??= {})[p.name] = instances.length;   // for tests
            G.labels!.add({ position: cz.Cartesian3.fromDegrees(p.lon, p.lat, h + mesh.bounds.max[2] + 2), text: visualOrder(p.name), font, fillColor: cz.Color.WHITE,
              outlineColor: cz.Color.fromCssColorString("#0b1118"), outlineWidth: 3, style: cz.LabelStyle.FILL_AND_OUTLINE, verticalOrigin: cz.VerticalOrigin.BOTTOM,
              disableDepthTestDistance: Number.POSITIVE_INFINITY, translucencyByDistance: new cz.NearFarScalar(5e4, 1, 4e5, 0) });
            continue;
          } catch { /* a mesh the GPU cannot take: the pin below */ }
        }
        const base = cz.Cartesian3.fromDegrees(p.lon, p.lat, h), top = cz.Cartesian3.fromDegrees(p.lon, p.lat, h + (near(p) ? pole : poleOf(0)));     // the icon stands this high over its point
        G.poles!.add({ positions: [base, top], width: 1.5, material: cz.Material.fromType("Color", { color: col.withAlpha(0.85) }) });
        G.bills!.add({ id: `place-${p.id}`, position: top, image: placeIconSvg(p.icon, p.color, 48), width: 26, height: 26,
          verticalOrigin: cz.VerticalOrigin.BOTTOM, disableDepthTestDistance: Number.POSITIVE_INFINITY });
        G.labels!.add({ position: top, text: visualOrder(p.name), font, fillColor: cz.Color.WHITE, outlineColor: cz.Color.fromCssColorString("#0b1118"),
          outlineWidth: 3, style: cz.LabelStyle.FILL_AND_OUTLINE, pixelOffset: new cz.Cartesian2(16, -14), verticalOrigin: cz.VerticalOrigin.CENTER,
          disableDepthTestDistance: Number.POSITIVE_INFINITY, translucencyByDistance: new cz.NearFarScalar(5e4, 1, 4e5, 0) });
      } else if (p.points && p.points.length > 1) {
        const area = p.kind === "area";
        const deg = p.points.flatMap(([a, b]) => [b, a]);
        let labelH: number | null = null;
        if (area && p.top !== undefined && p.points.length > 2) {
          // IN2: a body - an extruded footprint from its base (or the ground) up to its top, with its outline
          const base = p.alt ?? ground(p.points[0][0], p.points[0][1]);
          const hier = new cz.PolygonHierarchy(cz.Cartesian3.fromDegreesArray(deg));
          const heights = { polygonHierarchy: hier, height: base, extrudedHeight: p.top, perPositionHeight: false };
          try {
            G.ground.push(w.scene.primitives.add(new cz.Primitive({
              geometryInstances: new cz.GeometryInstance({ geometry: new cz.PolygonGeometry(heights),
                attributes: { color: cz.ColorGeometryInstanceAttribute.fromColor(col.withAlpha(0.55)) } }),
              appearance: new cz.PerInstanceColorAppearance({ translucent: true, closed: true }), asynchronous: false })));
            G.ground.push(w.scene.primitives.add(new cz.Primitive({
              geometryInstances: new cz.GeometryInstance({ geometry: new cz.PolygonOutlineGeometry(heights),
                attributes: { color: cz.ColorGeometryInstanceAttribute.fromColor(col) } }),
              appearance: new cz.PerInstanceColorAppearance({ flat: true }), asynchronous: false })));
            bodies.push(p.name);
            labelH = p.top + 2;
          } catch { /* a degenerate shape: left out */ }
        }
        if (labelH !== null) { /* drawn as a body above */ }
        else if (lightMode) {
          const pos = p.points.map(([a, b]) => cz.Cartesian3.fromDegrees(b, a, ground(a, b) + 2));
          G.poles!.add({ positions: area ? [...pos, pos[0]] : pos, width: 2.5, material: cz.Material.fromType("Color", { color: col }) });
        } else {
          try {
            G.ground.push(w.scene.primitives.add(new cz.GroundPolylinePrimitive({
              geometryInstances: new cz.GeometryInstance({ geometry: new cz.GroundPolylineGeometry({ positions: cz.Cartesian3.fromDegreesArray(deg), width: 3, loop: area }),
                attributes: { color: cz.ColorGeometryInstanceAttribute.fromColor(col) } }),
              appearance: new cz.PolylineColorAppearance() })));
            if (area) G.ground.push(w.scene.primitives.add(new cz.GroundPrimitive({
              geometryInstances: new cz.GeometryInstance({ geometry: new cz.PolygonGeometry({ polygonHierarchy: new cz.PolygonHierarchy(cz.Cartesian3.fromDegreesArray(deg)) }),
                attributes: { color: cz.ColorGeometryInstanceAttribute.fromColor(col.withAlpha(0.2)) } }),
              appearance: new cz.PerInstanceColorAppearance({ flat: true, translucent: true }) })));
          } catch { /* a degenerate shape: left out */ }
        }
        const mid = p.points[Math.floor(p.points.length / 2)];
        G.labels!.add({ position: cz.Cartesian3.fromDegrees(mid[1], mid[0], labelH ?? ground(mid[0], mid[1]) + 5), text: visualOrder(p.name), font, fillColor: cz.Color.WHITE,
          outlineColor: cz.Color.fromCssColorString("#0b1118"), outlineWidth: 3, style: cz.LabelStyle.FILL_AND_OUTLINE,
          disableDepthTestDistance: Number.POSITIVE_INFINITY, translucencyByDistance: new cz.NearFarScalar(5e4, 1, 4e5, 0) });
      }
    }
    G.labels!.show = !clean;
    (window as unknown as { __svBodiesDrawn?: string[] }).__svBodiesDrawn = bodies;   // for tests
    (window as unknown as { __svModelsDrawn?: string[] }).__svModelsDrawn = models;     // for tests: the 3D models whose mesh is in the scene
    (window as unknown as { __svPlacesDrawn?: string[] }).__svPlacesDrawn = placesRef.current.map((p) => p.name);   // for tests
    w.scene.requestRender();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, placesKey, lightMode, meshVer, pole, clean]);
  return placeGfx;
}
