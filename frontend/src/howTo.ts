/* DS1 (e): How do I…? - short answers to the tasks users ask about, each with the way to do it and, where one exists, a
   registry command (commands.ts) that *Do it* runs. Help ▸ How do I…?, the What can it do? dialog's tab, and Ctrl+K
   (each question is a row of the group "How do I…"). A new one: a row here and its two strings in i18n/commands.ts +
   he/commands.ts - how_<id> (the question) and how_<id>_s (the steps). commands.test.ts checks every `cmd` exists. */
import type { TKey } from "./i18n";

export interface HowTo { id: string; cmd?: string }

export const HOW_TOS: HowTo[] = [
  { id: "remove-plot", cmd: "ly-remove-plot" },
  { id: "sub-two", cmd: "sel-sub" },
  { id: "mean-several", cmd: "sel-mean" },
  { id: "other-recording", cmd: "sel-pairs" },
  { id: "join-files", cmd: "mrj-join" },
  { id: "align-files", cmd: "syncalign" },
  { id: "compare-cursors", cmd: "dual" },
  { id: "spectrum-span", cmd: "span-fft" },
  { id: "delay", cmd: "sel-delay" },
  { id: "euler-quat", cmd: "vec-toEuler" },
  { id: "dot-cross", cmd: "vec-dot" },
  { id: "crossing", cmd: "line-find" },
  { id: "derivative", cmd: "line-create" },
  { id: "filter-scale", cmd: "line-change" },
  { id: "right-axis", cmd: "line-axis" },
  { id: "xy-plot", cmd: "line-asx" },
  { id: "states-lane", cmd: "line-states" },
  { id: "histogram", cmd: "mode-hist" },
  { id: "axis-limits", cmd: "plot-axis" },
  { id: "hide-legend", cmd: "plot-legend" },
  { id: "rename-plot", cmd: "plot-rename" },
  { id: "add-plot", cmd: "plot-add-beside" },
  { id: "change-layout" },
  { id: "note-span", cmd: "span-note" },
  { id: "find-similar", cmd: "span-similar" },
  { id: "what-changed", cmd: "span-changed" },
  { id: "data-quality", cmd: "file-quality" },
  { id: "another-flight", cmd: "retarget-current" },
  { id: "report-plot", cmd: "rdplot" },
  { id: "export-data", cmd: "exportrec" },
  { id: "save-work", cmd: "savesession" },
  { id: "update", cmd: "upg-check" },
  { id: "manage-updates", cmd: "upg-guide" },
  { id: "shortcuts", cmd: "help" },
  { id: "go-to-time", cmd: "goto-time" },
  { id: "several-ops", cmd: "sel-ops" },
  { id: "frequency-response", cmd: "sel-frf" },
  { id: "compare-attitudes", cmd: "vec-compare" },
  { id: "formula-function", cmd: "fn-unwrap" },
  { id: "compare-span", cmd: "span-compare" },
  { id: "same-from", cmd: "line-samefrom" },
  { id: "instead", cmd: "plot-instead" },
  { id: "hide-recording" },
  { id: "reorder-recordings", cmd: "file-up" },
  { id: "plot-row", cmd: "plot-size" },
  { id: "several-plots", cmd: "plots-remove" },
  { id: "line-new-plot", cmd: "line-tonewplot" },
  { id: "copy-image", cmd: "plot-copyimg" },
  { id: "group-signals", cmd: "sel-group" },
  { id: "link-tabs", cmd: "link-tabs" },
  { id: "every-scenario", cmd: "sw-scenarios" },
];

export const howKey = (h: HowTo, steps = false) => `how_${h.id}${steps ? "_s" : ""}` as TKey;
