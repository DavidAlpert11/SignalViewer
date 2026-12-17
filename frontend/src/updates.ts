/* UP3 / UP4 (docs/dev/RUN_UP_MR.md SPEC UP, contracts_up_mr.md §1): the page's side of updates - the first-start
   question, the check after start, the notice (Update now / Later / Skip this version), the fetch with its progress (the
   jobs API), the apply after the unsaved-work prompt, and the message the last update left. The server does the work
   (backend app/updates.py); nothing here copies, downloads or runs anything without the user's *Update now*. */
import { useEffect } from "react";
import { api, type InstallKind, type UpdateManual, type UpdateMessage, type UpdateOffer, type UpdatesMode, type UpdatesState } from "./api";
import { translate, type TKey } from "./i18n";
import { useApp } from "./store";
import { askBeforeEnding } from "./unsaved";

/** Why online cannot be chosen here ("" = it can): SV_OFFLINE, or Settings ▸ Network's "Never use the network". */
export function useOnlineOff(s: UpdatesState | null): "" | TKey {
  const offlineOnly = useApp((x) => x.offlineOnly);
  const offlineForced = useApp((x) => x.offlineForced);
  if (offlineForced || s?.onlineReason === "offlineForced") return "upgOnlineOffForced";
  if (offlineOnly || s?.onlineReason === "offlineOnly" || (s && !s.onlineAllowed)) return "upgOnlineOffOnly";
  return "";
}

/** What the notice shows: a newer version and what is being done with it, or the message the last update left. */
export type UpgNotice =
  | { step: "offer"; offer: UpdateOffer; note?: string }
  | { step: "fetch"; offer: UpdateOffer; jobId: string | null; progress: number; phase: string }
  | { step: "apply"; offer: UpdateOffer }
  | { step: "done"; offer: UpdateOffer; closing: "window" | "server" | "none"; dryRun: boolean }
  /** UPl: a copy the app cannot replace itself - the fetched file, to install by hand */
  | { step: "manual"; offer: UpdateOffer; manual: UpdateManual }
  | { step: "error"; offer: UpdateOffer; error: string }
  | { step: "message"; message: UpdateMessage };

/** The notice's buttons for an offer: a required version has no Later and no Skip; pip has no download (its command).
 *  `admin` (needsAdmin, UPl): Update now stays - the notice says beforehand that Windows will ask for an administrator's
 *  approval (installed for all users), or that the file is fetched to install by hand (a portable folder it cannot write). */
export function offerButtons(o: UpdateOffer): { now: boolean; later: boolean; skip: boolean; pip: boolean; admin: boolean } {
  const pip = !!o.pipCommand;
  return { now: !pip, later: !o.required, skip: !o.required, pip, admin: !pip && !!o.needsAdmin };
}

/** UPl: Update now only fetches the file and names it (nothing closes, so no unsaved-work question): a copy the app
 *  cannot replace (one exe, a build it does not recognise), or a portable folder this user cannot write to. */
export function isManual(kind: InstallKind | undefined, o: UpdateOffer): boolean {
  if (kind === "windows-x64-onefile" || kind === "unknown") return true;
  return !!o.needsAdmin && !!kind && kind !== "windows-x64-installer" && kind !== "pip" && kind !== "source";
}

/** UPl: what to do with a fetched file by hand - run a Setup, extract a package. */
export function manualKey(path: string): TKey {
  return /\.exe$/i.test(path) ? "upgManual_setup" : "upgManual_extract";
}

/** The words of a manual check that found nothing: the latest version, checking off, or no source answered. */
/** why.folder's starts that Settings ▸ Updates shows as the folder's problem (updates.py _problem, besides
 *  missing / unreachable, which upgNoSource says) */
const FOLDER_SAYS = ["no package of this kind", "no complete newer file", "newer file cannot be read",
  "newer file does not match latest.json", "no signed latest.json", "latest.json signature is not valid"];
export function nothingNewKey(why: { folder: string; online: string }, mode: UpdatesMode): TKey {
  if (mode === "off" || why.folder === "off") return "upgCheckOff";
  // a source was read and had nothing newer (the server's words: scan_folder / check_online)
  if (["ok", "no newer file"].includes(why.folder) || ["ok", "no newer version"].includes(why.online)) return "upgLatest";
  // the folder was read but what is in it cannot be offered (empty, not the release, damaged...): Settings says what
  if (FOLDER_SAYS.some((w) => why.folder.startsWith(w))) return "upgFolderSays";
  return "upgNoSource";
}

/** Why this copy is never checked (state.noUpdatesReason), in words. */
export function noUpdatesKey(reason: UpdatesState["noUpdatesReason"]): TKey {
  return reason === "env" ? "upgNo_env" : reason === "source" ? "upgNo_source" : "upgNo_unknown";
}

