// UP3 / UP4: the page's side of updates - the question at first start, the check after it, the notice's buttons, the
// fetch through the jobs API, the apply after the unsaved-work prompt (Cancel there cancels the update)
import { beforeEach, describe, expect, test, vi } from "vitest";
import type { JobInfo, UpdateOffer, UpdatesState } from "./api";
import { useApp } from "./store";
import { reset } from "./test/fixtures";

const state = (over: Partial<UpdatesState> = {}): UpdatesState => ({
  kind: "windows-x64-installer", version: "1.57.0", settings: { mode: "folder", folder: "\\\\lab\\updates" }, asked: true,
  suggestedFolder: "\\\\lab\\updates", onlineAllowed: true, onlineReason: "", noUpdates: false, noUpdatesReason: "", offer: null,
  skipped: null, message: null, ...over,
});
const offer = (over: Partial<UpdateOffer> = {}): UpdateOffer => ({
  version: "1.58.0", source: "folder", file: "SignalViewer-Setup-1.58.0.exe", size: 100, required: false, notes: null,
  pipCommand: null, skipped: false, ...over,
});
const job = (over: Partial<JobInfo> = {}): JobInfo => ({
  id: "j1", kind: "update-fetch", label: "", state: "running", progress: 0, phase: "copy", error: null, result: null, elapsed: 0, ...over,
});

const m = vi.hoisted(() => ({
  updatesState: vi.fn(), updatesSettings: vi.fn(), updatesCheck: vi.fn(), updatesFetch: vi.fn(), updatesApply: vi.fn(),
  updatesSkip: vi.fn(), updatesDismissMessage: vi.fn(), job: vi.fn(), cancelJob: vi.fn(), diagnostics: vi.fn(),
  updatesRetry: vi.fn(), updatesPendingCancel: vi.fn(), updatesReveal: vi.fn(),
}));
vi.mock("./api", async (orig) => {
  const real = await orig<typeof import("./api")>();
  return { ...real, api: { ...real.api, ...m } };
});
const U = await import("./updates");
const { closeAnswered, closeAsk, closeCancelled } = await import("./unsaved");

const until = async (f: () => boolean, ms = 3000) => {
  const t0 = Date.now();
  while (!f()) { if (Date.now() - t0 > ms) throw new Error("timed out"); await new Promise((r) => setTimeout(r, 10)); }
};

beforeEach(() => {
  reset();
  for (const f of Object.values(m)) f.mockReset();
  m.cancelJob.mockResolvedValue({ cancelled: true });
  useApp.setState({ upgState: null, upgVersion: "", upgAsk: false, upgNotice: null, wsRev: 0, savedRev: 0, askBeforeClose: true, lang: "en" });
});

describe("the notice's buttons", () => {
  test("a version: Update now, Later, Skip", () => {
    expect(U.offerButtons(offer())).toEqual({ now: true, later: true, skip: true, pip: false, admin: false });
  });
  test("a required version: no Later, no Skip", () => {
    expect(U.offerButtons(offer({ required: true }))).toEqual({ now: true, later: false, skip: false, pip: false, admin: false });
  });
  test("pip: the command instead of Update now", () => {
    expect(U.offerButtons(offer({ pipCommand: "pip install -U signalviewer" }))).toEqual({ now: false, later: true, skip: true, pip: true, admin: false });
  });
  test("a folder this user cannot write: Update now stays, and the notice says what it will do (UPl)", () => {
    expect(U.offerButtons(offer({ needsAdmin: true, adminPath: "\\\\lab\\updates\\SignalViewer-Setup-1.58.0.exe" })))
      .toEqual({ now: true, later: true, skip: true, pip: false, admin: true });
  });
  test("which copies install by hand: one exe, an unknown build, a portable folder it cannot write (UPl)", () => {
    expect(U.isManual("windows-x64-onefile", offer())).toBe(true);
    expect(U.isManual("unknown", offer())).toBe(true);
    expect(U.isManual("windows-x64-portable", offer({ needsAdmin: true }))).toBe(true);
    expect(U.isManual("windows-x64-portable", offer())).toBe(false);
    expect(U.isManual("windows-x64-installer", offer({ needsAdmin: true }))).toBe(false);     // Windows' approval instead
    expect(U.manualKey("C:\\x\\SignalViewer-Setup-1.58.0.exe")).toBe("upgManual_setup");
    expect(U.manualKey("/x/SignalViewer-1.58.0-Windows-x64-portable.7z")).toBe("upgManual_extract");
  });
});

