/**
 * Units from signal names (N-14): "Speed [km/h]", "Temp (°C)", "P_kPa" is left alone.
 * The bracket must contain a letter or a unit symbol, so "imu[1]" is not a unit.
 */
const UNIT = /\s*[[(]([^[\]()]*[A-Za-z%°µΩ‰/][^[\]()]*)[\])]\s*$/;

export function unitOf(name: string): string | null {
  const m = UNIT.exec(name);
  return m ? m[1].trim() : null;
}

const squareUnit = (name: string): string | null => (/\]\s*$/.test(name) ? unitOf(name) : null);

/** The name without the unit written after it: "ATT.Roll [deg]" -> "ATT.Roll" ("imu[1]" is left alone). */
export function withoutUnit(name: string): string {
  return UNIT.test(name) ? name.replace(UNIT, "") : name;
}

export function withUnit(text: string, unit: string | null): string {
  return unit ? `${text} ${unit}` : text;
}

/* ------------------------------------------------------------------ unit conversions
   Each one is a change of the values (y = scale·x + offset) and of the unit shown. They are made as
   an in-place edit of the signal (transforms.ts: composed with any change already there, undoable,
   saved in the session), so a log in radians is read in degrees without a formula. */
export interface UnitConversion { from: string; to: string; scale: number; offset?: number; group: ConvGroup }
export type ConvGroup = "angle" | "rate" | "speed" | "length" | "accel" | "temp" | "pressure" | "time" | "coord"
  | "massflow" | "volumeflow" | "mass" | "volume" | "force" | "torque" | "power" | "energy" | "voltage" | "current" | "frequency";

/** NC2-E: ONE table - every unit with what one of it is in its family's base unit (and where its zero stands there):
 *  any unit of a family is read in any other. The same numbers as backend/svcore/units.py (tests/test_units_one_table.py). */
const FAMILY: Record<ConvGroup, [unit: string, scale: number, zero?: number][]> = {
  angle: [["deg", 0.017453292519943295], ["rad", 1], ["mrad", 0.001], ["cdeg", 0.00017453292519943296]],
  rate: [["deg/s", 0.017453292519943295], ["rad/s", 1], ["rpm", 0.10471975511965977], ["rev/s", 6.283185307179586]],
  speed: [["m/s", 1], ["km/h", 0.2777777777777778], ["kn", 0.5144444444444445], ["mph", 0.44704], ["ft/s", 0.3048], ["ft/min", 0.00508], ["cm/s", 0.01]],
  length: [["m", 1], ["km", 1000], ["cm", 0.01], ["mm", 0.001], ["ft", 0.3048], ["in", 0.0254], ["NM", 1852], ["mi", 1609.344]],
  accel: [["m/s²", 1], ["g", 9.80665], ["ft/s²", 0.3048]],
  temp: [["°C", 1, 273.15], ["°F", 0.5555555555555556, 255.3722222222222], ["K", 1]],
  pressure: [["bar", 100000], ["kPa", 1000], ["Pa", 1], ["hPa", 100], ["MPa", 1000000], ["psi", 6894.757293168], ["mmHg", 133.322387415], ["inHg", 3386.389]],
  massflow: [["kg/h", 0.0002777777777777778], ["kg/s", 1], ["kg/min", 0.016666666666666666], ["g/s", 0.001], ["g/min", 1.6666666666666667e-5], ["t/h", 0.2777777777777778],
    ["lb/h", 0.00012599788055555556], ["lb/min", 0.007559872833333333], ["lb/s", 0.45359237]],
  volumeflow: [["L/min", 1.6666666666666667e-5], ["L/h", 2.7777777777777776e-7], ["L/s", 0.001], ["mL/min", 1.6666666666666667e-8], ["m³/h", 0.0002777777777777778], ["m³/s", 1],
    ["gal/min", 0.0000630901964], ["ft³/min", 0.0004719474432]],
  mass: [["kg", 1], ["lb", 0.45359237]],
  volume: [["L", 0.001], ["mL", 0.000001], ["m³", 1], ["gal", 0.003785411784]],
  force: [["N", 1], ["kN", 1000], ["lbf", 4.4482216152605]],
  torque: [["N·m", 1], ["kN·m", 1000], ["lbf·ft", 1.3558179483314], ["lbf·in", 0.1129848290276]],
  power: [["kW", 1000], ["W", 1], ["MW", 1000000], ["mW", 0.001], ["hp", 745.69987158227], ["PS", 735.49875]],
  energy: [["kJ", 1000], ["J", 1], ["MJ", 1000000], ["Wh", 3600], ["kWh", 3600000]],
  voltage: [["V", 1], ["mV", 0.001]],
  current: [["A", 1], ["mA", 0.001]],
  frequency: [["Hz", 1], ["kHz", 1000]],
  time: [["s", 1], ["ms", 0.001], ["µs", 0.000001], ["min", 60], ["h", 3600]],
  coord: [["deg·1e7", 1.7453292519943295e-9], ["deg", 0.017453292519943295]],
};
const GROUPS = Object.keys(FAMILY) as ConvGroup[];
/** from one unit to another of its family; exact where the numbers are (100, not 100.00000000000001) */
function between(group: ConvGroup, from: string, to: string): UnitConversion {
  const of = (u: string) => FAMILY[group].find((x) => x[0] === u)!;
  const [, a, za = 0] = of(from), [, b, zb = 0] = of(to), r = (v: number) => Number(v.toPrecision(14));
  const offset = r((za - zb) / b);
  return { group, from, to, scale: r(a / b), ...(offset ? { offset } : {}) };
}
const familyOf = (unit: string): ConvGroup | undefined => GROUPS.find((g) => FAMILY[g].some((x) => x[0] === unit));

