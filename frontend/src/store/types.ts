import type { TKey } from "../i18n";
export type Range = [number, number] | null;
/** One step of zoom history: the x window before it, and the value-axis window if that changed too. */
export interface ZoomStep { x: Range; y?: { key: string; r: Range } }
export type NewFilesMode = "ask" | "auto" | "ignore";
export interface CursorState { on: boolean; dual: boolean; t1: number | null; t2: number | null; active?: 1 | 2 }
/** FX2: a message's words by key - shown in the language of the moment (a switch to Hebrew while it is up, or the
 *  Hebrew words arriving after it, no longer leaves it in English); `text` stays the words it was made with. */
export interface ToastWords { key: TKey; vars?: Record<string, string | number> }
export interface Toast { id: string; kind: "info" | "error"; text: string; action?: { label: string; run: () => void; words?: ToastWords }; ms?: number;
  /** FX2: `text` by key, in the current language */
  words?: ToastWords;
  /** N5: a second button (the objects template's *Why?* beside *Undo*) */
  action2?: { label: string; run: () => void; words?: ToastWords };
  /** RP (1.58): a third (a result's *Add to report* beside *Shift* and *Copy*) */
  action3?: { label: string; run: () => void; words?: ToastWords };
  /** its action undoes the LAST workspace change: valid only until the next change / undo / redo */
  undoesWs?: boolean;
  /** a message that replaces the previous one of the same key (Q123: refresh after refresh) */
  key?: string;
  /** UR8: about the plots on screen - dropped when a page (the Report, Messages...) takes their place */
  plots?: boolean;
  /** DS1: a class of its own (a tip shown once: "hint-toast") */
  cls?: string }
export type PanelId = "data" | "analysis" | "compare" | "report" | "log" | "investigate" | "messages";
/** One condition in one file: its stretches [start, end] as shown, or why it could not be looked for. */
export interface CondResult { intervals?: [number, number][]; count?: number; total?: number; missing?: string[];
  error?: string; ranges?: Record<string, [number, number]>; cut?: boolean }
export type LogMarkers = "off" | "important" | "all";
export type PlayMode = "cursor" | "draw" | "window";
export interface MenuItem { label: string; icon?: string; run: () => void; disabled?: boolean; danger?: boolean; sep?: boolean;
  /** one of a set of choices (a plot's type): the current one is marked */
  checked?: boolean;
  /** its keyboard shortcut, shown at the end (Ctrl+O) */
  keys?: string;
  /** a submenu (T21b): the item opens these instead of running */
  items?: MenuItem[];
  /** FI 14: a group's title - the items after it (to the next title or separator) are a group named by it (at the
   *  top level too, DS1) */
  /** LY4: its tooltip - why it is disabled, or what it does to several plots (ANC: how the result is made); `why`
   *  (DS1) is the reason drawn on a greyed row, `title` a plain tooltip */
  title?: string;
  heading?: boolean;
  /** DS1: why it is greyed or what it needs ("Ctrl+click another chip") - its tooltip, and a muted second line while
   *  it is disabled, so a greyed item teaches what to do */
  why?: string;
  /** a muted second line, whether it is greyed or not: what is in the file it writes or reads */
  what?: string;
  /** DS1: the id of the same action in the command registry (commands.ts) - drawn as data-cmd; Ctrl+K finds it */
  cmd?: string;
  /** DRV-1: stays in the menu itself when its rows do not all fit (menuRows.ts fitRows) */
  main?: boolean }
export interface PickerRequest {
  mode: "open" | "save" | "folder";     // folder: choose a folder (only folders are listed)
  title: string;
  exts?: string[];                 // e.g. [".svsession"]; default: data files
  defaultName?: string;
  /** save: the "Save as type" choices (the path comes back with the chosen one's extension);
   *  `type` is the one chosen first */
  types?: { label: string; ext: string }[];
  type?: number;
  /** open: the folder listed can be chosen too (*Choose this folder* beside Open) */
  folderToo?: boolean;
  /** open: several files can be picked (Ctrl / Shift, as when opening data) - pickPaths resolves them */
  many?: boolean;
  /** folder: the file the folder is chosen for (a program, `bin/Program`): the dialog says whether it is there */
  lookFor?: string;
  /** save: a new thing, never offered under the name of a file that is there ("study 2") */
  freeName?: boolean;
  /** the folder to start in (e.g. the one already typed beside Browse…) - before the last one used */
  startIn?: string;
  resolve: (path: string | null) => void;
}
/** A dashed line computed but not kept (Create signals > Preview). */
export interface PreviewLine { label: string; x: Float64Array; y: Float32Array }

