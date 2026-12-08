/* MT4: the recording Help ▸ Name your signals builds - its parts and its header, with no screen (found.test.ts). */
import CHAIN from "../../backend/svcore/chain_names.json";

/** N16: the chain's words (layers, loop kinds, sensors, mixer axes, the speed weight) - one file for the app and the server */
export const CHAIN_WORDS = CHAIN;
/** MT4: the finds a recording can be made with (svcore/example_data/make_automations_example.py PARTS) and its default
 *  (the example recording). "envelope" makes three runs of it. */
export type NamingPart = "guidance" | "aim" | "pairs" | "objects" | "truthnav" | "imu" | "angles" | "states" | "copies" | "effort" | "bytes" | "envelope"
  | "sixdof" | "sensors" | "loops" | "rates" | "servos" | "mixer";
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
  if (p.has("guidance")) cols.push("gdn.wp", "gdn.dist_wp", "gdn.course_cmd", "gdn.course");     // N9
  const obj = (x: string) => [...(position === "lla" ? ["lat", "lon", "alt"] : ["posx", "posy", "posz"]), "att.roll", "att.pitch", "att.yaw",
    ...(p.has("truthnav") ? ["vel.n", "vel.e", "vel.d"] : [])].map((f) => `${x}.${f}`);
  if (p.has("aim")) cols.push("wp.lat", "wp.lon", "target.lat", "target.lon", "target.alt");   // N10
  if (p.has("objects")) {
    cols.push(...obj("6dof"));
    if (p.has("truthnav")) cols.push(...obj("ins"));
    if (position === "xyz") cols.push("origin.lat", "origin.lon", "origin.alt");
  }
  if (p.has("pairs")) cols.push("ctrl.roll_cmd", "ctrl.roll", "ctrl.alt_cmd", "ctrl.alt", "ctrl.speed_cmd", "ctrl.speed");
  if (p.has("imu")) cols.push("imu.acc_x", "imu.acc_y", "imu.acc_z", "imu.gyro_x", "imu.gyro_y", "imu.gyro_z");   // N7
  if (p.has("copies")) cols.push("imu[0].ax", "imu[0].ay", "imu[0].az", "imu[1].ax", "imu[1].ay", "imu[1].az");
  if (p.has("effort")) cols.push("act.servo_elevator", "act.throttle");
  if (p.has("angles")) cols.push("ahrs.qw", "ahrs.qx", "ahrs.qy", "ahrs.qz");      // N3: a quaternion, no angles
  if (p.has("bytes")) for (let i = 0; i < 8; i++) cols.push(`byte_${i}`);
  // N16: the chain end to end - the 6-DOF's own extras, sensors, guidance loops, attitude / rate loops, servos, a mixer
  if (p.has("sixdof")) cols.push("6dof.alpha", "6dof.beta", "6dof.nz", "6dof.p", "6dof.q", "6dof.r", "6dof.mass",
    "6dof.thrust", "6dof.Ixx", "6dof.Iyy", "6dof.Izz", "6dof.cg_x");          // N16b: the mass properties too
  if (p.has("sensors")) cols.push("gps.lat", "gps.lon", "gps.alt", "baro.alt", "mag.heading", "airspeed.ias");
  if (p.has("loops")) cols.push("gdn.acc_y_cmd", "gdn.acc_y", "gdn.alt_cmd", "gdn.alt", "gdn.speed_cmd", "gdn.speed", "gdn.spd_weight");
  if (p.has("rates")) cols.push("ctrl.roll_cmd", "ctrl.roll", "ctrl.pitch_cmd", "ctrl.pitch", "ctrl.p_cmd", "ctrl.p", "ctrl.q_cmd", "ctrl.q");
  if (p.has("servos")) for (const x of SURFACES) cols.push(`act.${x}_cmd`, `act.${x}`);
  if (p.has("mixer")) cols.push("mix.roll", "mix.pitch", "mix.yaw", "mix.thrust", ...SURFACES.map((x) => `act.${x}_cmd`), "act.motor");
  return [...new Set(cols)].join(",");            // a column two parts share is written once
}
/** N16: the example's control surfaces - two ailerons and a V-tail (make_automations_example.py SURFACES) */
const SURFACES = ["aileron_l", "aileron_r", "vtail_l", "vtail_r"];
/** The example recording's header (svcore/example_data/make_automations_example.py) - every find at once. */
export const NAMING_HEADER = namingHeader(DEFAULT_PARTS);
/** N9 / N16: a recording from end to end - the 6-DOF and its extras, sensors, navigation with its truth and IMU, guidance
 *  loops with waypoints and a target, attitude and rate loops, servos, a mixer, the modes */
export const END_TO_END: NamingPart[] = ["states", "guidance", "aim", "objects", "truthnav", "sixdof", "sensors", "imu", "loops", "rates", "servos", "mixer"];
/** N9 / N16: the whole-segment words of a guidance group (gdn.course_cmd, guidance.wp, mission.target, tecs.h) - the
 *  chain's word list (backend/svcore/chain_names.json), shared with the server so the two cannot drift */
export const GUIDANCE_WORDS: string[] = CHAIN.layers.guidance;
