import { checkQuality } from "./quality";
import { isClockTime } from "./moment";
import { forgetAllRunState, forgetRuns } from "./runGone";
import { DATA_EXTS } from "./values";
import { hasSetting } from "./settings";
import { isEmptyStart, offerStart, openView } from "./smartStart";
import { api, type FaultyMessage, type JobInfo, type LoadErrorInfo, type RunInfo, type SignalInfo } from "./api";
import { actions, colorLinesQuietly, newTab, tabHasContent, undoHooks, useApp } from "./store";
import { tabRun } from "./tabRun";
import { clock, forgetNewer } from "./fileTimes";
import { unsavedParts } from "./unsaved";
import { knownBase } from "./mapBase";
import { dictionaries, fmtNum, translate, type Lang, type TKey } from "./i18n";
// D-6: static - five components and templates.ts import it statically, so a dynamic import here split nothing
import { offerDecodings, remakeRecordings } from "./messages";

/** P3: what the load report says about message types left out because the firmware wrote them with
 *  another length than their format (or unreadably), and how much of the log could be read. */
export function faultyNotes(rep: { faultyMessages?: FaultyMessage[]; readableShare?: number }, lang: Lang): string[] {
  const out = (rep.faultyMessages ?? []).map((f) => f.names != null && f.fields != null
    ? translate(lang, "faultyMessageNames", { name: f.name, names: f.names, fields: f.fields })
    : f.noFormat ? translate(lang, "faultyMessageNoFormat", { name: f.name, written: f.written ?? 0 })
    : f.written && f.declared != null
    ? translate(lang, "faultyMessage", { name: f.name, written: f.written, declared: f.declared })
    : translate(lang, "faultyMessageUnreadable", { name: f.name }));
  if (rep.readableShare != null && rep.readableShare < 1) out.push(translate(lang, "readableShare", { pct: Math.floor(rep.readableShare * 100) }));
  return out;
}

/** Run a long operation as a background job: progress panel + cancel (N-04).
 *  Resolves with the job's result, or null when the user cancelled. Throws on errors. */

/** Signal ids saved before 1.21 with ArduPilot's "[degheading]" / "[UNKNOWN]" units, mapped to the
 *  names the reopened logs have now (keys too: changes on signals are kept by id). Only for .bin
 *  files, and only when the old name is gone and the new one is there. */
export function legacyUnitNames<T>(state: T, runs: { id: string; format: string; signals: { name: string }[] }[]): T {
  const names = new Map(runs.filter((r) => r.format === "bin").map((r) => [r.id, new Set(r.signals.map((x) => x.name))]));
  if (!names.size) return state;
  const map = (v: string): string => {
    const k = v.indexOf("/");
    const have = k > 0 ? names.get(v.slice(0, k)) : undefined;
    if (!have) return v;
    const name = v.slice(k + 1);
    if (have.has(name)) return v;
    const now = name.endsWith(" [degheading]") ? name.slice(0, -" [degheading]".length) + " [deg]"
      : name.endsWith(" [UNKNOWN]") ? name.slice(0, -" [UNKNOWN]".length) : null;
    return now && have.has(now) ? v.slice(0, k + 1) + now : v;
  };
  const walk = (v: unknown): unknown => {
    if (typeof v === "string") return map(v);
    if (Array.isArray(v)) return v.map(walk);
    if (v && typeof v === "object") return Object.fromEntries(Object.entries(v).map(([key, x]) => [map(key), walk(x)]));
    return v;
  };
  return walk(state) as T;
}

export async function runJob<T = any>(kind: string, body: unknown, label: string): Promise<T | null> {
  return followJob<T>(await api.startJob(kind, body, label), label);
}

/** Follow a job some endpoint started (progress in the jobs bar, like runJob). `quietMs`: the bar only for a job
 *  still running after that long (a small table opens without a flash of it). */
export async function followJob<T = any>(job: JobInfo, label: string, quietMs = 0): Promise<T | null> {
  const t0 = Date.now();
  const upd = (j: JobInfo) => {
    const show = j.state === "running" && Date.now() - t0 >= quietMs;
    const had = useApp.getState().jobs.some((x) => x.id === j.id);
    if (!show && !had) return;
    useApp.setState({ jobs: useApp.getState().jobs.filter((x) => x.id !== j.id).concat(show ? [{ id: j.id, label, progress: j.progress, phase: j.phase }] : []) });
  };
  let j = job, wait = quietMs ? 50 : 200;
  upd(j);
  while (j.state === "running") {
    await new Promise((r) => setTimeout(r, wait));
    wait = Math.min(200, wait * 2);
    try { j = await api.job(job.id); } catch { continue; }
    upd(j);
  }
  if (j.state === "error") throw new Error(j.error || "Failed");
  return j.state === "done" ? (j.result as T) : null;
}

/** A background job the CALLER controls: quiet progress (no popup) and cancel().
 *  Cancelling stops the work on the server, not just the waiting in the UI. */
export function startJob<T = any>(kind: string, body: unknown, onProgress?: (p: number) => void) {
  let jobId: string | null = null;
  let cancelled = false;
  const result = (async (): Promise<T | null> => {
    const j0 = await api.startJob(kind, body, kind);
    jobId = j0.id;
    if (cancelled) { api.cancelJob(j0.id).catch(() => {}); return null; }
    let j = j0, wait = 60;
    while (j.state === "running") {
      await new Promise((r) => setTimeout(r, wait));
      wait = Math.min(200, wait * 2);           // quick jobs finish without a visible delay
      if (cancelled) return null;
      try { j = await api.job(j0.id); } catch { continue; }
      onProgress?.(j.progress);
    }
    if (j.state === "error") throw new Error(j.error || "Failed");
    return j.state === "done" ? (j.result as T) : null;
  })();
  return {
    result,
    cancel: () => { cancelled = true; if (jobId) api.cancelJob(jobId).catch(() => {}); },
  };
}

export async function cancelJob(id: string) {
  await api.cancelJob(id);
}

const SUPPORTED_LABEL = DATA_EXTS.map((e) => e.slice(1).toUpperCase()).join(", ");

