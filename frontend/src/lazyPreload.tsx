import { lazy, useState, type ComponentType } from "react";

/* Panels and dialogs whose code loads on demand. React reveals a lazily loaded component only after
   a ~300 ms throttle, so the FIRST open of each felt slow although its code arrived in ~10 ms.
   preloadAll() fetches them in the background once the app is idle; from then on each one renders
   directly, without going through Suspense at all.
   PF-1: in two waves. The first idle moment took every chunk at once - Sweeps (300 kB), the report, Investigate and
   Messages among them, 1.5 MB parsed while the first file was being opened. Now the panels and dialogs of the screen
   the app starts on come first; the big screens somebody goes to (`later`) follow once those are in and the app is
   idle again - or at once when they are opened, as before. */
type Loader<P> = () => Promise<{ default: ComponentType<P> }>;
const loaders: { get: () => Promise<unknown>; later: boolean }[] = [];
export const LATER_MS = 6000;

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export function lazyPreload<P extends Record<string, any>>(load: Loader<P>, later = false): ComponentType<P> {
  let Loaded: ComponentType<P> | null = null;
  let pending: Promise<{ default: ComponentType<P> }> | null = null;
  const get = () => (pending ??= load().then((m) => { Loaded = m.default; return m; }));
  const Lazy = lazy(get);
  loaders.push({ get, later });
  // each mounted instance keeps the component it started with: switching from Lazy to Loaded while
  // open would remount it and lose what the user typed
  return function Preloadable(props: P) {
    const [C] = useState<ComponentType<P>>(() => Loaded ?? Lazy);
    return <C {...props} />;
  };
}

/** The two waves over any list (the test's too): `idle` runs a job when the app is idle, `wait` after a while. */
export function preloadWaves(list: { get: () => Promise<unknown>; later: boolean }[], idle: (run: () => void) => void,
  wait: (run: () => void, ms: number) => void): void {
  const fetch = (later: boolean) => Promise.all(list.filter((l) => l.later === later).map((l) => l.get().catch(() => { /* loads again when opened */ })));
  idle(() => { void fetch(false).then(() => wait(() => idle(() => { void fetch(true); }), LATER_MS)); });
}

/** Load every registered panel / dialog in the background (call once the app is up). */
export function preloadAll() {
  const w = window as unknown as { requestIdleCallback?: (cb: () => void, o?: { timeout: number }) => void };
  const idle = (run: () => void) => { if (w.requestIdleCallback) w.requestIdleCallback(run, { timeout: 3000 }); else setTimeout(run, 1500); };
  preloadWaves(loaders, idle, (run, ms) => { setTimeout(run, ms); });
}
