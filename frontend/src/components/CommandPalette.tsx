import { clearAllTabs, clearReport, clearWork, closeOtherTabs } from "../clearing";
import { useEffect, useMemo, useRef, useState } from "react";
import { mavlinkDisconnect } from "../mavlink";
import { actions, activeTab, recordingExtent, useApp } from "../store";
import { clockText, isClock, parseTimeFor } from "../shownStats";
import { pairOf } from "../relation";
import { FIND_LABEL, findIn, onSomeMap, runFind } from "../found";
import { isMapPlot } from "../mapObjects";
import { mapSeen } from "../globeBridge";
import { fmtNum, useT } from "../i18n";
import { Icon } from "../icons";
import { openPaths, recentToOpen, refreshRecent } from "../files";
import { api, type FsPlaces } from "../api";
import { tieredSort } from "../fuzzy";
import { areaCommands, type AreaCommand } from "../areaCommands";
import { getPrefValue, setPref } from "../prefs";
import { CAPABILITIES, capKey } from "../capabilities";
import { HOW_TOS, howKey, type HowTo } from "../howTo";
import { COMMANDS, context, entryOf, kwText, rankEntries, type Entry, type SubCmd } from "../commands";
import { listRecordings } from "../recordings";
import { derivedLabel } from "../derivedLabel";

const AREA_ICON: Record<NonNullable<AreaCommand["icon"]>, React.ReactNode> = {
  undo: <Icon.Undo />, redo: <Icon.Redo />, open: <Icon.Open />, save: <Icon.Save />, report: <Icon.Report />,
};

/** DS1: a row of the list - a registry command (commands.ts), one of the lists made here (tabs, map objects, the finds,
 *  the abilities, signals), with its icon */
interface Cmd extends Entry { icon?: React.ReactNode }

/* W8: the last commands run, newest first (kept in the app folder), shown first when nothing is typed */
const RECENT_KEY = "paletteRecent";
const RECENT_N = 5;
function recentCommands(): string[] {
  const v = getPrefValue<unknown>(RECENT_KEY);
  return Array.isArray(v) ? v.filter((x): x is string => typeof x === "string").slice(0, RECENT_N) : [];
}
function rememberCommand(id: string, kept: string[] = recentCommands()): string[] {
  const next = [id, ...kept.filter((x) => x !== id)].slice(0, RECENT_N);
  setPref(RECENT_KEY, next);
  return next;
}

/** a command's second list as rows (one that cannot run now greyed, with why) */
const subRow = (x: SubCmd): Cmd => ({ id: x.id, label: x.label, group: "", more: "", run: x.run, unmet: x.off });

/** A row of the list: a command, or (nothing typed) a group's header. */
type Row = { head: string } | { cmd: Cmd; n: number };

