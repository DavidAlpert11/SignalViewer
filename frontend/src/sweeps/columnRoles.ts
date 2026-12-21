/* The roles a column can take in the Columns step - ONE list for both screens: a table opened (RolesStep) and the
   definition of a study run from the app (PlanColumns, the study file's own blocks through sweeps/setup.ts). Each
   role says its words, the colour of its header and whether the definition offers it (identifiers do not: the app
   makes the run ids). A new role (WP-C's "Monte Carlo seed") is one entry here plus its handling in
   `RolesStep.choose` and `setup.setPlanRole`. Pure data and helpers: no screen. */
import type { TKey } from "../i18n";
import { addOption, type OptionNode } from "./options";

/** A column's role as Columns offers it. `option` is a parameter compared value by value (SX3, the Design choices);
 *  `assume` a scenario the sets are chosen for that may turn out otherwise (TR9, the working assumptions); `ident` a
 *  run id or a recording (chosen beside it). */
export type RoleChoice = "param" | "option" | "output" | "hold" | "assume" | "ident" | "ignore";

interface RoleEntry {
  r: RoleChoice; key: TKey; tip: TKey;
  /** the role's plain kind (its header colour; what the study file / the table holds under it) */
  base: "param" | "output" | "hold" | "id" | "ignore";
  /** offered in the definition of a study run from the app (PlanColumns) */
  plan: boolean;
}

const ROLES: RoleEntry[] = [
  { r: "param", key: "swRoleParam", tip: "swRoleParamTip", base: "param", plan: true },
  { r: "option", key: "swRoleOption", tip: "swRoleOptionTip", base: "param", plan: true },
  { r: "output", key: "swRoleOutput", tip: "swRoleOutputTip", base: "output", plan: true },
  { r: "hold", key: "swRoleHold", tip: "swRoleHoldTip", base: "hold", plan: true },
  { r: "assume", key: "swRoleAssume", tip: "swRoleAssumeTip", base: "hold", plan: true },
  { r: "ident", key: "swRoleIdent", tip: "swRoleIdentTip", base: "id", plan: false },
  { r: "ignore", key: "swRoleIgnore", tip: "swRoleIgnoreTip", base: "ignore", plan: true },
];

/** The role columns of a screen, in order: a table opened shows them all, the definition leaves identifiers out. */
export const roleList = (where: "table" | "plan"): RoleEntry[] => (where === "plan" ? ROLES.filter((x) => x.plan) : ROLES);

/** A role's plain kind: a design choice is a parameter, a working assumption a scenario. */
export const baseOf = (r: RoleChoice): RoleEntry["base"] => ROLES.find((x) => x.r === r)!.base;

/** The class of a role's header (its colour). */
export const thClass = (r: RoleChoice): string => `sw-th-${baseOf(r)}`;

/** A column made a design choice, the same way on both screens: the root when there is no tree, else under the first
 *  value of the root (moved in Design choices beside the table). */
export function asOption(tree: OptionNode | null | undefined, column: string, values: (string | number)[]): OptionNode {
  const first = tree ? Object.keys(tree.values)[0] : undefined;
  return tree && first !== undefined ? addOption(tree, column, values, [[tree.column, first]]) : addOption(tree, column, values);
}