describe("the words of a check that found nothing", () => {
  test("a source answered: the latest version", () => expect(U.nothingNewKey({ folder: "ok", online: "off" }, "folder")).toBe("upgLatest"));
  test("checking is off", () => expect(U.nothingNewKey({ folder: "off", online: "off" }, "off")).toBe("upgCheckOff"));
  // the walk (WB): the server never says "ok" for nothing new - these are its words for "read, nothing newer"
  test("the folder or GitHub had nothing newer: the latest version", () => {
    expect(U.nothingNewKey({ folder: "no newer file", online: "not chosen" }, "folder")).toBe("upgLatest");
    expect(U.nothingNewKey({ folder: "no folder set", online: "no newer version" }, "folder+online")).toBe("upgLatest");
  });
  test("the folder was read but cannot offer what it holds: Settings says why", () => {
    for (const w of ["no package of this kind", "no complete newer file", "newer file does not match latest.json: x.exe",
      "newer file cannot be read: x.7z: BCJ2", "no signed latest.json for the newer file (x)", "latest.json signature is not valid"])
      expect(U.nothingNewKey({ folder: w, online: "not chosen" }, "folder")).toBe("upgFolderSays");
    expect(U.nothingNewKey({ folder: "folder not found", online: "not chosen" }, "folder")).toBe("upgNoSource");
  });
  test("no source answered", () => expect(U.nothingNewKey({ folder: "no folder set", online: "off" }, "folder")).toBe("upgNoSource"));
  test("why no check, by reason", () => {
    expect(U.noUpdatesKey("env")).toBe("upgNo_env");
    expect(U.noUpdatesKey("source")).toBe("upgNo_source");
    expect(U.noUpdatesKey("")).toBe("upgNo_unknown");
  });
  test("a folder problem, in words", () => {
    expect(U.folderProblemKey("missing")).toBe("upgFolder_missing");
    expect(U.folderProblemKey("incomplete")).toBe("upgFolder_incomplete");
    expect(U.folderProblemKey("empty")).toBe("upgFolder_empty");
    expect(U.folderProblemKey("unreachable")).toBe("upgFolder_unreachable");
    expect(U.folderProblemKey("unusable")).toBe("upgFolder_unusable");
    expect(U.folderProblemKey("mismatch")).toBe("upgFolder_mismatch");
    expect(U.folderProblemKey("unsigned")).toBe("upgFolder_unsigned");
    expect(U.folderProblemKey("badsig")).toBe("upgFolder_badsig");
  });
  test("every kind of installation has its words", () => {
    expect(U.kindKey("linux-x64-portable")).toBe("upgKind_linux");
    expect(U.kindKey("pip")).toBe("upgKind_pip");
    expect(U.kindKey("windows-x64-onefile")).toBe("upgKind_onefile");
  });
});