/** The reason a file could not be opened, in the UI language when the server gave a known code. */
function loadErrorText(err: LoadErrorInfo, lang: Lang): string {
  const key = `err_${err.code}` as TKey;
  if (err.code && key in dictionaries.en) return translate(lang, key, err.params as Record<string, string | number> | undefined);
  return err.message;
}

/** Open files by path. Errors become actionable toasts. Nothing is plotted
 *  automatically: the user picks the signals. */
/** Returns the ids of the files it opened; with `autoView`, once their suggested view is open too. */
export async function openPaths(paths: string[], settings?: Record<string, unknown>, opts: { copy?: boolean; autoView?: boolean; noStart?: boolean } = {}): Promise<string[]> {
  if (!paths.length) return [];
  const st = useApp.getState();
  const lang = st.lang;
  // F19: a file that is already open is read again from the disk instead of being added a second
  // time without a word; "Open another copy" is one click away (the same log with another offset)
  if (!opts.copy) {
    const key = (p: string) => p.replace(/\\/g, "/").toLowerCase();
    const open = new Map(st.runs.filter((r) => r.format !== "derived" && r.path && !r.copy).map((r) => [key(r.path), r]));
    const again = paths.filter((p) => open.has(key(p)));
    if (again.length) {
      paths = paths.filter((p) => !open.has(key(p)));
      const names = again.map((p) => open.get(key(p))!.name).join(", ");
      try {
        const before = st.runs;
        for (const p of again) await runJob("reload", { id: open.get(key(p))!.id }, translate(lang, "reloadingFile", { name: open.get(key(p))!.name }));
        const s2 = useApp.getState();
        useApp.setState({ runs: await api.listRuns(), dataVersion: s2.dataVersion + 1 });
        actions.dropStaleRanges();
        actions.pinTimeToEnd(before);
        void checkQuality(again.map((p) => open.get(key(p))!.id));      // 26.U7: read again - checked again
        s2.toast({ kind: "info", text: translate(lang, "alreadyOpen", { names }),
          action: { label: translate(lang, "openAnotherCopy"), run: () => { openPaths(again, settings, { copy: true }); } } });
      } catch (e) {
        useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
      }
      if (!paths.length) return [];
    }
  }
  st.set({ busy: st.busy + 1 });
  let opened: string[] = [];
  let started: Promise<void> | null = null;
  const emptyStart = isEmptyStart();                    // T29: the first file(s) into an empty workspace
  try {
    const names = paths.map((p) => p.split(/[\\/]/).pop()).join(", ");
    const res = await runJob<{ opened: any[]; errors: LoadErrorInfo[] }>(
      "open", { paths, settings }, translate(lang, "openingFiles", { names }));
    if (!res) return [];   // cancelled
    const runs = await api.listRuns();
    useApp.setState({ runs });
    const firstNew = res.opened.find((o) => o?.id)?.id;
    // F20: several files at once get a suggestion for several files (Compare), not for the first one
    // 26.U7: each file's data quality, checked in the background (a note when there is something to say)
    void checkQuality(res.opened.filter((o) => o?.id).map((o) => o.id as string));
    void import("./quatDefs").then((m) => m.askQuaternions(res.opened.filter((o) => o?.id).map((o) => o.id as string)));
    opened = res.opened.filter((o) => o?.id).map((o) => o.id as string);
    // 1.40: a file a decoding template fits - said once, Decode in the toast (in the background)
    void offerDecodings(opened);
    // RG3: files that look like one recording (a simulation written one file per part) - offered, in the background
    if (opened.length) void offerGroups();
    // NC2-D: loggers of one run that did not start together
    if (opened.length) void import("./sync").then((m) => m.offerLineUp(opened));
    // IV4: with Link plots on, a file opened after the plots were built is offered their signals (Add / Always)
    if (!emptyStart && !opts.noStart) for (const id of opened) void offerNewFile(id);
    // a file beside others brings its own answer: nothing of the one before stands for it (showRecording.ts)
    if (!emptyStart && opened.length === 1 && !opts.noStart && !opts.autoView) void import("./showRecording").then((m) => m.bringAnswer(opened[0]));
    if (emptyStart && firstNew && !opts.noStart) started = offerStart(firstNew, opened.length, !!opts.autoView || openView() === "drawn", !opts.autoView && openView() === "drawn");   // in the background
    refreshRecent();
    for (const err of res.errors) {
      const name = err.path.split(/[\\/]/).pop() || err.path;
      useApp.getState().toast({
        kind: "error",
        text: `${translate(lang, "loadFailed", { name })}: ${loadErrorText(err, lang)}`,
        // import options can help only a text file the loader misread - not a wrong type / empty / binary file
        action: /\.(mat|bin|tlog|ulg)$/i.test(err.path) || ["unsupported", "empty", "binaryText", "wrongExt", "notFound", "unreadable"].includes(err.code ?? "") ? undefined
          : { label: translate(lang, "importOptions"), run: () => useApp.setState({ importPaths: [err.path] }) },
      });
    }
    // D-04: tell what was skipped while reading - F20: one message for every file with the same note
    // (three files with a DriveMode column were three identical toasts)
    const notes = new Map<string, string[]>();
    for (const o of res.opened) {
      const rep = o.report || {};
      const parts: string[] = [];
      if (rep.skippedColumns?.length) parts.push(translate(lang, "skippedCols", { n: rep.skippedColumns.length }) + ` (${rep.skippedColumns.slice(0, 3).join(", ")}${rep.skippedColumns.length > 3 ? "…" : ""})`);
      // RV4: text columns read as states are no news (the list marks them Aa) - only what was lost is told
      if (rep.tooManyTexts?.length) parts.push(translate(lang, "textColsTooMany", { n: rep.tooManyTexts.length }) + ` (${rep.tooManyTexts.slice(0, 3).join(", ")}${rep.tooManyTexts.length > 3 ? "…" : ""})`);
      // O2: a ULog reports only THAT it was damaged (pyulog gives no count) - not "1 damaged bytes"
      if (rep.corruptBytes) parts.push(rep.damaged ? translate(lang, "damagedFile") : translate(lang, "corruptBytes", { n: rep.corruptBytes }));
      if (rep.droppedMessages) parts.push(translate(lang, "droppedMessages", { n: rep.droppedMessages }));
      parts.push(...faultyNotes(rep, lang));
      if (rep.phantomInstances?.length) parts.push(translate(lang, "phantomInstances", { list: rep.phantomInstances.slice(0, 4).join(", ") + (rep.phantomInstances.length > 4 ? " …" : "") }));
      if (rep.badTimestamps) parts.push(translate(lang, "badTimestamps", { n: rep.badTimestamps }));
      if (rep.damagedParams) parts.push(translate(lang, "damagedParams", { n: rep.damagedParams }));
      if (rep.damagedTexts) parts.push(translate(lang, "damagedTexts", { n: rep.damagedTexts }));
      if (rep.cutOff) parts.push(translate(lang, "cutOff"));
      if (rep.matObjects?.length) parts.push(translate(lang, "matObjects", { list: rep.matObjects.slice(0, 4).join(", ") }));
      if (rep.damagedText) parts.push(translate(lang, "damagedText"));
      if (rep.damagedObjects) parts.push(translate(lang, "damagedObjects", { n: rep.damagedObjects }));
      if (rep.noTime) parts.push(translate(lang, "noTimeSamples"));
      if (rep.timePairs) parts.push(translate(lang, "timePairsRead", { n: rep.timePairs }));
      if (rep.sparseColumns) parts.push(translate(lang, "sparseColsRead", { n: rep.sparseColumns }));
      // RB-1: rows of the wrong length are counted in droppedRows too, and said in their own words
      if (rep.badRows) parts.push(translate(lang, "badRows", { n: rep.badRows }));
      if ((rep.droppedRows ?? 0) - (rep.badRows ?? 0) > 0) parts.push(translate(lang, "droppedRows", { n: (rep.droppedRows ?? 0) - (rep.badRows ?? 0) }));
      if (rep.lead?.length) parts.push(translate(lang, rep.lead.length === 1 ? "leadSkipped1" : "leadSkipped", { n: rep.lead.length, text: rep.lead[0].slice(0, 80) }));
      if (rep.sorted) parts.push(translate(lang, "sortedRows"));
      if (rep.timeUnit) parts.push(translate(lang, "timeUnitRead", { unit: rep.timeUnit }));
      if (rep.clockStart) parts.push(translate(lang, "clockTimeRead", { t: rep.clockStart }));
      if (rep.dateJoined) parts.push(translate(lang, rep.dateJoined.order === "dmy?" ? "dateJoinedGuess" : "dateJoined", { col: rep.dateJoined.column }));
      // WA-1: only an order nothing told is worth a word; the others are read as they are written
      if (rep.dateRead === "dmy?") parts.push(translate(lang, "dateReadGuess"));
      if (rep.skipped?.length) parts.push(translate(lang, "skippedCols", { n: rep.skipped.length }));
      if (parts.length) notes.set(parts.join(" · "), [...(notes.get(parts.join(" · ")) ?? []), o.name]);
      // MSG3: a link recording without its structure is bytes - the Messages panel describes them (the library there)
      if (o.id && /\.svraw$/i.test(o.path ?? "") && !rep.structure && rep.bytes) useApp.getState().toast({
        kind: "info", text: translate(lang, "msgpRaw", { name: o.name }), ms: 12000,
        action: { label: translate(lang, "msgPanel"), run: () => useApp.setState({ panel: "messages", msgFocus: { ids: [`${o.id}/byte`] } }) },
      });
      // OR-S7c: the time starts again - several recordings in one file; each part opens as its own file
      if (o.id && o.path && rep.restarts && !rep.segment) {
        const n = rep.restarts + 1, id = o.id, path = o.path, base = o.importSettings ?? {};
        useApp.getState().toast({
          kind: "info", text: translate(lang, "timeRestarts", { name: o.name, n }), ms: 30000,
          action: { label: translate(lang, "splitParts", { n }), run: async () => {
            for (let k = 0; k < n; k++) await openPaths([path], { ...base, segment: k }, { copy: true, noStart: true });
            await removeRun(id);
          } },
        });
      }
      if (rep.rememberedSettings) useApp.getState().toast({
        kind: "info", text: translate(lang, "usedRemembered", { name: o.name }),
        action: { label: translate(lang, "forget"), run: () => { api.forgetImport(o.path).catch(() => {}); } },
      });
    }
    for (const [details, names] of notes)
      useApp.getState().toast({ kind: "info", text: translate(lang, "loadedNote", {
        name: names.length <= 2 ? names.join(", ") : translate(lang, "filesOpen", { n: names.length }), details }) });
    // OR-S2b: a clock's time beside a file that starts at 0 - one shared timeline 55 years long; offered in one click
    const clockIds = res.opened.filter((o) => o?.id && o.report?.clockStart).map((o) => o.id as string);
    if (clockIds.length) {
      const { startEachAtZero } = await import("./sync");
      if (useApp.getState().runs.some((r) => r.format !== "derived" && !isClockTime(r.start))) useApp.getState().toast({
        kind: "info", text: translate(lang, clockIds.length === 1 ? "clockBesideZeroOne" : "clockBesideZero", { n: clockIds.length }), ms: 20000,
        action: { label: translate(lang, "startEachAtZero"), run: () => { void startEachAtZero(clockIds); } },
      });
    }
    // OR-N4: a file with the same signals as one checked before - what changed, in one line, the comparison a click away
    const fresh = res.opened.filter((o) => o?.id && o.path && !o.report?.segment);
    // two files of one pair opened together: one message for the pair (each named the other "the last file")
    if (fresh.length && fresh.length <= 2) void (async () => { const told = new Set<string>(); for (const o of fresh) await sinceLast(o.id as string, o.name, o.path as string, told); })();
  } catch (e) {
    useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
  } finally {
    useApp.setState({ busy: Math.max(0, useApp.getState().busy - 1) });
  }
  if (opts.autoView && started) await started.catch(() => {});
  return opened;
}

