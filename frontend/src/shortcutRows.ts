/* The keyboard shortcuts sheet's rows (Help ▸ Keyboard shortcuts, ?): the keys and what they do, then the mouse.
   shortcutRows.test.ts checks every key shortcuts.ts (and Sweeps' keys.ts) reacts to has its row here. */
import type { TKey } from "./i18n";

export const KEY_ROWS: [string, TKey][] = [
  ["Ctrl+K", "hCommands"], ["Ctrl+J", "hLetters"], ["F6 · Shift+F6", "hNextPart"], ["Ctrl+O", "openFiles"], ["Ctrl+S", "saveSession"], ["Ctrl+Shift+O", "openSession"],
  ["Ctrl+Z", "undo"], ["Ctrl+Y", "redo"],
  // KB-1: Space fits the view (as MATLAB's SDI; Settings can give it back to the cursor), the cursor is C
  ["Space · R", "hFitView"], ["Y", "hFitValues"], ["T", "hFitTime"], ["+ / −", "hZoomTime"], ["Ctrl+← →", "hPanTime"],
  ["Backspace · Alt+←", "zoomBack"],
  ["C", "hCursor"], ["D", "dualCursor"], ["← →", "hMoveCursor"],
  ["Shift+← →", "hMoveCursorFast"], ["Home / End", "hHomeEnd"], ["P", "hPlay"], ["N", "hNote"], ["] / [", "hEvents"],
  ["1 – 9", "hSelectPlot"], ["PgDn / PgUp", "hNextPlot"], ["M", "soloPlot"], ["L", "linkX"], ["Ctrl+Shift+← → ↑ ↓", "hMovePlot"],
  ["Delete", "hRemoveSignal"],
  ["Ctrl+P", "quickOpen"], ["Ctrl+PgUp / PgDn", "hSwitchTab"],
  ["Ctrl+B", "hDataPanel"], ["I", "hInspectorKey"],
  ["F5 · Ctrl+R", "refreshAll"],
  ["← → ↑ ↓ · + − · F · 0 · Space", "hMapKeys"], ["Q · Shift+Q · X", "relKeysHint"],
  ["Alt+1 – 4", "hSwSteps"], ["PgDn / PgUp", "hSwTabs"], ["Ctrl+Enter", "hSwMain"], ["Space", "hSwFit"],
  ["Ctrl+Plus / Ctrl+Minus", "hTextSize"], ["Ctrl+0", "hTextReset"], ["?", "shortcuts"], ["F1", "menuGuide"], ["Ctrl+,", "settings"], ["Esc", "hEscape"],
];
/** Ctrl+Tab reaches the page only in the app's own window: a browser keeps it for its own tabs, so the sheet does not
 *  promise it there. */
export const DESKTOP_ROWS: [string, TKey][] = [["Ctrl+Tab · Ctrl+Shift+Tab", "hSwitchTab"]];
export const keyRows = (desktop: boolean): [string, TKey][] => {
  if (!desktop) return KEY_ROWS;
  const at = KEY_ROWS.findIndex(([k]) => k === "Ctrl+PgUp / PgDn") + 1;
  return [...KEY_ROWS.slice(0, at), ...DESKTOP_ROWS, ...KEY_ROWS.slice(at)];
};
export const MOUSE_ROWS: [TKey, TKey][] = [
  ["hDrag", "hDragDo"], ["hWheel", "hWheelDo"], ["hDouble", "hDoubleDo"], ["hClick", "hClickDo"],
  ["hShiftClick", "hShiftClickDo"], ["hDragSignal", "hDragSignalDo"], ["hPan", "hPanDo"], ["hDragY", "hDragYDo"], ["hDragXY", "hDragXYDo"],
  ["hWheelAxis", "hWheelAxisDo"], ["hCtrlWheel", "hCtrlWheelDo"],
  ["hRings", "hRingsDo"], ["hRight", "hRightDo"], ["hDragChip", "hDragChipDo"], ["hCtrlClick", "hCtrlClickDo"], ["hListSel", "hListSelDo"], ["hAltClick", "hAltClickDo"], ["hGutter", "hGutterDo"],
];
