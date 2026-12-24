/* A 3D model the person placed and marked *A structure to keep away from* is part of the site, as one written in a site file
   (backend/svcore/site.py): the server is told of them here, whatever changed them (the dialog, Undo, a session opened,
   My places), and what was judged without them is asked again. */
import { api } from "./api";
import { allPlaces } from "./places";
import { modelFields } from "./placeModel";
import { useApp, type Place } from "./store";

/** The marked ones, as the server reads them. One of a site file's own (its id says so) is judged already. */
export const siteModelsOf = (places: Place[]) => places.filter((p) => p.kind === "point" && p.model?.site && !p.id.startsWith("site-"))
  .map((p) => ({ name: p.name, ...modelFields(p.model!), lat: p.lat, lon: p.lon, alt: p.alt, color: p.color, ...(p.model!.clearance ? { clearance: p.model!.clearance } : {}) }));

let told: string | null = null;
async function tell() {
  const models = siteModelsOf(allPlaces()), key = JSON.stringify(models);
  if (key === told) return;
  const first = told === null;
  told = key;
  try {
    await api.siteModels(models);
    if (!first || models.length) useApp.setState((s) => ({ chainOf: {}, siteModelsKey: s.siteModelsKey + 1 }));
  } catch (e) { useApp.getState().toast({ kind: "error", text: (e as Error).message }); }
}

export function watchSiteModels(): void {
  void tell();
  useApp.subscribe((s, prev) => { if (s.ws.places !== prev.ws.places || s.myPlaces !== prev.myPlaces) void tell(); });
}
