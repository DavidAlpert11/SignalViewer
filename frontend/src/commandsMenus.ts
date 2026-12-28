/* DS2: the registry's commands of the menus restructured in this round (the chip's, the plot's, the span's, a file's, a
   signal row's, the selection's) - part of COMMANDS (commands.ts). Each runs the very items its menu shows (lineMenu.ts,
   quickOps.ts, spanActions.ts, plotHandles.ts...) on what Ctrl+K acts on (commands.ts Ctx: the selected line, the
   active plot, the selection, the file of the active plot), never a copy of a menu's code. */
import type { Command, Ctx } from "./commands";
import { translate, type TKey } from "./i18n";
import { actions, activeTab, onTimeAxis, plotHasContent, tabBandLanes, useApp, type MenuItem, type Plot } from "./store";
import { menuSub, flatSub, type SubCmd } from "./menuRows";
import { displayItems, moveItems, sameFromItem } from "./lineMenu";
import { quickOpItems } from "./quickOps";
import { vectorOpItems } from "./vectorOps";
import { spanAnalyseItems } from "./spanActions";
import { plotHandles } from "./plotHandles";
import { findMenu } from "./findOnLine";
import { laneMenuItems, laneMenuForSignal } from "./lanes";
import { fxGroups } from "./fxActions";
import { createSignalItem } from "./createSignalMenu";
import { readAsItem } from "./readAs";
import { insteadItem } from "./instead";
import { errorsOf, plotsWithTwoLines } from "./errors";
import { listRecordings, recordingOf, recordingsOf } from "./recordings";
import { addToGroup, groupNames, removeFromGroup, renameGroup, ungroup } from "./userGroups";
import { renameMadeSignal } from "./derivedOps";
import { moveRecording } from "./recOrder";
import { applySyncOffset } from "./sync";
import { chooseFilesFor, groupOf, leaveRecording, splitGroup } from "./recGroups";
import { findLabel, findIn, onSomeMap, runFind } from "./found";
import { errorSignals } from "./relation";
import { mapObjectAt, mapTool } from "./globeBridge";
import { fallOffers, isFoldedFall, isMapPlot } from "./mapObjects";
import { drawFall } from "./drawFall";
import { beforeAfter } from "./beforeAfter";
import { runLineOn } from "./runAnswer";
import { FUNC_INFO } from "./formulaHelp";
import { prompt } from "./components/Overlays";
import { glanceLabel } from "./templates";
import type { GlanceStat } from "./store/model";
import { pairOf } from "./relation";

const st = () => useApp.getState();
const tr = (k: TKey, p?: Record<string, string | number>) => translate(st().lang, k, p);
const fail = (e: unknown) => st().toast({ kind: "error", text: String((e as Error).message) });
const used = () => useApp.setState({ listSelUsed: true });
/** the item of a menu that names this command, run */
const runIn = (items: MenuItem[], id: string) => { flatSub(items).find((x) => x.cmd === id && !x.disabled && !x.items)?.run(); };
const has = (items: MenuItem[], id: string) => flatSub(items).some((x) => x.cmd === id);
const handle = (c: Ctx) => (c.plot ? plotHandles.get(c.plot.id) : undefined);
const findSig = (id: string) => st().runs.find((r) => id.startsWith(r.id + "/"))?.signals.find((s) => s.id === id);
const fx = (c: Ctx, id: string) => { for (const g of fxGroups([c.line!.sig])) g.actions.find((a) => a.id === id)?.run(); };
const mapPlot = (c: Ctx) => (c.plot && isMapPlot(c.plot) ? c.plot : activeTab(st().ws)?.plots.find((p) => isMapPlot(p) && (p.objects?.length ?? 0) > 0) ?? null);
const vecOk = (id: string) => (c: Ctx) => vectorOpItems(c.sel, c.selPlot).some((x) => x.cmd === id);
const quick = (c: Ctx) => quickOpItems(c.sel, c.selPlot);
const userGroupSub = (id: string, run: (g: string) => void): SubCmd[] => groupNames().map((g, i) => ({ id: `${id}-${i}`, label: g, run: () => run(g) }));

/* the vectors' and attitudes' operations (vectorOps.ts keys), each found by its own words */
const VEC_KEYS = ["unit", "deriv", "integ", "toQuat", "toDcm", "toRotvec", "toEuler", "toEulerOther", "toAxisAngle", "qCont", "qPos", "define",
  "dot", "cross", "angle", "diff", "along", "across", "proj", "compare"] as const;
/* ANC C2 and ANA: the formula functions of this round - Ctrl+K finds each by its name and its words and opens Create
   signals ▸ Formula with it written in */
const FN_NAMES = ["shift", "unwrap", "demean", "detrend", "bandpass", "movmin", "movmax", "movstd", "deadband", "ratelimit", "hyst", "zcr",
  "envelope", "hypot", "norm3", "dot", "angle3", "cross_x", "cross_y", "cross_z", "quat_norm", "quat_angle", "rises", "falls", "changes", "missing"];
