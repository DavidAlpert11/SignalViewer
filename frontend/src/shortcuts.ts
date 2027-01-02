/* The app's keyboard shortcuts in one listener (A3: moved out of App.tsx). Help > Keyboard shortcuts
   lists them; a key is handled here only when nothing being typed into has it.
   KB-1: every key is read through keyOf (keys.ts), so a Hebrew (or any non-Latin) layout presses the same keys;
   nothing fires through a dialog, a menu or a popover; Space fits the view (Settings: or the cursor, as before) and
   leaves a button that shows the keyboard's focus to be pressed. */
import { closeWhereElse, stepPlace } from "./whereElse";
import { stepEvent } from "./events";
import { useEffect } from "react";
import { actions, recordingExtent, useApp } from "./store";
import { areaKey } from "./areaCommands";
import { stepOccurrence } from "./conditions";
import { openSession, saveSession } from "./files";
import { refreshAll } from "./live";
import { escapeTaken } from "./components/Overlays";
import { isPressable, isTyping, keyboardFocused, keyOf, overlayCount, overlayOpen, watchFocus } from "./keys";
import { getPrefValue, setPref } from "./prefs";
import { asBuilt } from "./keymap";
import { nextPart, showLetters } from "./letters";
import { translate } from "./i18n";
import { setInspectorByUser } from "./store";
import { pressPanel } from "./shell/whyFolds";

export const TEXT_SCALES = [1, 1.12, 1.25, 1.5, 2] as const;
/** the one-time word about Space's new meaning was shown (prefs: once per user, not per workspace) */
const SPACE_TOLD = "spaceFitTold";

/** Space on a plot: fit everything (time plots: the tab's zoom; the map / 3D: its camera). */
function spaceKey() {
  const st = useApp.getState();
  actions.fitView();
  if (!getPrefValue<boolean>(SPACE_TOLD)) {
    setPref(SPACE_TOLD, true);
    st.toast({ kind: "info", key: "space-fit", text: translate(st.lang, "spaceNowFits"), words: { key: "spaceNowFits" }, ms: 20000,
      action: { label: translate(st.lang, "settings"), words: { key: "settings" }, run: () => useApp.setState({ settingsOpen: true, settingsSection: "keys" }) } });
  }
}
let spaceTaken = false;                // set by handleKey, read by handleKeyUp

