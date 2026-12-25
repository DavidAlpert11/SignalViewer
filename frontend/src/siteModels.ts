/* A 3D model the person placed and marked *A structure to keep away from* is part of the site, as one written in a site file
   (backend/svcore/site.py): the server is told of them here, whatever changed them (the dialog, Undo, a session opened,
   My places), and what was judged without them is asked again. */
import { api } from "./api";
import { allPlaces } from "./places";
import { modelFields } from "./placeModel";
import { recordingOf } from "./mapObjects";
import { useApp, type AppState, type Place } from "./store";

/** The marked ones, as the server reads them. One of a site file's own (its id says so) is judged already. */
export const siteModelsOf = (places: Place[]) => places.filter((p) => p.kind === "point" && p.model?.site && !p.id.startsWith("site-"))
  .map((p) => ({ name: p.name, ...modelFields(p.model!), lat: p.lat, lon: p.lon, alt: p.alt, color: p.color, ...(p.model!.clearance ? { clearance: p.model!.clearance } : {}) }));

/** What a person chose for the objects of the maps - a kind, a 3D file of his own - with the recording each is of; the map on
 *  screen first (the server takes the first of an object). */
export function drawnObjects(s: Pick<AppState, "ws" | "runs">) {
  const seen = new Set<string>();
  return [...s.ws.tabs].sort((a, b) => Number(b.id === s.ws.activeTab) - Number(a.id === s.ws.activeTab)).flatMap((tb) => tb.plots).flatMap((p) => p.objects ?? []).flatMap((o) => {
    const run = recordingOf(o.lat, s.runs), kind = o.kindSet || o.kind !== "aircraft" ? o.kind : undefined;
    if (!run || o.aim || !(kind || o.model) || seen.has(o.lat)) return [];
    seen.add(o.lat);
    return [{ run, lat: o.lat, ...(kind ? { kind } : {}), ...(o.model ? { model: modelFields(o.model) } : {}) }];
  });
}
let drawn = "";                                      // (a server that kept running may remember another workspace's: told once at least)
function tellDrawn() {
  const objects = drawnObjects(useApp.getState()), key = JSON.stringify(objects);
  if (key === drawn) return;
  drawn = key;
  void api.objectsDrawn(objects).catch(() => { drawn = ""; });         // (asked again with the next change)
}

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
  useApp.subscribe((s, prev) => {
    if (s.ws.tabs !== prev.ws.tabs || s.runs !== prev.runs) tellDrawn();
    if (s.ws.places !== prev.ws.places || s.myPlaces !== prev.myPlaces) void tell();
  });
}