/** The ways one unit is written in logs and file headers, as the table above writes it. */
const ALIAS: Record<string, string> = {
  radian: "rad", radians: "rad", degree: "deg", degrees: "deg", "°": "deg", centideg: "cdeg",
  "°/s": "deg/s", dps: "deg/s", "rev/min": "rpm", "r/min": "rpm", rps: "rev/s",
  mps: "m/s", kmh: "km/h", kph: "km/h", "km/hr": "km/h", kt: "kn", kts: "kn", knot: "kn", knots: "kn", fpm: "ft/min", fps: "ft/s",
  meter: "m", meters: "m", feet: "ft", inch: "in", nm: "NM", nmi: "NM", mile: "mi",
  "m/s/s": "m/s²", "m/s^2": "m/s²", "m/s2": "m/s²", mps2: "m/s²", "ft/s^2": "ft/s²", "ft/s2": "ft/s²",
  degc: "°C", c: "°C", celsius: "°C", degf: "°F", f: "°F", fahrenheit: "°F", k: "K",
  mbar: "hPa", psia: "psi", "lbf/in²": "psi", "lbf/in^2": "psi",
  "kg/hr": "kg/h", "lb/hr": "lb/h", "lbs/h": "lb/h", "lbs/hr": "lb/h", pph: "lb/h", lbs: "lb",
  lpm: "L/min", lph: "L/h", gpm: "gal/min", cfm: "ft³/min", "ft3/min": "ft³/min", "ft^3/min": "ft³/min", "m3/h": "m³/h", "m^3/h": "m³/h", "m3/s": "m³/s", "m^3/s": "m³/s",
  liter: "L", litre: "L", "m3": "m³", "m^3": "m³",
  Nm: "N·m", "N*m": "N·m", "N m": "N·m", "N.m": "N·m", "N-m": "N·m", kNm: "kN·m", "lbf-ft": "lbf·ft", "lb-ft": "lbf·ft", "ft-lb": "lbf·ft", "ft·lbf": "lbf·ft", "ft-lbf": "lbf·ft",
  "lbf-in": "lbf·in", "lb-in": "lbf·in", "in-lb": "lbf·in",
  us: "µs", sec: "s", hr: "h",
  deglatitude: "deg", deglongitude: "deg", degE7: "deg·1e7", "1e-7deg": "deg·1e7",
};
// (case tells mW from MW and Pa from pA: without it only where one unit of the table is meant)
const LOWER = new Map<string, string | null>();
for (const [u] of GROUPS.flatMap((g) => FAMILY[g])) { const k = u.toLowerCase(), was = LOWER.get(k); LOWER.set(k, was === undefined || was === u ? u : null); }

