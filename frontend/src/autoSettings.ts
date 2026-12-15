/* N6-N8: the settings of the events found by themselves and the pairs' marks - no imports (the store's ui slice reads them). */
export interface AutoSettings {
  trkFrac: number; trkMin: number; trkDelay: number; inactive: boolean; shade: boolean;
  states: boolean; cmdStep: number; navErr: number; posvel: number; velimu: number; gyroatt: number;
  /** N16: the chain's bounds (svcore/chain.py DEFAULTS) - the 6-DOF's, a loop's overshoot, the path's */
  rollMax: number; alphaMax: number; nzMax: number; rateMax: number; overshoot: number; wpRadius: number; xtrack: number; miss: number;
  /** 1.50: every other threshold of the automatic checks (svcore/thresholds.py: the chain's, a sensor against the truth,
   *  a flight log's health, any file's own check) - the same names as the server's */
  pitchMax: number; alphaMin: number; betaMax: number; nzMin: number; speedMax: number; belowStart: number; boundMin: number;
  trkErr: number; satShare: number; r2: number; endHeight: number; fidelityTol: number; wpAltErr: number; orbitErr: number;
  navVelErr: number; navAttErr: number; navJump: number; innovShare: number; biasGyro: number; biasAcc: number; scaleErr: number; accErr: number; mixLeak: number; cohMin: number; gmMin: number; pmMin: number; resDb: number; repDb: number;
  biasAlt: number; biasHeading: number; biasSpeed: number; biasRange: number; biasPos: number; sensorLag: number; sensorGap: number;
  magDecl: number; modelSigns: boolean;
  vibWarn: number; vibErr: number; clipErr: number; satsWarn: number; satsErr: number; hdopMax: number; ekfWarn: number;
  vccLo: number; vccHi: number; vccErr: number; motorSpread: number; motorSat: number;
  anyOsc: number; anyTrkRms: number; anyTrkBias: number; anyOvershoot: number;
  /** REV B3: the kind of vehicle - its groups of thresholds (VEHICLES); absent (older settings): generic */
  vehicle?: VehicleKind;
}
export type VehicleKind = "generic" | "aeroplane" | "multirotor" | "missile" | "ground";
export const VEHICLE_KINDS: VehicleKind[] = ["generic", "aeroplane", "multirotor", "missile", "ground"];
export const AUTO_DEFAULTS: AutoSettings = { trkFrac: 10, trkMin: 0.5, trkDelay: 1, inactive: true, shade: true,
  states: true, cmdStep: 25, navErr: 10, posvel: 2, velimu: 2, gyroatt: 5,
  rollMax: 75, alphaMax: 20, nzMax: 6, rateMax: 300, overshoot: 30, wpRadius: 50, xtrack: 100, miss: 30,
  pitchMax: 60, alphaMin: -10, betaMax: 15, nzMin: -2, speedMax: 350, belowStart: 5, boundMin: 0.2,
  trkErr: 2, satShare: 2, r2: 0.95, endHeight: 10, fidelityTol: 30, wpAltErr: 10, orbitErr: 20,
  navVelErr: 1, navAttErr: 5, navJump: 5, innovShare: 2, biasGyro: 1, biasAcc: 0.5, scaleErr: 5, accErr: 20, mixLeak: 20, cohMin: 0.6, gmMin: 6, pmMin: 45, resDb: 6, repDb: 3,
  biasAlt: 5, biasHeading: 5, biasSpeed: 2, biasRange: 2, biasPos: 10, sensorLag: 0.5, sensorGap: 1,
  magDecl: 0, modelSigns: true,
  vibWarn: 30, vibErr: 60, clipErr: 100, satsWarn: 6, satsErr: 4, hdopMax: 2, ekfWarn: 0.5,
  vccLo: 4.75, vccHi: 5.4, vccErr: 4.5, motorSpread: 10, motorSat: 2,
  anyOsc: 60, anyTrkRms: 20, anyTrkBias: 5, anyOvershoot: 25, vehicle: "generic" };
/** the keys of the first version: settings saved with only these are still valid (the defaults fill the rest in -
 *  withAutoDefaults) */
const FIRST = new Set(["trkFrac", "trkMin", "trkDelay", "inactive", "shade", "states", "cmdStep", "navErr", "posvel", "velimu", "gyroatt"]);
export const validAuto = (v: unknown): v is AutoSettings => !!v && typeof v === "object"
  && Object.entries(AUTO_DEFAULTS).every(([k, d]) => typeof (v as Record<string, unknown>)[k] === typeof d
    || (!FIRST.has(k) && (v as Record<string, unknown>)[k] === undefined));
export const withAutoDefaults = (v: AutoSettings): AutoSettings => ({ ...AUTO_DEFAULTS, ...v });

/** REV B3: what each kind of vehicle sets (svcore/thresholds.py VEHICLES - a test keeps the two equal); generic: the
 *  defaults. Not judged: an angle of attack / sideslip of ±90°. */
