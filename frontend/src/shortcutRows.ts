/* The keyboard shortcuts sheet's rows (Help ▸ Keyboard shortcuts, ?): the keys and what they do, then the mouse.
   shortcuts.test.ts checks every key shortcuts.ts reacts to has its row here. */
import type { TKey } from "./i18n";

export const KEY_ROWS: [string, TKey][] = [
  ["Ctrl+K", "hCommands"], ["Ctrl+O", "openFiles"], ["Ctrl+S", "saveSession"], ["Ctrl+Shift+O", "openSession"],
  ["Ctrl+Z", "undo"], ["Ctrl+Y", "redo"], ["Space", "hCursor"], ["D", "dualCursor"], ["← →", "hMoveCursor"],
  ["Shift+← →", "hMoveCursorFast"], ["Home / End", "hHomeEnd"], ["1 – 9", "hSelectPlot"], ["Ctrl+P", "quickOpen"],
  ["Ctrl+PgUp / PgDn · Ctrl+Tab", "hSwitchTab"], ["M", "soloPlot"], ["R", "resetZoom"], ["Backspace · Alt+←", "zoomBack"],
  ["F5 · Ctrl+R", "refreshAll"], ["P", "hPlay"], ["N", "hNote"], ["] / [", "hEvents"], ["Delete", "hRemoveSignal"],
  ["← → ↑ ↓ · + − · F · 0", "hMapKeys"], ["Q · Shift+Q · X", "relKeysHint"],
  ["Ctrl+Shift+← → ↑ ↓", "hMovePlot"],
  ["Ctrl+Plus / Ctrl+Minus", "hTextSize"], ["Ctrl+0", "hTextReset"], ["?", "shortcuts"], ["F1", "menuGuide"], ["Ctrl+,", "settings"], ["Esc", "hEscape"],
];
export const MOUSE_ROWS: [TKey, TKey][] = [
  ["hDrag", "hDragDo"], ["hWheel", "hWheelDo"], ["hDouble", "hDoubleDo"], ["hClick", "hClickDo"],
  ["hShiftClick", "hShiftClickDo"], ["hDragSignal", "hDragSignalDo"], ["hPan", "hPanDo"], ["hDragY", "hDragYDo"], ["hDragXY", "hDragXYDo"],
  ["hWheelAxis", "hWheelAxisDo"], ["hCtrlWheel", "hCtrlWheelDo"],
  ["hRings", "hRingsDo"], ["hRight", "hRightDo"], ["hDragChip", "hDragChipDo"], ["hCtrlClick", "hCtrlClickDo"], ["hListSel", "hListSelDo"], ["hAltClick", "hAltClickDo"], ["hGutter", "hGutterDo"],
];
