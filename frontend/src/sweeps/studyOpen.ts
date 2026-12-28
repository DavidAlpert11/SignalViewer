/* W14 / W18: a study file to open in the Sweeps area's *Common parameters* panel, asked from outside the
   area (the welcome screen's cards, a file opened from outside). The panel takes it when it shows. */
import { showRunsPage } from "./runsPage";
import { useApp } from "../store";

let pending: { path: string; demo: boolean } | null = null;
const listeners = new Set<() => void>();

/** Open this .svstudy.json as the Sweeps area's study (demo: the smart-sweep demo's view). */
export function requestStudy(path: string, demo = false): void {
  pending = { path, demo };
  showRunsPage(false);
  useApp.setState({ area: "sweeps" });
  for (const f of listeners) f();
}

/** The study asked for, once (the panel calls it when it mounts and when told). */
export function takeStudy(): { path: string; demo: boolean } | null {
  const p = pending;
  pending = null;
  return p;
}

export function onStudyRequest(f: () => void): () => void {
  listeners.add(f);
  return () => { listeners.delete(f); };
}

// the e2e tests open a study the way the welcome card does
(window as unknown as { __svRequestStudy: unknown }).__svRequestStudy = requestStudy;

/* SC: a place of the area asked for from outside it (Ctrl+K's "Scenarios for each proposed point"): the area opens
   Next runs and the control there takes the request when it shows. */
let place: string | null = null;
const placeListeners = new Set<() => void>();

export function requestPlace(p: string): void {
  place = p;
  showRunsPage(false);
  useApp.setState({ area: "sweeps" });
  for (const f of placeListeners) f();
}

/** True once for the place asked for (and forgotten then). */
export function takePlace(p: string): boolean {
  if (place !== p) return false;
  place = null;
  return true;
}
export const placeAsked = (): string | null => place;

export function onPlaceRequest(f: () => void): () => void {
  placeListeners.add(f);
  return () => { placeListeners.delete(f); };
}