/** The kind of installation, in words (Settings ▸ Updates). */
export function kindKey(kind: InstallKind): TKey {
  return ({ "windows-x64-installer": "upgKind_installer", "windows-x64-portable": "upgKind_winPortable", "linux-x64-portable": "upgKind_linux",
    "macos-arm64-portable": "upgKind_mac", "windows-x64-onefile": "upgKind_onefile", pip: "upgKind_pip", source: "upgKind_source",
    unknown: "upgKind_unknown" } as const)[kind] ?? "upgKind_unknown";
}

/** Why the updates folder gave nothing (state.folderProblem), in words - Settings only. */
export function folderProblemKey(p: string): TKey {
  return p === "missing" ? "upgFolder_missing" : p === "empty" ? "upgFolder_empty" : p === "unusable" ? "upgFolder_unusable"
    : p === "mismatch" ? "upgFolder_mismatch" : p === "incomplete" ? "upgFolder_incomplete" : p === "unsigned" ? "upgFolder_unsigned" : p === "badsig" ? "upgFolder_badsig"
    : "upgFolder_unreachable";
}

const tr = (k: TKey, p?: Record<string, string | number>) => translate(useApp.getState().lang, k, p);
const setNotice = (n: UpgNotice | null) => useApp.setState({ upgNotice: n });
const keep = (s: UpdatesState) => useApp.setState({ upgState: s, upgVersion: s.version });
/** an offer found while the last update's message is still up waits until that is dismissed */
let waiting: UpdateOffer | null = null;

/** Run when the browser is idle after the first render (the check never competes with opening the app). */
function whenIdle(f: () => void) {
  const w = window as Window & { requestIdleCallback?: (cb: () => void, o?: { timeout: number }) => number };
  if (w.requestIdleCallback) w.requestIdleCallback(f, { timeout: 3000 });
  else window.setTimeout(f, 800);
}

let booted = false;
/** App: once after the first render - the state (the version in the top row, the question, the last update's message),
 *  then the check in the background. */
export function useUpdatesAtStart(): void {
  useEffect(() => { bootUpdatesOnce(); }, []);
}
/** FINB: the same from App, which loads this module after the first render (not in the start-up bundle). */
export function bootUpdatesOnce(): void {
  if (booted) return;
  booted = true;
  void bootUpdates();
}

export async function bootUpdates(): Promise<void> {
  let s: UpdatesState;
  try { s = await api.updatesState(); } catch {
    // a server without the updates routes: the version from the diagnostics, nothing else
    try { useApp.setState({ upgVersion: (await api.diagnostics()).version }); } catch { /* no version known */ }
    return;
  }
  keep(s);
  if (s.message) setNotice({ step: "message", message: s.message });
  else if (s.updating) void messageLater();
  if (s.noUpdates) return;
  if (!s.asked) {
    useApp.setState({ upgAsk: true });
    if (!s.settings.folder) void prefillLater();
    return;
  }
  if (s.settings.mode !== "off") whenIdle(() => { void startCheck(); });
}

/** UPp: the helper that started this version writes its message a few seconds later - read the state again a few
 *  times so *updated to …* (or what failed) is said at this start, not only at the next. */
async function messageLater(): Promise<void> {
  for (const ms of MESSAGE_MS) {
    await sleep(ms);
    let s: UpdatesState;
    try { s = await api.updatesState(); } catch { return; }
    keep(s);
    if (s.message) {
      const n = useApp.getState().upgNotice;
      if (n && n.step === "offer") waiting = n.offer;            // the message first, the offer after it
      if (!n || n.step === "offer") setNotice({ step: "message", message: s.message });
      return;
    }
    if (!s.updating) return;
  }
}
export const MESSAGE_MS = [3000, 4000, 6000, 8000];

/** The server works out the suggested folder in the background (install.ini's Source may be a slow share; known within
 *  ~3 s): while the first-start question is up without a folder, the state is read again a few times until it has one.
 *  The question fills it in only when the user has not typed there (UpdatesAskDialog). */
async function prefillLater(): Promise<void> {
  for (const ms of PREFILL_MS) {
    await sleep(ms);
    if (!useApp.getState().upgAsk) return;
    let s: UpdatesState;
    try { s = await api.updatesState(); } catch { return; }
    keep(s);
    if (s.settings.folder || s.suggestedFolder) return;
  }
}
export const PREFILL_MS = [800, 1200, 2000, 3000];

/** The check at start (not manual). The backend answers it at once (a real scan at most once a day, in the background,
 *  no sooner than 5 s after the server started, then up to 3 s + the 2 s settle wait per source): while it answers
 *  "pending" it is asked again a few times, further apart each time, and never again once it has answered (a fixed
 *  number of cheap calls, no polling loop; the call never starts a second scan). */