describe("at start", () => {
  test("never asked: the question, the version shown, no check yet", async () => {
    m.updatesState.mockResolvedValue(state({ asked: false }));
    await U.bootUpdates();
    expect(useApp.getState().upgAsk).toBe(true);
    expect(useApp.getState().upgVersion).toBe("1.57.0");
    expect(m.updatesCheck).not.toHaveBeenCalled();
  });
  test("no updates for this copy (source, SV_NO_UPDATES): no question, no check", async () => {
    m.updatesState.mockResolvedValue(state({ asked: false, noUpdates: true, noUpdatesReason: "source", kind: "source" }));
    await U.bootUpdates();
    await new Promise((r) => setTimeout(r, 900));
    expect(useApp.getState().upgAsk).toBe(false);
    expect(m.updatesCheck).not.toHaveBeenCalled();
  });
  test("answered before: the check runs after start and a newer version shows in the notice", async () => {
    m.updatesState.mockResolvedValue(state());
    m.updatesCheck.mockResolvedValue({ offer: offer(), why: { folder: "ok", online: "off" } });
    await U.bootUpdates();
    await until(() => !!useApp.getState().upgNotice);
    expect(m.updatesCheck).toHaveBeenCalledWith(false);
    expect(useApp.getState().upgNotice).toMatchObject({ step: "offer", offer: { version: "1.58.0" } });
  });
  test("the start's check answers at once while the background scan runs: asked again a few times, then its offer shows", async () => {
    vi.useFakeTimers();
    try {
      const pending = { offer: null, why: { folder: "pending", online: "pending" } };
      m.updatesState.mockResolvedValue(state());
      m.updatesCheck.mockResolvedValueOnce(pending).mockResolvedValueOnce(pending)
        .mockResolvedValue({ offer: offer(), why: { folder: "ok", online: "not chosen" } });
      await U.bootUpdates();
      await vi.advanceTimersByTimeAsync(1000);
      expect(m.updatesCheck).toHaveBeenCalledTimes(1);
      expect(useApp.getState().upgNotice).toBeNull();
      expect(useApp.getState().toasts).toEqual([]);                  // never a message at start for nothing found
      await vi.advanceTimersByTimeAsync(U.PENDING_MS[0] + U.PENDING_MS[1] + 100);
      expect(m.updatesCheck).toHaveBeenCalledTimes(3);
      expect(useApp.getState().upgNotice).toMatchObject({ step: "offer", offer: { version: "1.58.0" } });
      await vi.advanceTimersByTimeAsync(60_000);
      expect(m.updatesCheck).toHaveBeenCalledTimes(3);                // answered: never asked again
    } finally { vi.useRealTimers(); }
  });
  test("a scan that stays pending: a bounded number of re-asks, then nothing more", async () => {
    vi.useFakeTimers();
    try {
      m.updatesState.mockResolvedValue(state());
      m.updatesCheck.mockResolvedValue({ offer: null, why: { folder: "pending", online: "pending" } });
      await U.bootUpdates();
      await vi.advanceTimersByTimeAsync(5 * 60_000);
      expect(m.updatesCheck).toHaveBeenCalledTimes(1 + U.PENDING_MS.length);
      expect(useApp.getState().toasts).toEqual([]);
    } finally { vi.useRealTimers(); }
  });
  test("a kept answer (not pending): no re-ask", async () => {
    vi.useFakeTimers();
    try {
      m.updatesState.mockResolvedValue(state());
      m.updatesCheck.mockResolvedValue({ offer: null, why: { folder: "cached", online: "cached" } });
      await U.bootUpdates();
      await vi.advanceTimersByTimeAsync(60_000);
      expect(m.updatesCheck).toHaveBeenCalledTimes(1);
    } finally { vi.useRealTimers(); }
  });
  test("the question without a folder yet: the state is read again until the server's suggestion arrives", async () => {
    vi.useFakeTimers();
    try {
      m.updatesState.mockResolvedValueOnce(state({ asked: false, settings: { mode: "folder", folder: "" }, suggestedFolder: null }))
        .mockResolvedValueOnce(state({ asked: false, settings: { mode: "folder", folder: "" }, suggestedFolder: null }))
        .mockResolvedValue(state({ asked: false }));
      await U.bootUpdates();
      expect(useApp.getState().upgAsk).toBe(true);
      await vi.advanceTimersByTimeAsync(30_000);
      expect(m.updatesState).toHaveBeenCalledTimes(3);                // stops once it has the folder
      expect(useApp.getState().upgState?.settings.folder).toBe("\\\\lab\\updates");
    } finally { vi.useRealTimers(); }
  });
  test("checking off: no check", async () => {
    m.updatesState.mockResolvedValue(state({ settings: { mode: "off", folder: "" } }));
    await U.bootUpdates();
    await new Promise((r) => setTimeout(r, 900));
    expect(m.updatesCheck).not.toHaveBeenCalled();
  });
  test("the last update's message comes first; a newer version found meanwhile waits for it", async () => {
    m.updatesState.mockResolvedValue(state({ message: { ok: false, version: "1.58.0", from: "1.57.0", kind: "linux-x64-portable", message: "disk full", log: "/x/update.log", at: 1 } }));
    m.updatesCheck.mockResolvedValue({ offer: offer({ version: "1.59.0" }), why: { folder: "ok", online: "off" } });
    m.updatesDismissMessage.mockResolvedValue({ ok: true });
    await U.bootUpdates();
    await until(() => m.updatesCheck.mock.calls.length > 0);
    await new Promise((r) => setTimeout(r, 20));
    expect(useApp.getState().upgNotice?.step).toBe("message");
    await U.dismissMessage();
    expect(m.updatesDismissMessage).toHaveBeenCalled();
    expect(useApp.getState().upgNotice).toMatchObject({ step: "offer", offer: { version: "1.59.0" } });
  });
  test("just updated: the helper's message comes a few seconds after the start and is said at this start (UPp)", async () => {
    vi.useFakeTimers();
    try {
      const msg = { ok: true, version: "1.57.0", from: "1.56.0", kind: "linux-x64-portable" as const, message: "Updated.", log: null, at: 1 };
      m.updatesState.mockResolvedValueOnce(state({ updating: true, settings: { mode: "off", folder: "" } }))
        .mockResolvedValueOnce(state({ updating: true, settings: { mode: "off", folder: "" } }))
        .mockResolvedValue(state({ message: msg, settings: { mode: "off", folder: "" } }));
      await U.bootUpdates();
      expect(useApp.getState().upgNotice).toBeNull();
      await vi.advanceTimersByTimeAsync(U.MESSAGE_MS[0] + U.MESSAGE_MS[1] + 100);
      expect(useApp.getState().upgNotice).toMatchObject({ step: "message", message: { ok: true, version: "1.57.0" } });
      await vi.advanceTimersByTimeAsync(60_000);
      expect(m.updatesState).toHaveBeenCalledTimes(3);              // stops once the message came
    } finally { vi.useRealTimers(); }
  });
  test("a server without the updates routes: the version from the diagnostics, nothing else", async () => {
    m.updatesState.mockRejectedValue(new Error("Not Found"));
    m.diagnostics.mockResolvedValue({ text: "", logFile: "", version: "1.57.0" });
    await U.bootUpdates();
    expect(useApp.getState().upgVersion).toBe("1.57.0");
    expect(useApp.getState().upgAsk).toBe(false);
  });
});

