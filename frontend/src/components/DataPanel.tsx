import { countRender } from "../perf";
import { stretchText } from "../moment";
import { tagStyle } from "../tagInk";
import { goToFinding, kindsText, placeOf, signalLines } from "../quality";
import { DATA_EXTS } from "../values";
import { readAsItem } from "../readAs";
import { laneMenuForSignal } from "../lanes";
import { useEffect, useMemo, useRef, useState } from "react";
import { GROUP_MIN, HEURISTIC_SEPS, LOG_FORMATS, groupByPrefix, groupDerived, memberLabel, nameTree, subGroups, type TreeEntry } from "../signalGroups";
import { nameShown, signalUnit, withoutUnit } from "../units";
import { sparkPath, sparkVersion, useSpark } from "../sparks";
import type { RunInfo, SignalInfo, SignalQuality } from "../api";
import { fileMark, showFileTags, actions, activeTab, fileLabel, isHiddenRec, signalName, useApp } from "../store";
import { fmtInt, fmtNum, useT } from "../i18n";
import { Icon } from "../icons";
import { targetPlots } from "../pairing";
import { clearFileItem } from "../clearing";
import { closeRun, openPaths, recentToOpen, refreshRecent, soon, reloadRun } from "../files";
import { fileTimeLines, shortClock } from "../fileTimes";
import TemplateStrip from "./TemplateStrip";
import { tx } from "../templates";
import FoundBar from "./FoundBar";
import { findLabel, findIn, onSomeMap, runFind } from "../found";
import { applySyncOffset } from "../sync";
import { openMenu, prompt } from "./Overlays";
import { pickPath } from "../store";
import { openRecordings, tabRun } from "../tabRun";
import { describeTransform } from "../transforms";
import { SIGNAL_MIME } from "./PlotView";
import { api } from "../api";
import { createSignalItem } from "../createSignalMenu";
import { deleteMadeSignals, renameMadeSignal } from "../derivedOps";
import { derivedLabel, derivedParts } from "../derivedLabel";
import { fxMenuItems } from "../fxActions";
import { gridNote, quickOpItems } from "../quickOps";
import { clickable, flatSub } from "../menuRows";
import { MENU_ROWS } from "../lineMenu";
import { addToGroup, groupNames, groupTree, removeFromGroup, renameGroup, ungroup, type GroupNode } from "../userGroups";
import type { MenuItem } from "../store";
import { askJoin, chooseFilesFor, joinFiles, leaveRecording, renameGroup as renameRecGroup, splitGroup } from "../recGroups";
import { chooseLinkSet, linkedRecordings } from "../linkSet";
import { copyBase, homeRecording, joinHintOf, listRecordings, madeByHome, recordingOf, recordingsMadeFrom } from "../recordings";
import { FileTag, MadeMark } from "./FileTag";
import { madeTip } from "../madeTip";
import { moveRecording } from "../recOrder";

const REC_MIME = "application/x-sv-recording";       // LY4: a recording's row dragged by its grip

/* Virtualized rows: only what is on screen is in the DOM (thousands of signals). */
type Row =
  | { kind: "run"; run: RunInfo; closed: boolean; h: number; depth?: number }
  | { kind: "parts"; run: RunInfo; members: string[]; closed: boolean; h: number }
  | { kind: "group"; runId: string; key: string; ids: string[]; closed: boolean; h: number; depth?: number; label?: string; name?: string }
  | { kind: "sig"; sig: SignalInfo; depth: number; h: number; ugroup?: string; label?: string }
  | { kind: "uroot"; closed: boolean; n: number; h: number }
  | { kind: "ugroup"; node: GroupNode; closed: boolean; h: number };
const H_RUN = 30, H_GROUP = 26, H_SIG = 26, OVERSCAN = 10;

import { exactMatch, fuzzyMatch } from "../fuzzy";
/** D2: quick chips show from this many signals on (a small file is read at a glance), at most QUICK_N. */
const QUICK_MIN = 40, QUICK_N = 6;

/** Smart search: substrings, letters in order, or one typo (see fuzzy.ts). */
const match = (name: string, q: string) => fuzzyMatch(name, q);
/** KB-1: a row that folds on a click folds on Enter / Space too - while the row itself shows the keyboard's focus
 *  (a row a click left the focus on keeps Space for the plots, as a clicked button does). */
const foldKey = (e: React.KeyboardEvent<HTMLElement>) => {
  if (e.target !== e.currentTarget || (e.key !== "Enter" && e.key !== " ") || !e.currentTarget.matches(":focus-visible")) return;
  e.preventDefault();
  e.currentTarget.click();
};

function Highlight({ text, q }: { text: string; q: string }) {
  const tok = q.trim().split(/\s+/)[0];
  if (!tok) return <>{text}</>;
  const i = text.toLowerCase().indexOf(tok.toLowerCase());
  if (i < 0) return <>{text}</>;
  return <>{text.slice(0, i)}<mark>{text.slice(i, i + tok.length)}</mark>{text.slice(i + tok.length)}</>;
}

const FLIGHT_FORMATS = new Set(["bin", "tlog", "ulg"]);