async function sinceLast(id: string, name: string, path: string, told: Set<string>) {
  const h = await api.runHistory(id).catch(() => null);
  const prev = h?.previous;
  if (!h || !prev || (!h.changes.length && !h.newFindings.length)) return;
  const pair = [path, prev.path].sort().join("\n");
  if (told.has(pair)) return;
  told.add(pair);
  const st = useApp.getState(), lang = st.lang;
  const num = (v: number) => fmtNum(Number(Math.abs(v).toPrecision(3)), lang);
  const what = [
    ...h.changes.map((c) => translate(lang, c.delta > 0 ? "sinceUp" : "sinceDown", { sig: c.signal, d: num(c.delta) })),
    ...(h.newFindings.length ? [translate(lang, h.newFindings.length === 1 ? "sinceNewOne" : "sinceNew", { n: h.newFindings.length })] : []),
  ].join(", ");
  st.toast({
    kind: "info", key: `since|${id}`, ms: 20000, text: translate(lang, "sinceLast", { name, prev: prev.name, what }),
    // US-1: one button - Compare (the panel answers "how different" at once; *Where they parted*, a whole Investigate
    // screen, was a wall for a first comparison - it is one link away in the Compare panel, under the list's head)
    action: prev.exists ? { label: translate(lang, "sinceCompare"), run: async () => {
      await openPaths([prev.path], undefined, { noStart: true });
      useApp.setState({ panel: "compare" });
    } } : undefined,
  });
}

