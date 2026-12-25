/* P9: the light on the 3D view - the sun where it was when the recording has real dates, else an early-afternoon one. Never the
   sun of the computer's own clock: a model must not go dark because it is evening where the user sits. */

/** The sun's elevation over a place (degrees), to about half a degree - as backend/app/scene3d.py sun_position. */
export function sunElevation(ms: number, lat: number, lon: number): number {
  const r = Math.PI / 180, d = ms / 86400000 + 2440587.5 - 2451545;
  const g = (357.529 + 0.98560028 * d) * r, q = 280.459 + 0.98564736 * d;
  const l = (q + 1.915 * Math.sin(g) + 0.02 * Math.sin(2 * g)) * r, e = (23.439 - 0.00000036 * d) * r;
  const ra = Math.atan2(Math.cos(e) * Math.sin(l), Math.cos(l)), dec = Math.asin(Math.sin(e) * Math.sin(l));
  const h = ((18.697374558 + 24.06570982441908 * d) * 15 + lon) * r - ra;
  return Math.asin(Math.sin(lat * r) * Math.sin(dec) + Math.cos(lat * r) * Math.cos(dec) * Math.cos(h)) / r;
}

/** The moment whose sun lights the scene: the recording's own time `t` when it is a date (Unix seconds) and the sun was up
 *  (8 degrees, the least the report's scene is lit by), else 14:00 local solar time at an equinox - from the west, the side
 *  the ground is shaded from (light from the right turns hills into valleys to the eye). */
export function sunMoment(t: number, lat: number, lon: number): number {
  if (t > 1e9 && sunElevation(t * 1000, lat, lon) >= 8) return t * 1000;
  return Date.UTC(2026, 2, 20, 14, 0, 0) - (lon / 15) * 3600_000;
}

/** Is the sun in the east at that moment and place (the landscape is lit from the same side)? */
export const sunInEast = (ms: number, lon: number): boolean => (((ms / 3600_000 + lon / 15) % 24) + 24) % 24 < 12;
