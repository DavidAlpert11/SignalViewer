import { describe, expect, it } from "vitest";
import { defKey, findSets, guessScalarLast, splitName } from "./vectorSets";

const ids = (run: string, names: string[]) => names.map((n) => `${run}/${n}`);

describe("ANC: vectors and attitudes from the names", () => {
  it("splits a name into its shared part and the component", () => {
    expect(splitName("a/IMU.AccX [m/s/s]")[0]).toEqual({ stem: "IMU.Acc", token: "x" });
    expect(splitName("a/q[2]")[0]).toEqual({ stem: "q", token: "2" });
    expect(splitName("a/C_bn_23")[0]).toEqual({ stem: "C_bn", token: "23" });
    expect(splitName("a/ATT.Roll")[0]).toEqual({ stem: "ATT", token: "roll" });
  });
  it("one triple, two triples, in the order selected and the components' order", () => {
    const acc = ids("a", ["IMU.AccZ", "IMU.AccX", "IMU.AccY"]);
    expect(findSets(acc)).toEqual([{ kind: "vec", ids: ids("a", ["IMU.AccX", "IMU.AccY", "IMU.AccZ"]), stem: "IMU.Acc" }]);
    const two = findSets([...ids("a", ["GyrX", "GyrY", "GyrZ"]), ...acc]);
    expect(two?.map((s) => s.stem)).toEqual(["Gyr", "IMU.Acc"]);
    expect(findSets(ids("a", ["ATT.Roll", "ATT.Pitch", "ATT.Yaw"]))?.[0].kind).toBe("euler");
    expect(findSets(ids("a", ["vn", "ve", "vd"]))?.[0].ids).toEqual(ids("a", ["vn", "ve", "vd"]));
    // the same names in two recordings: two triples
    expect(findSets([...ids("a", ["VelX", "VelY", "VelZ"]), ...ids("b", ["VelX", "VelY", "VelZ"])])?.length).toBe(2);
    expect(findSets(ids("a", ["Speed", "Alt", "Roll"]))).toBeNull();
    expect(findSets(ids("a", ["AccX", "AccY"]))).toBeNull();
  });
  it("four as a quaternion: scalar first or last from the names, unsure when they do not say", () => {
    const q = findSets(ids("a", ["AHR2.Q1", "AHR2.Q2", "AHR2.Q3", "AHR2.Q4"]))![0];
    expect(q).toMatchObject({ kind: "quat", unsure: true });
    expect(q.qlast).toBeFalsy();
    expect(findSets(ids("a", ["XKQ.Q0", "XKQ.Q1", "XKQ.Q2", "XKQ.Q3"]))![0]).toMatchObject({ kind: "quat", stem: "XKQ.Q" });
    expect(findSets(ids("a", ["XKQ.Q0", "XKQ.Q1", "XKQ.Q2", "XKQ.Q3"]))![0].unsure).toBeFalsy();
    const w = findSets(ids("a", ["att.qx", "att.qz", "att.qw", "att.qy"]))![0];
    expect(w.ids).toEqual(ids("a", ["att.qw", "att.qx", "att.qy", "att.qz"]));
    expect(w.unsure).toBeFalsy();
    expect(findSets(ids("a", ["quat[0]", "quat[1]", "quat[2]", "quat[3]"]))![0].unsure).toBe(true);
  });
  it("nine as a rotation matrix: R11..R33 row by row, dcm[0..8] unsure", () => {
    const names = ["11", "12", "13", "21", "22", "23", "31", "32", "33"].map((x) => `C_bn_${x}`);
    const d = findSets(ids("a", [...names].reverse()))![0];
    expect(d).toMatchObject({ kind: "dcm", stem: "C_bn" });
    expect(d.ids).toEqual(ids("a", names));
    expect(findSets(ids("a", Array.from({ length: 9 }, (_, i) => `dcm[${i}]`)))![0].unsure).toBe(true);
  });
  it("a quaternion beside Euler angles: two attitude sources", () => {
    const s = findSets([...ids("a", ["XKQ.Q0", "XKQ.Q1", "XKQ.Q2", "XKQ.Q3"]), ...ids("a", ["ATT.Roll", "ATT.Pitch", "ATT.Yaw"])]);
    expect(s?.map((x) => x.kind)).toEqual(["quat", "euler"]);
  });
  it("scalar first / last from the data", () => {
    expect(guessScalarLast([{ mean: 0.95, min: 0.7 }, { mean: 0.01, min: -0.1 }, { mean: 0, min: -0.1 }, { mean: 0.2, min: -0.3 }]))
      .toEqual({ last: false, sure: true });
    expect(guessScalarLast([{ mean: -0.1, min: -0.4 }, { mean: 0, min: -0.1 }, { mean: 0, min: -0.1 }, { mean: 0.97, min: 0.9 }]).last).toBe(true);
  });
  it("a definition is remembered by the names, whatever the recording", () => {
    expect(defKey(["a/q[1]", "a/q[0]"])).toBe(defKey(["b/q[0]", "b/q[1]"]));
  });
});

import { setName, type VecSet } from "./vectorSets";
describe("UAT2: set names", () => {
  it("a matrix's name leaves out the letter of its entries", () => {
    const set = (kind: string, stem: string) => ({ kind, stem }) as unknown as VecSet;
    expect(setName(set("dcm", "q_dcm.R"), "v")).toBe("q_dcm");
    expect(setName(set("dcm", "C_bn"), "v")).toBe("C_bn");
    expect(setName(set("dcm", "R"), "v")).toBe("R");
    expect(setName(set("quat", "ATT.Q"), "v")).toBe("ATT_Q");
  });
});