async function startCheck(): Promise<void> {
  const gen = manualGen;
  let r = await checkUpdates(false);
  for (const ms of PENDING_MS) {
    if (!r?.pending) return;
    await sleep(ms);
    if (gen !== manualGen || useApp.getState().upgNotice) return;   // a manual check or a notice took over meanwhile
    r = await checkUpdates(false);
  }
}

/** the waits between the start's re-asks while the background scan is pending (together ~30 s, well past the scan's
 *  worst case of delay 5 s + suggested folder 3 s + folder 3 s + settle 2 s) */
export const PENDING_MS = [3000, 4000, 5000, 8000, 10000];
/** counts manual checks: one during the start's re-asks ends them (it has the newer answer) */
let manualGen = 0;

/** Show a newer version in the notice (after the last update's message, when one is up). */
export function showOffer(offer: UpdateOffer): void {
  const n = useApp.getState().upgNotice;
  if (n && n.step === "message") { waiting = offer; return; }
  if (n && n.step !== "offer" && n.offer.version === offer.version) return;    // already being fetched / applied
  setNotice({ step: "offer", offer });
}

/** `pending`: the automatic check has just started (or is running) a background scan - nothing known yet */
export interface CheckResult { offer: UpdateOffer | null; text: string; error?: boolean; pending?: boolean }

/** Look for a newer version. `manual` (Check now, Help, Ctrl+K): a skipped version is offered too, and the result is
 *  said also when there is nothing new - as a message when `say`, always in the returned text. */
export async function checkUpdates(manual: boolean, say = manual): Promise<CheckResult | null> {
  const toast = (text: string, error = false, settings = false) => {
    if (say) useApp.getState().toast({ kind: error ? "error" : "info", key: "upg-check", text, ms: 8000,
      ...(settings ? { action: { label: tr("upgOpenSettings"), run: openUpdatesSettings } } : {}) });
  };
  let s = useApp.getState().upgState;
  if (manual) {
    manualGen++;
    try { s = await api.updatesState(); keep(s); } catch (e) {
      const text = tr("upgCheckFailed", { err: (e as Error).message });
      toast(text, true);
      return { offer: null, text, error: true };
    }
  }
  if (!s) return null;
  if (s.noUpdates) {
    const text = tr(noUpdatesKey(s.noUpdatesReason));
    toast(text);
    return { offer: null, text };
  }
  let r: Awaited<ReturnType<typeof api.updatesCheck>>;
  try { r = await api.updatesCheck(manual); } catch (e) {
    const text = tr("upgCheckFailed", { err: (e as Error).message });
    if (manual) toast(text, true);
    return { offer: null, text, error: true };
  }
  if (r.offer) {
    showOffer(r.offer);
    return { offer: r.offer, text: tr("upgAvailable", { v: r.offer.version, cur: s.version }) };
  }
  if (!manual && r.why.folder === "pending") return { offer: null, text: "", pending: true };
  const key = nothingNewKey(r.why, s.settings.mode);
  const text = tr(key, { v: s.version });
  toast(text, false, key !== "upgLatest");
  return { offer: null, text };
}

/** UG: the page on managing versions and updates (docs/updates.md, in the app's language) in the docs dialog - from
 *  Help, Help ▸ About, Settings ▸ Updates and Ctrl+K. It takes the place of the dialog it was opened from. */
export function openUpdatesGuide(): void {
  useApp.setState({ guideOpen: true, guidePage: "updates", aboutOpen: false, settingsOpen: false });
}

/** Settings ▸ Updates (the version in the top row opens it). */
export function openUpdatesSettings(): void {
  useApp.setState({ settingsOpen: true, settingsSection: "updates" });
}

/** Save the choice (the first-start question, Settings ▸ Updates); `asked` is set with it. */
export async function saveUpdatesChoice(c: { mode?: UpdatesMode; folder?: string }): Promise<UpdatesState | null> {
  try {
    const s = await api.updatesSettings({ ...c, asked: true });
    keep(s);
    return s;
  } catch (e) {
    useApp.getState().toast({ kind: "error", text: tr("upgSaveFailed", { err: (e as Error).message }) });
    return null;
  }
}

/** The first-start question was answered or closed (closing = the default, *In a folder*): saved, not asked again,
 *  and the first check runs when a way to look was chosen. `folder` undefined (nothing typed, nothing suggested yet):
 *  none is saved, so the server's suggestion, once known, stays the folder. */
export async function answerQuestion(mode: UpdatesMode, folder?: string): Promise<void> {
  useApp.setState({ upgAsk: false });
  const s = await saveUpdatesChoice(folder === undefined ? { mode } : { mode, folder });
  if (s && !s.noUpdates && s.settings.mode !== "off") void startCheck();
}

