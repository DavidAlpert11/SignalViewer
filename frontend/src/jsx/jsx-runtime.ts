/* Every element is made here (tsconfig jsxImportSource), so there is ONE place where words become a picture: the direction marks
   a Hebrew line needs around the names in it are put on the text and the tips of an element, never into the strings themselves -
   those are also saved, copied, exported and compared (i18n/drawn.ts). */
import { Fragment, jsx as make, jsxs as makes, type JSX } from "react/jsx-runtime";
import { drawnProps } from "../i18n/drawn";

export { Fragment };
export type { JSX };
type Make = (type: never, props: Record<string, unknown>, key?: string) => JSX.Element;
export const jsx = ((type: unknown, props: Record<string, unknown>, key?: string) =>
  (make as Make)(type as never, typeof type === "string" ? drawnProps(type, props) : type === Fragment ? drawnProps(null, props) : props, key)) as typeof make;
export const jsxs = ((type: unknown, props: Record<string, unknown>, key?: string) =>
  (makes as Make)(type as never, typeof type === "string" ? drawnProps(type, props) : type === Fragment ? drawnProps(null, props) : props, key)) as typeof makes;
