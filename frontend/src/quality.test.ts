// 26.U7 / UAT: files opened with something to say about their data - one note, not one per file
import { describe, expect, it, vi } from "vitest";
import { api } from "./api";
import { useApp } from "./store";
import { reset, run } from "./test/fixtures";
import { checkQuality } from "./quality";

const q = (withIssues: number) => ({ checked: 3, withIssues, count: { missing: withIssues, gaps: 0, duplicates: 0, backwards: 0, rateChanges: 0 }, signals: {} });

describe("checkQuality", () => {
  it("one file: its own note; several: one note naming them", async () => {
    reset([run("a", ["x"]), run("b", ["x"]), run("c", ["x"])]);
    const spy = vi.spyOn(api, "runQuality").mockImplementation(async (id: string) => q(id === "c" ? 0 : 1) as never);
    await checkQuality(["a"]);
    expect(useApp.getState().toasts.map((t) => t.text)).toEqual([expect.stringContaining("a.csv: 1 of 3 signals needs a look")]);
    useApp.setState({ toasts: [] });
    await checkQuality(["a", "b", "c"]);
    const texts = useApp.getState().toasts.map((t) => t.text);
    expect(texts).toHaveLength(1);
    expect(texts[0]).toContain("2 files have signals that need a look (a.csv, b.csv)");
    spy.mockRestore();
  });
});
