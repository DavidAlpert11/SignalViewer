/* AG10: the page run headless by `signalviewer-cli render` - a saved session's report or tab page, made by the same
   code as the Report screen's and the tab's buttons (no second copy of how a plot or a report is put together).
   The page reads its job from the private server that started it (app/routes/render.py), opens the session,
   makes the file and says how it went. Nothing here runs in a window a person opened: only with ?render=1. */
import { api } from "./api";
import { applyState, runJob } from "./files";
import { useApp } from "./store";
import type { Lang } from "./i18n";

type Format = "html" | "pdf" | "docx" | "tex" | "texpdf" | "deck" | "pptx";
interface RenderJob { session: string; out: string; format: Format; deck?: "short" | "lecture"; tab?: string; lang?: Lang }

async function post(body: unknown) {
  await fetch("/api/render/done", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
}

/** The tab a name or a 1-based number points at (the tab on screen when the session was saved, with none). */
function pickTab(want: string | undefined): string | null {
  const tabs = useApp.getState().ws.tabs;
  if (!want) return useApp.getState().ws.activeTab;
  const n = Number(want);
  const t = Number.isInteger(n) && n >= 1 && n <= tabs.length ? tabs[n - 1]
    : tabs.find((x) => x.name === want) ?? tabs.find((x) => (x.name || "").toLowerCase() === want.toLowerCase());
  return t ? t.id : null;
}

export async function runRender(): Promise<void> {
  const errors: string[] = [];
  // what the app says went wrong on the way (a file not found, a signal it could not make) goes with the answer
  const un = useApp.subscribe((s, prev) => {
    if (s.toasts !== prev.toasts) for (const t of s.toasts) if (t.kind === "error" && !prev.toasts.includes(t)) errors.push(t.text);
  });
  try {
    const job = await (await fetch("/api/render/job")).json() as RenderJob;
    if (job.lang === "en" || job.lang === "he") useApp.setState({ lang: job.lang });     // a private server: not saved
    const { state } = await api.loadSession(job.session);
    await applyState(state, { announce: false });
    const st = useApp.getState();
    const wanted = (state?.runs ?? []).length;
    const open = st.runs.filter((r) => r.format !== "derived").length;
    if (job.tab !== undefined) {
      const id = pickTab(job.tab);
      if (!id) throw new Error(`No tab "${job.tab}" in the session - its tabs: ${st.ws.tabs.map((t, i) => `${i + 1}. ${t.name || "(no name)"}`).join(", ")}.`);
      useApp.setState({ ws: { ...st.ws, activeTab: id } });
      const { replayBody } = await import("./replay");
      const r = await runJob<{ path: string }>("report", replayBody(job.out), "render");
      await post({ ok: !!r, path: r?.path, files: { wanted, open }, problems: [], errors });
    } else {
      const { docBody } = await import("./reportDoc");
      const { body, prepared } = await docBody(job.format, job.out);
      const deck = job.format === "deck" || job.format === "pptx" ? { deck: job.deck ?? "short" } : {};
      const r = await runJob<{ path: string }>("report", { ...body, path: job.out, ...deck }, "render");
      await post({ ok: !!r, path: r?.path, files: { wanted, open }, problems: prepared.problems, errors });
    }
  } catch (e) {
    await post({ ok: false, error: String((e as Error).message || e), errors }).catch(() => undefined);
  } finally { un(); }
}
