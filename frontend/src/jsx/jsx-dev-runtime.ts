/* The same as jsx-runtime.ts for `npm run dev`. */
import { Fragment, jsxDEV as make, type JSX } from "react/jsx-dev-runtime";
import { drawnProps } from "../i18n/drawn";

export { Fragment };
export type { JSX };
type Make = (type: never, props: Record<string, unknown>, ...rest: unknown[]) => JSX.Element;
export const jsxDEV = ((type: unknown, props: Record<string, unknown>, ...rest: unknown[]) =>
  (make as unknown as Make)(type as never, typeof type === "string" ? drawnProps(type, props) : type === Fragment ? drawnProps(null, props) : props, ...rest)) as unknown as typeof make;