describe("the question", () => {
  test("answered: saved with asked, closed, the first check runs", async () => {
    useApp.setState({ upgAsk: true });
    m.updatesSettings.mockResolvedValue(state({ settings: { mode: "folder+online", folder: "/u" } }));
    m.updatesCheck.mockResolvedValue({ offer: null, why: { folder: "ok", online: "ok" } });
    await U.answerQuestion("folder+online", "/u");
    expect(m.updatesSettings).toHaveBeenCalledWith({ mode: "folder+online", folder: "/u", asked: true });
    expect(useApp.getState().upgAsk).toBe(false);
    await until(() => m.updatesCheck.mock.calls.length > 0);
  });
  test("closed with nothing typed and nothing suggested yet: no folder saved (the suggestion counts later)", async () => {
    m.updatesSettings.mockResolvedValue(state({ settings: { mode: "folder", folder: "" } }));
    m.updatesCheck.mockResolvedValue({ offer: null, why: { folder: "no folder set", online: "not chosen" } });
    await U.answerQuestion("folder", undefined);
    expect(m.updatesSettings).toHaveBeenCalledWith({ mode: "folder", asked: true });
  });
  test("Do not check: saved, no check", async () => {
    m.updatesSettings.mockResolvedValue(state({ settings: { mode: "off", folder: "" } }));
    await U.answerQuestion("off", "");
    expect(m.updatesCheck).not.toHaveBeenCalled();
  });
});

