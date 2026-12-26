/* What the parts of the 3D map share (Globe3D.tsx makes it, each file here draws one thing with it). A new thing on the map = a new file
   here: a hook that takes the view, draws when what it depends on changes, and takes away what it drew. It needs nothing of the others. */
import type { MutableRefObject } from "react";
import type { MapObject, Plot } from "../../store/model";
import type { C, Track3 } from "../globe3dParts";

export interface Drawn { idx: number[]; /** after which of its points it has no place until the next one: no line there */ cuts: Set<number>; pos: import("cesium").Cartesian3[]; full: import("cesium").Polyline | null; part: import("cesium").Polyline | null;
  fullMat: import("cesium").Material | null; label: import("cesium").Label | null;
  /** its name is asked for now (one of a few at one place is written with the others: joinNames) */
  named?: boolean; name?: string; joined?: boolean; mark?: import("cesium").Label;
  recent?: import("cesium").Polyline | null; drop?: import("cesium").Polyline | null; disc?: import("cesium").PointPrimitive | null;
  /** a coloured track: one line per stretch of one colour (a, b: its points in pos), each with its faint whole copy */
  runs?: { a: number; b: number; line: import("cesium").Polyline; faint: import("cesium").Polyline }[] }
// two line collections: the whole tracks (only rebuilt with the data) and the parts shown (change as time passes)

/** The collections of the scene that more than one part draws in or asks about. */
export interface GlobeParts { models: Map<string, import("cesium").Model>; lines: import("cesium").PolylineCollection | null; parts: import("cesium").PolylineCollection | null;
  labels: import("cesium").LabelCollection | null; links: import("cesium").PolylineCollection | null; linkLabels: import("cesium").LabelCollection | null;
  events: import("cesium").PointPrimitiveCollection | null; eventLabels: import("cesium").LabelCollection | null;
  measure: import("cesium").PolylineCollection | null; measurePts: import("cesium").PointPrimitiveCollection | null;
  ghosts: import("cesium").PointPrimitiveCollection | null;      // U6: each object at the time under the pointer
  drops: import("cesium").PolylineCollection | null; discs: import("cesium").PointPrimitiveCollection | null; recent: import("cesium").PolylineCollection | null; relief: import("cesium").PolylineCollection | null;   // P9, WA-7
  rings: import("cesium").PointPrimitiveCollection | null;       // N7: the primary and the secondary marked
  drawn: Map<string, Drawn>; fitted: boolean }

export interface GlobeView {
  /** CesiumJS, once it is loaded */ cz: C | null;
  widgetRef: MutableRefObject<import("cesium").CesiumWidget | null>;
  scene3: MutableRefObject<GlobeParts>;
  /** the scene drawn again for the time there is now */ updateRef: MutableRefObject<() => void>;
  plot: Plot;
  /** the objects drawn, and every one of the plot (a borrowed attitude is looked up there) */ objects: MapObject[]; allObjs: MapObject[];
  /** change when an object's signals, or its look, change */ objKey: string; objLook: string;
  tracks: Record<string, Track3>;
  /** a clean picture: tracks, vehicles, what they aim at */ clean: boolean;
  /** no graphics card: what costs is not drawn */ lightMode: boolean;
}
