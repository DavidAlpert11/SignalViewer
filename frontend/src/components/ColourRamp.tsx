/* A colour scale's key: its low end, the colours, its high end - always from left to right, as the axes of the plots are, also in a
   right-to-left page (J23: the numbers changed sides there and the colours did not, so the key said the opposite). Every key with two
   ends is drawn by this one (colourRamp.test.ts). */
import type { ReactNode } from "react";

export default function ColourRamp({ lo, hi, background, className = "" }: { lo: ReactNode; hi: ReactNode; /** a gradient from the low end's colour (left) to the high end's */ background: string; className?: string }) {
  return <span className={`ramp-key ${className}`} dir="ltr"><bdi data-end="lo">{lo}</bdi><i className="ramp-bar" style={{ background }} aria-hidden="true" /><bdi data-end="hi">{hi}</bdi></span>;
}