export default function CommandPalette() {
  const t = useT();
  const open = useApp((s) => s.paletteOpen);
  const mode = useApp((s) => s.paletteMode);
  const lang = useApp((s) => s.lang);
  const [places, setPlaces] = useState<FsPlaces | null>(null);
  useApp((s) => s.recent);
  useEffect(() => {
    if (!open || mode !== "open") return;
    refreshRecent();
    api.places().then(setPlaces).catch(() => setPlaces(null));
  }, [open, mode]);
  const runs = useApp((s) => s.runs);
  const [q, setQ] = useState("");
  const [sel, setSel] = useState(0);
  const listRef = useRef<HTMLDivElement>(null);

  const [sub, setSub] = useState<{ head: string; cmds: Cmd[]; time?: boolean } | null>(null);
  const close = () => { useApp.setState({ paletteOpen: false, paletteMode: "all", paletteSub: null }); setQ(""); setSel(0); setSub(null); };

  const cmds = useMemo<Cmd[]>(() => {
    const st = () => useApp.getState();
    const ctx = context();
    // a row made here (not a registry command): found by its label, its group and its keywords
    const row = (id: string, label: string, group: string, run: () => void, extra: Partial<Cmd> = {}): Cmd =>
      ({ id, label, group, more: `${group} ${kwText(id)}`, run, ...extra });
    // the registry (commands.ts): every command, a greyed one with what it needs
    const reg = (c: (typeof COMMANDS)[number]): Cmd | null => {
      const e = entryOf(c, lang, ctx);
      return e && { ...e, icon: c.icon ? (() => { const I = Icon[c.icon!]; return <I />; })() : undefined };
    };
    // "Clear: the report" - the item's own words go on after the colon, so not with a capital (English)
    const cl = (x: string) => `${t("clearMenu")}: ${lang === "en" ? x.charAt(0).toLowerCase() + x.slice(1) : x}`;
    // another area: its own commands, and what is the same everywhere (areaCommands.ts)
    const area = st().area;
    const howRow = (h: HowTo) => row(`how-${h.id}`, t(howKey(h)), t("cmdGHow"), () => useApp.setState({ capsOpen: t(howKey(h)), capsTab: "how" }),
      { late: true, help: t(howKey(h, true)), more: `${t("cmdGHow")} ${t(howKey(h, true))}` });
    if (area !== "recordings")
      return [...areaCommands(area).map((c) => row(c.id, c.label, c.group, c.run, { keys: c.keys, icon: c.icon ? AREA_ICON[c.icon] : <Icon.Analysis /> })),
        ...COMMANDS.filter((c) => c.everywhere).map(reg).filter((c): c is Cmd => !!c),
        // the questions about Sweeps are asked in Sweeps (H): found there too, not only from Recordings
        ...(area === "sweeps" ? HOW_TOS.filter((h) => h.cmd === "area-sweeps" || h.cmd === "sw-scenarios").map(howRow) : [])];
    const tab = activeTab(st().ws), act = tab?.plots[tab.active ?? 0];
    const base: Cmd[] = [
      ...COMMANDS.map(reg).filter((c): c is Cmd => !!c),
      row("clearothertabs", cl(t("clearOtherTabs", { n: Math.max(0, st().ws.tabs.length - 1) })), t("tab"), closeOtherTabs, { icon: <Icon.Eraser /> }),
      row("clearalltabs", cl(t("clearAllTabs", { n: st().ws.tabs.length })), t("tab"), clearAllTabs, { icon: <Icon.Eraser /> }),
      row("clearwork", cl(t("clearWork", { d: st().runs.find((r) => r.format === "derived")?.signals.length ?? 0, e: st().runs.reduce((n, r) => n + r.signals.filter((s) => s.transform).length, 0) })),
        t("files"), () => { clearWork(); }, { icon: <Icon.Trash />, unmet: ctx.files.length ? undefined : t("need_file") }),
      row("clearreport", cl(t("clearReportItem")), t("report"), () => { void clearReport(); }, { icon: <Icon.Eraser /> }),
      // the Map's camera (2026-11-16): Free, or on each object - the active plot when it is a Map, else the tab's first
      ...(() => {
        const isMap = (p?: typeof act): p is NonNullable<typeof act> => !!p && isMapPlot(p) && (p.objects?.length ?? 0) > 0;
        const pl = isMap(act) ? act : tab?.plots.find(isMap);
        if (!pl) return [];
        return [
          ...(mapSeen.has(pl.id) ? [row("camabove", t("cmdCamAbove"), t("objects"), () => mapSeen.get(pl.id)?.("above"), { icon: <Icon.Globe />, keys: "T" }), row("camside", t("cmdCamSide"), t("objects"), () => mapSeen.get(pl.id)?.("side"), { icon: <Icon.Globe /> })] : []),
          ...(pl.followObject ? [row("camfree", t("cmdCamFree"), t("objects"), () => actions.setMapCamera(pl.id, null), { icon: <Icon.Globe />, keys: "F" })] : []),
          ...pl.objects!.filter((o) => !o.hidden && o.id !== pl.followObject).map((o) => row(`camon-${o.id}`, t("cmdCamOn", { name: o.name }), t("objects"),
            () => actions.setMapCamera(pl.id, o.id), { icon: <Icon.Globe /> })),
        ];
      })(),
      // L10: the active plot to a new tab / to another tab
      ...(!act || (!act.signals.length && !(act.objects?.length)) ? [] : [
        row("plotnewtab", t("cmdMovePlotNewTab"), t("layout"), () => { actions.movePlotToTab(act.id, "new"); }),
        ...st().ws.tabs.filter((x) => x.id !== tab.id).map((x, n) => row(`plottab-${x.id}`, t("cmdMovePlotTab", { name: x.name || `${t("tab")} ${n + 1}` }),
          t("layout"), () => { actions.movePlotToTab(act.id, x.id); })),
      ]),
      // L7: the reference object of the active tab's first map / 3D view with two or more objects (Ctrl+K)
      ...(() => {
        const pl = tab?.plots.find((p) => (p.mode === "geo" || p.mode === "3d") && (p.objects?.length ?? 0) > 1);
        if (!pl) return [];
        const pr = pairOf(pl);
        return [
          ...pl.objects!.filter((o) => o.id !== pr.primary).map((o) => row(`relref-${o.id}`, t("relCmdSetRef", { name: o.name }), t("objects"),
            () => actions.setObjectPair(pl.id, o.id, o.id === pr.secondary ? pr.primary : pr.secondary))),
          ...(pr.secondary ? [row("relswap", t("relCmdSwap"), t("objects"), () => actions.setObjectPair(pl.id, pr.secondary, pr.primary), { keys: "X" })] : []),
        ];
      })(),
      // AU1: what the app can do by itself with each open file (the file panel's *Found in this file* line)
      ...st().runs.filter((r) => r.format !== "derived").flatMap((r, _i, all) => findIn(r, st().runs, onSomeMap).map((f) =>
        row(`found-${r.id}-${f.id}`, `${t(FIND_LABEL[f.id], { n: f.n })}${all.length > 1 ? ` · ${r.name}` : ""}`, t("fndPalette"), () => { void runFind(f.id, r); }))),
      // LY4: a recording hidden / shown everywhere (the eye on its row in the file list) - found by kw_rec-eye too
      ...listRecordings(st().runs).map((r) => { const off = st().hiddenRecs.includes(r.id);
        return row(`rec-eye-${r.id}`, t(off ? "ly4CmdShow" : "ly4CmdHide", { name: r.tag ? `${r.tag} · ${r.label}` : r.label }), t("files"),
          () => actions.toggleRecHidden(r.id), { icon: <Icon.Eye />, more: `${t("files")} ${kwText("rec-eye")}` }); }),
      // what it can do (capabilities.ts): each ability found by its words - opens the map at it, with Show me / Open
      // (N16: after the commands that match as well - "template" + Enter opens the template library)
      ...CAPABILITIES.map((c) => row(`cap-${c.id}`, `${t(capKey(c))} - ${t(capKey(c, "_w"))}`, t("capPalette"),
        () => useApp.setState({ capsOpen: t(capKey(c)), capsTab: "abilities" }), { late: true })),
      // DS1: How do I…? - each task a row (after the commands that match as well): the dialog's tab at that task
      ...HOW_TOS.map(howRow),
      // F22: every tab is reachable by name, however many there are
      ...st().ws.tabs.map((tb, i) => row(`goto-${tb.id}`, t("goToTab", { name: tb.name || `${t("tab")} ${i + 1}` }), t("tab"), () => actions.switchTab(tb.id), { icon: <Icon.Layout /> })),
      st().mavlink?.running
        ? row("mav-off", t("mavCmdDisconnect"), t("files"), () => { mavlinkDisconnect(); }, { icon: <Icon.Live /> })
        : row("mav-on", t("mavCmdConnect"), t("files"), () => useApp.setState({ liveMenuOpen: true }), { icon: <Icon.Live /> }),
    ];
    for (const [r, c] of [[1, 1], [2, 1], [3, 1], [4, 1], [2, 2]] as const)
      base.push(row(`layout${r}${c}`, `${t("layout")} ${r} × ${c}`, t("layout"), () => actions.setLayout(r, c), { icon: <Icon.Layout /> }));
    for (const run of runs)
      for (const s of run.signals) {
        const lb = run.format === "derived" ? derivedLabel(runs, s, lang) : null;     // WA: found by its label and its name
        base.push({ id: s.id, label: lb ?? s.name, group: run.name, more: lb ? s.name : "", signal: true, icon: <Icon.Analysis />, run: () => actions.addSignal(s.id) });
      }
    return base;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runs, open, t, lang]);

  // How do I… > Do it on a command with a second list (Legend ▸): Ctrl+K opens on that list
  const openSub = useApp((s) => s.paletteSub);
  useEffect(() => {
    if (!open || !openSub) return;
    const c = cmds.find((x) => x.id === openSub);
    if (c?.sub) setSub({ head: c.label, cmds: c.sub().map(subRow), time: c.time });
    useApp.setState({ paletteSub: null });
  }, [open, openSub, cmds]);

  // T24: quick open (Ctrl+P) - favourites, recent folders (open in the file dialog), recent files
  const quick: Cmd[] = [];
  if (mode === "open") {
    const folder = (p: string) => () => useApp.setState({ browserOpen: true, browserStart: p });
    const seen = new Set<string>();
    const once = (p: string) => { const k = p.toLowerCase(); if (seen.has(k)) return false; seen.add(k); return true; };
    for (const f of places?.favourites ?? []) if (f.exists && once(f.path)) quick.push({ id: `fav:${f.path}`, label: f.path, group: t("placesFav"), icon: <Icon.Folder />, run: folder(f.path) });
    for (const r of recentToOpen(12)) if (r.exists) quick.push({ id: `file:${r.path}`, label: r.name, group: r.folder, icon: <Icon.File />, run: () => { openPaths([r.path]); } });
    for (const f of places?.recent ?? []) if (f.exists && once(f.path)) quick.push({ id: `dir:${f.path}`, label: f.path, group: t("placesRecent"), icon: <Icon.Folder />, run: folder(f.path) });
  }
  // DS1: what is typed - the commands first (by their words in both languages), then the signals (rankEntries); quick
  // open (Ctrl+P) keeps its files' order of matching
  const ranked = mode === "open" ? tieredSort(quick, (c) => `${c.label} ${c.group}`, q) : rankEntries(sub ? sub.cmds : cmds, q) as Cmd[];
  // ANA F12: a typed time (12.5, 12.5s, 1:02.5; a clock recording's 10:42:07) - first in the list
  const ext = recordingExtent(runs);
  const typedT = mode !== "open" && (!sub || sub.time) && useApp.getState().area === "recordings" && ext ? parseTimeFor(q, ext) : null;
  const goT: Cmd[] = typedT === null ? [] : [{ id: "goto-t", label: t("anaGoToT", { t: isClock(ext) ? clockText(typedT) : `${fmtNum(typedT, useApp.getState().lang, 10)} s` }),
    group: t("cursor"), icon: <Icon.Cursor />, run: () => actions.goToTime(typedT) }];
  const items0 = [...goT, ...ranked].slice(0, 60);
  // W8: nothing typed - the recent commands first, then every command under its group's header
  const grouped = mode !== "open" && !q.trim() && !sub;
  const rows: Row[] = [];
  let items: Cmd[] = items0;
  if (grouped) {
    const byId = new Map(cmds.map((c) => [c.id, c]));
    const recent = recentCommands().map((id) => byId.get(id)).filter((c): c is Cmd => !!c && !c.unmet);
    const groups = new Map<string, Cmd[]>();
    // (a command that needs what is not there yet is listed only when typed - greyed, with what it needs)
    for (const c of cmds.filter((c) => !c.signal && !c.unmet)) groups.set(c.group, [...(groups.get(c.group) ?? []), c]);
    items = [];
    const add = (head: string, cs: Cmd[]) => { if (!cs.length) return; rows.push({ head }); for (const c of cs) { rows.push({ cmd: c, n: items.length }); items.push(c); } };
    add(t("palRecent"), recent);
    for (const [g, cs] of groups) add(g, cs);
  } else {
    if (sub) rows.push({ head: sub.head });
    items.forEach((c, n) => rows.push({ cmd: c, n }));
  }
  const groupIcon: Record<string, React.ReactNode> = {
    [t("layout")]: <Icon.Layout />, [t("logEvents")]: <Icon.Log />, [t("plot")]: <Icon.Chart />, [t("objects")]: <Icon.Globe />,
    [t("files")]: <Icon.File />, [t("tab")]: <Icon.Layout />, [t("cursor")]: <Icon.Cursor />, [t("theme")]: <Icon.Settings />,
  };
  const iconOf = (c: Cmd) => c.icon ?? groupIcon[c.group] ?? <Icon.Chevron />;
  // a command with a second list (UR20: Confluence…) shows it in place; Backspace on an empty field goes back
  const runCmd = (c: Cmd) => {
    // DS1: a command whose need is not met says what it needs (its row says it too)
    if (c.unmet !== undefined) { useApp.getState().toast({ kind: "info", text: c.unmet ? `${c.label} - ${c.unmet}` : c.label }); return true; }
    if (mode !== "open" && !sub && c.id !== "goto-t") rememberCommand(c.id);
    if (c.sub) { setSub({ head: c.label, cmds: c.sub().map(subRow), time: c.time }); setQ(""); setSel(0); return false; }
    c.run();
    return true;
  };

  useEffect(() => { setSel(0); }, [q]);
  useEffect(() => { listRef.current?.querySelector(".pal-item.on")?.scrollIntoView({ block: "nearest" }); }, [sel]);

  if (!open) return null;
  const tab = activeTab(useApp.getState().ws);
  return (
    <div className="scrim" onMouseDown={close}>
      <div className="dialog" role="dialog" aria-label={t("commands")} onMouseDown={(e) => e.stopPropagation()}>
        <input className="palette-input" autoFocus value={q} placeholder={mode === "open" ? t("quickOpen") : t("commands")} aria-label={mode === "open" ? t("quickOpen") : t("commands")}
          onChange={(e) => { setQ(e.target.value); setSel(0); }}
          onKeyDown={(e) => {
            if (e.key === "Escape") { if (sub) setSub(null); else close(); }
            else if (e.key === "Backspace" && sub && !q) { e.preventDefault(); setSub(null); }
            else if (e.key === "ArrowDown") { e.preventDefault(); setSel((s) => Math.min(items.length - 1, s + 1)); }
            else if (e.key === "ArrowUp") { e.preventDefault(); setSel((s) => Math.max(0, s - 1)); }
            // 1.40: the row picked, or the first - a row the pointer rested on in the longer list before the typing
            // (sel left past the end of the filtered list) made a quick Enter do nothing
            else if (e.key === "Enter" && (items[sel] ?? items[0])) { if (runCmd(items[sel] ?? items[0])) close(); }
          }} />
        <div className="dialog-body" ref={listRef} role="listbox">
          {!items.length && <p className="empty-note">{mode === "open" ? t("quickOpenNone") : sub?.time ? t("anaGoToHint") : t("noCommands")}</p>}
          {rows.map((r) => "head" in r ? <div key={`h-${r.head}`} className="pal-head" role="presentation">{r.head}</div> : (() => {
            const c = r.cmd, i = r.n;
            return (
              <button key={`${c.id}-${i}`} role="option" aria-selected={i === sel} aria-disabled={c.unmet !== undefined || undefined}
                className={`pal-item${i === sel ? " on" : ""}${c.unmet !== undefined ? " pal-unmet" : ""}`} data-cmd={c.id}
                title={c.help} onMouseEnter={() => setSel(i)} onClick={() => { if (runCmd(c)) close(); }}>
                {iconOf(c)}<span className="pal-label">{c.label}{c.unmet && <span className="pal-need"> - {c.unmet}</span>}</span>
                {/* UR20: the right column is for the shortcut; a category is the list's header, not repeated per row -
                    only a signal says its file (and the plot it goes to) */}
                {/* (quick open, Ctrl+P: the group is where the file is - a folder, Recent folders - kept) */}
                <span className="grp">{mode === "open" ? c.group : runs.some((rn) => rn.name === c.group) && `${c.group} → ${tab.plots[tab.active] ? t("plotTitle", { n: tab.active + 1 }) : ""}`}</span>
                <span className="pal-keys">{c.keys && <span className="kbd">{c.keys}</span>}</span>
              </button>
            );
          })())}
        </div>
      </div>
    </div>
  );
}
