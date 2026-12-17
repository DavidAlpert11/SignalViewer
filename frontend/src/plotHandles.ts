/* DS2: each plot's menu parts, for the registry's plot commands (commands.ts: plot-view, plot-csv, plot-copyimg...) -
   Ctrl+K acts on the active plot with the same items its ⋯ menu shows. PlotView keeps its entry current (as
   globeBridge's maps do); an unmounted plot has none. */
import type { MenuItem } from "./store";

export interface PlotHandle {
  view: () => MenuItem[]; lines: () => MenuItem[]; thisPlot: () => MenuItem[]; share: () => MenuItem[]; exports: () => MenuItem[];
  copyImage: () => void;
  /** a map whose objects draw the track: show the plain Lat / Lon pickers (null: shown already, or not such a map) */
  geoTrack: (() => void) | null;
}
export const plotHandles = new Map<string, PlotHandle>();