export async function removeRun(id: string) {
  const made = madeFrom(useApp.getState().runs, id);
  await api.remove(id);
  actions.removeRunSignals(id);
  // what was made of this file alone has nothing left to be made from: an empty "ins check" stood in the list of the next one
  for (const s of made) { await api.deleteDerived(s.name).catch(() => null); }
  forgetRuns([id]);
  useApp.setState({ runs: await api.listRuns() });
  if (made.length) dropLines(new Set(made.map((s) => s.id)));
}

/** The made signals whose every recorded source is in run `id` (through any number of steps). */
export function madeFrom(runs: RunInfo[], id: string): SignalInfo[] {
  const all = runs.find((r) => r.format === "derived")?.signals ?? [], by = new Map(all.map((s) => [s.id, s]));
  const of = (s: SignalInfo, depth = 0): boolean => !!s.sources?.length && depth < 20 && s.sources.every((x) => (x.startsWith("derived/") ? !!by.get(x) && of(by.get(x)!, depth + 1) : x.startsWith(`${id}/`)));
  return all.filter((s) => of(s));
}

/** Signals that are gone leave the plots; a tab the app itself made for a recording's check, empty now, goes with them. */
function dropLines(gone: Set<string>) {
  useApp.getState().commit((ws) => {
    for (const p of ws.tabs.flatMap((x) => x.plots)) {
      p.signals = p.signals.filter((s) => !gone.has(s.sig));
      if (p.objects) p.objects = p.objects.filter((o) => !gone.has(o.lat));
      if (p.xSignal && gone.has(p.xSignal)) p.xSignal = null;
    }
    return ws;
  });
}

/** The tabs the app itself made for a recording that is closed (its check's, its first look): with nothing in them they go too. */
function dropEmptyChecks(were: Set<string>) {
  const st = useApp.getState(), stay = st.ws.tabs.filter((x) => !(were.has(x.id) && !tabHasContent(x)));
  if (stay.length === st.ws.tabs.length) return;
  st.commit((ws) => {
    const left = ws.tabs.filter((x) => stay.some((y) => y.id === x.id)), at = ws.tabs.findIndex((x) => x.id === ws.activeTab);
    if (!left.length) { const t = newTab(1); return { ...ws, tabs: [t], activeTab: t.id }; }
    return { ...ws, tabs: left, activeTab: left.some((x) => x.id === ws.activeTab) ? ws.activeTab : (left[Math.min(at, left.length - 1)] ?? left[0]).id };
  });
}

/** LY4 (audit): how many lines (and X axes) of run `id` the plots show, and in how many plots. */
export function linesOfRun(ws: Workspace, id: string): { lines: number; plots: number } {
  const of = (x?: string | null) => !!x && x.startsWith(`${id}/`);
  let lines = 0, plots = 0;
  for (const t of ws.tabs) for (const p of t.plots) {
    const k = p.signals.filter((s) => of(s.sig)).length + (of(p.xSignal) ? 1 : 0);
    lines += k; if (k) plots++;
  }
  return { lines, plots };
}

/** LY4: the workspace as it was with run `from`, for run `to` (the same file opened again under a new id). */
export function retargetRun(ws: Workspace, from: string, to: string): Workspace {
  const esc = from.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return JSON.parse(JSON.stringify(ws).replace(new RegExp(`"${esc}(/|")`, "g"), `"${to}$1`)) as Workspace;
}

/** LY4 (audit, 2026-12-16): the file menu's Close - the file goes, and the toast says what went with it ("N lines in M
 *  plots were removed"). Its data is gone from the server, so Undo opens the file again from its path (as a recent file
 *  opens), gives it back its name, tag, colour and time offset, and puts the plots back as they were - on the new id.
 *  A file that cannot be opened again (a joined recording, data sent from Python) gets the count alone. */
