/* N6-N8: the settings of the events found by themselves and the pairs' marks - no imports (the store's ui slice reads them). */
export interface AutoSettings {
  trkFrac: number; trkMin: number; trkDelay: number; inactive: boolean; shade: boolean;
  states: boolean; cmdStep: number; navErr: number; posvel: number; velimu: number; gyroatt: number;
}
export const AUTO_DEFAULTS: AutoSettings = { trkFrac: 10, trkMin: 0.5, trkDelay: 1, inactive: true, shade: true,
  states: true, cmdStep: 25, navErr: 10, posvel: 2, velimu: 2, gyroatt: 5 };
export const validAuto = (v: unknown): v is AutoSettings => !!v && typeof v === "object"
  && Object.entries(AUTO_DEFAULTS).every(([k, d]) => typeof (v as Record<string, unknown>)[k] === typeof d);

/** what shades a pair's plot: the command, its response, where it does not follow and where its loop is not in control */
export interface PairMarks { sp: string; ms: string; error: [number, number][]; inactive: [number, number][] }
