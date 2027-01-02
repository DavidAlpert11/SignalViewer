import { marked } from "../i18n/drawn";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { getPref, setPref } from "../prefs";
import { api, type FsEntry, type FsPlaces } from "../api";
import { useApp } from "../store";
import { keyOf } from "../keys";
import { useT } from "../i18n";
import { Icon } from "../icons";
import { useEscape } from "./Overlays";
import { fileAt, openPaths, recentToOpen, refreshRecent } from "../files";
import { fmtSize } from "../values";
import { homePlace } from "../homePlace";
import { freeName, startsSomewhere, typedOnList } from "../fileNames";
import { safeFileName } from "../fileName";

const LAST_DIR = "sv3.lastDir";        // opening data files (the key since 1.0 - kept)
const usedAt = new Set<string>();
/** F21: each use of the dialog remembers its own folder (saving a report somewhere else must not
 *  move where Open files starts); a use with no folder yet starts where the data is. */
const lastDirKey = (picker: { mode: string; exts?: string[] } | null) =>
  picker ? `${LAST_DIR}:${picker.mode}:${(picker.exts ?? []).join(",")}` : LAST_DIR;
const dirOfPath = (p: string) => {        // the folder of a file path; a drive or "/" keeps its separator
  const d = p.replace(/[\\/][^\\/]*$/, "");
  return !d ? "/" : /^[a-zA-Z]:$/.test(d) ? `${d}\\` : d;
};
function startFolder(picker: { mode: string; exts?: string[]; startIn?: string } | null): string | null {
  if (picker?.startIn) return picker.startIn;           // Browse… beside a folder already filled in opens there
  // beside the work on the screen (Sweeps: its study), until another folder was used for this since it was opened
  const home = homePlace();
  if (picker && home && !usedAt.has(`${home}|${lastDirKey(picker)}`)) return home;
  const once = useApp.getState().browserStart;          // T24: quick open chose a folder
  if (once && !picker) { useApp.setState({ browserStart: null }); return once; }
  const own = getPref(lastDirKey(picker));
  if (own) return own;
  const st = useApp.getState();
  // a recording with no file behind it (pushed data, one made from messages: "python:...") has no folder to start in
  const lastRun = [...st.runs].reverse().find((r) => r.format !== "derived" && r.path && !r.copy && !r.path.startsWith("python:"));
  if (lastRun) return dirOfPath(lastRun.path);
  return getPref(LAST_DIR) ?? st.recent.find((x) => x.exists)?.folder ?? null;
}
const SORT_KEY = "sv3.fsSort";          // "modified" (default: newest first) or "name"


/** Built-in file browser (works on every OS).
 *  Two uses: opening data files (multi-select, import options) and a generic
 *  open/save picker for sessions, reports and exports (see pickPath). */