export async function closeRun(id: string) {
  const st = useApp.getState();
  const run = st.runs.find((r) => r.id === id);
  const before: Workspace = structuredClone(st.ws);
  const { lines, plots } = linesOfRun(st.ws, id);
  const own = madeFrom(st.runs, id), made = own.map((s) => ({ name: s.name, op: s.op!, sources: s.sources!, params: s.params }));
  const steps = Object.fromEntries(own.filter((s) => s.transform).map((s) => [s.id, s.transform!]));       // (a unit conversion made on one of them)
  const checks = new Set(st.ws.tabs.filter((x) => x.check && tabRun(x, st.runs) === id).map((x) => x.id));
  await removeRun(id);
  dropEmptyChecks(checks);
  if (!run) return;
  const L = useApp.getState().lang;
  const text = translate(L, lines ? "ly4Closed" : "ly4ClosedNone", { name: run.name, n: lines, m: plots });
  const reopenable = run.format !== "group" && !!run.path && !run.path.startsWith("python:");
  if (!reopenable) { useApp.getState().toast({ kind: "info", text }); return; }
  const reopen = async () => {
    undoHooks.delete(after);
    const opened = await openPaths([run.path], run.importSettings as Record<string, unknown> | undefined, { noStart: true });
    const key = (p: string) => p.replace(/\\/g, "/").toLowerCase();
    const nid = opened[0] ?? useApp.getState().runs.find((r) => r.format !== "derived" && r.path && key(r.path) === key(run.path))?.id;
    if (!nid) { useApp.getState().toast({ kind: "error", text: translate(L, "ly4ReopenFailed", { name: run.name, path: run.path }) }); return; }
    try {
      await api.patchRun(nid, { name: run.name, tag: run.tag, color: run.color, ...(run.timeOffset ? { timeOffset: run.timeOffset } : {}), byHand: false });
    } catch { /* the plots come back all the same */ }
    const onNew = <T,>(x: T): T => JSON.parse(JSON.stringify(x).replaceAll(`"${id}/`, `"${nid}/`).replaceAll(`{@${id}:`, `{@${nid}:`)) as T;
    if (made.length) await api.restoreDerived(onNew(made)).catch(() => null);
    if (Object.keys(steps).length) await api.setTransformSpecs(onNew(steps)).catch(() => null);
    useApp.setState({ runs: await api.listRuns(), dataVersion: useApp.getState().dataVersion + 1 });
    useApp.getState().commit(() => retargetRun(before, id, nid));
  };
  // Ctrl+Z does what the message's Undo does (a plain Undo brought the lines back without their file)
  const after = useApp.getState().ws;
  undoHooks.set(after, () => { void reopen(); });
  useApp.getState().toast({ kind: "info", text, undoesWs: true, ms: 12000, action: { label: translate(L, "undo"), run: () => { void reopen(); } } });
}

export async function reloadRun(id: string) {
  const run = useApp.getState().runs.find((r) => r.id === id);
  if (run?.copy) { explainCopy(id); return; }
  try {
    // a background job: a big file shows its progress, and no single request waits minutes
    const done = await runJob("reload", { id }, translate(useApp.getState().lang, "reloadingFile", { name: run?.name ?? "" }));
    if (done === null) return;                    // cancelled
    const st = useApp.getState();
    const before = st.runs;
    useApp.setState({ runs: await api.listRuns(), dataVersion: st.dataVersion + 1 });
    actions.dropStaleRanges();
    actions.pinTimeToEnd(before);
    forgetNewer([id]);
    // Q123: and the time its version on screen was saved
    const ft = useApp.getState().runs.find((x) => x.id === id)?.fileTime;
    st.toast({ kind: "info", text: translate(st.lang, "reloaded", { name: run?.name ?? "" }) + (ft ? "\n" + translate(st.lang, "ftSaved", { time: clock(ft, st.lang) }) : ""),
      ms: 8000, key: "refresh" });
  } catch (e) {
    useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
  }
}

/** A file dragged into a browser window was opened from a COPY: say so, and offer the original. */
export function explainCopy(id: string, more = 0) {
  const st = useApp.getState();
  const run = st.runs.find((r) => r.id === id);
  st.toast({
    kind: "info", text: translate(st.lang, "copyExplain", { name: run?.name ?? "" }) + (more > 1 ? " " + translate(st.lang, "copyExplainMore", { n: String(more) }) : ""),
    action: { label: translate(st.lang, "chooseOriginal"), run: async () => {
      const path = await pickPath({ mode: "open", title: translate(st.lang, "chooseOriginal"), exts: DATA_EXTS });
      if (!path) return;
      try {
        await api.replace(id, path);
        useApp.setState({ runs: await api.listRuns(), dataVersion: useApp.getState().dataVersion + 1 });
        actions.dropStaleRanges();
      } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
    } },
  });
}

/** Desktop window: pywebview gives the REAL paths of dropped files (see run.py), so they open
 *  from the original file and refresh / live mode follow edits to it. */
type DropWin = { __svOpenDroppedPaths?: (p: string[]) => void; __svDropHandledAt?: number; pywebview?: unknown };
(window as unknown as DropWin).__svOpenDroppedPaths = (paths: string[]) => {
  (window as unknown as DropWin).__svDropHandledAt = Date.now();
  if (paths.length) openPaths(paths);
};

/** Dropped files are opened from their ORIGINAL whenever possible - there is no advantage in a
 *  copy (refresh and live mode could not follow the original):
 *   1. desktop window: pywebview hands the real paths (run.py);
 *   2. otherwise the server finds the original by name + size + modified time (one exact match only);
 *   3. only what is still not found is uploaded as a copy (marked "copy" in the list). */
export async function openDropped(dropped: File[]) {
  // unsupported types are named to the user, never silently ignored
  const ok = (f: File) => DATA_EXTS.some((e) => f.name.toLowerCase().endsWith(e));
  const isDbc = (n: string) => n.toLowerCase().endsWith(".dbc");
  const skipped = dropped.filter((f) => !ok(f)).map((f) => f.name);
  const files = dropped.filter(ok);
  const st = useApp.getState();
  if (skipped.some(isDbc)) st.toast({ kind: "info", text: translate(st.lang, "err_dbc") });   // C1: a .dbc is used with its log
  const other = skipped.filter((n) => !isDbc(n));
  if (other.length) st.toast({ kind: "error", text: translate(st.lang, "droppedUnsupported", { names: other.join(", "), supported: SUPPORTED_LABEL }) });
  if (!files.length) return;
  const w = window as unknown as DropWin;
  if (w.pywebview) {
    const t0 = Date.now();
    await new Promise((r) => setTimeout(r, 900));
    if ((w.__svDropHandledAt ?? 0) >= t0 - 100) return;      // opened from the real paths
  }
  let located: (string | null)[] = files.map(() => null);
  try {
    located = (await api.locate(files.map((f) => ({ name: f.name, size: f.size, mtime: f.lastModified / 1000 })))).paths;
  } catch { /* fall back to copies */ }
  const originals = located.filter((p): p is string => !!p);
  const rest = files.filter((_, i) => !located[i]);
  if (originals.length) await openPaths(originals);
  if (rest.length) {
    const { paths } = await api.upload(rest);
    await openPaths(paths);
    // tell the user WHY a copy was opened (the original was not found, or exists in two places)
    const copies = useApp.getState().runs.filter((r) => paths.includes(r.path));
    if (copies.length) explainCopy(copies[0].id, copies.length > 1 ? copies.length : 0);
  }
}