export const VEHICLES: Record<VehicleKind, Partial<AutoSettings>> = {
  generic: {},
  aeroplane: { rollMax: 60, pitchMax: 30, alphaMin: -5, alphaMax: 15, betaMax: 10, nzMin: -1, nzMax: 3.8, rateMax: 120, modelSigns: true },
  multirotor: { rollMax: 45, pitchMax: 45, alphaMin: -90, alphaMax: 90, betaMax: 90, nzMin: -1, nzMax: 3, rateMax: 360, speedMax: 30, modelSigns: false },
  missile: { rollMax: 180, pitchMax: 90, alphaMin: -25, alphaMax: 25, betaMax: 25, nzMin: -30, nzMax: 30, rateMax: 720, speedMax: 1500, modelSigns: false },
  ground: { rollMax: 30, pitchMax: 30, alphaMin: -90, alphaMax: 90, betaMax: 90, nzMin: -1, nzMax: 2, rateMax: 120, speedMax: 70, belowStart: 100, modelSigns: false },
};
const PRESET_KEYS = [...new Set(Object.values(VEHICLES).flatMap((v) => Object.keys(v)))] as (keyof AutoSettings)[];
/** the settings with a kind of vehicle chosen: every key a kind sets takes this kind's value (else the default), the
 *  others stay as the user set them */
export function withVehicle(o: AutoSettings, v: VehicleKind): AutoSettings {
  const out: Record<string, unknown> = { ...o, vehicle: v };
  for (const k of PRESET_KEYS) out[k] = VEHICLES[v][k] ?? AUTO_DEFAULTS[k];
  return out as unknown as AutoSettings;
}

