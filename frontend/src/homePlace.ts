/* Where the work on the screen is on the disk: the file dialogs open there. The area says it (Sweeps: the study's folder). */
import { useApp } from "./store";
import type { AreaId } from "./areas";

const places: Partial<Record<AreaId, () => string | null>> = {};
export function registerPlace(area: AreaId, f: () => string | null): void { places[area] = f; }
export const homePlace = (): string | null => places[useApp.getState().area]?.() ?? null;