const FN_WORDS: Record<string, string> = {
  shift: "delay shift move later earlier time הזזה השהיה", unwrap: "unwrap angle continuous wrap 360 פתיחת זווית רציפה",
  demean: "mean remove offset ממוצע", detrend: "trend drift line מגמה סחיפה", bandpass: "band-pass band pass filter מסנן מעביר פס",
  movmin: "moving minimum window מינימום נע", movmax: "moving maximum window מקסימום נע", movstd: "moving standard deviation noise רעש סטיית תקן",
  deadband: "dead band dead zone אזור מת", ratelimit: "rate limit slew rate הגבלת קצב", hyst: "hysteresis threshold היסטרזיס סף",
  zcr: "zero crossing rate frequency חציות אפס", envelope: "envelope hilbert amplitude מעטפת", hypot: "hypotenuse magnitude length גודל",
  norm3: "norm magnitude length vector אורך וקטור גודל", dot: "dot product vectors מכפלה סקלרית", angle3: "angle between vectors זווית בין וקטורים",
  cross_x: "cross product vectors מכפלה וקטורית", cross_y: "cross product vectors מכפלה וקטורית", cross_z: "cross product vectors מכפלה וקטורית",
  quat_norm: "quaternion norm length valid קווטרניון", quat_angle: "quaternion angle between attitudes קווטרניון זווית",
  rises: "rises rising up עולה", falls: "falls falling down יורד", changes: "changes change every step משתנה שינוי", missing: "missing gaps nan no value חסר",
};