type NumKey = Exclude<{ [K in keyof AutoSettings]-?: AutoSettings[K] extends number ? K : never }[keyof AutoSettings], undefined>;
type AutoGroup = "pairs" | "nav" | "sixdof" | "sensors" | "path" | "act" | "health" | "any";
/** Settings ▸ Events found by themselves: each number's row - its unit, step and range, under its group's heading */
export const AUTO_ROWS: { k: NumKey; unit: string; step: number; min: number; max: number; grp: AutoGroup }[] = [
  { k: "trkFrac", unit: "%", step: 1, min: 0, max: 100, grp: "pairs" }, { k: "trkMin", unit: "s", step: 0.1, min: 0, max: 60, grp: "pairs" },
  { k: "trkDelay", unit: "s", step: 0.1, min: 0, max: 10, grp: "pairs" }, { k: "trkErr", unit: "s", step: 0.1, min: 0, max: 600, grp: "pairs" },
  { k: "cmdStep", unit: "%", step: 1, min: 0, max: 100, grp: "pairs" }, { k: "overshoot", unit: "%", step: 1, min: 0, max: 500, grp: "pairs" },
  { k: "navErr", unit: "m", step: 1, min: 0, max: 10000, grp: "nav" },
  { k: "navVelErr", unit: "m/s", step: 0.1, min: 0, max: 1000, grp: "nav" }, { k: "navAttErr", unit: "°", step: 0.5, min: 0, max: 180, grp: "nav" },
  { k: "navJump", unit: "m", step: 1, min: 0, max: 100000, grp: "nav" }, { k: "innovShare", unit: "%", step: 0.5, min: 0, max: 100, grp: "nav" }, { k: "posvel", unit: "m/s", step: 0.1, min: 0, max: 100, grp: "nav" },
  { k: "velimu", unit: "m/s²", step: 0.1, min: 0, max: 100, grp: "nav" }, { k: "gyroatt", unit: "deg/s", step: 0.5, min: 0, max: 360, grp: "nav" },
  { k: "rollMax", unit: "°", step: 1, min: 0, max: 180, grp: "sixdof" }, { k: "pitchMax", unit: "°", step: 1, min: 0, max: 90, grp: "sixdof" },
  { k: "alphaMax", unit: "°", step: 1, min: 0, max: 90, grp: "sixdof" }, { k: "alphaMin", unit: "°", step: 1, min: -90, max: 0, grp: "sixdof" },
  { k: "betaMax", unit: "°", step: 1, min: 0, max: 90, grp: "sixdof" }, { k: "nzMax", unit: "g", step: 0.5, min: 0, max: 50, grp: "sixdof" },
  { k: "nzMin", unit: "g", step: 0.5, min: -50, max: 0, grp: "sixdof" }, { k: "rateMax", unit: "°/s", step: 10, min: 0, max: 3600, grp: "sixdof" },
  { k: "speedMax", unit: "m/s", step: 10, min: 0, max: 10000, grp: "sixdof" }, { k: "belowStart", unit: "m", step: 1, min: 0, max: 10000, grp: "sixdof" },
  { k: "boundMin", unit: "s", step: 0.1, min: 0, max: 60, grp: "sixdof" }, { k: "endHeight", unit: "m", step: 1, min: 0, max: 10000, grp: "sixdof" },
  { k: "biasAlt", unit: "m", step: 0.5, min: 0, max: 10000, grp: "sensors" }, { k: "biasHeading", unit: "°", step: 0.5, min: 0, max: 180, grp: "sensors" },
  { k: "magDecl", unit: "°", step: 0.1, min: -180, max: 180, grp: "sensors" },
  { k: "biasSpeed", unit: "m/s", step: 0.5, min: 0, max: 1000, grp: "sensors" }, { k: "biasRange", unit: "m", step: 0.5, min: 0, max: 10000, grp: "sensors" },
  { k: "biasPos", unit: "m", step: 1, min: 0, max: 100000, grp: "sensors" }, { k: "sensorLag", unit: "s", step: 0.1, min: 0, max: 60, grp: "sensors" },
  { k: "sensorGap", unit: "s", step: 0.1, min: 0, max: 600, grp: "sensors" },
  { k: "biasGyro", unit: "", step: 0.1, min: 0, max: 1000, grp: "sensors" }, { k: "biasAcc", unit: "m/s²", step: 0.1, min: 0, max: 100, grp: "sensors" },
  { k: "scaleErr", unit: "%", step: 0.5, min: 0, max: 100, grp: "sensors" },
  { k: "wpRadius", unit: "m", step: 1, min: 0, max: 100000, grp: "path" }, { k: "xtrack", unit: "m", step: 1, min: 0, max: 100000, grp: "path" },
  { k: "miss", unit: "m", step: 0.5, min: 0, max: 100000, grp: "path" }, { k: "accErr", unit: "%", step: 1, min: 0, max: 500, grp: "path" },
  { k: "mixLeak", unit: "%", step: 1, min: 0, max: 100, grp: "act" },
  { k: "cohMin", unit: "", step: 0.05, min: 0, max: 1, grp: "act" }, { k: "gmMin", unit: "dB", step: 0.5, min: 0, max: 40, grp: "act" },
  { k: "pmMin", unit: "°", step: 1, min: 0, max: 90, grp: "act" }, { k: "resDb", unit: "dB", step: 0.5, min: 0, max: 40, grp: "act" },
  { k: "repDb", unit: "dB", step: 0.5, min: 0, max: 40, grp: "act" },
  { k: "wpAltErr", unit: "m", step: 1, min: 0, max: 100000, grp: "path" }, { k: "orbitErr", unit: "m", step: 1, min: 0, max: 100000, grp: "path" },
  { k: "satShare", unit: "%", step: 0.5, min: 0, max: 100, grp: "act" }, { k: "r2", unit: "", step: 0.01, min: 0, max: 1, grp: "act" },
  { k: "fidelityTol", unit: "%", step: 5, min: 1, max: 500, grp: "act" },
  { k: "vibWarn", unit: "m/s²", step: 1, min: 0, max: 1000, grp: "health" }, { k: "vibErr", unit: "m/s²", step: 1, min: 0, max: 1000, grp: "health" },
  { k: "clipErr", unit: "", step: 1, min: 0, max: 1000000, grp: "health" }, { k: "satsWarn", unit: "", step: 1, min: 0, max: 100, grp: "health" },
  { k: "satsErr", unit: "", step: 1, min: 0, max: 100, grp: "health" }, { k: "hdopMax", unit: "", step: 0.1, min: 0, max: 99, grp: "health" },
  { k: "ekfWarn", unit: "", step: 0.05, min: 0, max: 10, grp: "health" }, { k: "vccLo", unit: "V", step: 0.05, min: 0, max: 100, grp: "health" },
  { k: "vccHi", unit: "V", step: 0.05, min: 0, max: 100, grp: "health" }, { k: "vccErr", unit: "V", step: 0.05, min: 0, max: 100, grp: "health" },
  { k: "motorSpread", unit: "%", step: 1, min: 0, max: 100, grp: "health" }, { k: "motorSat", unit: "%", step: 0.5, min: 0, max: 100, grp: "health" },
  { k: "anyOsc", unit: "%", step: 1, min: 0, max: 100, grp: "any" }, { k: "anyTrkRms", unit: "%", step: 1, min: 0, max: 1000, grp: "any" },
  { k: "anyTrkBias", unit: "%", step: 1, min: 0, max: 1000, grp: "any" }, { k: "anyOvershoot", unit: "%", step: 1, min: 0, max: 1000, grp: "any" },
];
export const AUTO_GROUPS: AutoGroup[] = ["pairs", "nav", "sixdof", "sensors", "path", "act", "health", "any"];
/** the page's copy of the thresholds for a request (the server reads the saved Settings itself; this is the same,
 *  a moment sooner - it leaves out what is not a threshold of its own) */
export const chainOpts = (o: AutoSettings): Record<string, number> => Object.fromEntries(
  Object.entries(o).filter(([k, v]) => typeof v === "number" || k === "modelSigns").map(([k, v]) => [k, Number(v)]));

/** what shades a pair's plot: the command, its response, where it does not follow and where its loop is not in control */
export interface PairMarks { sp: string; ms: string; error: [number, number][]; inactive: [number, number][] }
