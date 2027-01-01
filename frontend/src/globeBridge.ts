/* 26.U3: what a 3D view can do from its plot's ⋯ menu - the picture of the view is drawn by Cesium
   inside Globe3D (a lazy-loaded part), so it registers its own "save image" here by plot id. */
export const globeImage = new Map<string, (scale: number) => void>();
/** The whole track from straight above, north up, or from its side (the bar's cameras; Ctrl+K), by plot id. */
export const mapSeen = new Map<string, (from: "above" | "side") => void>();

/** P7: what a Map can do for the Places panel, registered by Globe3D by
 *  plot id - fly the camera to a place or a saved view, the camera as it is now (Save this view), an object's
 *  position at the cursor (Mark this spot). */
export interface FlyTarget { lat: number; lon: number; alt?: number; heading?: number; pitch?: number; range?: number }
export const mapFly = new Map<string, (to: FlyTarget) => void>();
export const mapCameraNow = new Map<string, () => FlyTarget | null>();
/** INS-L: the ground in the middle of the view - where a new 3D model is put (the camera itself stands far from it). */
export const mapLook = new Map<string, () => { lat: number; lon: number } | null>();
export const mapObjectAt = new Map<string, (objectId: string) => { lat: number; lon: number; alt: number | null } | null>();
/** The map's tools that live in the view alone: a clock of its own, measuring, the curtain (on or off as it is seen; Ctrl+K). */
export const mapTool = new Map<string, { ownTime: () => void; measure: () => void; curtain: () => void }>();

/** A map's view as it is now, with its sky and what must be said on it (a saved picture, a plot dragged out of the window). */
export const globeShot = new Map<string, () => HTMLCanvasElement | null>();
