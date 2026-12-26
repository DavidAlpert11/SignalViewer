/* Work the server does in the background: started, followed in the jobs bar, cancelled. */
import { api, type JobInfo } from "./api";
import { useApp } from "./store/state";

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
