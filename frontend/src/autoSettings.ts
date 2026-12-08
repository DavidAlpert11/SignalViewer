/* N6-N8: the settings of the events found by themselves and the pairs' marks - no imports (the store's ui slice reads them). */
export interface AutoSettings {
  trkFrac: number; trkMin: number; trkDelay: number; inactive: boolean; shade: boolean;
  states: boolean; cmdStep: number; navErr: number; posvel: number; velimu: number; gyroatt: number;
  /** N16: the chain's bounds (svcore/chain.py DEFAULTS) - the 6-DOF's, a loop's overshoot, the path's */
  rollMax: number; alphaMax: number; nzMax: number; rateMax: number; overshoot: number; wpRadius: number; xtrack: number; miss: number;
}
export const AUTO_DEFAULTS: AutoSettings = { trkFrac: 10, trkMin: 0.5, trkDelay: 1, inactive: true, shade: true,
  states: true, cmdStep: 25, navErr: 10, posvel: 2, velimu: 2, gyroatt: 5,
  rollMax: 75, alphaMax: 20, nzMax: 6, rateMax: 300, overshoot: 30, wpRadius: 50, xtrack: 100, miss: 30 };
/** N16's keys came later: settings saved before them are still valid (the defaults fill them in - withAutoDefaults) */
const LATER = new Set(["rollMax", "alphaMax", "nzMax", "rateMax", "overshoot", "wpRadius", "xtrack", "miss"]);
export const validAuto = (v: unknown): v is AutoSettings => !!v && typeof v === "object"
  && Object.entries(AUTO_DEFAULTS).every(([k, d]) => typeof (v as Record<string, unknown>)[k] === typeof d
    || (LATER.has(k) && (v as Record<string, unknown>)[k] === undefined));
export const withAutoDefaults = (v: AutoSettings): AutoSettings => ({ ...AUTO_DEFAULTS, ...v });
/** N16: what /api/chain takes of them (its names: svcore/chain.py DEFAULTS) */
export const chainOpts = (o: AutoSettings): Record<string, number> => ({ trkFrac: o.trkFrac, trkMin: o.trkMin, trkDelay: o.trkDelay, navErr: o.navErr,
  rollMax: o.rollMax, alphaMax: o.alphaMax, nzMax: o.nzMax, rateMax: o.rateMax, overshoot: o.overshoot, wpRadius: o.wpRadius, xtrack: o.xtrack, miss: o.miss });

/** what shades a pair's plot: the command, its response, where it does not follow and where its loop is not in control */
export interface PairMarks { sp: string; ms: string; error: [number, number][]; inactive: [number, number][] }
