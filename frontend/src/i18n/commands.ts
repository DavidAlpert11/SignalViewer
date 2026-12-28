/* DS1: every ability can be found - the command registry's words (commands.ts): a new command's label (cmd_<id>), the
   words a user would type for it (kw_<id>: Ctrl+K matches them in both languages, so add the habits of the job -
   "delete remove close plot chart graph"), its one line of help (hp_<id>), what an unmet need asks for (need_<need>);
   the tips shown once (hints.ts), the stage bar's selection. FINB: the labels (cmd_), keywords (kw_), help lines (hp_),
   How do I…? (how_) and What's new (wn_) are in commandWords.ts - a chunk loaded when Ctrl+K or Help's dialog first opens. */
export const en = {
  /* what a command needs, when it is not met */
  need_line: "select a line first (click its chip above a plot)",
  need_plot: "click a plot first",
  need_plotc: "put a signal in the plot first",
  need_file: "open a file first (Ctrl+O)",
  need_sel1: "Ctrl-click signals in the list, or their chips, first",
  need_sel2: "Ctrl-click two signals in the list, or their chips",
  need_sel3: "Ctrl-click three or more signals in the list, or their chips",
  need_pairs: "select signals that pair up: the same signals of two recordings, or vx, vy, vz with vx1, vy1, vz1 (Ctrl+click)",
  need_tworec: "select the same signals in two recordings (Ctrl+click)",
  need_twofiles: "open two or more files",
  need_span: "two cursors first (D), then this works on the span between them",
  need_twolines: "a plot with two lines (the value and its reference)",
  need_tworecplot: "a plot that shows two or more recordings",
  // merged from main (ANA, ANB, LY4)
  need_plots2: "two plots or more selected (Ctrl+click their headers)",
  /* the tips shown once (hints.ts) */
  hintChips2: "Two lines selected: right-click a selected chip, or Operations ▾ above the plots - A − B, mean, RMS…",
  mvTop: "Refresh, Clear and Live are in File ▾ now. Refresh comes back to the top row when a file changes on the disk. Messages comes to the side with a file that has messages.",
  mvSpan: "Find similar is in *Analyse the span* ▸ now.",
  mvRuns: "Runs matrix and Cases come here with a second recording - or by their names in Ctrl+K.",
  mvLine: "State lane and Step response stand here for signals that call for them. For any other: right-click the line ▸ Display, or Ctrl+K.",
  mvInst: "Instruments stand here for a file with an attitude or a speed - or by name in Ctrl+K.",
  hintSpan: "Two cursors: right-click between them (or the plot's ⋯) - a note on the span, what changed, more.",
  hintMade: "A new signal: right-click its chip ▸ ƒ shows how it is made and edits it.",
  hintTwoFiles: "Two or more recordings open: the plots colour by recording. Compare shows them side by side.",
  hintShowMe: "Show me", hintNever: "No more tips", hintCompare: "Compare", tipsAgainDone: "The tips will show again.",
  setTips: "Tips", setTipsHint: "A short tip the first time you do something that opens more", setTipsAgain: "Show the tips again",
  /* the stage bar's selection (two or more chips Ctrl+clicked) */
  selN: "{n} lines selected", selOps: "Operations", selOpsHint: "A − B, mean, RMS… of the selected lines - the same as their right-click",
  selFirstHint: "Make this signal from the selected lines (into their plot)", selClear: "Clear the selection (Esc)",
  /* Help: the dialog's tabs, How do I…?, What's new, the guide's and the shortcuts' search */
  capTabAbilities: "What it can do", capTabHow: "How do I…?", capTabNew: "What's new",
  howSearch: "Search the tasks - remove a plot, A − B, join…", howIntro: "Short answers. *Do it* goes straight there; a step that needs something first says what.",
  howDoIt: "Do it", howNone: "No task matches. Ctrl+K finds every command by its words.",
  newIntro: "What each version brought. A line with *Try it* opens what it is about.", newTryIt: "Try it", newVersion: "Version {v}",
  guideSearch: "Search the guide", guideNone: "Nothing in the guide matches.", keysFilter: "Filter the shortcuts", upgMsgWhatsNew: "What's new",
  // DS2: the menus' groups and rows (lineMenu.ts, PlotView, DataPanel, spanActions.ts)
  mnThisLine: "This line", mnPlace: "Place", mnChange: "Change", mnDisplay: "Display", mnChangeCreate: "Change or create",
  mnProps: "Properties…", mnAsStates: "Show as a state lane", mnAsLine: "Show as a line", mnRightAxis: "Move to the right axis",
  mnLeftAxis: "Move back to the left axis", mnLaneWhere: "State lane: where it is shown", mnOrder: "Order in the legend",
  mnOpsTeach: "A − B, mean… of selected lines", mnOpsTeachWhy: "Ctrl+click another chip (or rows in the signal list) to select two or more",
  mnMoreOps: "More with these", mnRemoveN: "Remove the {n} selected", mnClearPlot: "Remove all lines (keep the plot)",
  mnSpanHead: "Between the cursors {a} – {b} s", mnSpanTeach: "Spectrum, what changed… of a span",
  mnSpanTeachWhy: "Two cursors (D) - then right-click between them", mnSpanMore: "Analyse the span",
  mnSpanXyWhy: "Pick two lines (Ctrl+click their chips), or a plot with two lines", mnAtHead: "At {t} s",
  mnView: "View", mnLines: "Its lines", mnThisPlot: "This plot", mnShare: "Save / export / share", mnExport: "Export", mnMap: "Map",
  mnOneOnly: "Rename, caption, export… - one plot at a time", mnFileRec: "Recording", mnTimeOrder: "Time and order",
  mnRecOrder: "Order (who is A)", mnQualityWork: "Quality and work", mnPlotHead: "Plot", mnMorePlots: "Other ways to plot",
  mnCompareHead: "Compare", plotNoMergeTargetShort: "No plot of the same kind",
  need_selmany: "Ctrl-click two or more signals in the list, or their chips",
  need_selvec: "Ctrl-click the signals of the vector, quaternion or rotation matrix in the list (3 / 4 / 9) - or make it in Create signals ▸ Vectors and attitudes",
  need_linechanged: "a changed signal (ƒ on its chip) selected", need_linemade: "a made signal (Create signals) selected", need_lineworked: "a made or changed signal selected",
  need_threerecplot: "a plot that shows three or more recordings", need_map: "a map or 3D view with objects on this tab",
  need_cursor: "the cursor on (C)",
  // FINB: the Help menu's rows (TopBar, at start) - the other cmd_ labels are in commandWords.ts
  cmd_howto: "How do I…?", cmd_whatsnew: "What's new",
};