/* ------------------------------------------------------------------ sessions */

import { pickPath } from "./store";
import type { Plot, Workspace } from "./store";
import type { MessageStream, RecordingGroup } from "./store/model";
import { offerGroups } from "./recGroups";
import { offerNewFile } from "./linkSet";

/** Everything needed to rebuild the workspace: layout, files (paths + import
 *  settings, not data), derived signals as formulas, and UI preferences. */
export function currentState() {
  const st = useApp.getState();
  const drv = st.runs.find((r) => r.format === "derived");
  return {
    ws: st.ws,
    derived: (drv?.signals ?? []).map((s) => ({ name: s.name, op: s.op, sources: s.sources, params: s.params })),
    // MSG2: a recording made from messages has no file - it is made again from ws.messageStreams
    // RG3: a joined recording has no file either - it is made again from ws.recordingGroups
    runs: st.runs.filter((r) => r.format !== "derived" && r.format !== "group" && !r.path.startsWith("python:messages/")).map((r) => ({
      id: r.id, path: r.path, name: r.name, importSettings: r.importSettings, timeOffset: r.timeOffset, tag: r.tag, color: r.color,
      ...(r.markHand?.length ? { markHand: r.markHand } : {}),
    })),
    ui: { theme: st.theme, lang: st.lang, uiScale: st.uiScale, linkRuns: st.linkRuns, linkEdits: st.linkEdits,
      liveAutoStop: st.liveAutoStop, liveNewFiles: st.liveNewFiles, geoBase: st.geoBase, geoBorders: st.geoBorders, ...(st.geoPhoto ? {} : { geoPhoto: false }), ...(st.geoLandLines ? { geoLandLines: true } : {}),
      playMode: st.playMode, playSpeed: st.playSpeed, windowSec: st.windowSec, timelineOpen: st.timelineOpen,
      ...(st.findingMarksOn ? {} : { findingMarksOn: false }) },
    transforms: Object.fromEntries(st.runs.flatMap((r) => r.signals.filter((x) => x.transform).map((x) => [x.id, x.transform]))),
    journal: st.journal,                  // investigation step 6
    view: { ranges: st.ranges, cursor: st.cursor },   // zoom and cursors (optional: older sessions have none)
  };
}

/** Re-open the files of a saved state (keeping their ids), recreate derived
 *  signals from formulas, and drop references to anything that is missing. */
/** PF-1: may a reload's restore still replace the workspace? Only one nobody touched since the restore began: with
 *  big files it ends seconds after the window is usable, and it used to replace what was done meanwhile - the plots
 *  and the undo steps. (The window is veiled until then - shell/effects.ts; this is the rule for what still gets
 *  through: a key, a file sent from outside.) */
export function restoreStillFits(revAtStart: number, revNow: number): boolean {
  return revNow === revAtStart;
}

