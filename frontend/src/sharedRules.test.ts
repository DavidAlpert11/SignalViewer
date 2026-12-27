/* ARCH-2: the rules that are written twice, here because the page needs them at once and in Python - both held to ONE table of examples,
   tests/data/shared_rule_cases.json (the other reader: backend/tests/test_shared_rules.py, which lists the rules with tables of their own). */
import { describe, expect, it, vi } from "vitest";
import DOC from "../../tests/data/shared_rule_cases.json";
import { api } from "./api";
import { heightAt, stepWords, wholeTint, type Track3 } from "./components/globe3dParts";
import { tileAt } from "./mapLayers";
import { addable, heldAims } from "./objectAdd";
import type { Candidate } from "./objectDetect";
import { atMetres, metresFrom, modelFields } from "./placeModel";
import { AXES, relation, type At, type CompareFrame } from "./relation";
import type { MapObject } from "./store";
import { angleWrap, findFamilies, referenceOf } from "./similar";
import { sunElevation } from "./sun";
import { columnOf, limitOf, readable, ref, renameNames } from "./sweeps/colRef";
import { autoMasks, combine, groupMask, indicesOf, setIds, type Group } from "./sweeps/groups";
import type { Answer, Col } from "./sweeps/model";
import { pathThin } from "./thin";

const nums = (v: readonly (number | null)[]) => v.map((x) => x ?? NaN);

describe("a rule written twice: one table of examples", () => {
  it.each(DOC.thin)("thinning: $name", (c) => {
    const cols = (c.cols as (number | null)[][]).map(nums);
    const whole = (i: number) => cols.every((v) => !Number.isNaN(v[i]));       // (the server keeps the first empty row of a chunk too; here a hole is trackPoints')
    expect(pathThin(cols, cols[0].length, c.most).filter(whole)).toEqual(c.keep.filter(whole));
  });
  it.each(DOC.families)("similar signals: $name", (c) => {
    const got = findFamilies(c.names.map((n) => ({ id: n, name: n })), c.loose);
    expect(got.map((f) => [f.key, f.leaf, f.how, f.members.map((m) => [m.name, m.seg, m.unit, m.cls ?? null]), f.unitsDiffer, referenceOf(f).name])).toEqual(c.families);
  });
  it.each(DOC.angleWrap)("an angle's wrap: $name", (c) => expect(angleWrap(c.name)).toBe(c.wrap));
  it.each(DOC.relation)("the relation of two objects: $name", (c) => {
    const at = (o: { lat: number[]; lon: number[]; alt: number[] | null; hdg: number[] }, i: number): At => ({ lat: o.lat[i], lon: o.lon[i], alt: o.alt ? o.alt[i] : null, hdg: o.hdg[i] });
    const r = relation(at(c.p, 0), at(c.s, 0), at(c.p, 1), at(c.s, 1), c.t[1] - c.t[0]);
    for (const [k, w] of Object.entries(c.at0)) {
      const got = r[k as keyof typeof r] as number | null;
      if (w === null) expect(got, k).toBeNull();
      else expect(Math.abs(got! - w), k).toBeLessThan(1e-5 + 1e-6 * Math.abs(w));
    }
  });
  it.each(DOC.axes)("the axes of a frame: $name", (c) => expect(AXES[c.name as CompareFrame]).toEqual(c.axes));
  it.each(DOC.addable)("what *Add all* adds: $name", (c) => expect(addable(c.object as unknown as Candidate)).toBe(c.addable));
  it.each(DOC.height)("a height: $name", (c) => {
    const tr = { alt: Float32Array.from(nums(c.alt)), ground: Float32Array.from(c.ground) } as unknown as Track3;
    expect(c.alt.map((_, i) => heightAt({ altRef: c.ref } as unknown as MapObject, tr, i)).map((v) => (Number.isNaN(v) ? null : v))).toEqual(c.height);
  });
  it.each(DOC.sun)("the sun's height: $name", (c) => expect(Math.abs(sunElevation(c.unix * 1000, c.lat, c.lon) - c.elevation)).toBeLessThan(0.5));
  it.each(DOC.spacing)("a spacing in words: $m", (c) => expect([stepWords(c.m), stepWords(c.m, "he")].map(String)).toEqual([c.en, c.he]));
  it.each(DOC.tint)("a model's colour at $px px", (c) => expect(wholeTint(c.px)).toBeCloseTo(c.tint, 9));
  it.each(DOC.up)("the axis up of $file", (c) => expect(modelFields({ file: c.file }).up).toBe(c.up));
  it.each(DOC.metres)("local metres: $name", (c) => {
    const o = c.origin as [number, number, number], p = atMetres(o, c.east, c.north), [e, n] = metresFrom(o, p.lat, p.lon);
    expect(p.lat).toBeCloseTo(c.at[0], 10);
    expect(p.lon).toBeCloseTo(c.at[1], 10);
    expect([e, n].map((v) => Math.round(v * 1e5) / 1e5 + 0)).toEqual([c.east, c.north]);
  });
  it.each(DOC.tile)("the tile under a place: $name", (c) => expect(tileAt(c.lat, c.lon, c.z)).toEqual([c.z, ...c.xy]));
  it.each(DOC.held)("a point aimed at holds: $name", async (c) => {
    const spy = vi.spyOn(api, "objectHeld").mockResolvedValue({ objects: [{ n: c.n, changes: c.changes }] });
    const cand = { key: "k", aim: "waypoint", pos: "lla", picks: { lat: { id: "a" }, lon: { id: "b" } } } as unknown as Candidate;
    expect(await heldAims([cand])).toEqual({ k: c.held });
    spy.mockRestore();
  });
  it.each(DOC.columnRef)("a column in an expression: $name", (c) => {
    const e = ref(c.name);
    expect([e, columnOf(e), readable(`${e} <= 3`)]).toEqual([c.ref, c.name, `${c.name} <= 3`]);
  });
  it.each(DOC.limit)("a limit on one column: $name", (c) => {
    const m = limitOf(c.name);
    expect(m && [m.column, m.op, m.value]).toEqual(c.limit);
  });
  it.each(DOC.rename)("a column under another name: $name", (c) => expect(renameNames(c.name, c.names as unknown as Record<string, string>)).toBe(c.now));
  it.each(DOC.groups)("groups of parameter sets: $name", (c) => {
    const columns = c.columns as unknown as Record<string, (number | null)[]>;
    const a = { sets: Object.entries(columns).map(([name, v]): Col => ({ name, kind: "num", values: Float32Array.from(nums(v)), group: c.params.includes(name) ? "param" : "result" })), conditions: [] } as unknown as Answer;
    a.sets.sort((x, y) => c.params.indexOf(x.name) - c.params.indexOf(y.name));
    expect(setIds(a)).toEqual(c.ids);
    expect(Object.fromEntries(Object.entries(autoMasks(a, c.suggested)).map(([k, m]) => [k, indicesOf(m)]))).toEqual(c.auto);
    const masks = c.of.map((g) => groupMask({ id: "g", name: "g", color: 0, source: "user", ...g.group } as unknown as Group, a));
    expect(masks.map(indicesOf)).toEqual(c.of.map((g) => g.sets));
    expect(Object.fromEntries((["union", "intersect", "minus"] as const).map((op) => [op, indicesOf(combine(op, masks[0], masks[1]))]))).toEqual(c.firstTwo);
  });
});
