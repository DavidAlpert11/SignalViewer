/* The app's keyboard shortcuts in one listener (A3: moved out of App.tsx). Help > Keyboard shortcuts
   lists them; a key is handled here only when nothing being typed into has it. */
import { stepEvent } from "./events";
import { useEffect } from "react";
import { actions, recordingExtent, useApp } from "./store";
import { areaKey } from "./areaCommands";
import { stepOccurrence } from "./conditions";
import { openSession, saveSession } from "./files";
import { refreshAll } from "./live";
import { escapeTaken } from "./components/Overlays";

export function useShortcuts() {
  useEffect(() => {
    let spaceTaken = false;                // set by onKey, read by onKeyUp (below)
    const onKey = (e: KeyboardEvent) => {
      const st = useApp.getState();
      const typing = e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement || e.target instanceof HTMLTextAreaElement;
      const mod = e.ctrlKey || e.metaKey;
      // an arrow a list or a menu already took (What changed's clusters: → opens one) is not also a step of the cursor
      // (it moved cursor 1 by a sample, so the span changed and the question was asked again, closing what was opened)
      if (e.defaultPrevented && e.key.startsWith("Arrow")) return;
      const rec = st.area === "recordings";        // files, sessions, tabs and refresh are the Recordings area's
      if (mod && e.key.toLowerCase() === "k") { e.preventDefault(); useApp.setState({ paletteOpen: true, paletteMode: "all" }); return; }
      // T24: quick open - recent files and folders, favourites (Ctrl+P is the editors' "go to file")
      if (rec && mod && e.key.toLowerCase() === "p" && !e.shiftKey) { e.preventDefault(); useApp.setState({ paletteOpen: true, paletteMode: "open" }); return; }
      if (rec && mod && e.key.toLowerCase() === "o" && e.shiftKey) { e.preventDefault(); openSession(); return; }
      if (rec && mod && e.key.toLowerCase() === "o") { e.preventDefault(); useApp.setState({ browserOpen: true }); return; }
      if (rec && mod && e.key.toLowerCase() === "s") { e.preventDefault(); saveSession(); return; }
      const SCALES = [1, 1.12, 1.25] as const;
      if (mod && (e.key === "=" || e.key === "+")) { e.preventDefault(); const i = SCALES.indexOf(st.uiScale); useApp.setState({ uiScale: SCALES[Math.min(2, i + 1)] }); return; }
      if (mod && e.key === "-") { e.preventDefault(); const i = SCALES.indexOf(st.uiScale); useApp.setState({ uiScale: SCALES[Math.max(0, i - 1)] }); return; }
      if (mod && e.key === "0") { e.preventDefault(); useApp.setState({ uiScale: 1 }); return; }
      // F22: next / previous tab (Ctrl+Tab too where the window lets it through - a browser keeps it)
      if (rec && mod && (e.key === "PageDown" || e.key === "PageUp")) { e.preventDefault(); actions.cycleTab(e.key === "PageDown" ? 1 : -1); return; }
      if (rec && e.ctrlKey && e.key === "Tab") { e.preventDefault(); actions.cycleTab(e.shiftKey ? -1 : 1); return; }
      // never a page reload, in any area (owner, 2026-12-10: F5 in Sweeps reloaded the window, and a reload whose files
      // did not come left "Signal Viewer did not start"): Recordings reads its files again, Sweeps its table
      if (e.key === "F5" || (mod && !e.shiftKey && e.key.toLowerCase() === "r")) {
        e.preventDefault();
        if (rec) refreshAll();
        else if (st.area === "sweeps") void import("./sweeps/state").then(({ useSweeps }) => useSweeps.getState().reload());
        return;
      }
      if (typing || st.paletteOpen || st.browserOpen || st.picker || st.importPaths || st.helpOpen || st.guideOpen || st.settingsOpen) return;
      // the key's character must not reach the shortcuts' filter, which takes the focus as Help opens (it filtered to "?")
      if (e.key === "?") { e.preventDefault(); useApp.setState({ helpOpen: true }); return; }
      if (e.key === "F1") { e.preventDefault(); useApp.setState({ guideOpen: true }); return; }   // T55
      if (mod && e.key === ",") { e.preventDefault(); useApp.setState({ settingsOpen: true }); return; }   // T18
      if (!rec) { if (areaKey(st.area, e)) e.preventDefault(); return; }   // another area's own keys (areaCommands.ts)
      // the keys below act on the Recordings area (undo, cursor, plots, timeline)
      if (mod && e.key.toLowerCase() === "z" && !e.shiftKey) { e.preventDefault(); st.undo(); return; }
      if (mod && (e.key.toLowerCase() === "y" || (e.key.toLowerCase() === "z" && e.shiftKey))) { e.preventDefault(); st.redo(); return; }
      // N2: Ctrl+Shift+arrow moves the active plot to its neighbour's place (Q1's default; not Ctrl+Alt:
      // it turns the screen on many Windows machines, nor Alt+Shift: it switches the keyboard language)
      if (e.ctrlKey && e.shiftKey && !e.altKey && e.key.startsWith("Arrow")) {
        e.preventDefault();
        actions.moveActivePlot(e.key.slice(5).toLowerCase() as "left" | "right" | "up" | "down");
        return;
      }
      if (mod) return;
      if (e.key === " ") { e.preventDefault(); spaceTaken = true; actions.toggleCursor(); }
      else if (e.key.toLowerCase() === "d") actions.toggleDual();
      else if (e.key.toLowerCase() === "r") actions.resetZoom();
      else if (e.key.toLowerCase() === "m") useApp.setState({ soloPlot: !st.soloPlot });   // one plot at a time (1-9 then flips through them)
      else if (e.key.toLowerCase() === "n") { e.preventDefault(); actions.addNoteAtCursor(); }
      else if ((e.key === "]" || e.key === "[") && st.condFocus) { e.preventDefault(); stepOccurrence(st.condFocus, e.key === "]" ? 1 : -1); }
      // 26.U8: the next / previous event of any kind (modes, log events, findings, conditions, limits)
      else if (e.key === "]" || e.key === "[") { e.preventDefault(); void stepEvent(e.key === "]" ? 1 : -1); }
      else if (e.key === "Backspace" || (e.altKey && e.key === "ArrowLeft")) { e.preventDefault(); actions.zoomBack(); }
      else if (e.key === "Home" || e.key === "End") {          // the timeline: start / end of the recording
        const r = recordingExtent(st.runs);
        if (r) { e.preventDefault(); const tt = e.key === "Home" ? r[0] : r[1]; actions.setTime(tt); actions.followTime(tt); }
      }
      else if (e.key.toLowerCase() === "p") actions.togglePlay();
      else if (/^[1-9]$/.test(e.key)) actions.setActivePlot(Number(e.key) - 1);
      else if ((e.key === "ArrowLeft" || e.key === "ArrowRight") && st.cursor.on && st.cursor.t1 !== null) {
        // jump from recorded value to recorded value (no interpolation); Shift = 10 samples
        e.preventDefault();
        actions.stepCursor((e.key === "ArrowRight" ? 1 : -1) * (e.shiftKey ? 10 : 1));
      } else if (e.key === "Delete" && st.selected) actions.removeSignal(st.selected.plotId, st.selected.sig);
      else if (e.key === "Escape" && !escapeTaken() && !st.menu) {
        // one step back per press: the selection, then the newest message, then the start card
        // (the start card used to stay over the plots until its × was clicked)
        if (st.selected) useApp.setState({ selected: null });
        else if (st.plotSel.length) useApp.setState({ plotSel: [] });          // LY4: the selected plots
        else if (st.soloPlot) useApp.setState({ soloPlot: false });
        else if (st.toasts.length) st.dismiss(st.toasts[st.toasts.length - 1].id);
        else if (st.startCard) useApp.setState({ startCard: null });
      }
    };
    // RV11 (review B7): after a click on a toolbar button that button keeps the focus, and the browser "clicks" it
    // again when Space comes up - Space looked like it did nothing (or pressed the button). Space is the cursor:
    // its keyup does not reach the focused button (Enter still presses it). The report pages do the same for Play.
    const onKeyUp = (e: KeyboardEvent) => { if (e.key === " " && spaceTaken) { e.preventDefault(); spaceTaken = false; } };
    window.addEventListener("keydown", onKey);
    window.addEventListener("keyup", onKeyUp);
    return () => { window.removeEventListener("keydown", onKey); window.removeEventListener("keyup", onKeyUp); };
  }, []);

}
