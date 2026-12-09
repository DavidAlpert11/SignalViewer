/** The Low-pass / High-pass cut-off a new filter starts with: 10 Hz, unless the signal's sample rate makes that
 *  invalid (it must be below half the rate) - then a tenth of the rate, so the first filter a user makes works. */
export function defaultCutoff(rateHz: number): number {
  return rateHz > 0 && 10 >= rateHz / 2 ? Number((rateHz / 10).toPrecision(2)) : 10;
}
