/* MT4: the recording Help ▸ Name your signals builds - its parts and its header, with no screen (found.test.ts). */
/** MT4: the finds a recording can be made with (svcore/example_data/make_automations_example.py PARTS) and its default
 *  (the example recording). "envelope" makes three runs of it. */
export type NamingPart = "pairs" | "objects" | "truthnav" | "angles" | "states" | "copies" | "effort" | "bytes" | "envelope";
/** lat / lon / alt; posx / posy / posz from an origin (NED); posx / posy / posz from the Earth's centre (ECEF, N1) */
export type NamingPosition = "lla" | "xyz" | "ecef";
export const DEFAULT_PARTS: NamingPart[] = ["states", "objects", "truthnav", "pairs", "copies", "effort"];
/** The header of such a recording - the same columns, in the same order, as Python's columns() (test_naming_recording,
 *  found.test.ts). position: lat / lon / alt, or posx / posy / posz in metres (NED) with an origin group. */
export function namingHeader(parts: NamingPart[], position: NamingPosition = "lla"): string {
  const p = new Set(parts);
  if (p.has("truthnav")) p.add("objects");
  const cols = ["time"];
  if (p.has("states")) cols.push("mode");
  const obj = (x: string) => [...(position === "lla" ? ["lat", "lon", "alt"] : ["posx", "posy", "posz"]), "att.roll", "att.pitch", "att.yaw",
    ...(p.has("truthnav") ? ["vel.n", "vel.e", "vel.d"] : [])].map((f) => `${x}.${f}`);
  if (p.has("objects")) {
    cols.push(...obj("6dof"));
    if (p.has("truthnav")) cols.push(...obj("ins"));
    if (position === "xyz") cols.push("origin.lat", "origin.lon", "origin.alt");
  }
  if (p.has("pairs")) cols.push("ctrl.roll_cmd", "ctrl.roll", "ctrl.alt_cmd", "ctrl.alt", "ctrl.speed_cmd", "ctrl.speed");
  if (p.has("copies")) cols.push("imu[0].ax", "imu[0].ay", "imu[0].az", "imu[1].ax", "imu[1].ay", "imu[1].az");
  if (p.has("effort")) cols.push("act.servo_elevator", "act.throttle");
  if (p.has("angles")) cols.push("ahrs.qw", "ahrs.qx", "ahrs.qy", "ahrs.qz");      // N3: a quaternion, no angles
  if (p.has("bytes")) for (let i = 0; i < 8; i++) cols.push(`byte_${i}`);
  return cols.join(",");
}
/** The example recording's header (svcore/example_data/make_automations_example.py) - every find at once. */
export const NAMING_HEADER = namingHeader(DEFAULT_PARTS);