/** "deg" for "Yaw [degrees]", null when the unit is not one of the table's. */
export function canonUnit(u: string | null | undefined): string | null {
  if (!u) return null;
  const k = u.trim();
  return ALIAS[k] ?? (familyOf(k) ? k : null) ?? ALIAS[k.toLowerCase()] ?? LOWER.get(k.toLowerCase()) ?? null;
}

/** What a list of every conversion offers when the signal's unit is not known (a name often does not say - exactly the
 *  case of angles that turn out to be radians): the usual ones, not every pair. */
const USUAL: [ConvGroup, string, string][] = [
  ...([["rad", "deg"], ["deg", "rad"], ["cdeg", "deg"]].map(([a, b]) => ["angle", a, b])),
  ...([["rad/s", "rpm"], ["rpm", "rad/s"], ["rad/s", "deg/s"], ["deg/s", "rad/s"]].map(([a, b]) => ["rate", a, b])),
  ...([["m/s", "km/h"], ["km/h", "m/s"], ["m/s", "kn"], ["kn", "m/s"], ["km/h", "kn"], ["kn", "km/h"], ["m/s", "mph"], ["m/s", "ft/min"], ["ft/min", "m/s"], ["cm/s", "m/s"]].map(([a, b]) => ["speed", a, b])),
  ...([["m", "ft"], ["ft", "m"], ["m", "km"], ["km", "m"], ["m", "NM"], ["NM", "m"], ["cm", "m"], ["mm", "m"]].map(([a, b]) => ["length", a, b])),
  ...([["m/s²", "g"], ["g", "m/s²"]].map(([a, b]) => ["accel", a, b])),
  ...([["°C", "°F"], ["°F", "°C"], ["K", "°C"], ["°C", "K"]].map(([a, b]) => ["temp", a, b])),
  ...([["Pa", "hPa"], ["hPa", "Pa"], ["bar", "kPa"], ["kPa", "bar"], ["bar", "psi"], ["psi", "bar"], ["Pa", "psi"], ["psi", "Pa"], ["bar", "Pa"], ["psi", "kPa"], ["kPa", "psi"]].map(([a, b]) => ["pressure", a, b])),
  ...([["lb/h", "kg/h"], ["kg/h", "lb/h"], ["kg/s", "kg/h"], ["kg/h", "g/s"]].map(([a, b]) => ["massflow", a, b])),
  ...([["gal/min", "L/min"], ["L/min", "gal/min"], ["m³/h", "L/min"], ["L/min", "m³/h"]].map(([a, b]) => ["volumeflow", a, b])),
  ...([["lbf·ft", "N·m"], ["N·m", "lbf·ft"]].map(([a, b]) => ["torque", a, b])),
  ...([["hp", "kW"], ["kW", "hp"], ["W", "kW"]].map(([a, b]) => ["power", a, b])),
  ...([["ms", "s"], ["µs", "s"], ["s", "ms"]].map(([a, b]) => ["time", a, b])),
  ["coord", "deg·1e7", "deg"],
] as [ConvGroup, string, string][];

/** A full turn in an angle's unit (360, 2π), 0 for anything that is no angle. */
export const turnIn = (unit: string | null | undefined): number => { const c = canonUnit(unit); return c === "deg" ? 360 : c === "rad" ? 2 * Math.PI : 0; };