describe("Check now (Help, Ctrl+K, Settings)", () => {
  test("nothing new: says so, with the version", async () => {
    m.updatesState.mockResolvedValue(state());
    m.updatesCheck.mockResolvedValue({ offer: null, why: { folder: "ok", online: "off" } });
    const r = await U.checkUpdates(true);
    expect(m.updatesCheck).toHaveBeenCalledWith(true);
    expect(r?.text).toContain("1.57.0");
    expect(useApp.getState().toasts.at(-1)?.text).toBe(r?.text);
  });
  test("this copy is not updated by the app: says why, no check", async () => {
    m.updatesState.mockResolvedValue(state({ noUpdates: true, noUpdatesReason: "env" }));
    const r = await U.checkUpdates(true);
    expect(m.updatesCheck).not.toHaveBeenCalled();
    expect(r?.text).toContain("SV_NO_UPDATES");
  });
});

describe("Update now", () => {
  test("fetch with progress, then apply (no unsaved work: no prompt)", async () => {
    const o = offer();
    useApp.setState({ upgNotice: { step: "offer", offer: o } });
    m.updatesFetch.mockResolvedValue(job());
    m.job.mockResolvedValueOnce(job({ progress: 0.5 })).mockResolvedValue(job({ state: "done", progress: 1, result: { version: "1.58.0", path: "/p", size: 100 } }));
    m.updatesApply.mockResolvedValue({ ok: true, closing: "none", dryRun: true });
    await U.updateNow(o);
    expect(m.updatesFetch).toHaveBeenCalledWith("1.58.0");
    expect(m.updatesApply).toHaveBeenCalledWith("1.58.0");
    expect(useApp.getState().upgNotice).toMatchObject({ step: "done", dryRun: true, closing: "none" });
  });
  test("a failed check of the file: the notice says it, nothing is applied", async () => {
    const o = offer();
    m.updatesFetch.mockResolvedValue(job());
    m.job.mockResolvedValue(job({ state: "error", error: "sha256 does not match" }));
    await U.updateNow(o);
    expect(m.updatesApply).not.toHaveBeenCalled();
    expect(useApp.getState().upgNotice).toMatchObject({ step: "error", error: "sha256 does not match" });
  });
  test("Cancel during the copy: the job is cancelled, the offer is back", async () => {
    const o = offer();
    m.updatesFetch.mockResolvedValue(job());
    m.job.mockResolvedValue(job());
    const p = U.updateNow(o);
    await until(() => { const n = useApp.getState().upgNotice; return n?.step === "fetch" && !!n.jobId; });
    U.cancelFetch();
    await p;
    expect(m.cancelJob).toHaveBeenCalledWith("j1");
    expect(useApp.getState().upgNotice?.step).toBe("offer");
    expect(m.updatesApply).not.toHaveBeenCalled();
  });
  test("pip: nothing is fetched", async () => {
    await U.updateNow(offer({ pipCommand: "pip install -U signalviewer" }));
    expect(m.updatesFetch).not.toHaveBeenCalled();
  });
  test("unsaved work: the prompt first - Cancel cancels the update", async () => {
    useApp.setState({ wsRev: 2, savedRev: 1 });
    const p = U.applyUpdate(offer());
    await until(() => closeAsk.open);                            // after the question whether a round runs (none does)
    closeCancelled();
    await p;
    expect(m.updatesApply).not.toHaveBeenCalled();
    expect(useApp.getState().upgNotice).toMatchObject({ step: "offer", note: expect.any(String) });
  });
  test("unsaved work: Don't save - the update goes on", async () => {
    useApp.setState({ wsRev: 2, savedRev: 1 });
    m.updatesApply.mockResolvedValue({ ok: true, closing: "server", dryRun: false });
    const p = U.applyUpdate(offer());
    await until(() => closeAsk.open);                            // after the question whether a round runs (none does)
    closeAnswered();
    await p;
    expect(closeAsk.open).toBe(false);
    expect(m.updatesApply).toHaveBeenCalledWith("1.58.0");
    expect(useApp.getState().upgNotice).toMatchObject({ step: "done", closing: "server" });
  });
  test("a manual install: no unsaved-work prompt (nothing closes), the fetched file in the notice (UPl)", async () => {
    useApp.setState({ wsRev: 2, savedRev: 1, upgState: state({ kind: "windows-x64-onefile" }) });
    const manual = { path: "/h/.signalviewer/updates/1.58.0/SignalViewer-Setup-1.58.0.exe", folder: "/h/.signalviewer/updates/1.58.0" };
    m.updatesApply.mockResolvedValue({ ok: true, closing: "none", dryRun: false, manual });
    await U.applyUpdate(offer());
    expect(closeAsk.open).toBe(false);
    expect(useApp.getState().upgNotice).toMatchObject({ step: "manual", manual });
  });
  test("Try again: the kept file becomes the offer and Update now runs with it (UPl)", async () => {
    useApp.setState({ upgNotice: { step: "message", message: { ok: false, version: "1.58.0", from: "1.57.0", kind: "windows-x64-portable",
      message: "x", log: null, at: 1, canRetry: true } } });
    m.updatesRetry.mockResolvedValue({ offer: offer() });
    m.updatesFetch.mockResolvedValue(job({ state: "done", progress: 1 }));
    m.updatesApply.mockResolvedValue({ ok: true, closing: "none", dryRun: true });
    m.updatesState.mockResolvedValue(state());
    await U.retryUpdate("1.58.0");
    expect(m.updatesRetry).toHaveBeenCalledWith("1.58.0");
    expect(m.updatesApply).toHaveBeenCalledWith("1.58.0");
    expect(useApp.getState().upgNotice).toMatchObject({ step: "done", dryRun: true });
  });
  test("a pending update's Cancel and Open folder go to the server (UPl)", async () => {
    m.updatesPendingCancel.mockResolvedValue(state({ pending: null }));
    await U.cancelPending();
    expect(useApp.getState().upgState?.pending).toBeNull();
    m.updatesReveal.mockResolvedValue({ folder: "/h" });
    await U.revealPath("/h/x.7z");
    expect(m.updatesReveal).toHaveBeenCalledWith("/h/x.7z");
  });
  test("apply refused (409): the reason in the notice", async () => {
    m.updatesApply.mockRejectedValue(new Error("The update is not fetched yet"));
    await U.applyUpdate(offer());
    expect(useApp.getState().upgNotice).toMatchObject({ step: "error", error: "The update is not fetched yet" });
  });
  test("Skip this version: saved, the notice goes", async () => {
    useApp.setState({ upgNotice: { step: "offer", offer: offer() } });
    m.updatesSkip.mockResolvedValue(state({ skipped: "1.58.0" }));
    await U.skipVersion("1.58.0");
    expect(m.updatesSkip).toHaveBeenCalledWith("1.58.0");
    expect(useApp.getState().upgNotice).toBeNull();
    expect(useApp.getState().upgState?.skipped).toBe("1.58.0");
  });
});