export const MENU_COMMANDS: Command[] = [
  /* ---------------------------------------------------------------- the line (a legend chip) */
  { id: "line-find", labelKey: "cmd_line-find", group: "cmdGLine", needs: "line", run: () => {},
    sub: (_tr, c) => menuSub("line-find", findMenu(c.line!.plotId, c.line!.sig).items) },
  { id: "line-up", labelKey: "moveUp", group: "cmdGLine", needs: "line", run: (c) => actions.moveSignal(c.line!.plotId, c.line!.sig, -1) },
  { id: "line-down", labelKey: "moveDown", group: "cmdGLine", needs: "line", run: (c) => actions.moveSignal(c.line!.plotId, c.line!.sig, 1) },
  { id: "line-moveto", labelKey: "sigMoveTo", group: "cmdGLine", needs: "line", run: () => {},
    sub: (_tr, c) => menuSub("line-moveto", moveItems(c.line!.plotId, c.line!.sig, false)) },
  { id: "line-copyto", labelKey: "sigCopyTo", group: "cmdGLine", needs: "line", run: () => {},
    sub: (_tr, c) => menuSub("line-copyto", moveItems(c.line!.plotId, c.line!.sig, true)) },
  { id: "line-tonewplot", labelKey: "cmd_line-tonewplot", group: "cmdGLine", needs: "line", run: (c) => { actions.lineToNewPlot(c.line!.plotId, c.line!.sig, false); } },
  { id: "line-samefrom", labelKey: "anbSameFrom", group: "cmdGLine", needs: "line", ok: (c) => !!sameFromItem(c.line!.plotId, [c.line!.sig]), run: () => {},
    sub: (_tr, c) => menuSub("line-samefrom", sameFromItem(c.line!.plotId, [c.line!.sig])?.items) },
  { id: "line-display", labelKey: "cmd_line-display", group: "cmdGLine", needs: "line", run: () => {},
    sub: (_tr, c) => menuSub("line-display", displayItems(c.line!.plotId, c.line!.sig)) },
  { id: "line-lane", labelKey: "cmd_line-lane", group: "cmdGLine", needs: "line", run: () => {},
    sub: (_tr, c) => menuSub("line-lane", laneMenuItems(c.line!.plotId, c.line!.sig)) },
  { id: "fx-edit", labelKey: "mrfEdit", group: "cmdGLine", needs: "linechanged", run: (c) => fx(c, "edit") },
  { id: "fx-last", labelKey: "mrfRemoveLast", group: "cmdGLine", needs: "linechanged", run: (c) => fx(c, "last") },
  { id: "fx-original", labelKey: "mrfOriginal", group: "cmdGLine", needs: "linechanged", run: (c) => fx(c, "original") },
  { id: "fx-made", labelKey: "mrfEditMade", group: "cmdGLine", needs: "linemade", run: (c) => fx(c, "made") },
  { id: "fx-delete", labelKey: "mrfDelete", group: "cmdGLine", needs: "linemade", run: (c) => fx(c, "delete") },
  // IV3: Make also for ▸ - its files, in place
  { id: "fx-also", labelKey: "alsoFor", group: "cmdGLine", needs: "lineworked", run: () => {},
    sub: (_tr, c) => menuSub("fx-also", fxGroups([c.line!.sig]).flatMap((g) => g.actions.find((a) => a.id === "also")?.items ?? [])) },
  { id: "glance-pin", labelKey: "cmd_glance-pin", group: "cmdGLine", needs: "line", run: () => {}, sub: (t, c) => {
    const name = c.line!.sig.slice(c.line!.sig.indexOf("/") + 1);
    return (["min", "max", "mean", "range"] as GlanceStat[]).map((stat) => ({ id: `glance-pin-${stat}`, label: t(`glStat_${stat}` as "glStat_max"), run: () => {
      if (actions.pinGlance(name, stat)) st().toast({ kind: "info", text: t("glPinned", { label: glanceLabel({ name, stat }) }) });
      else st().toast({ kind: "error", text: t("glFull") });
    } }));
  } },
  /* ---------------------------------------------------------------- the selected signals */
  { id: "sel-ops", labelKey: "cmd_sel-ops", group: "cmdGSel", needs: "selmany", run: () => {}, sub: (_tr, c) => menuSub("sel-ops", quick(c)) },
  { id: "sel-difffrom", labelKey: "cmd_sel-difffrom", group: "cmdGSel", needs: "sel3", run: () => {},
    sub: (_tr, c) => menuSub("sel-difffrom", quick(c).find((x) => x.cmd === "sel-difffrom")?.items) },
  { id: "sel-diffrec", labelKey: "cmd_sel-diffrec", group: "cmdGSel", needs: "tworec", ok: (c) => has(quick(c), "sel-diffrec"), run: (c) => runIn(quick(c), "sel-diffrec") },
  { id: "sel-quat-angle", labelKey: "cmd_sel-quat-angle", group: "cmdGVec", icon: "Analysis", needs: "sel2", ok: (c) => has(quick(c), "sel-quat-angle"), run: (c) => runIn(quick(c), "sel-quat-angle") },
  { id: "sel-delay", labelKey: "ancLagItem", group: "cmdGSel", needs: "sel2", run: (c) => runIn(quick(c), "sel-delay") },
  { id: "sel-frf", labelKey: "cmd_sel-frf", group: "cmdGSel", needs: "sel2", run: (c) => runIn(quick(c), "sel-frf") },
  ...VEC_KEYS.map((k): Command => ({ id: `vec-${k}`, labelKey: `cmd_vec-${k}` as TKey, group: "cmdGVec", icon: "Analysis", needs: "selvec", ok: vecOk(`vec-${k}`),
    run: (c) => runIn(vectorOpItems(c.sel, c.selPlot), `vec-${k}`),
    ...(k === "toEulerOther" ? { sub: (_t: unknown, c: Ctx) => menuSub("vec-toEulerOther", vectorOpItems(c.sel, c.selPlot).find((x) => x.cmd === "vec-toEulerOther")?.items) } : {}) })),
  { id: "sel-plot", labelKey: "cmd_sel-plot", group: "cmdGSel", needs: "sel1", run: (c) => { actions.addSignals(c.sel); used(); } },
  { id: "sel-plotmore", labelKey: "cmd_sel-plotmore", group: "cmdGSel", needs: "sel1", run: () => {}, sub: (t, c) => [
    { id: "sel-plotmore-new", label: t("groupEachNewPlot"), run: () => { actions.addSignalsToNewPlots(c.sel); used(); } },
    { id: "sel-plotmore-one", label: t("cmd_sel-oneper"), run: () => { actions.addSignalsOnePerPlot(c.sel); used(); } },
    { id: "sel-plotmore-hist", label: t("cmd_sel-hist"), run: () => { actions.addSignalsToOneNewPlot(c.sel, "hist"); used(); } },
    { id: "sel-plotmore-fft", label: t("cmd_sel-fft"), run: () => { actions.addSignalsToOneNewPlot(c.sel, "fft"); used(); } },
  ] },
  { id: "sel-oneper", labelKey: "cmd_sel-oneper", group: "cmdGSel", needs: "sel1", run: (c) => { actions.addSignalsOnePerPlot(c.sel); used(); } },
  { id: "sel-fft", labelKey: "cmd_sel-fft", group: "cmdGSel", needs: "sel1", run: (c) => { actions.addSignalsToOneNewPlot(c.sel, "fft"); used(); } },
  { id: "sel-contour", labelKey: "cmd_sel-contour", group: "cmdGSel", needs: "sel3", ok: (c) => c.sel.length === 3,
    run: (c) => { actions.addSignalsToOneNewPlot(c.sel, "contour"); used(); } },
  { id: "sel-asx", labelKey: "cmd_sel-asx", group: "cmdGSel", needs: "sel1", run: (c) => { const tb = activeTab(st().ws); const p = tb.plots[tb.active]; if (p) actions.setAsX(p.id, c.sel[0]); } },
  { id: "sel-similar", labelKey: "cmd_sel-similar", group: "cmdGSel", needs: "sel1",
    run: (c) => useApp.setState({ similarDialog: { runId: c.sel[0].slice(0, c.sel[0].indexOf("/")), ids: c.sel } }) },
  { id: "sel-change", labelKey: "cmd_sel-change", group: "cmdGSel", needs: "sel1", run: (c) => useApp.setState({ transformTargets: c.sel }) },
  { id: "sel-create", labelKey: "cmd_sel-create", group: "cmdGSel", needs: "sel1", run: () => {},
    sub: (_tr, c) => menuSub("sel-create", createSignalItem(c.sel.length > 1 ? c.sel : c.sel[0], c.selPlot).items) },
  { id: "sel-lane", labelKey: "cmd_sel-lane", group: "cmdGSel", needs: "sel1", run: () => {}, sub: (_tr, c) => menuSub("sel-lane", laneMenuForSignal(c.sel[0])) },
  { id: "sel-readas", labelKey: "cmd_sel-readas", group: "cmdGSel", needs: "sel1", ok: (c) => { const s = findSig(c.sel[0]); return !!s && !!readAsItem(s); }, run: () => {},
    sub: (_tr, c) => { const s = findSig(c.sel[0]); return menuSub("sel-readas", s ? readAsItem(s)?.items : []); } },
  { id: "sel-group", labelKey: "cmd_sel-group", group: "cmdGSel", needs: "sel1", run: () => {}, sub: (t, c) => [
    { id: "sel-group-new", label: `${t("ugNew")}…`, run: () => { void newGroup(c.sel); } },
    ...userGroupSub("sel-group", (g) => addToGroup(g, c.sel))] },
  { id: "sel-ungroup", labelKey: "cmd_sel-ungroup", group: "cmdGSel", needs: "sel1", run: () => {},
    sub: (_t, c) => userGroupSub("sel-ungroup", (g) => removeFromGroup(g, c.sel)) },
  { id: "sel-style", labelKey: "cmd_sel-style", group: "cmdGSel", needs: "sel1", run: (c) => useApp.setState({ styleDialog: { name: tr("cmd_sel-style"), sigs: c.sel } }) },
  { id: "sel-rename", labelKey: "dsRename", group: "cmdGSel", needs: "sel1", ok: (c) => c.sel.filter((id) => id.startsWith("derived/")).length === 1,
    run: (c) => { void renameMadeSignal(c.sel.find((id) => id.startsWith("derived/"))!); } },
  /* ---------------------------------------------------------------- the user's groups of signals */
  { id: "grp-select", labelKey: "cmd_grp-select", group: "cmdGSel", run: () => {}, sub: () => userGroupSub("grp-select", (g) => {
    const sigs = (st().ws.sigGroups ?? []).filter((x) => x.name === g || x.name.startsWith(`${g}/`)).flatMap((x) => x.sigs);
    useApp.setState({ listSel: Array.from(new Set(sigs)) });
  }) },
  { id: "grp-rename", labelKey: "ugRename", group: "cmdGSel", run: () => {}, sub: () => userGroupSub("grp-rename", (g) => {
    void prompt(tr("ugRename"), tr("ugNameLabel"), g).then((v) => { if (v !== null) renameGroup(g, v); });
  }) },
  { id: "grp-new", labelKey: "cmd_grp-new", group: "cmdGSel", needs: "sel1", run: (c) => { void newGroup(c.sel); } },
  { id: "grp-ungroup", labelKey: "ugUngroup", group: "cmdGSel", run: () => {}, sub: () => userGroupSub("grp-ungroup", (g) => ungroup(g)) },
  /* ---------------------------------------------------------------- the span between the two cursors */
  ...(["fft", "hist", "xy", "step", "zoom", "compare"] as const).map((k): Command => ({ id: `span-${k}`, labelKey: `cmd_span-${k}` as TKey, group: "cursor",
    needs: "span", run: (c) => { if (c.plot) runIn(spanAnalyseItems(c.plot.id), `span-${k}`); } })),
  { id: "span-more", labelKey: "mnSpanMore", group: "cursor", needs: "span", run: () => {}, sub: (_t, c) => menuSub("span-more", c.plot ? spanAnalyseItems(c.plot.id) : []) },
  { id: "before-after", labelKey: "baMenu", group: "cursor", icon: "Split", run: () => beforeAfter() },
  { id: "note", labelKey: "cmd_note", group: "cursor", keys: "N", run: () => { void actions.addNoteAtCursor(); } },
  /* ---------------------------------------------------------------- the active plot (its menu's parts: plotHandles.ts) */
  { id: "plot-showall", labelKey: "ly4ShowAllPlot", group: "plot", needs: "plot", run: (c) => actions.resetPlotZoom(c.plot!.id) },
  ...(["view", "lines", "this", "share"] as const).map((k): Command => ({ id: `plot-${k}`, labelKey: `cmd_plot-${k}` as TKey, group: "plot", needs: "plot", run: () => {},
    sub: (_t, c) => { const h = handle(c); return menuSub(`plot-${k}`, h ? (k === "this" ? h.thisPlot() : h[k]()) : []); } })),
  { id: "plot-copyimg", labelKey: "copyImage", group: "plot", needs: "plotc", run: (c) => handle(c)?.copyImage() },
  ...([["csv", "exportData"], ["pandas", "copyPandas"], ["matlab", "copyMatlab"], ["png", "cmd_plot-png"], ["pnghi", "saveImageHires"], ["svg", "cmd_plot-svg"],
    ["html", "saveImageHtml"]] as const).map(([k, key]): Command => ({ id: `plot-${k}`, labelKey: key, group: "plot", needs: "plotc",
    ok: (c) => has(handle(c)?.exports() ?? [], `plot-${k}`), run: (c) => runIn(handle(c)?.exports() ?? [], `plot-${k}`) })),
  { id: "plot-flight", labelKey: "cmd_plot-flight", group: "plot", needs: "map", ok: (c) => has(handle(c)?.exports() ?? [], "plot-flight"), run: () => {},
    sub: (_t, c) => menuSub("plot-flight", (handle(c)?.exports() ?? []).filter((x) => x.cmd === "plot-flight")) },
  { id: "plot-error-all", labelKey: "cmd_plot-error-all", group: "plot", needs: "twolines", ok: () => plotsWithTwoLines().length > 1,
    run: () => { void errorsOf(plotsWithTwoLines()); } },
  { id: "plot-reclines", labelKey: "lyRemoveRecLines", group: "plot", needs: "tworecplot", run: () => {}, sub: (_t, c) => {
    const p = c.plot!, recs = recordingsOf(st().runs, p.signals.filter((s) => !s.state).map((s) => s.sig));
    return listRecordings(st().runs).filter((r) => recs.includes(r.id)).map((r) => ({ id: `plot-reclines-${r.id}`, label: `${r.tag} · ${r.label}`,
      run: () => actions.removeRecordingFromPlot(p.id, r.runIds) }));
  } },
  { id: "plot-instead", labelKey: "cmd_plot-instead", group: "plot", needs: "tworecplot", ok: (c) => !!insteadItem([c.plot!]), run: () => {},
    sub: (_t, c) => menuSub("plot-instead", insteadItem([c.plot!])?.items) },
  { id: "plot-band", labelKey: "bandInPlot", group: "plot", needs: "plot",
    when: (c) => !!c.plot && onTimeAxis(c.plot) && tabBandLanes(st().ws.globalStates, activeTab(st().ws)).length > 0,
    run: (c) => actions.updatePlot(c.plot!.id, { ownBand: !c.plot!.ownBand || undefined }) },
  { id: "plot-envelope", labelKey: "mrcEnvelope", group: "plot", needs: "threerecplot", run: (c) => actions.setPlotMode(c.plot!.id, "env") },
  ...(["moveto", "copyto", "addlines", "size"] as const).map((k): Command => ({ id: `plot-${k}`, labelKey: `cmd_plot-${k}` as TKey, group: "plot", needs: "plot",
    ...(k === "size" ? { when: () => activeTab(st().ws).plots.length > 1 } : {}), run: () => {},
    sub: (_t, c) => menuSub(`plot-${k}`, (handle(c)?.thisPlot() ?? []).filter((x) => x.cmd === `plot-${k}` || (k === "copyto" && x.cmd === "plot-copy"))) })),
  { id: "plot-winstats", labelKey: "legendWinStats", group: "plot", needs: "plot", when: (c) => !!c.plot && (c.plot.mode ?? "time") === "time",
    run: (c) => useApp.setState((s) => { const w = { ...s.windowStats }; if (w[c.plot!.id]) delete w[c.plot!.id]; else w[c.plot!.id] = true; return { windowStats: w }; }) },
  { id: "run-line", labelKey: "raMenu", group: "plot", needs: "plot", when: (c) => !!c.plot && plotHasContent(c.plot),
    run: () => { const tb = activeTab(st().ws); actions.setRunLine(tb.id, runLineOn(tb, st().runLineAs) ? "hidden" : "shown"); } },
  { id: "map-along", labelKey: "mapAlong", group: "objects", needs: "map", run: (c) => { const p = mapPlot(c)!; actions.updatePlot(p.id, { attitudeTrack: p.attitudeTrack ? undefined : true }); } },
  // Create ▸ Vectors and attitudes, open on the conversion looked for
  ...(["attconv", "eulerrates", "bodyrates", "attrates", "course", "nogravity"] as const).map((fn): Command => ({ id: `make-${fn}`, labelKey: `ancFn_${fn}` as TKey, group: "analysis", icon: "Analysis", needs: "file",
    run: () => useApp.setState({ panel: "analysis", analysisVector: fn }) })),
  { id: "map-clean", labelKey: "mapClean", group: "objects", needs: "map", run: (c) => { const p = mapPlot(c)!; actions.updatePlot(p.id, { clean: p.clean ? undefined : true }); } },
  { id: "map-curtain", labelKey: "mapCurtain", group: "objects", needs: "map", run: (c) => { const p = mapPlot(c)!; actions.updatePlot(p.id, { curtain: p.curtain ? undefined : true }); } },
  ...(([["names", "mapNames", (p) => ({ showNames: p.showNames === false ? undefined : false })], ["rings", "mapRings", (p) => ({ showRings: p.showRings === false ? undefined : false })],
    ["relation", "relPanel", (p) => ({ relHidden: p.relHidden ? undefined : true })], ["data", "cmd_map-data", (p) => ({ showReadout: p.showReadout === false })],
    ["profile", "cmd_map-profile", (p) => ({ showProfile: !p.showProfile })]]) as [string, TKey, (p: Plot) => Partial<Plot>][]).map(([k, labelKey, next]): Command => (
    { id: `map-${k}`, labelKey, group: "objects", needs: "map", run: (c) => { const p = mapPlot(c)!; actions.updatePlot(p.id, next(p)); } })),
  { id: "map-events", labelKey: "cmd_map-events", group: "objects", needs: "map", run: () => {}, sub: (t, c) => ([["off", "g3EventsOff", false], ["dots", "g3EventsDots", "dots"], ["names", "g3EventsNames", true]] as const)
    .map(([k, key, v]) => ({ id: `map-events-${k}`, label: t(key), run: () => actions.updatePlot(mapPlot(c)!.id, { showEvents: v }) })) },
  { id: "map-third", labelKey: "cmd_map-third", group: "objects", needs: "map", ok: (c) => (mapPlot(c)?.objects?.length ?? 0) > 2, run: () => {}, sub: (t, c) => {
    const p = mapPlot(c)!, { primary, secondary } = pairOf(p);
    return [{ id: "map-third-none", label: t("g3ThirdNone"), run: () => actions.updatePlot(p.id, { relatedObjects: secondary ? [secondary] : [] }) },
      ...(p.objects ?? []).filter((o) => o.id !== primary && o.id !== secondary && !isFoldedFall(o)).map((o) => ({ id: `map-third-${o.id}`, label: o.name, run: () => actions.updatePlot(p.id, { relatedObjects: [secondary, o.id].filter((x): x is string => !!x) }) }))];
  } },
  { id: "map-owntime", labelKey: "g3TimeOwn", group: "objects", needs: "map", run: (c) => mapTool.get(mapPlot(c)!.id)?.ownTime() },
  { id: "map-measure", labelKey: "cmd_map-measure", group: "objects", needs: "map", run: (c) => mapTool.get(mapPlot(c)!.id)?.measure() },
  { id: "map-fall", labelKey: "cmd_map-fall", group: "objects", needs: "map", ok: (c) => { const all = mapPlot(c)?.objects ?? []; return all.some((o) => o.id.includes("-fall-")) || fallOffers(all, useApp.getState().chainOf).length > 0; },
    run: (c) => { const p = mapPlot(c)!; for (const o of p.objects ?? []) if (o.id.includes("-fall-")) actions.toggleObjectHidden(p.id, o.id, false);
      for (const x of fallOffers(p.objects ?? [], useApp.getState().chainOf)) void drawFall(p.id, x); } },
  { id: "map-parts", labelKey: "mapParts", group: "objects", needs: "map", run: (c) => { const p = mapPlot(c)!; actions.updatePlot(p.id, { partsStill: p.partsStill ? undefined : true }); } },
  { id: "g3-remove", labelKey: "g3Remove", group: "plot", needs: "plot", when: (c) => c.plot?.mode === "3d", run: (c) => actions.remove3d(c.plot!.id) },
  { id: "geo-track", labelKey: "geoTrackShow", group: "plot", needs: "plot", when: (c) => !!handle(c)?.geoTrack, run: (c) => handle(c)?.geoTrack?.() },
  { id: "att-beside", labelKey: "attBeside", group: "objects", needs: "map", run: (c) => actions.attitudeBeside(mapPlot(c)!.id) },
  { id: "shadow", labelKey: "shadowMenu", group: "objects", needs: "map", ok: (c) => !!mapPlot(c)?.objects?.some((o) => o.alt),
    run: (c) => { const id = mapPlot(c)!.id; void import("./fallToGround").then((m) => m.toggleComesDown(id)); } },
  /* ---------------------------------------------------------------- several plots selected (Ctrl+click their headers) */
  { id: "plots-showall", labelKey: "cmd_plots-showall", group: "plot", icon: "Reset", needs: "plots2", run: () => st().plotSel.forEach((id) => actions.resetPlotZoom(id)) },
  { id: "plots-style", labelKey: "cmd_plots-style", group: "plot", needs: "plots2", run: () => {
    const sel = st().plotSel, plots = st().ws.tabs.flatMap((tb) => tb.plots).filter((p) => sel.includes(p.id));
    const lines = plots.flatMap((p) => p.signals.map((s) => ({ plotId: p.id, sig: s.sig })));
    useApp.setState({ styleDialog: { name: tr("ly4SelN", { n: sel.length }), sigs: Array.from(new Set(lines.map((l) => l.sig))), lines } });
  } },
  { id: "plots-legend", labelKey: "cmd_plots-legend", group: "plot", needs: "plots2", run: () => {}, sub: (t) =>
    ([["auto", "legendAuto"], ["top", "legendTop"], ["side", "legendSide"], ["off", "legendOff"]] as const).map(([k, key]) => ({ id: `plots-legend-${k}`, label: t(key),
      run: () => actions.updatePlots(st().plotSel, { legend: k === "auto" ? undefined : k }) })) },
  { id: "plots-move", labelKey: "cmd_plots-move", group: "plot", needs: "plots2", run: () => {}, sub: (t) => [
    ...st().ws.tabs.map((tb, k) => ({ tb, k })).filter(({ tb }) => tb.id !== st().ws.activeTab).map(({ tb, k }) => ({ id: `plots-move-${tb.id}`,
      label: t("toTabArrow", { name: tb.name || `${t("tab")} ${k + 1}` }), run: () => actions.movePlotsToTab(st().plotSel, tb.id) })),
    { id: "plots-move-new", label: `+ ${t("plotMoveNewTab")}`, run: () => actions.movePlotsToTab(st().plotSel, "new") }] },
  { id: "plots-selclear", labelKey: "cmd_plots-selclear", group: "plot", needs: "plots2", run: () => useApp.setState({ plotSel: [] }) },
  /* ---------------------------------------------------------------- the objects of a map / 3D view */
  ...(["primary", "secondary"] as const).map((k): Command => ({ id: `obj-${k}`, labelKey: `cmd_obj-${k}` as TKey, group: "objects", needs: "map",
    ok: (c) => (mapPlot(c)?.objects?.length ?? 0) > (k === "secondary" ? 1 : 0), run: () => {}, sub: (_t, c) => {
      const p = mapPlot(c)!;
      return (p.objects ?? []).map((o) => ({ id: `obj-${k}-${o.id}`, label: o.name,
        run: () => { const pr = pairOf(p); if (k === "primary") actions.setObjectPair(p.id, o.id, o.id === pr.secondary ? pr.primary : pr.secondary); else actions.setObjectPair(p.id, pr.primary, o.id); } }));
    } })),
  { id: "obj-errors", labelKey: "relErrors", group: "objects", needs: "map", ok: (c) => { const p = mapPlot(c); return !!p && !!pairOf(p).primary && !!pairOf(p).secondary; },
    run: (c) => { const p = mapPlot(c)!, o = p.objects ?? [], pr = pairOf(p); const P = o.find((x) => x.id === pr.primary), S = o.find((x) => x.id === pr.secondary);
      if (P && S) errorSignals(P, S, o).catch(fail); } },
  { id: "obj-follow", labelKey: "objFollow", group: "objects", needs: "map", run: () => {}, sub: (_t, c) => { const p = mapPlot(c)!;
    return (p.objects ?? []).filter((o) => !isFoldedFall(o)).map((o) => ({ id: `obj-follow-${o.id}`, label: o.name, run: () => actions.setMapCamera(p.id, o.id) })); } },
  { id: "obj-edit", labelKey: "cmd_obj-edit", group: "objects", needs: "map", run: () => {}, sub: (_t, c) => {
    const p = mapPlot(c)!;
    return (p.objects ?? []).map((o) => ({ id: `obj-edit-${o.id}`, label: o.name, run: () => useApp.setState({ objectDialog: { plotId: p.id, objectId: o.id } }) }));
  } },
  { id: "obj-mark", labelKey: "cmd_obj-mark", group: "objects", needs: "map", run: () => {}, sub: (t, c) => {
    const p = mapPlot(c)!;
    return (p.objects ?? []).map((o) => { const at = mapObjectAt.get(p.id)?.(o.id);
      return { id: `obj-mark-${o.id}`, label: o.name, off: at ? undefined : t("need_cursor"),
        run: () => { if (at) useApp.setState({ placeEdit: { plotId: p.id, place: { kind: "point", lat: at.lat, lon: at.lon, ...(at.alt !== null ? { alt: at.alt } : {}), color: o.color, name: o.name } } }); } }; });
  } },
  /* ---------------------------------------------------------------- the file of the active plot */
  { id: "file-timeorder", labelKey: "cmd_file-timeorder", group: "cmdGFile", needs: "file", run: () => {}, sub: (t, c) => {
    const f = c.file!, recs = listRecordings(st().runs).map((r) => r.id), at = recs.indexOf(recordingOf(st().runs, f.id) ?? f.id);
    const span = c.span ? st().cursor.t1! - st().cursor.t2! : null;
    return [
      ...(f.timeAxis ? [{ id: "file-timeorder-axis", label: t("timeAxisMenu"), run: () => useApp.setState({ timeAxisFor: f.id }) }] : []),
      ...(c.files.length > 1 ? [{ id: "file-timeorder-sync", label: `${t("syncMenu")}…`, run: () => useApp.setState({ syncFor: f.id }) }] : []),
      ...(span !== null ? [{ id: "file-timeorder-cursor", label: t("syncCursorMenu", { s: span.toFixed(3) }), run: () => { applySyncOffset(f.id, (f.timeOffset ?? 0) + span); } }] : []),
      ...(at >= 0 && recs.length > 1 ? [{ id: "file-timeorder-up", label: t("ly4RecUp"), off: at === 0 ? "" : undefined, run: () => { void moveRecording(recs[at], at - 1); } },
        { id: "file-timeorder-down", label: t("ly4RecDown"), off: at === recs.length - 1 ? "" : undefined, run: () => { void moveRecording(recs[at], at + 1); } }] : []),
    ];
  } },
  ...([["up", -1], ["down", 1]] as const).map(([k, d]): Command => ({ id: `file-${k}`, labelKey: `cmd_file-${k}` as TKey, group: "cmdGFile", needs: "file",
    ok: () => listRecordings(st().runs).length > 1, run: (c) => {
      const recs = listRecordings(st().runs).map((r) => r.id), at = recs.indexOf(recordingOf(st().runs, c.file!.id) ?? c.file!.id);
      if (at >= 0 && at + d >= 0 && at + d < recs.length) void moveRecording(recs[at], at + d);
    } })),
  { id: "file-sync-cursor", labelKey: "cmd_file-sync-cursor", group: "cmdGFile", needs: "span", ok: (c) => !!c.file,
    run: (c) => { applySyncOffset(c.file!.id, (c.file!.timeOffset ?? 0) + (st().cursor.t1! - st().cursor.t2!)); } },
  { id: "file-split", labelKey: "rgSplit", group: "cmdGFile", needs: "file", ok: () => st().runs.some((r) => r.format === "group"), run: () => {},
    sub: () => st().runs.filter((r) => r.format === "group").map((r) => ({ id: `file-split-${r.id}`, label: r.name, run: () => splitGroup(r.id) })) },
  // IV4: one file in or out of a joined recording
  { id: "mrj-add", labelKey: "rgAddFile", group: "cmdGFile", needs: "file", ok: () => st().runs.some((r) => r.format === "group"), run: () => {},
    sub: () => st().runs.filter((r) => r.format === "group").map((r) => ({ id: `mrj-add-${r.id}`, label: r.name, run: () => chooseFilesFor(r.id) })) },
  { id: "mrj-leave", labelKey: "rgLeave", group: "cmdGFile", needs: "file", ok: (c) => !!groupOf(c.file!.id), run: (c) => { void leaveRecording(c.file!.id); } },
  { id: "file-found", labelKey: "cmd_file-found", group: "cmdGFile", needs: "file", run: () => {}, sub: (t, c) =>
    findIn(c.file!, st().runs, onSomeMap).map((f) => ({ id: `file-found-${f.id}`, label: findLabel(t, f), run: () => { void runFind(f.id, c.file!); } })) },
  { id: "files-selclear", labelKey: "mrjClearSel", group: "cmdGFile", needs: "twofiles", ok: () => st().fileSel.length > 0, run: () => useApp.setState({ fileSel: [] }) },
  /* ---------------------------------------------------------------- the formula functions of this round */
  ...FN_NAMES.filter((n) => FUNC_INFO[n]).map((n): Command => ({ id: `fn-${n}`, labelKey: "formula", group: "analysis", icon: "Analysis", late: true,
    label: (t) => `${t("formula")}: ${n}(${FUNC_INFO[n].args.join(", ")})`,
    words: `${n} ${FN_WORDS[n] ?? ""} ${FUNC_INFO[n].en} ${FUNC_INFO[n].he}`, helpOf: (l) => FUNC_INFO[n][l],
    run: (c) => {
      const s = c.line?.sig ?? c.sel[0];
      const arg = s ? `{${s.slice(s.indexOf("/") + 1)}}` : FUNC_INFO[n].args[0];
      useApp.setState({ panel: "analysis", analysisFormula: `${n}(${[arg, ...FUNC_INFO[n].args.slice(1).map((a) => a.split("=")[0])].join(", ")})` });
    } })),
];

async function newGroup(ids: string[]) {
  const v = await prompt(tr("ugNew"), tr("ugNameLabel"), tr("ugDefault", { n: groupNames().length + 1 }));
  if (v !== null) addToGroup(v, ids);
}
