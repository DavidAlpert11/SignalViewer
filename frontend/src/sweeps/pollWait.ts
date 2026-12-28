/* SWP-1: how long to wait before the loop's progress is asked for again. In a big round one answer takes about a second of
   the server: a fixed pause kept it busy and the app felt stuck - at least four times what the last answer took. */
export const pollWait = (tookMs: number): number => Math.min(5000, Math.max(600, 4 * tookMs));
