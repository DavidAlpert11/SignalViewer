/* What was said on the start screen beside a pasted line (H1). The reading itself is the server's (helpApi.ts
   readCommand), and what is wrong in it is corrected in the line. */

/** Kept by the screen above (the box stays the same element while it is read). */
export interface LineState { /** where the line is typed, once the program was looked for */ folder: string;
  /** an input of the open study the line does not send: out of the study, or kept */
  lost?: Record<string, "out" | "keep"> }
export const EMPTY_LINE: LineState = { folder: "" };