/** A key pressed: as the command it is given to knows it (keymap.ts), then what the app does with it. */
export function handleKey(pressed: KeyboardEvent): void {
  const e = asBuilt(pressed);
  if (!e) return;
  if (e !== pressed && keyOf(pressed) === " ") {               // Space given to another command: still the button's the keyboard is on
    if (isPressable(pressed.target) && keyboardFocused(pressed.target)) return;
    spaceTaken = true;
  }
  act(e);
}
function act(e: KeyboardEvent): void {
  const st = useApp.getState();
  const k = keyOf(e);
  const typing = isTyping(e.target);
  const mod = e.ctrlKey || e.metaKey;
  // an arrow a list or a menu already took (What changed's clusters: → opens one) is not also a step of the cursor
  // (it moved cursor 1 by a sample, so the span changed and the question was asked again, closing what was opened)
  if (e.defaultPrevented && k.startsWith("Arrow")) return;
  const rec = st.area === "recordings";        // files, sessions, tabs and refresh are the Recordings area's
  // the plots' own keys act on plots that are seen: with the picture of a jump in their place (WhyHere.tsx) none of them does anything, and the browser scrolls it with Space
  const plots = rec && !st.why;
  // a dialog, a menu or a popover is open: the browser's own meaning of a chord is still held back, nothing else happens
  const over = overlayOpen(e.target);
  // ... but the command palette is a launcher: the file chords act from it, and it gives way to what they open
  const held = over && !(st.paletteOpen && overlayCount() <= 1);
  if (mod && k === "k") { e.preventDefault(); if (!over || st.paletteOpen) useApp.setState({ paletteOpen: true, paletteMode: "all" }); return; }
  // KEY-1: a letter on every control in sight - in every area, from a field and over a dialog too (letters.ts)
  if (mod && !e.shiftKey && !e.altKey && k === "j") { e.preventDefault(); showLetters(true); return; }
  if (k === "F6" && !mod && !e.altKey) { e.preventDefault(); if (!over) nextPart(e.shiftKey ? -1 : 1); return; }
  // T24: quick open - recent files and folders, favourites (Ctrl+P is the editors' "go to file")
  if (rec && mod && k === "p" && !e.shiftKey) { e.preventDefault(); if (!held) useApp.setState({ paletteOpen: true, paletteMode: "open" }); return; }
  if (rec && mod && k === "o" && e.shiftKey) { e.preventDefault(); if (!held) { useApp.setState({ paletteOpen: false }); openSession(); } return; }
  if (rec && mod && k === "o") { e.preventDefault(); if (!held) useApp.setState({ browserOpen: true, paletteOpen: false }); return; }
  if (rec && mod && k === "s") { e.preventDefault(); if (!held) { useApp.setState({ paletteOpen: false }); saveSession(); } return; }
  // the app's own text size, up to 200 % (the browser's zoom keys are these, so they must reach as far)
  if (mod && (k === "=" || k === "+")) { e.preventDefault(); const i = TEXT_SCALES.indexOf(st.uiScale); useApp.setState({ uiScale: TEXT_SCALES[Math.min(TEXT_SCALES.length - 1, i + 1)] }); return; }
  if (mod && (k === "-" || k === "_")) { e.preventDefault(); const i = TEXT_SCALES.indexOf(st.uiScale); useApp.setState({ uiScale: TEXT_SCALES[Math.max(0, i - 1)] }); return; }
  if (mod && k === "0") { e.preventDefault(); useApp.setState({ uiScale: 1 }); return; }
  // F22: next / previous tab (Ctrl+Tab too where the window lets it through - a browser keeps it)
  if (rec && mod && (k === "PageDown" || k === "PageUp")) { e.preventDefault(); if (!over && plots) actions.cycleTab(k === "PageDown" ? 1 : -1); return; }
  if (rec && e.ctrlKey && k === "Tab") { e.preventDefault(); if (!over && plots) actions.cycleTab(e.shiftKey ? -1 : 1); return; }
  // never a page reload, in any area (owner, 2026-12-10: F5 in Sweeps reloaded the window, and a reload whose files
  // did not come left "Signal Viewer did not start"): Recordings reads its files again, Sweeps its table
  if (k === "F5" || (mod && !e.shiftKey && k === "r")) {
    e.preventDefault();
    if (over) return;
    if (rec) refreshAll();
    else if (st.area === "sweeps") void import("./sweeps/state").then(({ useSweeps }) => useSweeps.getState().reload());
    return;
  }
  // Ctrl+B: the Data panel (the editors' side bar) - also from a search box; the Report's editor keeps it for bold
  if (rec && mod && !e.shiftKey && !e.altKey && k === "b" && !over && !e.defaultPrevented && (e.target as { tagName?: string } | null)?.tagName !== "TEXTAREA") {
    e.preventDefault(); pressPanel("data"); return;
  }
  // Sweeps' Ctrl+Enter (the step's main button) also from a field: what was typed is taken first, as a click outside does
  if (!rec && typing && !over && mod && (k === "Enter" || k === "s")) {      // (Ctrl+S too: what was typed is saved)
    (e.target as HTMLElement | null)?.blur?.();
    if (areaKey(st.area, e)) e.preventDefault();
    return;
  }
  // (the slider of Where else keeps the focus after a drag, and takes only the arrows: ] and [ still step)
  const onSlider = (k === "]" || k === "[") && (e.target as { type?: string } | null)?.type === "range";
  if ((typing && !onSlider) || over) return;
  // the key's character must not reach the shortcuts' filter, which takes the focus as Help opens (it filtered to "?")
  if (k === "?") { e.preventDefault(); useApp.setState({ helpOpen: true }); return; }
  if (k === "F1") { e.preventDefault(); useApp.setState({ guideOpen: true }); return; }   // T55
  if (mod && k === ",") { e.preventDefault(); useApp.setState({ settingsOpen: true }); return; }   // T18
  if (!rec) {                            // another area's own keys (areaCommands.ts)
    if (k === " " && isPressable(e.target) && keyboardFocused(e.target)) return;          // Space presses the focused button
    if (areaKey(st.area, e)) { e.preventDefault(); if (k === " ") spaceTaken = true; }
    return;
  }
  // the keys below act on the Recordings area (undo, cursor, plots, timeline)
  if (mod && k === "z" && !e.shiftKey) { e.preventDefault(); st.undo(); return; }
  if (mod && (k === "y" || (k === "z" && e.shiftKey))) { e.preventDefault(); st.redo(); return; }
  if (!plots) return;
  // N2: Ctrl+Shift+arrow moves the active plot to its neighbour's place (Q1's default; not Ctrl+Alt:
  // it turns the screen on many Windows machines, nor Alt+Shift: it switches the keyboard language)
  if (e.ctrlKey && e.shiftKey && !e.altKey && k.startsWith("Arrow")) {
    e.preventDefault();
    actions.moveActivePlot(k.slice(5).toLowerCase() as "left" | "right" | "up" | "down");
    return;
  }
  // Ctrl+← / →: the time window a quarter of its width earlier / later
  if (mod && !e.shiftKey && !e.altKey && (k === "ArrowLeft" || k === "ArrowRight")) { e.preventDefault(); actions.panTimeBy(k === "ArrowRight" ? 0.25 : -0.25); return; }
  if (mod) return;
  if (k === " ") {
    if (e.defaultPrevented) return;      // a row or a view that has the focus took it
    // a button the keyboard reached is pressed by Space, as everywhere (the browser does it);
    // one a click left the focus on is not pressed a second time (RV11): Space is the plots' there
    if (isPressable(e.target) && keyboardFocused(e.target)) return;
    e.preventDefault(); spaceTaken = true; spaceKey();
  }
  else if (k === "c") actions.toggleCursor();
  else if (k === "d") actions.toggleDual();
  else if (k === "r") actions.fitView();
  else if (k === "y") actions.fitValues();
  else if (k === "t") actions.fitTime();
  else if (k === "+" || k === "=") { e.preventDefault(); actions.zoomTimeBy(0.8); }
  else if (k === "-" || k === "_") { e.preventDefault(); actions.zoomTimeBy(1.25); }
  else if (k === "l") actions.toggleLinkX();
  else if (k === "i") setInspectorByUser(!st.inspectorOpen);
  else if (k === "m") useApp.setState({ soloPlot: !st.soloPlot });   // one plot at a time (1-9 then flips through them)
  else if (k === "n") { e.preventDefault(); void (e.shiftKey ? actions.addNoteOnSpan() : actions.addNoteAtCursor()); }
  else if ((k === "]" || k === "[") && st.whereElse?.places) { e.preventDefault(); stepPlace(k === "]" ? 1 : -1); }
  else if ((k === "]" || k === "[") && st.condFocus) { e.preventDefault(); stepOccurrence(st.condFocus, k === "]" ? 1 : -1); }
  // 26.U8: the next / previous event of any kind (modes, log events, findings, conditions, limits)
  else if (k === "]" || k === "[") { e.preventDefault(); void stepEvent(k === "]" ? 1 : -1); }
  else if (k === "Backspace" || (e.altKey && k === "ArrowLeft")) { e.preventDefault(); actions.zoomBack(); }
  else if (k === "Home" || k === "End") {          // the timeline: start / end of the recording
    const r = recordingExtent(st.runs);
    if (r) { e.preventDefault(); const tt = k === "Home" ? r[0] : r[1]; actions.setTime(tt); actions.followTime(tt); }
  }
  else if (k === "PageDown" || k === "PageUp") { e.preventDefault(); actions.stepActivePlot(k === "PageDown" ? 1 : -1); }
  else if (k === "p") actions.togglePlay();
  else if (/^[1-9]$/.test(k)) actions.setActivePlot(Number(k) - 1);
  else if ((k === "ArrowLeft" || k === "ArrowRight") && st.cursor.on && st.cursor.t1 !== null) {
    // jump from recorded value to recorded value (no interpolation); Shift = 10 samples
    e.preventDefault();
    actions.stepCursor((k === "ArrowRight" ? 1 : -1) * (e.shiftKey ? 10 : 1));
  } else if (k === "Delete" && st.selected) actions.removeSignal(st.selected.plotId, st.selected.sig);
  else if (k === "Escape" && !escapeTaken() && !st.menu) {
    // one step back per press: the selection, then the newest message, then the start card
    // (the start card used to stay over the plots until its × was clicked)
    if (st.selected) useApp.setState({ selected: null });
    else if (st.plotSel.length) useApp.setState({ plotSel: [] });          // LY4: the selected plots
    else if (st.soloPlot) useApp.setState({ soloPlot: false });
    else if (st.whereElse) closeWhereElse();
    else if (st.toasts.length) st.dismiss(st.toasts[st.toasts.length - 1].id);
    else if (st.startCard) useApp.setState({ startCard: null });
  }
}

// RV11 (review B7): after a click on a toolbar button that button keeps the focus, and the browser "clicks" it
// again when Space comes up - Space looked like it did nothing (or pressed the button). When the app took the Space
// its keyup does not reach the focused button (Enter still presses it). The report pages do the same for Play.
export function handleKeyUp(e: KeyboardEvent): void { if (e.key === " " && spaceTaken) { e.preventDefault(); spaceTaken = false; } }

export function useShortcuts() {
  useEffect(() => {
    const unwatch = watchFocus();          // which element the keyboard put the focus on: see Space in handleKey
    window.addEventListener("keydown", handleKey);
    window.addEventListener("keyup", handleKeyUp);
    return () => { unwatch(); window.removeEventListener("keydown", handleKey); window.removeEventListener("keyup", handleKeyUp); };
  }, []);
}