export default function FileBrowser() {
  const t = useT();
  const dataOpen = useApp((s) => s.browserOpen);
  const picker = useApp((s) => s.picker);
  const open = dataOpen || !!picker;
  const saving = picker?.mode === "save";
  const folderMode = picker?.mode === "folder";
  const many = !picker || !!picker.many;                 // several files at once
  const [path, setPath] = useState<string>("");          // the folder listed
  const [typed, setTyped] = useState<string>("");        // what is in the path box (may be partial)
  const [sugg, setSugg] = useState<{ name: string; path: string; dir: boolean }[]>([]);
  const [suggAt, setSuggAt] = useState(-1);              // highlighted suggestion (-1: none)
  const [filter, setFilter] = useState("");              // type-to-filter on the folder list
  const [parent, setParent] = useState<string | null>(null);
  const [entries, setEntries] = useState<FsEntry[]>([]);
  const [picked, setPicked] = useState<string[]>([]);
  const [withOptions, setWithOptions] = useState(false);
  const [name, setName] = useState("");
  const [typeAt, setTypeAt] = useState(0);              // save: the "Save as type" chosen
  const [error, setError] = useState("");
  const [here, setHere] = useState<boolean | null>(null);   // the file the folder is chosen for is in it
  const [hidden, setHidden] = useState(0);              // files of other types in this folder
  const [places, setPlaces] = useState<FsPlaces | null>(null);
  // FB1: another folder is being listed - the list shown is the old folder's and takes no clicks until the new one
  // is in (a file clicked there was picked, then dropped when the new list came: Open stayed disabled)
  const [loading, setLoading] = useState(false);
  // §7b (a friend's request: "like a browser"): a folder being made, a row being renamed, a delete being asked,
  // and what the last of them did - all inline, in this dialog (a second dialog would open under a picker)
  const [making, setMaking] = useState(false);
  const [renaming, setRenaming] = useState<string | null>(null);
  const [asking, setAsking] = useState<FsEntry | null>(null);
  const [note, setNote] = useState<{ kind: "info" | "error"; text: string } | null>(null);
  const dragFav = useRef<number | null>(null);
  const [sort, setSort] = useState<"modified" | "name">(() => (getPref(SORT_KEY) === "name" ? "name" : "modified"));
  const lang = useApp((st) => st.lang);
  // recent files that are not open now: shown above the folder when opening data files
  useApp((st) => st.recent);
  useApp((st) => st.runs);
  const recent = dataOpen && !picker ? recentToOpen(6) : [];
  const changeSort = (v: "modified" | "name") => { setSort(v); setPref(SORT_KEY, v); };
  // last modified: folders and files mixed, newest first (whatever it is);
  // by name: folders first, as in Explorer, then A-Z with numbers in order (run_2 before run_10)
  const fq = filter.toLowerCase();
  const shown = entries.filter((e) => !fq || e.name.toLowerCase().includes(fq)).sort((a, b) => sort === "modified"
    ? (b.mtime ?? 0) - (a.mtime ?? 0)
    : a.dir !== b.dir ? (a.dir ? -1 : 1) : a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: "base" }));
  const fmtDate = (t?: number) => {
    if (!t) return "";
    const d = new Date(t * 1000), now = new Date();
    const sameDay = d.toDateString() === now.toDateString();
    return sameDay ? d.toLocaleTimeString(lang === "he" ? "he-IL" : "en-GB", { hour: "2-digit", minute: "2-digit" })
      : d.toLocaleDateString(lang === "he" ? "he-IL" : "en-GB", { day: "2-digit", month: "2-digit", year: "2-digit" }) + " " +
        d.toLocaleTimeString(lang === "he" ? "he-IL" : "en-GB", { hour: "2-digit", minute: "2-digit" });
  };

  // only the latest listing request may update the view (a slow initial load must
  // not overwrite a folder the user typed in the meantime)
  const proposed = useRef("");       // save: the name offered, as long as nobody typed another
  const [replacing, setReplacing] = useState<string | null>(null);    // save: the file of this name is there - asked first
  const seq = useRef(0);
  const navigated = useRef(false);   // the user moved on: the initial load must not apply
  const userTyped = useRef(false);   // the user typed in the path box: the initial load must not overwrite it
  const dialogRef = useRef<HTMLDivElement>(null);
  const pathRef = useRef<HTMLInputElement>(null);
  const anchor = useRef<string | null>(null);     // F21: where a Shift+click range starts
  const listed = useRef<string | null>(null);     // the folder listed now
  const going = useRef<Promise<unknown> | null>(null);   // the folder being listed: a save waits for it
  const lost = useRef(false);                     // the folder asked for last did not list
  const edited = useRef(false);                   // the path box was typed in since the last listing
  // Esc through the app's stack of dialogs: only this one closes when it was opened over another
  // (Esc in Export CSV's picker closed the table of all signals behind it too), and it closes wherever
  // the focus is (a breadcrumb that became the current folder lost the focus: Esc then did nothing).
  // The list's and the filter's own Esc stop the event first, so they still clear only themselves.
  useEscape(() => close(), open);
  // quiet: a path that does not list is handed back to the caller, who says it (it may be a file)
  const go = (p?: string | null, initial = false, quiet = false): Promise<Error | undefined> => (going.current = list(p, initial, quiet));
  const list = async (p?: string | null, initial = false, quiet = false): Promise<Error | undefined> => {
    if (!initial) navigated.current = true;
    const my = ++seq.current;
    // the folder shown, listed again (a refresh, a rename): its rows stay usable
    const bare = (x: string) => x.replace(/[\\/]+$/, "");
    setLoading(!!listed.current && (p == null || bare(p) !== bare(listed.current)));
    try {
      const r = await api.listDir(p, folderMode ? [".\u0000none"] : picker?.exts, picker?.lookFor);   // folder mode: folders only
      if (my !== seq.current || (initial && navigated.current)) return;
      // the folder already shown, listed again (typed while it was loading, Enter on the same path, a
      // refresh): keep what was picked - a click made meanwhile was lost and Open stayed disabled
      const same = !!listed.current && listed.current === r.path;
      listed.current = r.path;
      lost.current = false;
      edited.current = false;
      setLoading(false);
      setPath(r.path); if (!(initial && userTyped.current)) setTyped(r.path); setParent(r.parent); setEntries(r.entries); setError(""); setHidden(r.hidden ?? 0); setHere(r.here ?? null);
      setPicked((cur) => (same ? cur.filter((x) => r.entries.some((en) => en.path === x)) : []));
      if (!same) setReplacing(null);
      if (saving && picker?.freeName) {                                        // a new thing: a name no file here has
        const was = proposed.current, next = freeName(safeFileName(picker.defaultName ?? ""), r.entries.map((en) => en.name), picker.exts?.[0]);
        proposed.current = next;
        setName((n) => (n === was ? next : n));
      }
      if (!same) { anchor.current = null; setFilter(""); }
      setSugg([]); setSuggAt(-1);
      if (!same) { setMaking(false); setRenaming(null); setAsking(null); setNote(null); }
      if (r.path) setPref(lastDirKey(picker), r.path);
    } catch (e) {
      if (my !== seq.current || (initial && navigated.current)) return;
      // lecturer 3.7: the folder it starts in is gone (a moved session's folder): open the nearest folder that is
      // still there, at last the home folder - not "Folder not found." over an empty path box
      if (initial && p) {
        const bare = p.replace(/[\\/]+$/, "");
        const up = dirOfPath(bare);
        go(up && up !== bare && up !== p ? up : null, true);
        return;
      }
      setLoading(false);
      lost.current = true;
      if (quiet) return e as Error;
      setError((e as Error).message);
      if (p) setTyped(p);                                  // the path that failed stays in the box, to be corrected
    }
  };
  // a layout effect: runs before the dialog is painted, so nothing typed in the first moments can be
  // overwritten by this initial load (a plain effect ran after paint and could reset `navigated`)
  useLayoutEffect(() => {
    // "show import options" is a per-open choice: it must not silently stick to the next open
    if (open) {
      setPath(""); setTyped(""); setEntries([]); setSugg([]); setFilter(""); setLoading(false);   // not the previous open's folder, even for a moment
      setMaking(false); setRenaming(null); setAsking(null); setNote(null);
      api.places().then(setPlaces).catch(() => setPlaces(null));        // T24: the side column
      navigated.current = false; userTyped.current = false; listed.current = null; setWithOptions(false); go(startFolder(picker), true); proposed.current = safeFileName(picker?.defaultName ?? ""); setName(proposed.current); setReplacing(null);
      setTypeAt(Math.max(0, Math.min((picker?.types?.length ?? 1) - 1, picker?.type ?? 0)));
      if (!picker) refreshRecent();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, picker]);

  // path autocomplete: what was typed after the last separator, completed from that folder
  const completeSeq = useRef(0);
  const suggExts = folderMode ? [".\u0000none"] : picker?.exts;
  useEffect(() => {
    const bare = (x: string) => x.replace(/[\\/]+$/, "");
    // counted before the return: an answer still on its way for what was typed is dropped too, or it opened its list over the
    // folder that Enter had listed meanwhile (and the next Esc closed only that list)
    const my = ++completeSeq.current;
    if (!open || bare(typed) === bare(path)) { setSugg([]); return; }     // the folder shown: the list says it all
    const h = window.setTimeout(() => {
      api.completePath(typed, path || null, suggExts)
        .then((r) => { if (my === completeSeq.current) { setSugg(r.items); setSuggAt(-1); } })
        .catch(() => { if (my === completeSeq.current) setSugg([]); });
    }, 120);
    return () => window.clearTimeout(h);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [typed, path, open]);

  if (!open) return null;
  const sep = path.includes("\\") ? "\\" : "/";
  const close = (result: string | null = null) => {
    if (picker) { if (result) usedAt.add(`${homePlace() ?? ""}|${lastDirKey(picker)}`); picker.resolve(result); useApp.setState({ picker: null }); }
    else useApp.setState({ browserOpen: false });
  };
  /** The folder in the path box is where a save goes, and the one that is chosen: one typed and not entered yet is entered, one still being listed is
   *  waited for (pressed meanwhile, the file landed in the folder before it). false: it does not list (said above the list), or the window was closed. */
  const arrived = async (): Promise<boolean> => {
    const there = edited.current && typed.trim() ? await enter(typed) : (await going.current, !lost.current);
    return there && useApp.getState().picker === picker;
  };
  /** *Choose this folder*: the one in the path box. Pressed while it was still being listed, the folder before it was taken - with no word. */
  const takeFolder = async () => { if (await arrived()) close(listed.current || path || null); };
  // nameNow: what is in the name box at Enter (the state may not have caught up with the last keys)
  const confirm = async (paths = picked, nameNow = name) => {
    if (folderMode) { await takeFolder(); return; }
    if (picker) {
      if (saving) {
        const n = nameNow.trim();
        if (!n) return;
        const whole = /^([a-zA-Z]:)?[\\/]/.test(n);
        if (!whole && !(await arrived())) return;
        const folder = whole ? path : listed.current || path;
        let full = whole ? n : `${folder.replace(/[\\/]$/, "")}${sep}${n}`;
        const ext = picker.types?.[typeAt]?.ext ?? picker.exts?.[0];
        // a name typed with another of the allowed extensions (x.parquet while CSV is chosen) is kept as typed
        if (ext && ![ext, ...(picker.exts ?? [])].some((e) => full.toLowerCase().endsWith(e.toLowerCase()))) full += ext;
        // a file of this name is there: it is replaced only when that is said (every save of the app comes through here)
        if (replacing !== full) {
          const dir = dirOfPath(full), here = folder === path && samePath(dir, path) ? entries : await api.listDir(dir, picker.exts).then((x) => x.entries, () => []);
          if (here.some((en) => !en.dir && samePath(en.path, full))) { setReplacing(full); return; }
        }
        close(full);
      } else if (paths[0]) close(picker.many ? paths.join("\n") : paths[0]);
      return;
    }
    if (!paths.length) return;
    close();
    if (withOptions) useApp.setState({ importPaths: paths });
    else openPaths(paths);
  };
  // F21: Shift+click selects the range from the last clicked file (in the order shown), Ctrl+click
  // adds / removes one - as in Explorer (Shift used to act like Ctrl)
  const clickFile = (e: FsEntry, ev: { ctrlKey: boolean; metaKey: boolean; shiftKey: boolean }) => {
    if (saving) { setName(e.name); return; }
    const files = shown.filter((x) => !x.dir).map((x) => x.path);
    if (ev.shiftKey && many && anchor.current && files.includes(anchor.current)) {
      const [a, b] = [files.indexOf(anchor.current), files.indexOf(e.path)].sort((x, y) => x - y);
      setPicked(files.slice(a, b + 1));
      return;
    }
    anchor.current = e.path;
    setPicked((cur) => ((ev.ctrlKey || ev.metaKey) && many ? (cur.includes(e.path) ? cur.filter((x) => x !== e.path) : [...cur, e.path]) : [e.path]));
  };
  const dirOf = dirOfPath;
  // §7b: make, rename, delete - each lists the folder again and says what happened (or why not) above the list
  const fail = (e: unknown) => setNote({ kind: "error", text: (e as Error).message });
  const makeFolder = async (n: string) => {
    setMaking(false);
    if (!n.trim() || !path) return;
    try {
      const r = await api.makeFolder(path, n);
      // saving or choosing a folder: into the new one (made to save in); opening: it is listed
      await go(saving || folderMode ? r.path : path);
    } catch (e) { fail(e); }
  };
  const rename = async (e: FsEntry, n: string) => {
    setRenaming(null);
    if (!n.trim() || n.trim() === e.name) return;
    try {
      const was = picked.includes(e.path);
      const r = await api.renamePath(e.path, n);
      await go(path);                                    // (drops the old name from what is picked)
      if (was && !e.dir) setPicked((cur) => [...cur, r.path]);
    } catch (err) { fail(err); }
  };
  const trash = async (e: FsEntry) => {
    setAsking(null);
    try {
      await api.trashPath(e.path);
      await go(path);
      setPicked((cur) => cur.filter((x) => x !== e.path));
      setNote({ kind: "info", text: t("fsDeleted", { n: e.name }) });
    } catch (err) { fail(err); }
    // (the row and its question are gone, and the keys with them - unless the person went on meanwhile)
    if (document.activeElement === document.body) dialogRef.current?.focus();
  };
  /** F2 renames, Delete asks to delete - the one row picked (as in Explorer). */
  const editKey = (ev: React.KeyboardEvent) => {
    const one = picked.length === 1 ? entries.find((x) => x.path === picked[0]) : undefined;
    if (!one) return false;
    if (ev.key === "F2") { ev.preventDefault(); setRenaming(one.path); return true; }
    if (ev.key === "Delete") { ev.preventDefault(); setAsking(one); return true; }
    return false;
  };
  /** A suggestion chosen: a folder opens (and completion goes on from it); a file is picked -
   *  opened at once when opening, put in the name box when saving. */
  const choose = async (it: { path: string; dir: boolean; name: string }) => {
    setSugg([]); setSuggAt(-1);
    if (it.dir) { await go(it.path); setTyped(it.path); edited.current = true; return; }   // keep completing inside
    await go(dirOf(it.path));
    if (saving) { setName(it.name); return; }
    if (picker) close(it.path); else confirm([it.path]);
  };
  /** Enter on a path that was pasted: a file opens as a folder does, before its suggestion came too; Windows' *Copy as path* puts quotes
   *  around it. true: the folder is listed. The folder is asked for at once; only what does not list is looked for as a file (a slow drive's completion holds nothing). */
  const enter = async (text: string): Promise<boolean> => {
    let clean = text.trim().replace(/^"(.*)"$/, "$1").replace(/^'(.*)'$/, "$1");
    // a path that does not start somewhere goes from the folder listed, as its completion does
    if (clean && path && !startsSomewhere(clean)) clean = `${path.replace(/[\\/]$/, "")}${sep}${clean}`;
    const failed = await go(clean, false, true);
    if (!failed) return true;
    const my = seq.current;
    // every file is looked at, the types this list does not show too: "Folder not found" is for nothing there
    const named = async (exts?: string[]) => fileAt(clean, (await api.completePath(clean, path || null, exts).catch(() => null))?.items ?? []);
    const found = await named([""]);
    const read = found && !folderMode ? await named(suggExts) : undefined;
    if (my !== seq.current) return false;                        // gone elsewhere meanwhile
    if (!found) { setError(failed.message); setTyped(clean); }
    else if (read) await choose(found);
    else {
      await go(dirOf(found.path));
      if (!folderMode) setNote({ kind: "error", text: t(picker ? "fsNotTaken" : "fsNotRead", { n: found.name }) });
    }
    return false;
  };
  const tabComplete = async () => {
    const r = await api.completePath(typed, path || null, suggExts).catch(() => null);
    if (!r) return;
    if (r.items.length === 1) { await choose(r.items[0]); return; }
    if (r.common.length > typed.length) setTyped(r.common);
    setSugg(r.items); setSuggAt(-1);
  };
  const pathKey = (e: React.KeyboardEvent<HTMLInputElement>) => {
    const n = sugg.length;
    if (e.key === "ArrowDown" && n) { e.preventDefault(); setSuggAt((i) => (i + 1) % n); }
    else if (e.key === "ArrowUp" && n) { e.preventDefault(); setSuggAt((i) => (i <= 0 ? n - 1 : i - 1)); }
    // Tab completes only what was typed: in a path left as it is (just navigated), Tab moves on to the
    // next control - a keyboard user could not leave the path box (each Tab completed again)
    else if (e.key === "Tab" && !e.shiftKey && typed && edited.current) { e.preventDefault(); tabComplete(); }
    else if (e.key === "Escape" && n) { e.stopPropagation(); setSugg([]); }     // first Esc: only the list
    else if (e.key === "Enter") {
      if (suggAt >= 0 && sugg[suggAt]) choose(sugg[suggAt]);
      else if (sugg.length === 1 && !sugg[0].dir && sugg[0].path === typed) choose(sugg[0]);
      else void enter(typed);
    }
  };
  /** type-to-filter: letters typed while the dialog (not a text box) has focus filter the folder - letters that make
   *  a path go on in the path box, where Enter opens it. */
  const filterKey = (e: React.KeyboardEvent) => {
    const tag = (e.target as HTMLElement).tagName;
    if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;
    if (editKey(e)) return;
    if ((e.ctrlKey || e.metaKey) && keyOf(e) === "a" && many) {      // F21: every file shown
      e.preventDefault(); setPicked(shown.filter((x) => !x.dir).map((x) => x.path)); return;
    }
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    // the focused row may be filtered away: keep the keys coming to the dialog
    const keep = () => dialogRef.current?.focus();
    if (e.key === "Backspace" && filter) { e.preventDefault(); setFilter(filter.slice(0, -1)); keep(); }
    else if (e.key === "Escape" && filter) { e.stopPropagation(); setFilter(""); keep(); }
    else if (e.key === "Enter" && filter === "~") { e.preventDefault(); setFilter(""); void enter(filter); }
    else {
      const typedKey = typedOnList(filter, e.key);
      if (!typedKey) return;
      e.preventDefault();
      if ("filter" in typedKey) { setFilter(typedKey.filter); keep(); return; }
      userTyped.current = true; edited.current = true;
      setFilter(""); setTyped(typedKey.path);
      pathRef.current?.focus();                          // (the caret goes to the end with the new text)
    }
  };
  // T24: favourite folders - pin the folder shown (star in the path bar), unpin, drag to reorder
  const favs = places?.favourites ?? [];
  const samePath = (a: string, b: string) => a.replace(/[\\/]+$/, "").toLowerCase() === b.replace(/[\\/]+$/, "").toLowerCase();
  const pinned = !!path && favs.some((f) => samePath(f.path, path));
  const saveFavs = (paths: string[]) => {
    api.setFavourites(paths).then((r) => setPlaces((p) => (p ? { ...p, favourites: r.favourites } : p)))
      .catch((e) => useApp.getState().toast({ kind: "error", text: String((e as Error).message) }));
  };
  const togglePin = () => {
    if (!path) return;
    saveFavs(pinned ? favs.filter((f) => !samePath(f.path, path)).map((f) => f.path) : [...favs.map((f) => f.path), path]);
  };
  const moveFav = (from: number, to: number) => {
    if (from === to) return;
    const list = favs.map((f) => f.path);
    const [it] = list.splice(from, 1);
    list.splice(to, 0, it);
    saveFavs(list);
  };
  const baseName = (p: string) => p.replace(/[\\/]+$/, "").split(/[\\/]/).pop() || p;
  const place = (key: string, p: string, label: string, icon: React.ReactNode, exists = true, extra?: React.ReactNode, drag?: number) => (
    <div key={key} className={`fs-place${path && samePath(p, path) ? " on" : ""}${exists ? "" : " gone"}`}
      draggable={drag !== undefined}
      onDragStart={drag !== undefined ? (e) => { dragFav.current = drag; e.dataTransfer.effectAllowed = "move"; } : undefined}
      onDragOver={drag !== undefined ? (e) => { if (dragFav.current !== null) e.preventDefault(); } : undefined}
      onDrop={drag !== undefined ? (e) => { e.preventDefault(); if (dragFav.current !== null) moveFav(dragFav.current, drag); dragFav.current = null; } : undefined}>
      <button className="fs-place-go" disabled={!exists} title={exists ? p : `${p} - ${t("notFound")}`} onClick={() => go(p)}>
        {icon}<span>{label}</span>
      </button>
      {extra}
    </div>
  );
  const stdLabel: Record<string, string> = { home: t("home"), desktop: t("placeDesktop"), documents: t("placeDocuments"), downloads: t("placeDownloads"), lab: t("placeLab") };
  // a recent folder that is also a folder of an open file or a favourite is listed there already
  const recentDirs = (places?.recent ?? []).filter((r) => !places!.open.some((o) => samePath(o, r.path)) && !favs.some((f) => samePath(f.path, r.path)));
  const placesCol = places && (
    <nav className="fs-places" aria-label={t("places")}>
      {places.open.length > 0 && (<>
        <h3>{t("placesOpen")}</h3>
        {places.open.map((p) => place(`o:${p}`, p, baseName(p), <Icon.Folder />))}
      </>)}
      <h3>{t("placesFav")}</h3>
      {favs.length === 0 && <p className="fs-places-hint">{t("placesFavHint")}</p>}
      {favs.map((f, i) => place(`f:${f.path}`, f.path, baseName(f.path), <Icon.Star />, f.exists,
        <button className="iconbtn sm fs-unpin" onClick={() => saveFavs(favs.filter((_, j) => j !== i).map((x) => x.path))}
          title={t("unpinFolder")} aria-label={`${t("unpinFolder")}: ${baseName(f.path)}`}><Icon.X /></button>, i))}
      {recentDirs.length > 0 && (<>
        <h3>{t("placesRecent")}</h3>
        {recentDirs.map((r) => place(`r:${r.path}`, r.path, baseName(r.path), <Icon.Folder />, r.exists))}
      </>)}
      <h3>{t("placesPc")}</h3>
      {places.standard.map((s) => place(`s:${s.id}`, s.path, stdLabel[s.id] ?? baseName(s.path), s.id === "home" ? <Icon.Home /> : <Icon.Folder />))}
      {places.drives.map((d) => place(`d:${d}`, d, d, <Icon.Drive />))}
    </nav>
  );
  /** Breadcrumbs: every folder on the way to this one ("C:\\", "Users", ...), each clickable. */
  const crumbs = (() => {
    if (!path) return [] as { label: string; path: string }[];
    const win = /^[a-zA-Z]:/.test(path);
    const parts = path.split(/[\\/]+/).filter(Boolean);
    const out: { label: string; path: string }[] = [];
    let acc = win ? "" : "/";
    if (!win) out.push({ label: "/", path: "/" });
    parts.forEach((p, i) => {
      acc = win ? (i === 0 ? `${p}\\` : `${acc.replace(/\\$/, "")}\\${p}`) : `${acc.replace(/\/$/, "")}/${p}`;
      out.push({ label: p, path: acc });
    });
    return out;
  })();
  const title = picker?.title ?? t("openFiles");

  return (
    // a picker is opened FROM another dialog (templates: import, export, folder; reports...): above it
    <div className={`scrim${picker ? " scrim-top" : ""}`} onMouseDown={() => close()}>
      <div className="dialog fs-dialog" role="dialog" aria-label={title} onMouseDown={(e) => e.stopPropagation()}
        ref={dialogRef} tabIndex={-1}
        onKeyDown={filterKey}>
        <div className="dialog-head"><h2>{title}</h2>
          <button className="iconbtn" onClick={() => close()} aria-label={t("close")}><Icon.X /></button></div>
        <div className="crumbs" data-folder={path}>
          <button className="iconbtn" disabled={parent === null} onClick={() => go(parent)} title={t("up")} aria-label={t("up")}><Icon.Up /></button>
          <button className="iconbtn" onClick={() => go(null)} title={t("home")} aria-label={t("home")}><Icon.Home /></button>
          <button className={`iconbtn fs-pin${pinned ? " on" : ""}`} disabled={!path} onClick={togglePin} aria-pressed={pinned}
            title={pinned ? t("unpinFolder") : t("pinFolder")} aria-label={pinned ? t("unpinFolder") : t("pinFolder")}><Icon.Star /></button>
          <span className="fs-path">
            <input ref={pathRef} value={typed} onChange={(e) => { userTyped.current = true; edited.current = true; setTyped(e.target.value); }} onKeyDown={pathKey} aria-label={t("folder")}
              title={t("pathHint")} spellCheck={false} autoComplete="off" role="combobox" aria-expanded={sugg.length > 0}
              aria-controls="fs-complete" aria-activedescendant={suggAt >= 0 ? `fs-sugg-${suggAt}` : undefined}
              onBlur={() => window.setTimeout(() => setSugg([]), 150)} />
            {sugg.length > 0 && (
              <ul className="fs-complete" id="fs-complete" role="listbox">
                {sugg.map((it, i) => (
                  <li key={it.path} id={`fs-sugg-${i}`} role="option" aria-selected={i === suggAt} className={i === suggAt ? "on" : ""}
                    onMouseDown={(e) => { e.preventDefault(); choose(it); }} onMouseEnter={() => setSuggAt(i)}>
                    {it.dir ? <Icon.Folder /> : <Icon.File />}<span>{it.name}</span>
                  </li>
                ))}
              </ul>
            )}
          </span>
          <button className="btn outline sm fs-new-folder" disabled={!path || making} onClick={() => { setMaking(true); setNote(null); }}>
            <Icon.Plus /> {t("fsNewFolder")}</button>
          <span className="seg fs-sort" role="group" aria-label={t("sortBy")}>
            <button className={sort === "modified" ? "on" : ""} aria-pressed={sort === "modified"} onClick={() => changeSort("modified")}>{t("sortModified")}</button>
            <button className={sort === "name" ? "on" : ""} aria-pressed={sort === "name"} onClick={() => changeSort("name")}>{t("sortName")}</button>
          </span>
        </div>
        {(crumbs.length > 0 || filter) && (
          <div className="fs-crumbs">
            {crumbs.map((c, i) => (
              <span key={c.path} className="fs-crumb">
                {i > 0 && i < crumbs.length && crumbs[i - 1].label !== "/" && <span className="fs-crumb-sep" aria-hidden="true">›</span>}
                <button className="linkbtn" onClick={() => go(c.path)} disabled={i === crumbs.length - 1}>{c.label}</button>
              </span>
            ))}
            {filter && (
              <span className="fs-filter">{t("fsFilter", { q: filter })}
                <button className="iconbtn sm" onClick={() => setFilter("")} aria-label={t("fsFilterClear")}><Icon.X /></button></span>
            )}
          </div>
        )}
        <div className="fs-main">
        {placesCol}
        <div className="fs-content">
        {recent.length > 0 && !filter && (
          <div className="fs-recent" role="group" aria-label={t("recentOpen")}>
            <h3>{t("recentOpen")}</h3>
            {recent.map((x) => (
              <button key={x.path} className={`fs-row${picked.includes(x.path) ? " on" : ""}${x.exists ? "" : " gone"}`} disabled={!x.exists}
                title={x.path}
                onClick={(ev) => setPicked((cur) => (ev.ctrlKey || ev.metaKey || ev.shiftKey
                  ? (cur.includes(x.path) ? cur.filter((p) => p !== x.path) : [...cur, x.path]) : [x.path]))}
                onDoubleClick={() => confirm([x.path])}>
                <Icon.File /><span><bdi dir="ltr">{x.name}</bdi></span>
                <span className="mtime fs-folder">{x.exists ? <bdi dir="ltr">{x.folder}</bdi> : t("notFound")}</span><span className="size" />
              </button>
            ))}
          </div>
        )}
        <div className={`dialog-body${loading ? " fs-loading" : ""}`} style={{ minHeight: 260 }} inert={loading} aria-busy={loading}>
          {error && <p className="empty-note">{error}</p>}
          {note && <p className={`fs-note ${note.kind}`} role={note.kind === "error" ? "alert" : "status"}><span>{note.text}</span>
            <button className="iconbtn sm" onClick={() => setNote(null)} aria-label={t("close")}><Icon.X /></button></p>}
          {replacing && (
            <div className="fs-confirm fs-replace" role="alertdialog" aria-label={t("fsReplace")}>
              <span>{t("fsReplaceAsk", { name: marked`\u2066${baseName(replacing)}\u2069` })}</span>
              <button className="btn primary danger sm fs-replace-yes" onClick={() => close(replacing)}>{t("fsReplace")}</button>
            </div>
          )}
          {asking && (
            <div className="fs-confirm" role="alertdialog" aria-label={t("fsDeleteN", { n: asking.name })}>
              <span>{t(asking.dir ? "fsDeleteAskDir" : "fsDeleteAsk", { n: asking.name })}</span>
              <button className="btn outline sm" onClick={() => { setAsking(null); dialogRef.current?.focus(); }}>{t("cancel")}</button>
              <button className="btn primary danger sm fs-confirm-ok" autoFocus onClick={() => { void trash(asking); }}>{t("fsDelete")}</button>
            </div>
          )}
          {making && (
            <div className="fs-row fs-edit"><Icon.Folder />
              <NameBox value="" label={t("fsNewFolderName")} placeholder={t("fsNewFolder")} onDone={(v) => { void makeFolder(v); }}
                onCancel={() => setMaking(false)} /></div>
          )}
          {shown.map((e) => renaming === e.path ? (
            <div key={e.path} className="fs-row fs-edit">{e.dir ? <Icon.Folder /> : <Icon.File />}
              <NameBox value={e.name} label={t("fsRenameN", { n: e.name })} onDone={(v) => { void rename(e, v); }} onCancel={() => setRenaming(null)} /></div>
          ) : (
            <div key={e.path} className={`fs-item${picked.includes(e.path) ? " on" : ""}`}>
              {/* several can be opened at once: a tick each (Ctrl / Shift and Ctrl+A do the same) */}
              {many && !e.dir && <input type="checkbox" className="fs-tick" checked={picked.includes(e.path)} aria-label={t("fsTick", { n: e.name })} title={t("fsTickTip")}
                onChange={() => { anchor.current = e.path; setPicked((cur) => (cur.includes(e.path) ? cur.filter((x) => x !== e.path) : [...cur, e.path])); }} />}
              <button className={`fs-row${picked.includes(e.path) ? " on" : ""}`}
                onClick={(ev) => (e.dir ? go(e.path) : clickFile(e, ev))}
                onDoubleClick={() => !e.dir && !saving && void confirm([e.path])}>
                {e.dir ? <Icon.Folder /> : <Icon.File />}<span><bdi dir="ltr">{e.name}</bdi></span>
                <span className="mtime">{fmtDate(e.mtime)}</span><span className="size">{fmtSize(e.size)}</span>
              </button>
              {/* a row's own actions, on hover / focus / selection (F2 and Delete do the same) */}
              <span className="fs-acts">
                <button className="iconbtn sm fs-rename" onClick={() => { setRenaming(e.path); setNote(null); }} title={`${t("fsRenameN", { n: e.name })} (F2)`}
                  aria-label={t("fsRenameN", { n: e.name })}><Icon.Edit /></button>
                <button className="iconbtn sm fs-delete" onClick={() => { setAsking(e); setNote(null); }} title={`${t("fsDeleteN", { n: e.name })} (Del)`}
                  aria-label={t("fsDeleteN", { n: e.name })}><Icon.Trash /></button>
              </span>
            </div>
          ))}
          {folderMode && here !== null && !error && path && (
            <p className={`empty-note fs-here${here ? " yes" : ""}`} role="status">{here ? "✓ " : ""}{t(here ? "ssHere" : "ssNotInFolder", { program: marked`\u2066${picker?.lookFor}\u2069` })}</p>
          )}
          {!error && !filter && path && !entries.length && here === null && (
            <p className="empty-note fs-empty">{t(saving ? "fsEmptySave" : "fsEmpty")}{hidden > 0 ? ` ${t(hidden === 1 ? "fsHiddenOne" : "fsHidden", { n: hidden })}` : ""}</p>
          )}
          {!error && !filter && path && entries.length > 0 && !entries.some((e) => !e.dir) && !folderMode && (
            <p className="empty-note fs-empty">{t("fsNoFilesHere")}{hidden > 0 ? ` ${t(hidden === 1 ? "fsHiddenOne" : "fsHidden", { n: hidden })}` : ""}</p>
          )}
        </div>
        </div>
        </div>
        <div className="dialog-foot">
          {saving ? (
            <label className="savename"><span>{t("fileName")}</span>
              <input autoFocus value={name} onChange={(e) => { setName(e.target.value); setReplacing(null); }} onKeyDown={(e) => { if (e.key === "Enter" && !replacing) void confirm(picked, (e.target as HTMLInputElement).value); }} />
              {picker?.types && picker.types.length > 1 && <>
                <span>{t("saveAsType")}</span>
                <select aria-label={t("saveAsType")} value={typeAt} onChange={(e) => {
                  const i = Number(e.target.value), types = picker.types!;
                  // the name follows the type: its extension is swapped for the new one
                  const old = types.find((x) => name.toLowerCase().endsWith(x.ext));
                  setTypeAt(i); setName(old ? name.slice(0, -old.ext.length) + types[i].ext : name);
                }}>{picker.types.map((x, i) => <option key={x.ext} value={i}>{x.label}</option>)}</select>
              </>}
            </label>
          ) : !picker ? (
            <label style={{ display: "flex", gap: 6, alignItems: "center", color: "var(--muted)" }}>
              <input type="checkbox" checked={withOptions} onChange={(e) => setWithOptions(e.target.checked)} /> {t("openWithOptions")}
            </label>
          ) : null}
          <span className="spacer" />
          <button className="btn outline" onClick={() => close()}>{t("cancel")}</button>
          {/* EV0a: a file or the folder listed (Sweeps' *Open a file or a folder…*) */}
          {picker?.folderToo && !saving && !folderMode && <button className="btn outline fs-this-folder" disabled={!path} onClick={() => { void takeFolder(); }}>{t("chooseThisFolder")}</button>}
          <button className="btn primary" disabled={folderMode ? !path : saving ? !name.trim() || !!replacing : !picked.length} onClick={() => { void confirm(); }}>
            {folderMode ? t("chooseThisFolder") : saving ? t("save") : t("open")}{!saving && !folderMode && picked.length > 1 ? ` (${picked.length})` : ""}</button>
        </div>
      </div>
    </div>
  );
}

/** A name typed in a row of the list (a new folder, a rename): Enter keeps it, Esc does not; a file's name is
 *  chosen without its extension, as in Explorer. */
function NameBox({ value, label, placeholder, onDone, onCancel }: {
  value: string; label: string; placeholder?: string; onDone: (v: string) => void; onCancel: () => void;
}) {
  const [v, setV] = useState(value);
  const done = useRef(false);
  const finish = (ok: boolean) => { if (done.current) return; done.current = true; if (ok) onDone(v); else onCancel(); };
  return <input className="fs-name-in" dir="ltr" autoFocus value={v} aria-label={label} placeholder={placeholder} spellCheck={false}
    onChange={(e) => setV(e.target.value)}
    onFocus={(e) => { const dot = value.lastIndexOf("."); e.target.setSelectionRange(0, dot > 0 ? dot : value.length); }}
    onKeyDown={(e) => {
      if (e.key === "Enter") { e.preventDefault(); e.stopPropagation(); finish(true); }
      else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); finish(false); }
    }}
    onBlur={() => finish(!!v.trim() && v !== value)} />;
}
