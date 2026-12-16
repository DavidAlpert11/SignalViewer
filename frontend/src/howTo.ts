/* DS1 (e): How do I…? - short answers to the tasks users ask about, each with the way to do it and, where one exists, a
   registry command (commands.ts) that *Do it* runs. Help ▸ How do I…?, the What can it do? dialog's tab, and Ctrl+K
   (each question is a row of the group "How do I…"). A new one: a row here and its two strings in i18n/commands.ts +
   he/commands.ts - how_<id> (the question) and how_<id>_s (the steps). commands.test.ts checks every `cmd` exists.
   PENDING for the second worker: when the round's analyses land (span spectrum, delay, vectors, quaternion, crossing
   with Find ▸), give these their command and the new steps: spectrum-span, delay, euler-quat, dot-cross, crossing. */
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
  { id: "spectrum-span" },
  { id: "delay", cmd: "dual" },
  { id: "euler-quat", cmd: "analysis" },
  { id: "dot-cross", cmd: "analysis" },
  { id: "crossing", cmd: "investigate" },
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
  { id: "shortcuts", cmd: "help" },
];

export const howKey = (h: HowTo, steps = false) => `how_${h.id}${steps ? "_s" : ""}` as TKey;
