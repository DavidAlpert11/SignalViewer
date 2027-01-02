/* What the parts of the 3D map share (Globe3D.tsx makes it, each file here draws one thing with it). A new thing on the map = a new file
   here: a hook that takes the view, draws when what it depends on changes, and takes away what it drew. It needs nothing of the others. */
import type { MutableRefObject } from "react";
import type { MovingParts } from "../../api";
import type { FlyTarget } from "../../globeBridge";
import type { MapObject, Place, Plot } from "../../store/model";
import type { C, ObjState, Track3 } from "../globe3dParts";

type Cart = import("cesium").Cartesian3;

export interface Drawn { /** its stretches with no receiver (lost.ts) */ lost?: { t: number[]; pos: import("cesium").Cartesian3[]; line: import("cesium").Polyline }[]; lostWord?: import("cesium").Label; idx: number[]; /** after which of its points it has no place until the next one: no line there */ cuts: Set<number>; pos: import("cesium").Cartesian3[]; full: import("cesium").Polyline | null; part: import("cesium").Polyline | null;
  fullMat: import("cesium").Material | null; label: import("cesium").Label | null;
  /** its name is asked for now (one of a few at one place is written with the others: joinNames) */
  named?: boolean; name?: string; joined?: boolean; mark?: import("cesium").Label;
  recent?: import("cesium").Polyline | null; drop?: import("cesium").Polyline | null; disc?: import("cesium").PointPrimitive | null;
  /** a coloured track: one line per stretch of one colour (a, b: its points in pos), each with its faint whole copy */
  runs?: { a: number; b: number; /** it does not fit the ground here (hidden.ts) */ under: boolean; line: import("cesium").Polyline; faint: import("cesium").Polyline }[] }
// two line collections: the whole tracks (only rebuilt with the data) and the parts shown (change as time passes)

/** The collections of the scene that more than one part draws in or asks about: built once (when the objects or their data change) and only
 *  moved as time passes - rebuilding lines, colours (materials) and labels every frame held playback below 1 fps. */
export interface GlobeParts { models: Map<string, import("cesium").Model>; lines: import("cesium").PolylineCollection | null; parts: import("cesium").PolylineCollection | null;
  /** what the ground hides (hidden.ts): copies of the tracks where something stands before them, and dashed where they do not fit it; those stretches themselves */
  behind: import("cesium").PolylineCollection | null; dashes: import("cesium").PolylineCollection | null; under: import("cesium").PolylineCollection | null;
  labels: import("cesium").LabelCollection | null; links: import("cesium").PolylineCollection | null; linkLabels: import("cesium").LabelCollection | null;
  events: import("cesium").PointPrimitiveCollection | null; eventLabels: import("cesium").LabelCollection | null; placeLabels: import("cesium").LabelCollection | null;
  measure: import("cesium").PolylineCollection | null; measurePts: import("cesium").PointPrimitiveCollection | null;
  ghosts: import("cesium").PointPrimitiveCollection | null;      // U6: each object at the time under the pointer
  drops: import("cesium").PolylineCollection | null; discs: import("cesium").PointPrimitiveCollection | null; recent: import("cesium").PolylineCollection | null; relief: import("cesium").PolylineCollection | null;   // P9, WA-7
  rings: import("cesium").PointPrimitiveCollection | null;       // N7: the primary and the secondary marked
  /** words beside a mark, each to stand where nothing else is written (names.ts) */ notes: import("cesium").Label[]; /** heights written on the tracks (heights.ts), and what was written before them (outcomes.ts) */ heights: import("cesium").Label[]; ends: import("cesium").Label[]; tags: import("cesium").Label[];
  /** the curtain stands on the ground there is now, or is not drawn (relief.ts): asked with the names, a few times a second (names.ts) */ stand: (() => void) | null;
  drawn: Map<string, Drawn>; fitted: boolean }
export const noParts = (): GlobeParts => ({ models: new Map(), lines: null, parts: null, behind: null, dashes: null, under: null, labels: null, links: null, linkLabels: null, events: null, eventLabels: null, placeLabels: null,
  measure: null, measurePts: null, ghosts: null, rings: null, drops: null, discs: null, recent: null, relief: null, notes: [], heights: [], ends: [], tags: [], stand: null, drawn: new Map(), fitted: false });

export type Seen = "angle" | "above" | "side";

/** Where the folded relation chip stands when the fit moved it from its corner (px from the map's edges). */
export type ChipAt = { left?: number; right?: number; top?: number; bottom?: number };

/** What the view knows between one drawing and the next, and its parts tell each other: one object for its whole life, no render of React
 *  when it changes. */