/** *Later*: the notice goes; the next start asks again. */
export function updateLater(): void {
  setNotice(null);
}

/** *Skip this version*: not offered again at start (a manual check still shows it). */
export async function skipVersion(version: string): Promise<void> {
  setNotice(null);
  try { keep(await api.updatesSkip(version)); } catch (e) {
    useApp.getState().toast({ kind: "error", text: tr("upgSaveFailed", { err: (e as Error).message }) });
  }
}

/** The last update's message was read: the server forgets it; a newer version found meanwhile shows now. */
export async function dismissMessage(): Promise<void> {
  setNotice(null);
  try { await api.updatesDismissMessage(); } catch { /* shown again at the next start */ }
  const o = waiting;
  waiting = null;
  if (o) showOffer(o);
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
const current = (version: string) => {
  const n = useApp.getState().upgNotice;
  return n && n.step !== "message" && n.offer.version === version ? n : null;
};

/** *Update now*: copy (folder) or download (online) the file with its progress, then apply it - after the unsaved-work
 *  prompt. Any failure stays in the notice with what to do; the version running now keeps working. */
export async function updateNow(offer: UpdateOffer): Promise<void> {
  if (offer.pipCommand) return;                       // pip: the notice shows the command to run
  setNotice({ step: "fetch", offer, jobId: null, progress: 0, phase: "" });
  let j: Awaited<ReturnType<typeof api.updatesFetch>>;
  try { j = await api.updatesFetch(offer.version); } catch (e) {
    setNotice({ step: "error", offer, error: (e as Error).message });
    return;
  }
  let wait = 150;
  for (;;) {
    const n = current(offer.version);
    if (!n || n.step !== "fetch") return;               // cancelled, or the notice was closed
    setNotice({ ...n, jobId: j.id, progress: j.progress, phase: j.phase });
    if (j.state !== "running") break;
    await sleep(wait);
    wait = Math.min(400, wait * 1.5);
    try { j = await api.job(j.id); } catch { /* the server is busy: ask again */ }
  }
  if (j.state === "error") { setNotice({ step: "error", offer, error: j.error || tr("upgFetchFailedPlain") }); return; }
  if (j.state === "cancelled") { setNotice({ step: "offer", offer }); return; }
  await applyUpdate(offer);
}

/** Cancel the copy / download: the server stops and deletes the part fetched. */
export function cancelFetch(): void {
  const n = useApp.getState().upgNotice;
  if (!n || n.step !== "fetch") return;
  if (n.jobId) api.cancelJob(n.jobId).catch(() => {});
  setNotice({ step: "offer", offer: n.offer });
}

/** Apply a fetched update: the unsaved-work prompt first (Cancel there cancels the update), then the server starts the
 *  update and closes the app; it starts again by itself in the new version. */
export async function applyUpdate(offer: UpdateOffer): Promise<void> {
  setNotice({ step: "apply", offer });
  if (!isManual(useApp.getState().upgState?.kind, offer) && !(await askBeforeEnding())) {
    setNotice({ step: "offer", offer, note: tr("upgCancelled") });
    return;
  }
  try {
    const r = await api.updatesApply(offer.version);
    if (r.manual) setNotice({ step: "manual", offer, manual: r.manual });
    else setNotice({ step: "done", offer, closing: r.closing, dryRun: r.dryRun });
  } catch (e) {
    setNotice({ step: "error", offer, error: (e as Error).message });
  }
}

/** UPl: *Try again* - a failed update's (or a pending update's) kept file becomes the offer, and Update now runs with it
 *  (the server finds the file complete and does not copy it again). */
export async function retryUpdate(version: string): Promise<void> {
  let o: UpdateOffer;
  try { o = (await api.updatesRetry(version)).offer; } catch (e) {
    useApp.getState().toast({ kind: "error", text: tr("upgCheckFailed", { err: (e as Error).message }) });
    return;
  }
  waiting = null;
  await updateNow(o);
  try { keep(await api.updatesState()); } catch { /* the notice says how it went */ }
}

/** UPl: Settings ▸ Updates ▸ Cancel the update - the update that waits for its folder is dropped with its files. */
export async function cancelPending(): Promise<void> {
  try { keep(await api.updatesPendingCancel()); } catch (e) {
    useApp.getState().toast({ kind: "error", text: tr("upgSaveFailed", { err: (e as Error).message }) });
  }
}

/** UPl: *Open folder* beside a path the notice gives (the server opens only the update's own folders). */
export async function revealPath(path: string): Promise<void> {
  try { await api.updatesReveal(path); } catch (e) {
    useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
  }
}
