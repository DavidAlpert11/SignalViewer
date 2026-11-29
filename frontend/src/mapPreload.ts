/* UR18 (two reviewers, 2026-11-29: a map example took 1.0-1.8 s to show its map): the map's code (Globe3D and CesiumJS,
   lazy chunks - never in the main bundle) is fetched as soon as a map is coming - the pointer on a map example's card,
   or a template with a map being opened - instead of only once the plot is drawn. */
export const loadGlobe = () => import("./components/Globe3D");

let started = false;
export function preloadMap(): void {
  if (started) return;
  started = true;
  void loadGlobe().then(() => import("./components/globe3dParts")).then((p) => p.loadCesium()).catch(() => { started = false; });
}
