/* When a clock that starts again is worth a word (its own file: the opening reads it, the dialog's code comes later). */
import type { ClockRead } from "./api";

/** Is there something to offer: two stretches or more, a counter to unwrap, or one stretch inside other values. */
export const worthAsking = (c: ClockRead | undefined | null): c is ClockRead =>
  !!c && (c.parts.length > 1 || !!c.wrap || (c.parts.length === 1 && c.inside < c.total));
/** At the opening, only a clock that really goes back: a few samples out of place are handled as before. */
export const worthANotice = (c: ClockRead): boolean => c.back > 0 && worthAsking(c) && (c.restarts > 0 || !!c.wrap || c.inside < 0.98 * c.total);