/** Returns false when a reload's restore (`resume`) was not applied: the workspace was changed while it was on its way. */
export async function applyState(state: any, opts: { announce?: boolean; resume?: boolean } = {}): Promise<boolean | void> {
  if (!state?.ws) return;
  const st = useApp.getState();
  const revAtStart = st.wsRev;
  st.set({ busy: st.busy + 1 });
  try {
    // T18 / UX-1: theme, language and text size are the user's (Settings, else the computer's) - a session (the
    // autosave, a colleague's) keeps them in ui.* but never sets them: taking them would also save them as the
    // user's choice, so the app stopped following the computer's light / dark after one restart
    if (typeof state.ui?.linkRuns === "boolean") useApp.setState({ linkRuns: state.ui.linkRuns });
    // Q87, optional: sessions saved before it have none, and operations stay unlinked
    useApp.setState({ linkEdits: state.ui?.linkEdits === true });
    useApp.setState({ journal: Array.isArray(state.journal) ? state.journal : [], caseOpen: null, caseFresh: null, caseDiff: {} });
    // ui.zoomMode (sessions before 2026-11-16) is read as nothing: a drag now zooms by its direction
    // the timeline (sessions saved before it have none of these: the defaults stay)
    if (["cursor", "draw", "window"].includes(state.ui?.playMode)) useApp.setState({ playMode: state.ui.playMode });
    if (typeof state.ui?.playSpeed === "number" && state.ui.playSpeed > 0 && state.ui.playSpeed <= 1000) useApp.setState({ playSpeed: state.ui.playSpeed });
    if (typeof state.ui?.windowSec === "number" && state.ui.windowSec > 0) useApp.setState({ windowSec: state.ui.windowSec });
    if (typeof state.ui?.timelineOpen === "boolean") useApp.setState({ timelineOpen: state.ui.timelineOpen });
    useApp.setState({ findingMarksOn: state.ui?.findingMarksOn !== false });
    if (state.ui && "liveAutoStop" in state.ui && (state.ui.liveAutoStop === null || typeof state.ui.liveAutoStop === "number") && !hasSetting("liveAutoStop")) useApp.setState({ liveAutoStop: state.ui.liveAutoStop });
    if (["ask", "auto", "ignore"].includes(state.ui?.liveNewFiles) && !hasSetting("liveNewFiles")) useApp.setState({ liveNewFiles: state.ui.liveNewFiles });
    // (a session from before the realistic ground, or with no choice in it, keeps the drawing it was made on)
    useApp.setState({ geoBase: knownBase(state.ui?.geoBase) ? state.ui.geoBase : "auto" });
    // (saved only when not the default: a session without them has the default, not what the last one had)
    useApp.setState({ geoLandLines: state.ui?.geoLandLines === true, geoPhoto: state.ui?.geoPhoto !== false });
    if (typeof state.ui?.geoBorders === "boolean") useApp.setState({ geoBorders: state.ui.geoBorders });
    const res = state.runs?.length ? await api.restore(state.runs) : { restored: [], missing: [] };
    const keep = new Set<string>(res.restored.map((r) => r.id));
    // 1.21: ArduPilot's "degheading" / "UNKNOWN" units left the names ("ATT.Yaw [degheading]" is
    // "ATT.Yaw [deg]"): a session saved before maps its references to the names the file has now
    state = legacyUnitNames(state, res.restored);
    // changes made on signals themselves (before derived signals, which may use them): the files' now, the made and
    // joined recordings' once they are made again (a step on a joined recording's signal was lost on opening)
    const stepsDone = new Set<string>();
    const restoreSteps = async () => {
      const specs = Object.fromEntries(Object.entries(state.transforms ?? {}).filter(([id]) => !stepsDone.has(id) && keep.has(id.split("/")[0])));
      Object.keys(specs).forEach((id) => stepsDone.add(id));
      if (Object.keys(specs).length) await api.setTransformSpecs(specs as never).catch(() => {});
    };
    await restoreSteps();
    // MSG2: the recordings made from messages (their streams' files are open now), before the derived signals
    if (state.ws.messageStreams?.some((m: MessageStream) => m.made?.length)) {
      for (const id of await remakeRecordings(state.ws.messageStreams)) keep.add(id);
    }
    // RG3: the recordings joined from several files (their files are open now), before the derived signals
    if (state.ws.recordingGroups?.length) {
      const r = await api.putGroups(state.ws.recordingGroups.map((g: RecordingGroup) => ({ id: g.id, name: g.name, members: g.members }))).catch(() => null);
      for (const g of r?.runs.filter((x) => x.format === "group") ?? []) keep.add(g.id);
    }
    await restoreSteps();
    let derivedFailed = 0;
    if (state.derived?.length) {
      // IV1: steps the server still holds on made signals of these names (the same work opened again) go first - a
      // step naming a made signal not made again yet would stop the recipes made from it; the saved ones follow below
      const held = new Set((await api.listRuns()).find((r) => r.format === "derived")?.signals.filter((x) => x.transform).map((x) => x.name) ?? []);
      const stale = (state.derived as { name?: string }[]).filter((x) => x.name && held.has(x.name)).map((x) => [`derived/${x.name}`, null]);
      if (stale.length) await api.setTransformSpecs(Object.fromEntries(stale)).catch(() => {});
      const d = await api.restoreDerived(state.derived);
      derivedFailed = d.failed.length;
      keep.add("derived");
      // IV1: steps on top of a made signal's recipe (in `transforms` under its derived/ id; sessions before have
      // none) - each restored one gets its own, or none
      const specs = Object.fromEntries(d.restored.map((n) => [`derived/${n}`, state.transforms?.[`derived/${n}`] ?? null]));
      if (Object.keys(specs).length) await api.setTransformSpecs(specs).catch(() => {});
    }
    const ws: Workspace = structuredClone(state.ws);   // the original stays intact for "Locate…"
    const lost: Plot[] = [];
    for (const tb of ws.tabs) for (const p of tb.plots) {
      const n = p.signals.length;
      p.signals = p.signals.filter((s) => keep.has(s.sig.split("/")[0]));
      if (p.signals.length !== n) lost.push(p);
      if (p.xSignal && !keep.has(p.xSignal.split("/")[0])) p.xSignal = null;
    }
    // MRp: a plot that lost a missing file's lines follows the colour rule for what is left (two recordings -> one:
    // coloured by signal again; a colour set by hand stays) - silently: nothing was changed by the user. Locate… opens
    // the saved state again, with its colours.
    const runsNow = await api.listRuns();
    for (const p of lost) colorLinesQuietly(p, runsNow, ws);
    if (!ws.tabs.length) return;
    if (opts.resume && !restoreStillFits(revAtStart, useApp.getState().wsRev)) {
      useApp.setState({ runs: runsNow });               // the user's work stays, with its undo steps
      return false;
    }
    useApp.setState({ ws, past: [], future: [], runs: runsNow, ranges: {}, yRanges: {}, selected: null,
      dataVersion: useApp.getState().dataVersion + 1 });
    const v = state.view;
    if (v?.ranges && typeof v.ranges === "object") useApp.setState({ ranges: v.ranges });
    useApp.setState({ cursor: { on: false, dual: false, t1: null, t2: null, ...(v?.cursor && typeof v.cursor === "object" ? v.cursor : {}) } });
    useApp.getState().markSaved();                          // W10: a session (or the autosave) just opened is not unsaved work
    // a reload's restore (shell/effects.ts) keeps the session file the work came from and whether it had changes
    if (opts.resume) {
      if (typeof state.sessionPath === "string" && state.sessionPath) useApp.setState({ sessionPath: state.sessionPath });
      if (state.unsaved === true) useApp.setState({ savedRev: -1 });
    }
    const L = useApp.getState().lang;
    if (opts.announce !== false && res.restored.length) useApp.getState().toast({ kind: "info", text: translate(L, opts.resume ? "restored" : "workOpened") });
    // lecturer 3.7: "1 file ... was", and no "last workspace" after a session or a template was opened
    if (res.missing.length) useApp.getState().toast({
      kind: "error",
      text: res.missing.length === 1 ? translate(L, "missingFileOne") : translate(L, "missingFiles", { n: res.missing.length }),
      // E-02: point to the files' new location; the saved layout is then applied again
      action: { label: translate(L, "locateFile"), run: async () => {
        const runs = (state.runs as any[]).map((r) => ({ ...r }));
        for (const m of res.missing as any[]) {
          const name = String(m.path || "").split(/[\\/]/).pop() || m.name;
          const p = await pickPath({ mode: "open", title: translate(L, "locateTitle", { name }), exts: DATA_EXTS });
          if (!p) continue;
          const r = runs.find((x) => x.id === m.id);
          if (r) r.path = p;
        }
        await applyState({ ...state, runs }, { announce: true });
      } },
    });
    if (derivedFailed) useApp.getState().toast({ kind: "error", text: translate(L, "derivedFailed", { n: derivedFailed }) });
    if (state.skippedDerived) useApp.getState().toast({ kind: "info", text: translate(L, "v2DerivedSkipped", { n: state.skippedDerived }) });
  } finally {
    useApp.setState({ busy: Math.max(0, useApp.getState().busy - 1) });
  }
}

/** 1.40: the work of the previous start (kept in memory when the app started empty), opened again. Files open now
 *  stay open; the tabs on screen are replaced (asked first when there are any). */
