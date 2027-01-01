import { describe, expect, it } from "vitest";
import { mayMove } from "./focusNext";

describe("the keyboard after a file or a view opened", () => {
  const body = { tagName: "BODY" }, field = { tagName: "INPUT" }, button = { tagName: "BUTTON" };
  it("moves from nobody, and from where it was put", () => {
    expect(mayMove(null, null, body)).toBe(true);
    expect(mayMove(body, null, body)).toBe(true);
    expect(mayMove(button, button, body)).toBe(true);
  });
  it("never from somebody typing, nor from what the person went to", () => {
    expect(mayMove(field, null, body)).toBe(false);
    expect(mayMove(field, button, body)).toBe(false);
    expect(mayMove(button, null, body)).toBe(false);
  });
});