export default function DataPanel() {
  const busyNow = useApp((s) => s.busy);
  countRender("DataPanel");
  const t = useT();
  const lang = useApp((s) => s.lang);
  const runs = useApp((s) => s.runs);
  const hiddenRecs = useApp((s) => s.hiddenRecs);       // LY4
  const recIds = useMemo(() => listRecordings(runs).map((r) => r.id), [runs]);   // LY4: the recordings, in order
  const recGroups = useApp((s) => s.ws.recordingGroups);
  const groupOfRun = (id: string) => recGroups?.find((g) => g.members.includes(id)) ?? null;
  // 26.U7: the data-quality summaries of the open files: a badge on a file, a mark on its signals
  const quality = useApp((s) => s.quality);
  const sigQuality = useMemo(() => {
    const m = new Map<string, SignalQuality>();
    for (const [rid, q] of Object.entries(quality)) for (const x of q.signals) if (x.issues.length) m.set(`${rid}/${x.name}`, x);
    return m;
  }, [quality]);
  const ws = useApp((s) => s.ws);
  const [q, setQ] = useState("");
  const [closed, setClosed] = useState<Record<string, boolean>>({});
  const [renameRun, setRenaming] = useState<string | null>(null);
  const linkRuns = useApp((s) => s.linkRuns);
  const linkEdits = useApp((s) => s.linkEdits);
  const streaming = useApp((s) => s.streaming);
  const newerOnDisk = useApp((s) => s.newerOnDisk);
  const activity = useApp((s) => s.activity);
  // signals selected in the list: Ctrl / Shift + click, the checkboxes, or "select" from a search
  const picked = useApp((s) => s.listSel);
  const setPicked = (ids: string[]) => useApp.setState({ listSel: ids });
  const pickedSet = useMemo(() => new Set(picked), [picked]);
  const selUsed = useApp((s) => s.listSelUsed);
  // after an action ran on the selection, the next pick starts a NEW selection (no removing one by one)
  const togglePick = (id: string) => {
    const { listSel, listSelUsed } = useApp.getState();
    const next = listSel.includes(id) ? listSel.filter((x) => x !== id) : [...(listSelUsed ? [] : listSel), id];
    useApp.setState({ listSel: next, listAnchor: id, listSelUsed: false });
    span.current = { base: next, fromPick: true };          // Ctrl+click X, then Shift+click Y: X..Y
  };
  /** every id in `ids` selected -> unselect them all, else add them all (a group's checkbox / Ctrl+click) */
  const toggleMany = (ids: string[]) => {
    const { listSel, listSelUsed } = useApp.getState();
    const cur = new Set(listSel);
    const all = ids.every((id) => cur.has(id));
    useApp.setState({ listSel: all ? listSel.filter((id) => !ids.includes(id)) : Array.from(new Set([...(listSelUsed ? [] : listSel), ...ids])), listSelUsed: false });
    span.current.fromPick = false;
  };
  const clearSel = () => { useApp.setState({ listSel: [], listAnchor: null, listSelUsed: false }); span.current = { base: [], fromPick: false }; };
  /* Shift ranges (owner, 2026-10-22): hold Shift, click 1 and 3 (or press on 1 and drag to 3) -> 1..3;
     let go of Shift, hold it again on 7 and click 11 -> 7..11 is ADDED (1..3 stays). Each new press of
     Shift starts a new range at the first signal clicked; a Ctrl+click just before is that start.
     `base` is what was selected before the current range, so the range can still grow or shrink. */
  const span = useRef<{ base: string[]; fromPick: boolean }>({ base: [], fromPick: false });
  const shiftWasUp = useRef(true);        // Shift was let go since the last Shift+press on a signal
  const dragging = useRef(false);         // the mouse button is held after a Shift+press: hovering extends
  useEffect(() => {
    const keyUp = (e: KeyboardEvent) => { if (e.key === "Shift") shiftWasUp.current = true; };
    const move = (e: MouseEvent) => {
      if (!e.shiftKey) shiftWasUp.current = true;           // also when the window missed the key itself
      const tree = treeRef.current;
      if (!dragging.current || !tree) return;
      if (!(e.buttons & 1)) { dragging.current = false; return; }
      const r = tree.getBoundingClientRect();               // near an edge: the list scrolls on
      if (e.clientY < r.top + 24) tree.scrollTop -= 18;
      else if (e.clientY > r.bottom - 24) tree.scrollTop += 18;
    };
    const up = () => { dragging.current = false; };
    window.addEventListener("keyup", keyUp); window.addEventListener("mousemove", move); window.addEventListener("mouseup", up);
    return () => { window.removeEventListener("keyup", keyUp); window.removeEventListener("mousemove", move); window.removeEventListener("mouseup", up); };
  }, []);
  const refresh = async () => { useApp.setState({ runs: await api.listRuns(), dataVersion: useApp.getState().dataVersion + 1 }); actions.dropStaleRanges(); };
  const fail = (e: unknown) => useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
  const fileMenu = (e: React.MouseEvent, run: RunInfo) => {
    if (run.format === "derived") return;
    const inGroup = groupOfRun(run.id);
    const files = runs.filter((r) => r.format !== "derived" && r.format !== "group");
    // LY4: the recordings' order - who is A (also: drag the row's grip)
    const recs = listRecordings(runs).map((r) => r.id), at = recs.indexOf(run.id);
    // DS2 (the audit's design (a)): the recording, what the app finds in it, its quality and work, Remove - at most 12
    // rows, the time and the order in one submenu; every item a registry command
    const span = (() => { const c = useApp.getState().cursor; return c.on && c.dual && c.t1 !== null && c.t2 !== null && c.t1 !== c.t2 ? c.t1 - c.t2 : null; })();
    const timeOrder: MenuItem[] = [
      // the offset, the time column and its unit - one place (the offset alone was a prompt here)
      ...(run.timeAxis ? [{ cmd: "file-timeaxis", label: t("timeAxisMenu"), run: () => useApp.setState({ timeAxisFor: run.id }) }] : []),
      ...(runs.filter((r) => r.format !== "derived").length > 1 ? [{ cmd: "syncalign", label: t("syncMenu") + "…", run: () => useApp.setState({ syncFor: run.id }) }] : []),
      ...(span !== null ? [{ cmd: "file-sync-cursor", label: t("syncCursorMenu", { s: span.toFixed(3) }), run: () => { applySyncOffset(run.id, (run.timeOffset ?? 0) + span); } }] : []),
      // LY4: the recordings' order - who is A (also: drag the row's grip)
      ...(at >= 0 && recs.length > 1 ? [{ label: "", run: () => {}, sep: true }, { label: t("mnRecOrder"), run: () => {}, heading: true },
        { cmd: "file-up", label: t("ly4RecUp"), run: () => { void moveRecording(run.id, at - 1); }, disabled: at === 0 },
        { cmd: "file-down", label: t("ly4RecDown"), run: () => { void moveRecording(run.id, at + 1); }, disabled: at === recs.length - 1 }] : []),
    ];
    while (timeOrder[0]?.sep) timeOrder.shift();
    openMenu(e, [
      { label: t("mnFileRec"), run: () => {}, heading: true },
      { cmd: "file-rename", label: t("rename"), run: () => setRenaming(run.id) },
      { cmd: "file-tag", label: t("fileTag") + "…", run: async () => {      // T46
        const v = await prompt(t("fileTag"), `${run.name} - ${t("fileTagLimit")}`, fileMark(runs, run.id)?.tag ?? run.tag ?? "");
        if (v !== null && v.trim()) { await api.patchRun(recordingOf(runs, run.id) ?? run.id, { tag: v.trim() }); refresh(); }
      } },
      { cmd: "file-desc", label: t("fileDescription") + "…", run: async () => {
        const v = await prompt(t("fileDescription"), run.name, run.description ?? "", true);
        if (v !== null) { await api.patchRun(run.id, { description: v }); refresh(); }
      } },
      ...(timeOrder.length ? [{ cmd: "file-timeorder", label: t("mnTimeOrder"), run: () => {}, items: timeOrder }] : []),
      // RG3: one recording of several files (a simulation written one file per part)
      // IV4: a file in or out of it on its own
      ...(run.format === "group" ? [{ cmd: "file-split", label: t("rgSplit"), run: () => splitGroup(run.id) },
        { cmd: "mrj-add", label: t("rgAddFile"), run: () => chooseFilesFor(run.id), disabled: files.length <= (run.group?.members.length ?? 0) }]
        : files.length >= 2 ? [{ cmd: "mrj-join", label: t(inGroup ? "rgJoinAgain" : "rgJoinMenu") + "…", run: () => useApp.setState({ joinFor: run.id }) },
          ...(inGroup ? [{ cmd: "mrj-leave", label: t("rgLeave"), run: () => { void leaveRecording(run.id); } }] : [])] : []),
      // AU1: what the app can do by itself with this file (the same finds as the panel's *Found in this file* line)
      { cmd: "file-found", label: t("fndMenu"), run: () => {}, items: (() => {
        const fs = findIn(run, runs, onSomeMap);
        return [...(fs.length ? fs.map((f) => ({ cmd: "file-found", label: findLabel(t, f), run: () => { void runFind(f.id, run); } }))
          : [{ cmd: "file-found", label: t("fndNone"), run: () => {}, disabled: true }]),
          // MT4: what the app finds by itself, and a recording made that way to try it
          { label: "", run: () => {}, sep: true }, { cmd: "naming", label: t("nmBuildLink"), run: () => useApp.setState({ namingOpen: true }) }];
      })() },
      { label: t("mnQualityWork"), run: () => {}, heading: true },
      { cmd: "file-quality", label: t("dqMenu"), run: () => useApp.setState({ qualityFor: run.id }) },
      { cmd: "file-samework", label: t("sameWorkMenu"), run: () => useApp.setState({ sameWorkFor: run.id }) },
      { ...clearFileItem(run.id), cmd: "file-clear" },
      { cmd: "file-replace", label: t("replaceFile"), run: async () => {
        const path = await pickPath({ mode: "open", title: t("replaceFile"), exts: DATA_EXTS });
        if (!path) return;
        try { await api.replace(run.id, path); refresh(); } catch (err) { fail(err); }
      } },
      // (Reload: the ↻ next to the file, or F5 / the panel's ↻ for every file - T49 item 4)
      { label: "", run: () => {}, sep: true },
      { cmd: "file-remove", label: t("closeFile"), run: () => { void closeRun(run.id); }, danger: true },     // LY4: says what went, Undo
    ]);
  };
  // several selected signals, one into each plot of the tab (X beside X, Y beside Y...)
  const onePerPlotItem = (ids: string[], after?: () => void) => {
    const n = targetPlots(activeTab(useApp.getState().ws).plots).length;
    return { cmd: "sel-oneper", label: t("onePerPlot", { n }), run: () => { actions.addSignalsOnePerPlot(ids); after?.(); }, disabled: n === 0 };
  };
  const plotMenu = (e: React.MouseEvent, ids: string[]) => {
    const used = () => useApp.setState({ listSelUsed: true });
    openMenu(e, [
      { cmd: "sel-plot", label: t("selPlotMany", { n: ids.length }), run: () => { actions.addSignals(ids); used(); } },
      { cmd: "sel-newplots", label: t("groupEachNewPlot"), run: () => { actions.addSignalsToNewPlots(ids); used(); } },
      onePerPlotItem(ids, used),
    ]);
  };
  /* the user's groups: put signals in one (a new one, named), or take one out of the group it is listed in */
  const groupItems = (ids: string[], inGroup?: string): MenuItem[] => {
    const names = groupNames();
    const newGroup = async () => {
      const v = await prompt(t("ugNew"), t("ugNameLabel"), t("ugDefault", { n: names.length + 1 }));
      if (v !== null) addToGroup(v, ids);
    };
    return [
      { cmd: "sel-group", label: ids.length > 1 ? t("ugGroupN", { n: ids.length }) : t("ugAddTo"), run: () => {},
        items: [{ cmd: "sel-group", label: t("ugNew") + "…", run: newGroup }, ...(names.length ? [{ label: "", run: () => {}, sep: true }] : []),
          ...names.map((g) => ({ cmd: "sel-group", label: g, run: () => addToGroup(g, ids) })),
          ...(inGroup ? [{ label: "", run: () => {}, sep: true }, { cmd: "sel-ungroup", label: t("ugRemoveFrom", { g: inGroup }), run: () => removeFromGroup(inGroup, ids) }] : [])] },
    ];
  };
  /* a made signal (Create signals): rename it here, not only there (how it is made and its delete: fxMenuItems, MR9) */
  const madeItems = (ids: string[]): MenuItem[] => {
    const made = ids.filter((id) => id.startsWith("derived/"));
    if (made.length !== 1) return [];
    return [{ cmd: "sel-rename", label: t("dsRename") + "…", run: () => { renameMadeSignal(made[0]); } }];
  };
  const shortName = (id: string) => id.slice(id.indexOf("/") + 1);
  const sigMenu = (e: React.MouseEvent, sig: SignalInfo, inGroup?: string) => {
    const sel = useApp.getState().listSel;
    if (sel.length > 1 && sel.includes(sig.id)) {
      // right-click on one of several selected signals: the menu acts on all of them
      const originals = sel.filter((id) => !id.startsWith("derived/"));
      const used = () => useApp.setState({ listSelUsed: true });
      // DS2: the selection's quick operations first (as many as fit in 12 rows), then plot, change / create, group
      const rest: MenuItem[] = [
        { label: t("mnPlotHead"), run: () => {}, heading: true },
        { cmd: "sel-plot", label: t("selPlotMany", { n: sel.length }), run: () => { actions.addSignals(sel); used(); } },
        { cmd: "sel-plotmore", label: t("mnMorePlots"), run: () => {}, items: [
          { cmd: "sel-newplots", label: t("groupEachNewPlot"), run: () => { actions.addSignalsToNewPlots(sel); used(); } },
          onePerPlotItem(sel, used),
          // TB6: the two pictures of the values themselves - their spread, and Z over X and Y (the names say which is which)
          { cmd: "sel-hist", label: t("selHistMany", { n: sel.length }), run: () => { actions.addSignalsToOneNewPlot(sel, "hist"); used(); } },
          ...(sel.length === 3 ? [{ cmd: "sel-contour", label: t("selContour3", { x: shortName(sel[0]), y: shortName(sel[1]), z: shortName(sel[2]) }),
            run: () => { actions.addSignalsToOneNewPlot(sel, "contour"); used(); } }] : []),
        ] },
        { label: t("mnChange"), run: () => {}, heading: true },
        { cmd: "sel-change", label: t("mnChangeCreate"), run: () => {}, items: [
          { cmd: "sel-change", label: t("tfEditMany", { n: sel.length }), run: () => useApp.setState({ transformTargets: sel }) },
          ...flatSub(fxMenuItems(sel)),                      // MR9: the changes' steps, the made signals (fxActions.ts)
          ...flatSub([{ ...createSignalItem(sel), cmd: "sel-create" }]),
          // MSG1: byte columns, one message per row (byte_0..byte_N)
          { cmd: "sel-decode", label: t("sigDecodeMessages"), run: () => { useApp.setState({ panel: "messages", msgFocus: { ids: originals } }); used(); }, disabled: originals.length < 2 },
        ] },
        { label: "", run: () => {}, sep: true },
        ...groupItems(sel, inGroup),
        ...madeItems(sel),
        { label: "", run: () => {}, sep: true },
        { cmd: "sel-clear", label: t("clearSelection"), run: clearSel },
      ];
      return openMenu(e, [...quickOpItems(sel, undefined, MENU_ROWS - clickable(rest).length), ...rest]);
    }
    return sigMenu1(e, sig, inGroup);
  };
  const sigMenu1 = (e: React.MouseEvent, sig: SignalInfo, inGroup?: string) => openMenu(e, [
    { label: t("mnPlotHead"), run: () => {}, heading: true },
    ...(() => {
      const tb = activeTab(useApp.getState().ws); const p = tb.plots[tb.active];
      return p?.signals.some((s) => s.sig === sig.id)
        ? [{ cmd: "line-remove", label: t("removeFromActivePlot"), run: () => actions.removeSignal(p.id, sig.id) }]
        : [{ cmd: "sel-plot", label: t("addSigToActivePlot"), run: () => actions.addSignalLinked(sig.id) }];
    })(),
    { cmd: "sel-newplots", label: t("newPlot"), run: () => actions.addSignalToNewPlot(sig.id) },
    { cmd: "sel-plotmore", label: t("mnMorePlots"), run: () => {}, items: [
      { cmd: "sel-hist", label: t("selHistOne"), run: () => actions.addSignalsToOneNewPlot([sig.id], "hist") },      // TB6
      { cmd: "sel-fft", label: t("anbSpectrumOne"), run: () => actions.addSignalsToOneNewPlot([sig.id], "fft") },  // ANB F8
      { cmd: "sel-asx", label: t("useAsX"), run: () => { const tb = activeTab(useApp.getState().ws); const p = tb.plots[tb.active]; if (p) actions.setAsX(p.id, sig.id); } },
    ] },
    { label: t("mnCompareHead"), run: () => {}, heading: true },
    // L9: the same name but for one segment (nav1 / nav2, XKF1[0] / XKF1[1], truth / nav)
    { cmd: "sel-similar", label: t("simMenu"), run: () => useApp.setState({ similarDialog: { runId: sig.id.slice(0, sig.id.indexOf("/")), ids: [sig.id] } }) },
    { label: t("mnChange"), run: () => {}, heading: true },
    // T49 item 7: one way to change a signal itself (the same as Create signals > Change this signal)
    { cmd: "sel-change", label: t("tfEdit"), run: () => useApp.setState({ transformTargets: [sig.id] }) },
    ...fxMenuItems([sig.id]),                     // MR9
    { ...createSignalItem(sig.id), cmd: "sel-create" },
    // MSG1: a byte stream (whole numbers 0..255): its messages found and plotted
    ...(sig.labels || sig.discrete || sig.id.startsWith("derived/") ? [] : [{ cmd: "sel-decode", label: t("sigDecodeMessages"), run: () => useApp.setState({ panel: "messages", msgFocus: { ids: [sig.id] } }) }]),
    // a state (texts, or a few values): a lane on the tab or on every tab without adding it to a plot first
    ...(sig.labels || sig.discrete ? [{ cmd: "sel-lane", label: t("mnLaneWhere"), run: () => {}, items: laneMenuForSignal(sig.id).map((x) => ({ ...x, cmd: "sel-lane" })) }] : []),
    // 26.A5: held or interpolated between samples - what was detected, and the user's correction
    ...(() => { const it = readAsItem(sig); return it ? [{ ...it, cmd: "sel-readas", items: it.items?.map((x) => ({ ...x, cmd: "sel-readas" })) }] : []; })(),
    { label: "", run: () => {}, sep: true },
    ...groupItems([sig.id], inGroup),
    ...madeItems([sig.id]),
  ]);

  // recent files that are not open now, to add one more file quickly
  const recentMenu = async (e: React.MouseEvent) => {
    const at = { clientX: e.clientX, clientY: e.clientY, preventDefault() {}, stopPropagation() {} } as React.MouseEvent;
    await soon(refreshRecent());
    const items = recentToOpen(8);
    openMenu(at, [
      ...(items.length ? items.map((x) => ({ cmd: "quickopen", label: x.exists ? `${x.name}  ·  ${x.folder}` : `${x.name}  ·  ${t("notFound")}`,
        run: () => openPaths([x.path]), disabled: !x.exists }))
        : [{ cmd: "quickopen", label: t("recentNone"), run: () => {}, disabled: true }]),
      { label: "", run: () => {}, sep: true },
      { cmd: "open", label: t("openFiles") + "…", run: () => useApp.setState({ browserOpen: true }) },
    ]);
  };

  const dataFiles = runs.filter((r) => r.format !== "derived").length;
  const sharesNames = useMemo(() => {
    const seen = new Set<string>();
    for (const r of runs) if (r.format !== "derived" && r.format !== "group") { if (r.signals.some((x) => seen.has(withoutUnit(x.name)))) return true; r.signals.forEach((x) => seen.add(withoutUnit(x.name))); }
    return false;
  }, [runs]);
  const fileOfSig = (id: string) => (dataFiles > 1 ? recordingsMadeFrom(runs, id).map((r) => fileLabel(runs, id.startsWith("derived/") ? r : id.slice(0, id.indexOf("/")))).join(", ") : null);
  const tab = activeTab(ws);
  const activePlot = tab.plots[tab.active];
  // U7: the signals on the active tab's plots (their groups start open)
  const onTabKey = useApp((st) => activeTab(st.ws).plots.flatMap((p) => p.signals.map((x) => x.sig)).join("|"));
  const onTab = useMemo(() => new Set(onTabKey.split("|")), [onTabKey]);
  const colorOf = useMemo(() => {
    const m = new Map<string, string>();
    activePlot?.signals.forEach((s) => m.set(s.sig, s.color));
    return m;
  }, [activePlot]);

  // D2: how many signals are open (the panel head's count), and quick chips for big files: the groups this
  // tab already uses, then the largest - any format (a log's messages, a .mat's structs, a table's prefixes)
  const nSignals = runs.reduce((a, r) => a + r.signals.length, 0);
  const quick = useMemo(() => {
    if (nSignals < QUICK_MIN) return [];
    const grp = (name: string) => { const i = name.indexOf("."); return i > 0 ? name.slice(0, i) : null; };
    const size = new Map<string, number>(), used: string[] = [];
    for (const r of runs) for (const s of r.signals) {
      const g = grp(s.name);
      if (!g) continue;
      size.set(g, (size.get(g) ?? 0) + 1);
      if (onTab.has(s.id) && !used.includes(g)) used.push(g);
    }
    const big = Array.from(size.keys()).sort((a, b) => size.get(b)! - size.get(a)!);
    return Array.from(new Set([...used, ...big])).slice(0, QUICK_N);
  }, [runs, onTab, nSignals]);

  // shown while the search is in use (focused, or text in it): the screen keeps its count of controls
  const [searchFocus, setSearchFocus] = useState(false);
  // D14: the profile's pinned searches (a template's or the user's), as chips before the quick ones
  const pins = useApp((s) => s.ws.searches) ?? [];
  const quickShown = (quick.length > 0 || pins.length > 0) && (searchFocus || q.trim() !== "");
  const qPinned = pins.some((p) => p.q === q.trim());

  const [groupOpen, setGroupOpen] = useState<Record<string, boolean>>({});
  // while searching every match starts open, but files and groups can still be collapsed
  // ("r:<run>" / "g:<run>|<group>" -> closed); forgotten when the search is cleared
  const [sClosed, setSClosed] = useState<Record<string, boolean>>({});
  const searching = !!q.trim();
  useEffect(() => { if (!searching) setSClosed({}); }, [searching]);
  const treeRef = useRef<HTMLDivElement>(null);
  const [view, setView] = useState({ top: 0, height: 600 });
  useEffect(() => {
    const el = treeRef.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setView((v) => ({ ...v, height: el.clientHeight })));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  // exact matches (in any file) win; approximate ones are shown only when nothing matches exactly
  // WA: a vector / attitude result is found by its label too
  const labelOf = (x: SignalInfo) => (x.id.startsWith("derived/") ? derivedLabel(runs, x, lang) : null);
  const anyExact = !!q.trim() && runs.some((r) => r.signals.some((x) => exactMatch(x.name, q) || exactMatch(labelOf(x) ?? "", q)));
  const found = (sigs: SignalInfo[]) => (!q.trim() ? sigs : sigs.filter((x) => (anyExact ? exactMatch(x.name, q) || exactMatch(labelOf(x) ?? "", q)
    : match(x.name, q) || (!!labelOf(x) && match(labelOf(x)!, q)))));
  // DRV-1: a made signal is listed in the file it is made from; one made from several files stays under Derived
  const homes = useMemo(() => madeByHome(runs), [runs]);
  const filtered = runs.map((r) => {
    const made = found(r.format === "derived" ? homes.get(null) ?? [] : homes.get(r.id) ?? []), own = r.format === "derived" ? [] : found(r.signals);
    return { run: r, own, made, sigs: [...made, ...own] };
  }).filter((f) => f.run.format !== "derived" || f.made.length > 0);
  const anyMatch = filtered.some((f) => f.sigs.length);

  const rows = useMemo(() => {
    const out: Row[] = [];
    // the user's own groups (named, nested) above the files
    const byId = new Map<string, SignalInfo>();
    for (const r of runs) for (const x of r.signals) byId.set(x.id, x);
    const tree = groupTree(ws.sigGroups ?? [], (id) => { const x = byId.get(id); return !!x && (!q.trim() || match(x.name, q)); });
    if (tree.length) {
      const rootClosed = searching ? !!sClosed["u:"] : !!closed["u:"];
      out.push({ kind: "uroot", closed: rootClosed, n: new Set(tree.flatMap((n) => n.all)).size, h: H_RUN });
      const walk = (n: GroupNode) => {
        const k = `u|${n.path}`;
        const open = searching ? !sClosed[`g:${k}`] : groupOpen[k] ?? true;
        out.push({ kind: "ugroup", node: n, closed: !open, h: H_GROUP });
        if (!open) return;
        n.children.forEach(walk);
        n.sigs.forEach((id) => out.push({ kind: "sig", sig: byId.get(id)!, depth: n.depth + 1, h: H_SIG, ugroup: n.path }));
      };
      if (!rootClosed) tree.forEach(walk);
    }
    // MR6: a joined recording lists its files under it (folded) - they are not listed again at the top
    const sigsOf = new Map(filtered.map((f) => [f.run.id, f.sigs])), madeOf = new Map(filtered.map((f) => [f.run.id, f.made]));
    const partOf = new Map<string, string>();
    for (const r of runs) if (r.format === "group") for (const m of r.group?.members ?? []) partOf.set(m, r.id);
    const hasMatch = (r: RunInfo): boolean => !!sigsOf.get(r.id)?.length || (r.format === "group" && (r.group?.members ?? []).some((m) => !!sigsOf.get(m)?.length));
    const addParts = (g: RunInfo) => {
      const members = (g.group?.members ?? []).filter((m) => sigsOf.has(m) && (!searching || !!sigsOf.get(m)?.length));
      if (!members.length) return;
      const k = `p:${g.id}`;
      const open = searching ? !sClosed[k] : !!groupOpen[k];
      out.push({ kind: "parts", run: g, members, closed: !open, h: H_GROUP });
      if (open) for (const m of members) { const r = runs.find((x) => x.id === m); if (r) addRun(r, sigsOf.get(m) ?? [], 1); }
    };
    // made signals: those made together (a vector's components, a frame conversion's axes) as one group, by its readable label (WA)
    const addMade = (runId: string, made: SignalInfo[], d0: number) => {
      for (const g of groupDerived(made)) {
        const key = `ƒ|${g.key}`, gk = `${runId}|${key}`, open = searching ? !sClosed[`g:${gk}`] : groupOpen[gk] ?? true;
        if (!g.key) { g.items.forEach((sig) => out.push({ kind: "sig", sig, depth: d0, h: H_SIG, label: signalName(runs, sig.id, false) })); continue; }
        out.push({ kind: "group", runId, key, ids: g.items.map((x) => x.id), closed: !open, h: H_GROUP, ...(d0 ? { depth: d0 } : {}), label: derivedParts(runs, g.items[0], lang)?.group ?? g.key, name: g.key });
        if (open) g.items.forEach((sig) => out.push({ kind: "sig", sig, depth: 1 + d0, h: H_SIG, label: derivedParts(runs, sig, lang)?.comp ?? memberLabel(copyBase(runs, sig.name), g.key) }));
      }
    };
    const addRun = (run: RunInfo, all: SignalInfo[], d0: number) => {
      const closedRun = searching ? !!sClosed[`r:${run.id}`] : !!closed[run.id];
      out.push({ kind: "run", run, closed: closedRun, h: H_RUN, ...(d0 ? { depth: d0 } : {}) });
      if (run.format === "group" && !closedRun) addParts(run);
      if (closedRun) return;
      const made = madeOf.get(run.id) ?? [], sigs = all.slice(made.length);        // (made first: filtered, above)
      addMade(run.id, made, d0);
      if (run.format === "derived") return;
      const log = LOG_FORMATS.has(run.format);
      const many = run.signals.length > 200;
      // U7: a flight log's groups (more than 40 signals) start closed, except those with signals on
      // the tab's plots - what is plotted shows, the rest is a click away (a 73-signal log listed
      // every one of its groups open)
      const some = run.signals.length > 40;
      // N1: "." and "/" nest at any depth, whatever the number of signals (not in a flight log, whose
      // message.field names keep their grouping); a group with a plotted signal starts open
      const tree = log ? null : nameTree(sigs, (x) => x.name);
      if (tree) {
        const walk = (es: TreeEntry<SignalInfo>[], depth: number) => {
          for (const e of es) {
            if (e.kind === "item") { out.push({ kind: "sig", sig: e.t, depth: depth + d0, h: H_SIG, label: e.label }); continue; }
            const gk = `${run.id}|${e.node.key}`;
            const plotted = e.node.all.some((x) => onTab.has(x.id));
            const open = searching ? !sClosed[`g:${gk}`] : groupOpen[gk] ?? (plotted || (!many && (depth > 0 || !some)));
            out.push({ kind: "group", runId: run.id, key: e.node.key, label: e.node.label, ids: e.node.all.map((x) => x.id), closed: !open, h: H_GROUP, depth: depth + d0 });
            if (open) walk(e.node.entries, depth + 1);
          }
        };
        walk(tree, 0);
        return;
      }
      const seps = log ? undefined : HEURISTIC_SEPS;
      const groups = groupByPrefix(sigs, (s) => s.name, GROUP_MIN, seps);
      if (!groups) { sigs.forEach((sig) => out.push({ kind: "sig", sig, depth: d0, h: H_SIG })); return; }
      for (const g of groups) {
        const gk = `${run.id}|${g.key}`;
        // searching opens every matching group (the user may close it); otherwise big files start collapsed
        const open = searching ? !sClosed[`g:${gk}`] : groupOpen[gk] ?? (!many && !(some && !g.items.some((x) => onTab.has(x.id))));
        if (!g.key) { g.items.forEach((sig) => out.push({ kind: "sig", sig, depth: d0, h: H_SIG })); continue; }
        out.push({ kind: "group", runId: run.id, key: g.key, ids: g.items.map((x) => x.id), closed: !open, h: H_GROUP, ...(d0 ? { depth: d0 } : {}) });
        if (!open) continue;
        // a big group nests again by the rest of the name (IMU[0] > Acc > X...)
        const subs = subGroups(g.key, g.items, (x) => x.name, seps);
        if (!subs) { g.items.forEach((sig) => out.push({ kind: "sig", sig, depth: 1 + d0, h: H_SIG })); continue; }
        for (const sg of subs) {
          if (!sg.key) { sg.items.forEach((sig) => out.push({ kind: "sig", sig, depth: 1 + d0, h: H_SIG })); continue; }
          const sk = `${gk}|${sg.key}`;
          const sOpen = searching ? !sClosed[`g:${sk}`] : groupOpen[sk] ?? !many;
          out.push({ kind: "group", runId: run.id, key: `${g.key}|${sg.key}`, ids: sg.items.map((x) => x.id), closed: !sOpen, h: H_GROUP, depth: 1 + d0 });
          if (sOpen) sg.items.forEach((sig) => out.push({ kind: "sig", sig, depth: 2 + d0, h: H_SIG }));
        }
      }
    };
    for (const { run, sigs } of filtered) {
      if (partOf.has(run.id) && sigsOf.has(partOf.get(run.id)!)) continue;      // listed under its recording
      if (searching && !hasMatch(run)) continue;
      addRun(run, sigs, 0);
    }
    return out;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runs, q, closed, groupOpen, sClosed, ws.sigGroups, onTabKey, lang]);

  const offsets = useMemo(() => {
    const o = new Array(rows.length + 1);
    o[0] = 0;
    for (let i = 0; i < rows.length; i++) o[i + 1] = o[i] + rows[i].h;
    return o as number[];
  }, [rows]);
  const total = offsets[rows.length];
  let first = 0;
  { let lo = 0, hi = rows.length; while (lo < hi) { const m = (lo + hi) >> 1; if (offsets[m + 1] <= view.top) lo = m + 1; else hi = m; } first = lo; }
  first = Math.max(0, first - OVERSCAN);
  let last = first;
  while (last < rows.length && offsets[last] < view.top + view.height) last++;
  last = Math.min(rows.length, last + OVERSCAN);

  /** the signals in the order shown (closed files and groups left out) */
  const sigOrder = () => Array.from(new Set(rows.flatMap((r) => (r.kind === "sig" ? [r.sig.id] : []))));
  const rangeTo = (id: string) => {
    const order = sigOrder();
    const anchor = useApp.getState().listAnchor;
    const a = anchor ? order.indexOf(anchor) : -1, b = order.indexOf(id);
    const range = a < 0 || b < 0 ? [id] : order.slice(Math.min(a, b), Math.max(a, b) + 1);
    useApp.setState({ listSel: Array.from(new Set([...span.current.base, ...range])), listSelUsed: false });
  };
  /** Shift + mouse button down on a signal (or its checkbox) */
  const shiftPress = (id: string) => {
    const { listAnchor, listSel, listSelUsed } = useApp.getState();
    const fresh = shiftWasUp.current;
    shiftWasUp.current = false;
    dragging.current = true;
    const anchorShown = !!listAnchor && sigOrder().includes(listAnchor);
    if (anchorShown && (!fresh || span.current.fromPick)) { span.current.fromPick = false; rangeTo(id); return; }
    // a new range starts here, added to what is already selected (after an action: a new selection)
    const base = listSelUsed ? [] : listSel;
    span.current = { base, fromPick: false };
    useApp.setState({ listSel: Array.from(new Set([...base, id])), listAnchor: id, listSelUsed: false });
  };
  const skipChange = useRef(false);       // a Shift+press on a checkbox already did the work
  // W5 (MR6): files selected in the list (Ctrl / Shift + click on a file's row), the Join offer's chip, a joined
  // recording's files folded under it
  const fileSel = useApp((s) => s.fileSel);
  const fileSelSet = useMemo(() => new Set(fileSel), [fileSel]);
  // several recordings open: the list stands on the one the tab in front is of, as the line, the strip and Checks do (tabRun.ts)
  const front = useApp((s) => { const tb = activeTab(s.ws); return tb.check && openRecordings(s.runs).length > 1 ? tabRun(tb, s.runs) : null; });
  const rowsNow = useRef(rows);
  rowsNow.current = rows;
  useEffect(() => {
    if (!front) return;
    const all = rowsNow.current, k = all.findIndex((r) => r.kind === "run" && r.run.id === front);
    if (k >= 0) treeRef.current?.scrollTo({ top: all.slice(0, k).reduce((h, r) => h + r.h, 0) });
  }, [front]);
  const offerUp = useApp((s) => s.toasts.some((x) => x.key === "rg-offer"));
  const joinHintsAll = useApp((s) => s.joinHints);
  const joinHints = offerUp ? [] : joinHintsAll;
  const plainFiles = runs.filter((r) => r.format !== "derived" && r.format !== "group");
  const fileAnchor = useRef<string | null>(null);
  const pickFile = (id: string, range: boolean) => {
    const order = rows.flatMap((r) => (r.kind === "run" && r.run.format !== "derived" ? [r.run.id] : []));
    const a = fileAnchor.current ? order.indexOf(fileAnchor.current) : -1, b = order.indexOf(id);
    if (range && a >= 0 && b >= 0) {
      useApp.setState({ fileSel: Array.from(new Set([...fileSel, ...order.slice(Math.min(a, b), Math.max(a, b) + 1)])) });
      return;
    }
    fileAnchor.current = id;
    useApp.setState({ fileSel: fileSel.includes(id) ? fileSel.filter((x) => x !== id) : [...fileSel, id] });
  };
  const joinSelMenu = (e: React.MouseEvent) => {
    const n = plainFiles.filter((r) => fileSel.includes(r.id)).length;
    openMenu(e, [
      { label: t("mrjSelN", { n }), run: () => {}, heading: true },
      { cmd: "mrj-join", label: t("mrjJoinSel"), run: () => { void joinFiles(fileSel); }, disabled: n < 2 },
      { label: "", run: () => {}, sep: true },
      { cmd: "files-selclear", label: t("mrjClearSel"), run: () => useApp.setState({ fileSel: [] }) },
    ]);
  };
  const partsRow = (row: Extract<Row, { kind: "parts" }>) => {
    const k = `p:${row.run.id}`;
    return (
      <div className={`grp-head rg-parts${row.closed ? " closed" : ""}`} title={t("mrjPartsHint")}
        onClick={() => (searching ? setSClosed({ ...sClosed, [k]: !row.closed }) : setGroupOpen({ ...groupOpen, [k]: row.closed }))}>
        <Icon.Chevron className="chev" />
        <span className="nm">{t("mrjParts", { n: row.members.length })}</span>
        <button className="linklike rg-split" onClick={(e) => { e.stopPropagation(); splitGroup(row.run.id); }}>{t("rgSplit")}</button>
      </div>
    );
  };
  const count = (r: RunInfo) => (r.format === "derived" ? homes.get(null)?.length ?? 0 : r.signals.length + (homes.get(r.id)?.length ?? 0));
  const renderRow = (row: Row) => {
    if (row.kind === "parts") return partsRow(row);
    if (row.kind === "run") {
      const run = row.run;
      const mark = fileMark(runs, run.id);
      const fileSelected = fileSelSet.has(run.id);
      const hint = joinHintOf(joinHints, runs, run.id);
      const recHidden = run.format !== "derived" && isHiddenRec(runs, hiddenRecs, run.id);      // LY4
      return (
        <div className={`run-head${row.closed ? " closed" : ""}${row.depth ? " rg-part" : ""}${fileSelected ? " file-picked" : ""}${recHidden ? " rec-hidden" : ""}`}
          style={row.depth ? { paddingInlineStart: 8 + row.depth * 14 } : undefined}
          // KB-1: the file's row folds from the keyboard too (Enter / Space while it shows the focus)
          role="button" tabIndex={0} aria-expanded={!row.closed} onKeyDown={foldKey}
          onClick={(e) => {
            // MR6: Ctrl / Shift + click selects files (several: right-click - These are one recording)
            if (run.format !== "derived" && (e.ctrlKey || e.metaKey || e.shiftKey)) { pickFile(run.id, e.shiftKey); return; }
            if (fileSel.length) useApp.setState({ fileSel: [] });
            if (searching) setSClosed({ ...sClosed, [`r:${run.id}`]: !sClosed[`r:${run.id}`] });
            else setClosed({ ...closed, [run.id]: !closed[run.id] });
          }}
          onContextMenu={(e) => (fileSel.length > 1 && fileSelected ? joinSelMenu(e) : fileMenu(e, run))}
          onDragOver={(e) => { if (recIds.includes(run.id) && e.dataTransfer.types.includes(REC_MIME)) { e.preventDefault(); e.currentTarget.classList.add("rec-drop"); } }}
          onDragLeave={(e) => e.currentTarget.classList.remove("rec-drop")}
          onDrop={(e) => {
            e.currentTarget.classList.remove("rec-drop");
            const from = e.dataTransfer.getData(REC_MIME);
            if (!from || from === run.id || !recIds.includes(run.id)) return;
            e.preventDefault();
            void moveRecording(from, recIds.indexOf(run.id));         // takes the place of the row it was dropped on
          }}
          title={run.format === "derived" ? t("dsSeveralHint") : `${run.path}\n${fmtInt(run.samples, lang)} · ${stretchText(run.start, run.end, lang)}${
            fileTimeLines(run, lang, newerOnDisk[run.id]).map((x) => "\n" + x).join("")}${run.description ? "\n\n" + run.description : ""}${
            plainFiles.length > 1 && run.format !== "group" ? "\n\n" + t("mrjNeedTwo") : ""}`}>
          <Icon.Chevron className="chev" />
          {/* LY4: drag a recording by its grip to another recording's row - the order, and with it A, B, C */}
          {recIds.includes(run.id) && recIds.length > 1 && <span className="rec-grip" draggable role="button" tabIndex={-1} aria-label={t("ly4RecGrip")} title={t("ly4RecGrip")}
            onClick={(e) => e.stopPropagation()}
            onDragStart={(e) => { e.stopPropagation(); e.dataTransfer.setData(REC_MIME, run.id); e.dataTransfer.effectAllowed = "move"; }}>⠿</span>}
          {run.format !== "derived" && mark && (
            // T46: the file's colour (with several files: its tag in that colour) - click to change the colour; a file
            // inside a joined recording shows (and changes) the joined recording's (MR: one colour, one tag)
            <label className={showFileTags(runs) && mark.tag ? "file-tag run-tagpick" : "run-swatch"} style={tagStyle(mark.color)}
              title={`${showFileTags(runs) ? t("fileTagHint") + "\n" : ""}${t("fileColor")}`} onClick={(e) => e.stopPropagation()}>
              {showFileTags(runs) && mark.tag}
              <input type="color" value={mark.color} aria-label={`${t("fileColor")}: ${run.name}`}
                onChange={async (e) => { await api.patchRun(recordingOf(runs, run.id) ?? run.id, { color: e.target.value }); refresh(); }} />
            </label>
          )}
          {renameRun === run.id ? (
            <input autoFocus defaultValue={run.name} className="run-name" onClick={(e) => e.stopPropagation()}
              onBlur={async (e) => {
                setRenaming(null);
                const name = e.target.value.trim();
                if (name && name !== run.name && run.format === "group") renameRecGroup(run.id, name);     // RG3: in the workspace (Undo)
                else if (name && name !== run.name) { await api.patchRun(run.id, { name }); useApp.setState({ runs: await api.listRuns() }); }
              }}
              onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); if (e.key === "Escape") setRenaming(null); }} />
          ) : <span className="run-name">{run.format === "derived" ? t("derived") : fileLabel(runs, run.id)}</span>}
          {run.copy && <span className="badge-copy" title={t("copyBadgeHint")}>{t("copyBadge")}</span>}
          {recHidden && <span className="badge-copy rec-hidden-badge" title={t("ly4HiddenHint")}>{t("ly4Hidden")}</span>}
          {/* RG3: a joined recording says of what; a file in one says where it went */}
          {run.format === "group" && run.group && <span className="badge-fmt" title={t("rgJoinedOf", { n: run.group.members.length, parts: run.group.labels.join(", ") })}>{t("rgBadge", { n: run.group.members.length })}</span>}
          {/* MR6: the Join offer went, the files still look like one recording - a click joins them */}
          {hint && <button className="chipbtn mrj-chip" title={t("mrjChipHint", { n: hint.ids.length, parts: hint.labels.join(", ") })}
            onClick={(e) => { e.stopPropagation(); askJoin([hint]); }}>{t("mrjChip")}</button>}
          {run.format !== "group" && !row.depth && groupOfRun(run.id) && <span className="badge-copy" title={t("rgInHint", { name: groupOfRun(run.id)!.name })}>{t("rgIn", { name: groupOfRun(run.id)!.name })}</span>}
          {/* 26.U7: something in the file's data needs a look - its summary */}
          {!!quality[run.id]?.withIssues && (
            <button className="trust warn dq-badge" title={`${t("dqBadge", { n: quality[run.id].withIssues })}\n${kindsText(quality[run.id], lang)}`}
              aria-label={t("dqBadge", { n: quality[run.id].withIssues })}
              // US-1: one door - the Checks panel on this file, where each finding goes to its place (the whole table
              // of every signal stays in the file's menu: Data quality…)
              onClick={(e) => { e.stopPropagation(); useApp.setState({ panel: "log", panelChosen: true, checksRun: run.id }); }}>!</button>
          )}
          {!!run.timeOffset && <span className="badge-off" title={t("timeShifted", { s: fmtNum(run.timeOffset, lang) })}>{run.timeOffset > 0 ? "+" : ""}{fmtNum(run.timeOffset, lang, 4)}s</span>}
          {streaming && run.format !== "derived" && !run.copy && (() => {
            const ago = activity[run.id];
            const on = ago !== undefined && ago < 3;
            return <span className={`live-dot${on ? " on" : ""}`} role="img"
              aria-label={on ? t("liveUpdating") : t("liveIdle")}
              title={on ? t("liveUpdating") : ago === undefined ? t("liveNoData") : t("liveIdleFor", { s: fmtNum(ago, lang, 3) })} />;
          })()}
          {(run.format === "bin" || run.format === "tlog" || run.format === "ulg" || run.format === "mcap" || run.format === "hdf5" || run.format === "parquet") && (
            <span className="badge-fmt" title={t(run.format === "bin" ? "ardupilotLog" : run.format === "tlog" ? "tlogFile" : run.format === "mcap" ? "mcapFile" : run.format === "hdf5" ? "hdf5File" : run.format === "parquet" ? "parquetFile" : "ulogFile")}>
              {run.format === "ulg" ? "PX4" : run.format === "mcap" ? "ROS 2" : run.format.toUpperCase()}</span>)}
          {!streaming && run.format !== "derived" && !run.copy && run.fileTime !== undefined && (() => {
            // Q123: when the version on screen was saved to the disk (the tooltip: when the app read it).
            // Amber when the file was saved again since: a click (or F5) reads it.
            const newer = newerOnDisk[run.id];
            const tip = fileTimeLines(run, lang, newer).join("\n");
            return newer
              ? <button className="run-ftime newer" dir="ltr" title={`${tip}\n${t("ftClick")}`} aria-label={`${tip}. ${t("ftClick")}`}
                  onClick={(e) => { e.stopPropagation(); reloadRun(run.id); }}>↻ {shortClock(run.fileTime!, lang)}</button>
              : <span className="run-ftime" title={tip} aria-label={tip}>{t("ftShort", { time: shortClock(run.fileTime!, lang) })}</span>;
          })()}
          <span className="run-meta" title={t("nSignals", { n: fmtInt(count(run), lang) })}>{fmtInt(count(run), lang)}</span>
          {run.format !== "derived" && <span className="run-acts">
            {/* LY4: shown / hidden in every plot and strip (UI only, not saved) - always visible while hidden */}
            {(() => { const rec = recordingOf(runs, run.id) ?? run.id;
              const label = `${t(recHidden ? "ly4ShowRec" : "ly4HideRec")}: ${fileLabel(runs, rec)}`;
              return <button className={`iconbtn rec-eye${recHidden ? " off" : ""}`} aria-pressed={!recHidden} title={label} aria-label={label}
                onClick={(e) => { e.stopPropagation(); actions.toggleRecHidden(rec); }}>{recHidden ? <Icon.EyeOff /> : <Icon.Eye />}</button>; })()}
            <button className="iconbtn" title={t("reload")} aria-label={t("reload")} onClick={(e) => { e.stopPropagation(); reloadRun(run.id); }}><Icon.Reload /></button>
            <button className="iconbtn" title={t("fileMenu")} aria-label={t("fileMenu")} onClick={(e) => { e.stopPropagation(); fileMenu(e, run); }}><Icon.More /></button>
          </span>}
        </div>
      );
    }
    if (row.kind === "uroot") {
      return (
        <div className={`run-head ugroups-head${row.closed ? " closed" : ""}`} role="button" tabIndex={0} aria-expanded={!row.closed} onKeyDown={foldKey} onClick={() => (searching
          ? setSClosed({ ...sClosed, "u:": !sClosed["u:"] }) : setClosed({ ...closed, "u:": !closed["u:"] }))}
          title={t("ugHint")}>
          <Icon.Chevron className="chev" />
          <span className="run-name">{t("ugTitle")}</span>
          <span className="run-meta">{fmtInt(row.n, lang)}</span>
        </div>
      );
    }
    if (row.kind === "ugroup") {
      const n = row.node, k = `u|${n.path}`;
      const nSel = n.all.filter((id) => pickedSet.has(id)).length, allSel = nSel === n.all.length;
      return (
        <div className={`grp-head ugroup${row.closed ? " closed" : ""}`} style={{ paddingInlineStart: 18 + n.depth * 14 }}
          onClick={(e) => {
            if (e.ctrlKey || e.metaKey) { toggleMany(n.all); return; }
            if (searching) setSClosed({ ...sClosed, [`g:${k}`]: !row.closed });
            else setGroupOpen({ ...groupOpen, [k]: row.closed });
          }}
          onDragOver={(e) => { if (e.dataTransfer.types.includes(SIGNAL_MIME)) { e.preventDefault(); e.currentTarget.classList.add("drop"); } }}
          onDragLeave={(e) => e.currentTarget.classList.remove("drop")}
          onDrop={(e) => {
            e.currentTarget.classList.remove("drop");
            const id = e.dataTransfer.getData(SIGNAL_MIME);
            if (!id) return;
            e.preventDefault();
            const sel = useApp.getState().listSel;
            addToGroup(n.path, sel.includes(id) ? sel : [id]);
          }}
          onContextMenu={(e) => openMenu(e, [
            { cmd: "sel-plot", label: t("groupAddAll"), run: () => actions.addSignals(n.all) },
            { cmd: "sel-newplots", label: t("groupEachNewPlot"), run: () => actions.addSignalsToNewPlots(n.all) },
            onePerPlotItem(n.all),
            { label: "", run: () => {}, sep: true },
            { cmd: "grp-select", label: t(allSel ? "unselectGroup" : "selectGroup", { n: n.all.length }), run: () => toggleMany(n.all) },
            { cmd: "sel-style", label: t("styleLines"), run: () => useApp.setState({ styleDialog: { name: n.label, sigs: n.all } }) },
            { cmd: "grp-rename", label: t("ugRename"), run: async () => {
              const v = await prompt(t("ugRename"), t("ugNameLabel"), n.path);
              if (v !== null) renameGroup(n.path, v);
            } },
            { cmd: "grp-new", label: t("ugNewInside"), run: async () => {
              const sel = useApp.getState().listSel;
              const v = await prompt(t("ugNew"), t("ugNameLabel"), `${n.path}/`);
              if (v !== null && sel.length) addToGroup(v, sel);
              else if (v !== null) useApp.getState().toast({ kind: "info", text: t("ugNeedSel") });
            } },
            { cmd: "grp-ungroup", label: t("ugUngroup"), run: () => ungroup(n.path), danger: true },
          ])}>
          <Icon.Chevron className="chev" />
          {picked.length > 0 && (
            <input type="checkbox" className="grp-pick" checked={allSel} aria-label={t(allSel ? "unselectGroup" : "selectGroup", { n: n.all.length })}
              ref={(el) => { if (el) el.indeterminate = nSel > 0 && !allSel; }}
              onClick={(e) => e.stopPropagation()} onChange={() => toggleMany(n.all)} />
          )}
          <span className="nm" title={n.path}>{n.label}</span><span className="run-meta">{fmtInt(n.all.length, lang)}</span>
        </div>
      );
    }
    if (row.kind === "group") {
      const gk = `${row.runId}|${row.key}`;
      const nSel = row.ids.filter((id) => pickedSet.has(id)).length;
      const allSel = nSel === row.ids.length;
      return (
        <div className={`grp-head${row.closed ? " closed" : ""}`} style={row.depth ? { paddingInlineStart: 18 + row.depth * 14 } : undefined}
          onClick={(e) => {
            if (e.ctrlKey || e.metaKey) { toggleMany(row.ids); return; }      // Ctrl+click: the whole group
            if (searching) setSClosed({ ...sClosed, [`g:${gk}`]: !row.closed });
            else setGroupOpen({ ...groupOpen, [gk]: row.closed });
          }}
          onContextMenu={(e) => openMenu(e, [
            { cmd: "sel-plot", label: t("groupAddAll"), run: () => actions.addSignals(row.ids) },
            { cmd: "sel-newplots", label: t("groupEachNewPlot"), run: () => actions.addSignalsToNewPlots(row.ids) },
            onePerPlotItem(row.ids),
            { label: "", run: () => {}, sep: true },
            { cmd: "grp-select", label: t(allSel ? "unselectGroup" : "selectGroup", { n: row.ids.length }), run: () => toggleMany(row.ids) },
            { cmd: "sel-style", label: t("styleLines"), run: () => useApp.setState({ styleDialog: { name: String(row.label ?? row.key.split("|").pop()), sigs: row.ids } }) },
            // L9: every leaf under the group that has partners (nav1.att -> roll / pitch / yaw of nav2, truth...)
            { cmd: "sel-similar", label: t("simMenu"), run: () => useApp.setState({ similarDialog: { runId: row.ids[0].slice(0, row.ids[0].indexOf("/")), ids: row.ids } }) },
          ])}>
          <Icon.Chevron className="chev" />
          {picked.length > 0 && (
            <input type="checkbox" className="grp-pick" checked={allSel} aria-label={t(allSel ? "unselectGroup" : "selectGroup", { n: row.ids.length })}
              ref={(el) => { if (el) el.indeterminate = nSel > 0 && !allSel; }}
              onClick={(e) => e.stopPropagation()} onChange={() => toggleMany(row.ids)} />
          )}
          <span className="nm" title={row.label !== undefined && !row.key.startsWith("~") ? row.name ?? row.key : undefined}>{row.label ?? row.key.split("|").pop()}</span><span className="run-meta">{nSel > 0 && !allSel ? `${fmtInt(nSel, lang)}/` : ""}{fmtInt(row.ids.length, lang)}</span>
        </div>
      );
    }
    const s = row.sig;
    const color = colorOf.get(s.id), made = s.id.startsWith("derived/");
    // checkboxes only while there is a selection (Ctrl / Shift + click, or "select all shown")
    const picking = picked.length > 0;
    const button = (
      <button className={`sig${color ? " in" : ""}${row.depth ? " deep" : ""}${picking ? " pickable" : ""}`} draggable
        style={row.depth > 1 ? { paddingInlineStart: 38 + (row.depth - 1) * 14 } : undefined}
        onKeyDown={(e) => {
          if (e.key !== "Delete" || !s.id.startsWith("derived/")) return;
          const sel = useApp.getState().listSel;
          deleteMadeSignals(sel.includes(s.id) ? sel.filter((x) => x.startsWith("derived/")) : [s.id]);
        }}
        onDragStart={(e) => { e.dataTransfer.setData(SIGNAL_MIME, s.id); e.dataTransfer.effectAllowed = "copy"; }}
        // Shift: a range, on the press - so the row is not dragged to a plot and no text gets selected
        onMouseDown={(e) => { if (e.button === 0 && e.shiftKey) { e.preventDefault(); shiftPress(s.id); } }}
        onMouseEnter={(e) => { if (dragging.current && e.buttons & 1) rangeTo(s.id); }}
        onClick={(e) => {
          if (e.shiftKey) {                                        // done on the press - unless from the keyboard
            if (e.detail === 0) { shiftPress(s.id); dragging.current = false; }
            return;
          }
          if (e.ctrlKey || e.metaKey) { togglePick(s.id); return; }
          if (e.altKey) { actions.addSignalToNewPlot(s.id); return; }
          // FR3: a double-click plots the signal - its second click never takes away what the first one added
          // (it added and removed); on a plotted signal the pair removes and puts it back
          if (e.detail >= 2) {
            const w = useApp.getState().ws, tab = w.tabs.find((x) => x.id === w.activeTab);
            if (tab?.plots[tab.active]?.signals.some((x) => x.sig === s.id)) return;
          }
          if (colorOf.has(s.id)) actions.toggleSignal(s.id); else actions.addSignalLinked(s.id);
        }}
        onContextMenu={(e) => sigMenu(e, s, row.ugroup)}
        title={`${made ? `${madeTip(runs, s.id, lang)}\n` : ""}${s.formula ?? s.name}${rateLine(s, lang)}${gridNote(s.id, runs, lang) ? `\n${gridNote(s.id, runs, lang)}` : ""}\n${t("listSelHint")}`} aria-label={made ? signalName(runs, s.id) : s.name}>
        <span className="dot" style={color ? { background: color } : undefined} />
        {made && !row.ugroup && !homeRecording(runs, s.id) && <FileTag runs={runs} sig={s.id} />}
        <MadeMark runs={runs} sig={s.id} />
        <span className="nm">{(() => {
          const label = made ? squareOff(row.label ?? signalName(runs, s.id, false)) : nameOnly(row.label ?? nameShown(s));
          // W9: a flight log's row outside its group (a search lists them flat) - its message part dimmed
          const dot = label.lastIndexOf(".");
          const fromLog = row.label === undefined && dot > 0 && FLIGHT_FORMATS.has(runs.find((r) => r.id === s.id.split("/")[0])?.format ?? "");
          return fromLog ? <><span className="nm-grp">{label.slice(0, dot + 1)}</span><Highlight text={label.slice(dot + 1)} q={q} /></>
            : <Highlight text={label} q={q} />;
        })()}</span>
        {row.ugroup && fileOfSig(s.id) && <span className="sig-file" title={fileOfSig(s.id)!}>{fileOfSig(s.id)}</span>}
        {/* T22: the unit stays visible however long the name; the rate and a small picture of the signal */}
        {signalUnit(runs, s.id) && <span className="sig-unit">{signalUnit(runs, s.id)}</span>}
        {s.rate !== undefined && <span className="sig-rate">{fmtRate(s.rate, lang)}</span>}
        {!s.labels && <SigSpark id={s.id} version={sparkVersion(s, runs)} />}
        {s.transform && <span className="tf-badge" title={`${t("tfChanged")}: ${describeTransform(s.transform)}`}>ƒ</span>}
        {(() => { const dq = sigQuality.get(s.id); if (!dq) return null;
          // US-1: the mark goes to the place (zoom and cursor there; the signal joins the active plot when not shown)
          const at = placeOf(dq), off = runs.find((r) => r.id === s.id.slice(0, s.id.indexOf("/")))?.timeOffset ?? 0;
          return <button className="trust warn compact dq-sig" title={`${signalLines(dq, lang).join("\n")}\n${t(at.at === null ? "dqSigShow" : "dqSigGo")}`}
            aria-label={`${signalLines(dq, lang)[0]} - ${t(at.at === null ? "dqSigShow" : "dqSigGo")}`}
            onClick={(e) => { e.stopPropagation(); goToFinding(at.at === null ? null : at.at + off, at.end === null ? null : at.end + off, s.id); }}>!</button>; })()}
        {s.labels && <span className="txt-badge" title={t("textSignalHint", { n: Object.keys(s.labels).length, list: Object.values(s.labels).slice(0, 8).join(", ") + (Object.keys(s.labels).length > 8 ? "…" : "") })}>Aa</span>}
      </button>
    );
    if (!picking) return button;
    return (
      <div className="sig-wrap">
        <input type="checkbox" className="sig-pick" checked={pickedSet.has(s.id)}
          onMouseDown={(e) => { if (e.button === 0 && e.shiftKey) { e.preventDefault(); skipChange.current = true; shiftPress(s.id); } }}
          onMouseEnter={(e) => { if (dragging.current && e.buttons & 1) rangeTo(s.id); }}
          onChange={() => { if (skipChange.current) { skipChange.current = false; return; } togglePick(s.id); }}
          aria-label={s.name} onClick={(e) => e.stopPropagation()} onContextMenu={(e) => sigMenu(e, s, row.ugroup)} />
        {button}
      </div>
    );
  };

  return (
    <aside className="side" aria-label={t("data")}>
      <div className="side-head">
        {/* UR13: "Files 73" did not say what 73 counts - the word stays; a narrow panel keeps "73 signals" and drops
            "Data" (the rail's pressed Data names the panel; TB1: "Data", not "Files" - one "File" only, the top row's menu) */}
        <h2><span className={nSignals > 0 ? "ph-title" : ""}>{t("railData")}</span>{nSignals > 0 && <> <span className="ph-count" title={t("signalsOpenN", { n: nSignals })}>{nSignals.toLocaleString(lang === "he" ? "he-IL" : "en-US")}<span className="ph-word"> {t("signalsWord")}</span></span></>}</h2>
        {(linkRuns || linkEdits || sharesNames) && runs.filter((r) => r.format !== "derived").length > 1 && (
          // H: with no signal name in two files there is nothing to link
          // T50: an icon (pressed when on) - its label did not fit beside "Open files" with two files open
          // Q87: two links, each on its own - plots (add / remove) and operations (edits, new signals)
          // RW-1.7: each its own picture (two plots joined; ƒ) - both were the chain the stage bar's Link time also uses.
          // "Replace the input files…" left this head for File ▾ (an action on the whole work, not on this list)
          <>
            <button className="iconbtn link-toggle" aria-pressed={linkRuns} onClick={() => useApp.setState({ linkRuns: !linkRuns })}
              title={`${t("linkFiles")} - ${t("linkFilesHint")}`} aria-label={t("linkFiles")}><Icon.LinkPlots /></button>
            <button className="iconbtn link-edits" aria-pressed={linkEdits} onClick={() => useApp.setState({ linkEdits: !linkEdits })}
              title={`${t("linkEdits")} - ${t("linkEditsHint")}`} aria-label={t("linkEdits")}><Icon.LinkOps /></button>
          </>
        )}
        <span className="split-btn">
          {/* the + alone, its name in the tooltip (CC9: with no file the welcome's labelled Open files is the one way in;
              with files open the head also holds refresh, replace and two link toggles) */}
          <button className="btn outline" onClick={() => useApp.setState({ browserOpen: true })} data-tour="open"
            aria-label={t("openFiles")} title={t("openFiles")}>
            <Icon.Plus />
          </button>
          <button className="btn outline split-more" aria-label={t("recentFiles")} title={t("recentFiles")} onClick={recentMenu}>
            <Icon.Chevron width={12} height={12} />
          </button>
        </span>
      </div>
      {(linkRuns || linkEdits) && runs.filter((r) => r.format !== "derived").length > 1 && (
        <p className="link-note">{[linkRuns && t("linkOnNote"), linkEdits && t("linkEditsOnNote")].filter(Boolean).join(" ")}{" "}
          {/* IV4: which files the links act on - the list to tick */}
          <button className="linkbtn link-set-btn caret" onClick={chooseLinkSet}>{t("lsFiles", { which: ws.linkSet
            ? t("lsSome", { n: linkedRecordings(runs, ws).length, m: listRecordings(runs).length }) : t("lsEvery") })}</button></p>
      )}
      {q.trim() !== "" && (() => {
        const matchRuns = filtered.filter((f) => f.sigs.length);
        const allIds = matchRuns.flatMap((f) => f.sigs.map((x) => x.id));
        const shown = new Set(allIds);
        const hidden = picked.filter((id) => !shown.has(id));
        return allIds.length > 0 && (
          <div className="pick-bar">
            <span>{t("nResults", { n: allIds.length })}</span>
            <button className="linklike" onClick={() => setPicked(allIds)}>{t("selectOnlyResults", { n: allIds.length })}</button>
            {matchRuns.length > 1 && (
              <select className="mini-select" value="" aria-label={t("onlyInFile")}
                onChange={(e) => { const f = matchRuns.find((x) => x.run.id === e.target.value); if (f) setPicked(f.sigs.map((x) => x.id)); }}>
                <option value="">{t("onlyInFile")}</option>
                {matchRuns.map((f) => <option key={f.run.id} value={f.run.id}>{f.run.format === "derived" ? t("derived") : fileLabel(runs, f.run.id)} ({f.sigs.length})</option>)}
              </select>
            )}
            {(() => {
              // collapse / expand the results: every group closes (a file without groups closes itself)
              const grouped = new Set(rows.flatMap((r) => (r.kind === "group" ? [r.runId] : [])));
              const anyOpen = rows.some((r) => (r.kind === "group" && !r.closed) || (r.kind === "run" && !r.closed && !grouped.has(r.run.id)));
              const collapse = () => {
                const next: Record<string, boolean> = {};
                for (const r of rows) {
                  if (r.kind === "group") next[`g:${r.runId}|${r.key}`] = true;
                  else if (r.kind === "run" && !grouped.has(r.run.id)) next[`r:${r.run.id}`] = true;
                }
                setSClosed(next);
              };
              return <button className="linklike" onClick={() => (anyOpen ? collapse() : setSClosed({}))}>{t(anyOpen ? "collapseAll" : "expandAll")}</button>;
            })()}
            {hidden.length > 0 && (
              <span className="pick-warn">{t("hiddenChosen", { n: hidden.length })}{" "}
                <button className="linklike" onClick={() => setPicked(picked.filter((id) => shown.has(id)))}>{t("keepOnlyResults")}</button></span>
            )}
          </div>
        );
      })()}
      {runs.length > 0 && (
        <label className="filter">
          <Icon.Search />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("searchSignals")} aria-label={t("searchSignals")}
            // leaving the search hides the chips only after the click that left it has landed - hiding them at once
            // moved the list up under the pointer between press and release (the click was lost)
            onFocus={() => setSearchFocus(true)} onBlur={() => window.setTimeout(() => setSearchFocus(false), 300)}
            onKeyDown={(e) => {
              if (e.key !== "Escape") return;
              if (q) { setQ(""); e.stopPropagation(); } else if (picked.length) { clearSel(); e.stopPropagation(); }
            }} />
          {q.trim() && !qPinned && <button className="iconbtn sm pin-search" title={t("pinSearchHint")} aria-label={t("pinSearch")}
            onMouseDown={(e) => e.preventDefault()}
            onClick={() => { if (actions.pinSearch(q)) useApp.getState().toast({ kind: "info", text: t("glSearchPinned", { q: q.trim() }) }); }}><Icon.Star /></button>}
          {q && <button className="iconbtn" style={{ height: 20, minWidth: 20 }} onClick={() => setQ("")} aria-label={t("close")}><Icon.X /></button>}
        </label>
      )}
      {quickShown && (
        <div className="quick-chips" role="group" aria-label={t("quickGroups")}>
          {pins.map((p) => {
            const on = q === p.q, label = p.label ? tx(p.label) : p.q;
            return <span key={`p:${p.q}`} className="pin-chip">
              <button className={`chipbtn${on ? " on" : ""}`} aria-pressed={on} title={t("pinnedSearchHint", { q: p.q })} data-pinned={p.q}
                onMouseDown={(e) => e.preventDefault()} onClick={() => setQ(on ? "" : p.q)}>{label}</button>
              <button className="iconbtn sm" aria-label={t("unpinSearch", { q: label })} title={t("unpinSearch", { q: label })}
                onMouseDown={(e) => e.preventDefault()} onClick={() => actions.unpinSearch(p.q)}><Icon.X /></button>
            </span>;
          })}
          {quick.map((g) => {
            const on = q === `${g}.`;
            return <button key={g} className={`chipbtn${on ? " on" : ""}`} aria-pressed={on} title={t("quickGroupHint", { g })} data-group={g}
              onMouseDown={(e) => e.preventDefault()}            // the search keeps the focus (and the chips stay)
              onClick={() => setQ(on ? "" : `${g}.`)}>{g}</button>;
          })}
        </div>
      )}
      <div className="tree" ref={treeRef}
        onKeyDown={(e) => { if (e.key === "Escape" && picked.length) { clearSel(); e.stopPropagation(); } }}
        onScroll={(e) => setView({ top: e.currentTarget.scrollTop, height: e.currentTarget.clientHeight })}>
        {/* W13.5: one sentence and one action */}
        {/* W13.4: while the first file loads, a skeleton of the list */}
        {!runs.length && busyNow > 0 && <div className="skeleton tree-skeleton" role="status" aria-label={t("loading")}><i /><i /><i /><i /><i /><i /></div>}
        {/* W16: its action is the panel's own Open files, right above - one sentence, no second button */}
        {!runs.length && !busyNow && <div className="empty-state empty-tree" data-tour="signals"><p>{t("noFilesHint")}</p></div>}
        {runs.length > 0 && !anyMatch && <p className="empty-note">{t("noMatches", { q })}</p>}
        <div className="vlist" style={{ height: total }} data-tour="signals">
          {rows.slice(first, last).map((row, i) => {
            const idx = first + i;
            const key = row.kind === "run" ? `r:${row.run.id}` : row.kind === "parts" ? `p:${row.run.id}` : row.kind === "group" ? `g:${row.runId}|${row.key}`
              : row.kind === "uroot" ? "u:" : row.kind === "ugroup" ? `u:${row.node.path}` : `s:${row.ugroup ? `u:${row.ugroup}|` : ""}${row.sig.id}`;
            return <div key={key} className="vrow" style={{ top: offsets[idx], height: row.h }}>{renderRow(row)}</div>;
          })}
        </div>
      </div>
      <FoundBar />
      <TemplateStrip />
      {picked.length > 0 && (
        <div className="pick-actions" role="region" aria-label={t("nChosen", { n: picked.length })}>
          <div className="pick-top">
            <span className="pick-count">{t("nChosen", { n: picked.length })}</span>
            <button className="btn outline sm pick-clear" onClick={clearSel} title={`${t("clearSelection")} (Esc)`}><Icon.X width={12} height={12} /> {t("clearSelection")}</button>
          </div>
          <div className="pick-btns">
            {/* what a selection is for: the same thing to several signals at once */}
            <span className="btn-split">
              <button className="btn primary" onClick={() => { actions.addSignals(picked); useApp.setState({ listSelUsed: true }); }} title={t("plotSelectedHint")}>{t("plotSelected")}</button>
              <button className="btn primary pick-more" aria-label={t("plotSelectedMore")} title={t("plotSelectedMore")}
                onClick={(e) => plotMenu(e, picked)} disabled={picked.length < 2}><span className="caret-mark" aria-hidden="true" /></button>
            </span>
            {/* DS2: the selection's operations (A − B, mean...) - the same items as the right-click of a selected row */}
            {picked.length > 1 && <button className="btn outline pick-ops caret" aria-haspopup="menu" title={t("selOpsHint")}
              onClick={(e) => openMenu(e, quickOpItems(picked).filter((x, i, a) => !(x.sep && i === a.length - 1)))}>{t("selOps")}</button>}
            <button className="btn outline" onClick={() => useApp.setState({ transformTargets: picked })} title={t("resultEditHint")}>{t("editSelected")}</button>
            <button className="btn outline" onClick={() => useApp.setState({ analysisSeed: picked, panel: "analysis" })} title={t("resultNewHint")}>{t("newFromSelected")}</button>
          </div>
          <p className="pick-hint">{selUsed ? t("selUsedHint") : t("listSelHint")}</p>
        </div>
      )}
    </aside>
  );
}

/* ----------------------------------------------------------------- T22: unit, rate, picture */
const nameOnly = withoutUnit;
/** A made signal's unit is in square brackets: "derivative(Speed)" ends with a name, not a unit. */
const squareOff = (s: string) => s.replace(/\s*\[[^[\]]*\]$/, "");
function fmtRate(hz: number, lang: "en" | "he"): string {
  if (hz >= 1000) return `${fmtNum(hz / 1000, lang, 2)} kHz`;
  return `${fmtNum(hz >= 10 ? Math.round(hz) : hz, lang, hz >= 10 ? 4 : 2)} Hz`;
}
const rateLine = (s: SignalInfo, lang: "en" | "he") => (s.n ? `\n${fmtInt(s.n, lang)} · ${s.rate ? fmtRate(s.rate, lang) : "-"}` : "");
function SigSpark({ id, version }: { id: string; version: string }) {
  const sp = useSpark(id, version);
  return (
    <svg className="sig-spark" width="40" height="14" viewBox="0 0 40 14" aria-hidden="true">
      {sp && <path d={sparkPath(sp, 40, 14)} />}
    </svg>
  );
}