export async function openLastWork() {
  const st = useApp.getState();
  const lw = st.lastWork;
  if (!lw) return;
  if (st.runs.some((r) => r.format !== "derived")) {
    const { confirmAsk } = await import("./components/Overlays");
    if (!await confirmAsk(translate(st.lang, "lastWorkOpen"), translate(st.lang, "lastWorkReplace"), translate(st.lang, "lastWorkOpen"))) return;
  }
  useApp.setState({ lastWork: null, startOpen: false });
  try { await applyState(lw.state, { announce: true, resume: true }); }   // as the reload restore: the session name and the unsaved mark come back
  catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
}

export async function saveSession(): Promise<boolean> {
  const L = useApp.getState().lang;
  const path = await pickPath({ mode: "save", title: translate(L, "saveSession"), exts: [".svsession"], defaultName: "session.svsession" });
  if (!path) return false;
  try {
    const r = await api.saveSession(path, currentState());
    useApp.getState().markSaved();                        // W10: nothing unsaved now
    useApp.setState({ sessionPath: r.path });             // UR6: the top row names the work
    // US-1: the next step said once it is saved - a session opens THESE files; the same view on others is a template
    useApp.getState().toast({ kind: "info", text: translate(L, "sessionSaved", { path: r.path }),
      action: { label: translate(L, "tplMenuSave"), run: () => useApp.setState({ templatesOpen: true, templatesNew: "tab" }) } });
    return true;
  } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
  return false;
}

/** Opening a session replaces the work on screen (and Undo with it): with changes not in a session file (W10, the same
 *  `unsaved.ts` test the window's close uses) ask first. true = go on. */
export async function confirmReplaceWork(): Promise<boolean> {
  const st = useApp.getState();
  if (!st.askBeforeClose || !unsavedParts().ws) return true;
  const { confirmAsk } = await import("./components/Overlays");
  return confirmAsk(translate(st.lang, "openOverUnsavedTitle"), translate(st.lang, "openOverUnsaved"), translate(st.lang, "openOverUnsavedOk"), true);
}

/** RB-1: one notice when a file was made by a newer Signal Viewer - it opens, without what this version does not know. */
export function sayNewerFile(newer?: { version: number; reads: number } | null) {
  if (!newer) return;
  const st = useApp.getState();
  st.toast({ kind: "info", key: "newer-file", ms: 15000, text: translate(st.lang, "newerFile", { n: newer.version, m: newer.reads }) });
}

/** Open a session: the one at `given` (T54: a .svsession opened from outside), else one chosen in the dialog. */
export async function openSession(given?: string) {
  const L = useApp.getState().lang;
  const path = given ?? await pickPath({ mode: "open", title: translate(L, "openSession"), exts: [".svsession", ".json"] });
  if (!path || !(await confirmReplaceWork())) return;
  try {
    const r = await api.loadSession(path);
    await applyState(r.state, { announce: false });
    useApp.setState({ sessionPath: path });
    useApp.getState().toast({ kind: "info", text: translate(L, r.converted ? "sessionConverted" : "sessionOpened") });
    sayNewerFile(r.newer);
  } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
}


/** Start over: close every file, delete derived signals, one empty tab. Files on disk are untouched. */
export async function clearEverything() {
  const st = useApp.getState();
  const { confirmAsk } = await import("./components/Overlays");
  if (!(await confirmAsk(translate(st.lang, "clearEverything"), translate(st.lang, "clearEverythingAsk"), translate(st.lang, "clearEverything"), true))) return;
  for (const r of st.runs) {
    if (r.format === "derived") { for (const s of r.signals) await api.deleteDerived(s.name).catch(() => {}); }
    else await api.remove(r.id).catch(() => {});
  }
  const tabId = `t${Date.now().toString(36)}`;
  forgetAllRunState();
  useApp.setState({ runs: [] });                        // closed on the server: no panel asks for them again (404s)
  useApp.setState({
    ws: { tabs: [{ id: tabId, name: "", rows: 1, cols: 1, plots: [{ id: `p${Date.now().toString(36)}`, title: "", signals: [] }], active: 0, linkX: true }], activeTab: tabId },
    past: [], future: [], runs: await api.listRuns(), ranges: {}, yRanges: {}, zoomHistory: {}, selected: null, multi: [], preview: null,
    cursor: { on: false, dual: false, t1: null, t2: null }, playing: false, cvals: {}, yExtents: {},
    inspectorOpen: false,                               // UAT2: the empty start has nothing to inspect (as at launch)
    sessionPath: null,                                  // UAT: a new start - Ctrl+S no longer writes the empty work over the session
  });
  useApp.getState().toast({ kind: "info", text: translate(st.lang, "cleared") });
}


/** Same work, new runs: the current workspace, or a saved session, re-opened with new input files. */
export async function startRetarget(sessionPath?: string) {
  const st = useApp.getState();
  if (!sessionPath) {
    if (!st.runs.some((r) => r.format !== "derived")) return;
    useApp.setState({ retarget: { state: currentState(), title: "", fromCurrent: true } });
    return;
  }
  try {
    const r = await api.loadSession(sessionPath);
    useApp.setState({ retarget: { state: r.state, title: sessionPath.split(/[\\/]/).pop() || "", fromCurrent: false } });
  } catch (e) { st.toast({ kind: "error", text: String((e as Error).message) }); }
}

export async function pickSessionForRetarget() {
  const st = useApp.getState();
  const path = await pickPath({ mode: "open", title: translate(st.lang, "retargetPickSession"), exts: [".svsession", ".json"] });
  if (path) await startRetarget(path);
}

/* ------------------------------------------------------------------ recent files */

/** Reload the recent list from the server (after files were opened, or when a dialog opens). */
export async function refreshRecent() {
  try { useApp.setState({ recent: (await api.recent()).items }); } catch { /* keep what we have */ }
}

/** Recent data files that are not open now (newest first). Missing ones are kept, marked exists=false. */
export function recentToOpen(limit = 8) {
  const st = useApp.getState();
  const open = new Set(st.runs.map((r) => r.path.toLowerCase()));
  return st.recent.filter((x) => x.kind === "file" && !open.has(x.path.toLowerCase())).slice(0, limit);
}
