import { describe, expect, it } from "vitest";
import { mayMove } from "./focusNext";

describe("the keyboard after a file or a view opened", () => {
  const body = { tagName: "BODY" }, field = { tagName: "INPUT" }, button = { tagName: "BUTTON" };
  it("moves from nobody, and from where it was put", () => {
    expect(mayMove(null, null, body, false)).toBe(true);
    expect(mayMove(body, null, body, false)).toBe(true);
    expect(mayMove(button, button, body, false)).toBe(true);
  });
  it("never from somebody typing, nor from what the person went to", () => {
    expect(mayMove(field, null, body, false)).toBe(false);
    expect(mayMove(field, button, body, false)).toBe(false);
    expect(mayMove(button, null, body, false)).toBe(false);
  });
  it("never past an open dialog or menu", () => {
    expect(mayMove(body, null, body, true)).toBe(false);
    expect(mayMove(button, button, body, true)).toBe(false);
  });
});