/** The conversions that start from `unit`: every other unit of its family; the usual ones of all when it is not known. */
export function conversionsFrom(unit: string | null | undefined): UnitConversion[] {
  const c = canonUnit(unit), g = c && familyOf(c);
  return g ? FAMILY[g].filter((x) => x[0] !== c).map((x) => between(g, c!, x[0])) : USUAL.map(([grp, a, b]) => between(grp, a, b));
}

/** NC2-E: a signal's name as it reads now: one shown in another unit than its name says does not keep the old one -
 *  "fuel_flow_lb_per_h" converted is "fuel_flow [kg/h]", "Speed [rad/s]" is "Speed [rpm]". The id and the file's name stay. */
export function nameShown(s: { name: string; stem?: string; unit?: string; transform?: { unit?: string } }): string {
  const now = s.transform?.unit, was = unitOf(s.name) ?? (s.stem ? s.unit : null);
  return !now || !was || canonUnit(now) === canonUnit(was) && (canonUnit(now) || now === was) ? s.name : `${s.stem ?? withoutUnit(s.name)} [${now}]`;
}

/** The unit a signal is shown in: the one a conversion set, else its user label's, else its name's, else the one the
 *  reader found in the name's ending (RL-H: "pitch_deg"). */
export function signalUnit(runs: { id: string; signals: { id: string; name: string; unit?: string; transform?: { unit?: string } }[] }[],
  sigId: string, label?: string | null): string | null {
  const rid = sigId.slice(0, sigId.indexOf("/"));
  const s = runs.find((r) => r.id === rid)?.signals.find((x) => x.id === sigId);
  // a made signal's name ends with a name in round brackets ("derivative(heading_deg)"): that is no unit
  if (rid === "derived") return s?.transform?.unit || (label ? squareUnit(label) : null) || squareUnit(s?.name ?? sigId) || s?.unit || null;
  return s?.transform?.unit || (label ? unitOf(label) : null) || unitOf(s?.name ?? sigId.slice(sigId.indexOf("/") + 1)) || s?.unit || null;
}

/** FI 12: the unit a plotted signal is drawn in - its plot's own scale / offset (a template's knots × 1.852) change it:
 *  a known conversion gives its unit (km/h), any other scale is written beside the unit ("kn ×2"). A label the user
 *  wrote with a unit in it is taken as it is. */
export function plotSignalUnit(runs: Parameters<typeof signalUnit>[0],
  s: { sig: string; label?: string | null; scale?: number; offset?: number }): string | null {
  const u = signalUnit(runs, s.sig, s.label);
  return s.label && unitOf(s.label) ? u : scaledUnit(u, s.scale ?? 1, s.offset ?? 0);
}

/** A plotted signal's name with the unit it is drawn in: "P [bar]" scaled to kPa is "P [kPa]" (the value axis says the same), and
 *  "P [bar]" again once the scale is taken off. */
export function nameDrawn(runs: Parameters<typeof signalUnit>[0], s: { sig: string; label?: string | null; scale?: number; offset?: number }, name: string): string {
  if (s.label) return name;
  const own = signalUnit(runs, s.sig), now = plotSignalUnit(runs, s);
  return own && now && now !== own && !now.includes("×") ? name.replace(`[${own}]`, `[${now}]`) : name;
}

export function scaledUnit(u: string | null, scale: number, offset: number): string | null {
  if (!u || (scale === 1 && !offset)) return u;
  const c = canonUnit(u);
  const hit = c && familyOf(c) ? conversionsFrom(c).find((x) => Math.abs(x.scale / scale - 1) < 1e-3
    && Math.abs((x.offset ?? 0) - offset) <= 1e-3 * Math.max(1, Math.abs(offset))) : undefined;
  if (hit) return hit.to;
  const k = (v: number) => String(+v.toPrecision(4));
  return `${u} ×${k(scale)}${offset ? ` ${offset > 0 ? "+" : "−"}${k(Math.abs(offset))}` : ""}`;
}
