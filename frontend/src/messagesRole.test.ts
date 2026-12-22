import { describe, expect, it } from "vitest";
import { applyRole } from "./messages";
import type { InspectFrame } from "./api";
import type { Structure } from "./store/model";

/* MSG4: a click on a byte in the Messages panel says what it is - the structure changes accordingly. */
const frame: InspectFrame = { t: 0, at: 0, len: 9, id: 0x20, message: "MSG_20", status: "ok", values: [],
  bytes: [0xAA, 0x55, 0x20, 0x04, 0x10, 0x27, 0x01, 0x0D, 0x0A] };
const base = (): Structure => ({ kind: "binary", header: "AA55", length: null, type: null, size: 9, checksum: null,
  messages: [{ id: 0, name: "MSG_20", fields: [{ name: "b4", offset: 4, type: "u8" }] }] });

describe("applyRole", () => {
  it("header, length, footer from the bytes of the shown message", () => {
    expect(applyRole(base(), frame, { kind: "header", upto: 2 }).header).toBe("AA5520");
    const l = applyRole(base(), frame, { kind: "length", at: 3 });
    expect(l.length).toEqual({ offset: 3, add: 5 });
    expect(l.size).toBeNull();
    expect(applyRole(base(), frame, { kind: "footer", from: 7 }).footer).toBe("0D0A");
  });
  it("a type byte: the one message becomes that type", () => {
    const s = applyRole(base(), frame, { kind: "type", at: 2 });
    expect(s.type).toEqual({ offset: 2 });
    expect(s.messages[0].id).toBe(0x20);
  });
  it("a field replaces what it overlaps; not a field removes it", () => {
    const s = applyRole(base(), frame, { kind: "field", at: 4, type: "i16", endian: "le" });
    expect(s.messages[0].fields).toEqual([{ name: "value_4", offset: 4, type: "i16", endian: "le" }]);
    const n = applyRole(s, frame, { kind: "nofield", at: 5 });
    expect(n.messages[0].fields).toEqual([]);
    expect(base().messages[0].fields.length).toBe(1);                // the structure given is not changed
  });
  it("a frame of a type with no message gets one; text parts become fields by place", () => {
    const s: Structure = { ...base(), type: { offset: 2 }, messages: [{ id: 0x10, name: "A", fields: [] }] };
    const r = applyRole(s, { ...frame, message: "" }, { kind: "field", at: 5, type: "u8", endian: "le" });
    expect(r.messages.map((m) => m.name)).toEqual(["A", "MSG_20"]);
    const tx: Structure = { kind: "text", start: "$", sep: ",", messages: [] };
    const tf: InspectFrame = { t: 0, at: 0, id: "GPXYZ", message: "", status: "unknown", values: [], parts: ["GPXYZ", "1.5", "A"] };
    const r2 = applyRole(tx, tf, { kind: "text", index: 1, type: "number" });
    expect(r2.messages).toEqual([{ id: "GPXYZ", name: "GPXYZ", fields: [{ name: "f1", index: 1, type: "number" }] }]);
  });
});

describe("Add a stream: the signals offered (MSG-1)", () => {
  it("never offers a field of a recording made from messages, or of a decoded log", async () => {
    const { streamCandidates } = await import("./messages");
    const sig = (rid: string, name: string) => ({ id: `${rid}/${name}`, name });
    const got = streamCandidates([
      { name: "byte TX - messages", path: "python:messages/byte TX - messages", signals: [sig("r2", "MSG_01.b4"), sig("r2", "MSG_01.value_5")] },
      { name: "flight.bin", format: "bin", signals: [sig("r3", "RAW.data")] },
      { name: "link.csv", format: "csv", signals: [sig("r1", "alt"), sig("r1", "tx_byte")] },
      { name: "uart.svraw", format: "csv", importSettings: { format: "svraw" }, signals: [sig("r4", "bytes")] },
    ]);
    expect(got.map((o) => o.id)).toEqual(["r1/tx_byte", "r4/bytes", "r1/alt"]);        // byte-like names first
  });
});

describe("step 1's guess (MSG-1)", () => {
  it("a column of two texts gives TX and RX their real values, and is certain", async () => {
    const { streamFor, stepOneCertain } = await import("./messages");
    const { useApp } = await import("./store");
    const sig = (name: string, labels?: Record<string, string>) => ({ id: `r1/${name}`, name, ...(labels ? { labels } : {}) });
    useApp.setState({ runs: [{ id: "r1", name: "link.csv", format: "csv", signals: [sig("byte"), sig("dir", { 0: "TX", 1: "RX" }), sig("port", { 0: "a", 1: "b", 2: "c" })] }] as never });
    const d = streamFor(["r1/byte"]);
    expect(d).toMatchObject({ carries: "both", dir: "r1/dir", txValue: 0, rxValue: 1 });      // never "Every other value" here
    expect(stepOneCertain(d, false)).toBe(true);
    // a plain signal guessed as TX: the step stays open; a name that says the direction, or a kept definition: folded
    expect(stepOneCertain({ id: "x", sources: ["r1/payload"], carries: "tx" }, false)).toBe(false);
    expect(stepOneCertain({ id: "x", sources: ["r1/rx_byte"], carries: "rx" }, false)).toBe(true);
    expect(stepOneCertain({ id: "x", sources: ["r1/payload"], carries: "tx" }, true)).toBe(true);
    // texts that do not say TX / RX: both ways is guessed, but the user should look
    useApp.setState({ runs: [{ id: "r1", name: "link.csv", format: "csv", signals: [sig("byte"), sig("dir", { 0: "a", 1: "b" })] }] as never });
    expect(stepOneCertain(streamFor(["r1/byte"]), false)).toBe(false);
  });
});
