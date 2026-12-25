import { describe, expect, it } from "vitest";
import { apart, conventionLine } from "./conventions";
import { derivedLabel } from "./derivedLabel";
import { angleConversion, signalUnit, turnIn } from "./units";
import { opToStep } from "./transforms";
import { setAround } from "./vectorSets";
import { turnSeen, valueAt } from "./components/chartUtil";
import type { RunInfo, SignalInfo } from "./api";

const q = ["att_q1", "att_q2", "att_q3", "att_q4"];
const made = (group: string, rev: boolean, k = 2): SignalInfo => ({ id: `derived/${group}.yaw`, name: `${group}.yaw`, op: "vector", unit: "deg", sources: q.map((n) => `r/${n}`),
  params: { fn: "attconv", att: "quat", qlast: true, ...(rev ? { rev: true } : {}), out: "euler", out_order: "321", unit: "deg", axis: k, group } } as unknown as SignalInfo);
const runs = (...d: SignalInfo[]) => [{ id: "r", name: "s.csv", format: "csv", signals: q.map((n) => ({ id: `r/${n}`, name: n })) }, { id: "derived", name: "Derived", format: "derived", signals: d }] as unknown as RunInfo[];

describe("a conversion says its convention", () => {
  it("the sense, the scalar, the order and the unit", () => {
    expect(conventionLine(made("a", true), "en")).toBe("from quaternion, scalar last, reference → body · angles in the order 3-2-1, deg");
  });
  it("two results of one name made in two senses are told apart in the name; one alone is not lengthened", () => {
    const a = made("att_q_euler321", false), b = made("att_q_euler321_2", true);
    expect(derivedLabel(runs(a), a, "en")).toBe("att_q → Euler 3-2-1 · yaw");
    expect(derivedLabel(runs(a, b), a, "en")).toBe("att_q → Euler 3-2-1 · yaw (body → reference)");
    expect(derivedLabel(runs(a, b), b, "en")).toBe("att_q → Euler 3-2-1 · yaw (reference → body)");
    expect(apart("x, y", ["x, y"])).toBe("");
  });
  it("the height made from ECEF is the ellipsoid's, and an origin says its numbers", () => {
    expect(conventionLine({ op: "frame", params: { qty: "position", src: "ecef", dst: "lla" } } as never, "en")).toContain("above the WGS84 ellipsoid");
    expect(conventionLine({ op: "frame", params: { qty: "position", src: "enu", dst: "ned", ref: "signals" }, quality: { origin: [32.1, 34.9, 563.4] } } as never, "en")).toContain("32.100000, 34.900000, 563.4 m");
  });
  it("a made signal's unit is its unit, never the name inside its brackets", () => {
    const d = { ...made("a", false), name: "deriv({attconv_att_q.yaw})", id: "derived/deriv({attconv_att_q.yaw})", unit: "deg/s" } as SignalInfo;
    expect(signalUnit(runs(d), d.id)).toBe("deg/s");
    expect(signalUnit(runs({ ...d, unit: undefined } as SignalInfo), d.id)).toBeNull();
    expect(signalUnit([{ id: "r", signals: [{ id: "r/Temp (C)", name: "Temp (C)" }] }], "r/Temp (C)")).toBe("C");
  });
});

describe("one pick fills the set", () => {
  const all = [...q, "vel_n", "vel_e", "vel_d", "gyro_p_rad_s", "gyro_q_rad_s", "gyro_r_rad_s", "roll_deg", "pitch_deg", "heading_deg", "pos_east_m", "pos_north_m", "pos_up_m", "ecef_x_m", "ecef_y_m", "ecef_z_m"].map((n) => `r/${n}`);
  const names = (id: string, k: Parameters<typeof setAround>[2]) => setAround(`r/${id}`, all, k)?.ids.map((x) => x.slice(2));
  it("whichever of them was picked, in the order of the axes", () => {
    expect(names("att_q3", "quat")).toEqual(q);
    expect(names("vel_d", "vec")).toEqual(["vel_n", "vel_e", "vel_d"]);
    expect(names("gyro_q_rad_s", "vec")).toEqual(["gyro_p_rad_s", "gyro_q_rad_s", "gyro_r_rad_s"]);
    expect(names("heading_deg", "euler")).toEqual(["roll_deg", "pitch_deg", "heading_deg"]);
    expect(names("pos_up_m", "vec")).toEqual(["pos_east_m", "pos_north_m", "pos_up_m"]);
    expect(names("ecef_x_m", "vec")).toEqual(["ecef_x_m", "ecef_y_m", "ecef_z_m"]);
    expect(names("roll_deg", "quat")).toBeUndefined();
  });
});

describe("the hover reads one instant", () => {
  it("between a line's own samples, as the cursor; a state holds; nothing across a gap", () => {
    const xs = [0, 1, 2, 3, 4], slow = [10, undefined, undefined, undefined, 18];
    expect(valueAt(xs, slow, 1)).toBe(12);
    expect(valueAt(xs, slow, 3)).toBe(16);
    expect(valueAt(xs, slow, 3, true)).toBe(10);
    expect(valueAt(xs, [10, undefined, null, undefined, 18], 1)).toBeNull();
    expect(valueAt(xs, [undefined, undefined, 5], 1)).toBeNull();
    expect(valueAt([0, 1, 2], [178, undefined, -178], 1, false, 360)).toBe(-180);
    expect(valueAt([0, 1, 4], [179, undefined, -177], 1, false, 360)).toBe(-180);
    expect(valueAt([0, 3, 4], [179, undefined, -177], 1, false, 360)).toBe(-178);
    expect(valueAt([0, 1, 4], [358, undefined, 2], 1, false, 360)).toBe(359);
    expect(valueAt([0, 3, 4], [358, undefined, 2], 1, false, 360)).toBe(1);
    expect(valueAt([0, 3, 4], [-177, undefined, 179], 1, false, 360)).toBe(-180);
  });
});

describe("an angle that wraps, and its units, are one rule and one table", () => {
  it("only a line inside one turn that jumps by nearly a whole one goes the short way", () => {
    expect(turnSeen([170, undefined, 179, -179, null, -170], turnIn("degrees"))).toBe(360);
    expect(turnSeen([-100, 100, -100], 360)).toBe(0);                    // a servo
    expect(turnSeen([0, 700, 10], 360)).toBe(0);                         // a crank angle over two turns
    expect(turnIn("m")).toBe(0);
  });
  it("radians to degrees through the unit table: a rate into a rate", () => {
    expect(angleConversion("todeg", "rad/s").to).toBe("deg/s");
    expect(opToStep("torad", { unit: "dps" })).toEqual({ scale: angleConversion("torad").scale, unit: "rad/s" });
    expect(opToStep("todeg", {})!.unit).toBe("deg");
    expect(opToStep("todeg", {})!.scale).toBeCloseTo(180 / Math.PI, 10);
  });
});
