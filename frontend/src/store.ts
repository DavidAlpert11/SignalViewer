/* ----------------------------------------------------------------------------
   The app's state and the actions on it - the one place to import them from.
   Split by area under store/ (T42): model (the workspace's types), slices/ (the state by area:
   workspace + undo, data, view, live, ui), state (useApp), selectors (reading helpers) and
   actions/ (plots, layout, view, notes). Every workspace change goes through `commit`, which
   records it for Undo / Redo. Signals are referenced by stable ids "<runId>/<name>", never by index.
---------------------------------------------------------------------------- */
import { layoutActions } from "./store/actions/layout";
import { noteActions } from "./store/actions/notes";
import { plotActions } from "./store/actions/plots";
import { placeActions } from "./store/actions/places";
import { profileActions } from "./store/actions/profile";   // D14
import { viewActions } from "./store/actions/view";

export * from "./store/model";
export * from "./store/types";
export {
  activeTab, plotHasContent, tabHasContent, rangeKey, yRangeKey, recordingExtent, shownSpan, mapSpan, mapGhost, withTailPreview, tailToPos, posToTail, TAIL_STEPS, fileLabel, signalName,
  newPlotSignal, styledSignal, DEFAULT_LINE_WIDTH, nextColor, colorAllocator, colorLines, colorLinesQuietly, fileMark, fileMarks, showFileTags, placePlot, tabFullMessage, fitLayout, pickPath, pickPaths, alwaysState, laneScope, type LaneScope, onTimeAxis, tabBandLanes
} from "./store/selectors";
export { useApp, type AppState } from "./store/state";
export { setInspectorByUser } from "./store/inspector";
export { undoHooks } from "./store/slices/workspace";

/** Every action, under the names they always had (`actions.addSignal`, `actions.goToTime`...). */
export const actions = { ...plotActions, ...layoutActions, ...viewActions, ...noteActions, ...placeActions, ...profileActions };
// W4 (MR): the colour rule's helpers
export { nameColour, keepsColour, recordingLook, comparesRecordings, AUTO_STYLES, shownPlot, plotNumber, isHiddenRec, gridCells, coveredCells, nextPlotSel, type GridCell } from "./store/selectors";
// ANB (F13): a signal's name apart from its unit - "the same signal" in another recording (peers.ts sameIn)
export { sameSignalKey } from "./store/selectors";
