/* RMT-1: the other computers that run a study's rounds (backend app/routes/sweeps_far.py, svcore/launch/remote.py). The list, and how the
   studies go there, come with the list of what runs (running.ts `computers`); this file asks what only the *Run on* control needs. */
import { call } from "./api";
import type { FarChecked, FarFolder, FarList, FarReq, FarStep, FarTaken } from "./api.gen";
import type { TFn, TKey } from "./i18n";
import { refreshRunning, type Job } from "./running";
import { notify, notifyError } from "./sweeps/notify";

export type { FarReq, FarStep };

/** A study that was started from here on another computer. */
export interface FarJob extends Job {
  on: string;
  /** for how long nothing was heard of it, by this computer's clock */ silent_s: number;
  /** the study's folder cannot be read from here now */ away: boolean;
  /** nothing was heard for long enough: *Take it back* */ can_take_back: boolean;
}
export interface FarView {
  name: string; ssh: string; command: string; folders: FarFolder[];
  /** its cores are known: something of ours runs there now */ known: boolean; cores: number | null; set: boolean; of: number | null; used: number | null;
  running: FarJob[]; ended: FarJob[];
}

export const FAR_STEPS = ["reached", "there", "folder", "program", "stays", "clock"] as const;
export const SILENT_SAID_S = 60;

export const checkFar = (d: FarReq) => call<FarChecked>("/api/sweeps/computers/check", d);
export async function addFar(d: FarReq): Promise<void> { await call<FarList>("/api/sweeps/computers", d); await refreshRunning(); }
export async function removeFar(name: string): Promise<void> { await call<FarList>("/api/sweeps/computers", { name }, "DELETE"); await refreshRunning(); }
export async function takeBack(j: FarJob, t: TFn): Promise<void> {
  try { await call<FarTaken>("/api/sweeps/computers/take-back", { study_path: j.study }); notify(t("rnwFarTaken")); } catch (e) { notifyError(e); }
  await refreshRunning();
}

const plain = (p: string) => p.replace(/\\/g, "/").replace(/\/+$/, "");
/** The folder of a computer's list that holds this file: the longest. */
export function folderFor(folders: FarFolder[], path: string): FarFolder | undefined {
  const same = /^[A-Za-z]:|^\/\//.test(plain(path)) ? (x: string) => x.toLowerCase() : (x: string) => x;             // (Windows' own)
  return [...folders].sort((a, b) => plain(b.here).length - plain(a.here).length).find((f) => same(`${plain(path)}/`).startsWith(same(`${plain(f.here)}/`)));
}

/** What a check found, in the page's language; a reason the page does not know is said as the server said it. */
export function stepWords(t: TFn, s: FarStep): string {
  const v = Object.fromEntries(Object.entries(s.values).map(([k, x]) => [k, k === "ssh" ? String(x) : `\u2068${String(x ?? "")}\u2069`]));            // (an address is to be copied: as it is)
  if (s.ok) return t(`farOk_${s.key}` as TKey, v);
  const key = `farNo_${s.code}` as TKey, said = t(key, v);
  return said === key ? s.text : said;
}