export interface Live {
  /** the terrain version new tiles are asked with (P5) */ terrainV: number;
  /** the time under the pointer over a time plot of this tab (U6), and the view's own time (null: the shared one) */ pointerT: number | null; own: number | null;
  measuring: boolean; places: Place[]; scene: { size: number; near: (p: Pick<Place, "lat" | "lon" | "alt" | "top" | "points">) => boolean };
  /** each object where it was drawn last */ states: Map<string, ObjState>;
  /** what the readout's "from" is measured from (P4) */ from: { name: string; lat: number; lon: number } | null;
  /** the parts of each object that turn, and those of a person's own file that can */ moving: Map<string, MovingParts>; ownModels: WeakMap<object, string[]>;
  /** a model's half size as its file has it, and each object's as drawn (m) */ ownReach: WeakMap<object, number>; reaches: Map<string, number>;
  /** a person's own file on a point that does not move (a building): its true size at every distance, and never hidden */ still: Set<string>;
  /** a model's least size on the screen, before what stands beside it is asked; whether one is drawn larger than it is */ basePx: Map<string, number>; larger: boolean; onLarger: (v: boolean) => void; onChip: (at: ChipAt | null) => void;
  /** the pairs that are one vehicle (tracks.ts) */ oneVehicle: Set<string>;
  /** where the objects would come down now (comesDown.ts): Fit has them in view */ down: Cart[];
  /** the heights of a point aimed at that has none of its own */ aimHeights: Map<string, Float64Array | null>;
  /** where each distance stood last (null: no place), from the start of the next draw */ distanceAt: Map<string, { dx: number; dy: number } | null>;
  /** the dashed line material of each colour, made once (a new material per frame is costly) */ linkMats: Map<string, import("cesium").Material>;
  /** dragged off the object the camera is on: this far from it (m), until Back to following */ offBy: { e: number; n: number } | null;
  /** Track up was just chosen: from straight above to begin with */ upFresh: boolean;
  /** N6: a change of camera mode or of the object it is on flies there (FLY_MS) instead of jumping */ fly: { t0: number; fresh: boolean; raf: number; start: { pos: Cart; dir: Cart; up: Cart } | null } | null;
  /** a flight of Cesium's is on (flight.ts): the camera to its end at once, or left where it is */ flight: { land: () => void; stop: () => void } | null;
  /** P7: a flight set the camera free itself - no blend from the old mode */ ownFlight: boolean;
  sunMs: number;
  /** MAP-1 (ease.ts): when the time or the camera moved last (performance.now), whether the effects are lighter for it now, and the scene drawn again */ movedAt: number; lighter: boolean; redraw: () => void;
  /** the moment drawn last */ shownT: number | null;
  /** the map's own tiles have been here once; the tracks were read; the camera stands where it begins (on them, or there is nothing to fit) */ mapIn: boolean; tracksRead: boolean; framed: boolean;
  /** how the next Fit looks at the tracks, and whether it flies there (P9: every one but the first) */ seen: Seen; fitFlies: boolean;
  /** the object a double-click was on (Cesium's handler runs first) */ dblObj: string | null;
  pick: (id: string, second: boolean) => void; focus: () => void;
}
export const newLive = (seen: Seen): Live => ({ terrainV: 0, pointerT: null, own: null, measuring: false, places: [], scene: { size: 0, near: () => true }, states: new Map(), from: null, moving: new Map(),
  ownModels: new WeakMap(), ownReach: new WeakMap(), reaches: new Map(), still: new Set(), basePx: new Map(), larger: false, onLarger: () => {}, onChip: () => {}, oneVehicle: new Set(), down: [], aimHeights: new Map(), distanceAt: new Map(),
  linkMats: new Map(), offBy: null, upFresh: false, fly: null, flight: null, ownFlight: false, sunMs: NaN, movedAt: -1e9, lighter: false, redraw: () => {}, shownT: null, mapIn: false, tracksRead: false, framed: false, seen, fitFlies: false, dblObj: null, pick: () => {}, focus: () => {} });

export interface GlobeView {
  /** CesiumJS, once it is loaded */ cz: C | null;
  widgetRef: MutableRefObject<import("cesium").CesiumWidget | null>;
  scene3: MutableRefObject<GlobeParts>;
  /** the scene drawn again for the time there is now */ updateRef: MutableRefObject<() => void>;
  live: Live;
  plot: Plot;
  /** the objects drawn, and every one of the plot (a borrowed attitude is looked up there) */ objects: MapObject[]; allObjs: MapObject[];
  /** change when an object's signals, or its look, change */ objKey: string; objLook: string;
  tracks: Record<string, Track3>;
  /** a clean picture: tracks, vehicles, what they aim at */ clean: boolean;
  /** no graphics card: what costs is not drawn */ lightMode: boolean;
}
export type FlyTo = (to: FlyTarget) => void;
