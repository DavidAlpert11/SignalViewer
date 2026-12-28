/* The roles a column can take in the Columns step - ONE list for both screens: a table opened (RolesStep) and the
   definition of a study run from the app (PlanColumns, the study file's own blocks through sweeps/setup.ts). Each
   role says its words, the colour of its header and whether the definition offers it (identifiers do not: the app
   makes the run ids). A new role is one entry here plus its handling in `RolesStep.choose` and `setup.setPlanRole` -
   as the Monte Carlo seed (MC, C6): a column whose rows are the samples of one run (not a scenario). Pure data and
   helpers: no screen. */
import type { TKey } from "../i18n";
import { addOption, type OptionNode } from "./options";

/** A column's role as Columns offers it. `option` is a parameter compared value by value (SX3, the Design choices);
 *  `assume` a scenario the sets are chosen for that may turn out otherwise (TR9, the working assumptions); `ident` a
 *  run id or a recording (chosen beside it); `mc_seed` the Monte Carlo seed - a set's rows that differ only by it are its
 *  samples in one scenario, judged together (svcore/montecarlo.py). */
export type RoleChoice = "param" | "option" | "output" | "hold" | "assume" | "mc_seed" | "ident" | "ignore";

interface RoleEntry {
  /** `one`: the word for one column (the row's list, in full); `short`: the same where there is no room. The one table of the kinds' names. */
  r: RoleChoice; key: TKey; one: TKey; short: TKey; tip: TKey;
  /** the role's plain kind (its header colour; what the study file / the table holds under it) */
  base: "param" | "output" | "hold" | "mc" | "id" | "ignore";
  /** offered in the definition of a study run from the app (PlanColumns) */
  plan: boolean;
}

const ROLES: RoleEntry[] = [
  { r: "param", key: "swRoleParam", one: "swOneParam", short: "knParam", tip: "swRoleParamTip", base: "param", plan: true },
  { r: "option", key: "swRoleOption", one: "swRoleOption", short: "knOption", tip: "swRoleOptionTip", base: "param", plan: true },
  { r: "output", key: "swRoleOutput", one: "swOneOutput", short: "knOutput", tip: "swRoleOutputTip", base: "output", plan: true },
  { r: "hold", key: "swRoleHold", one: "swOneHold", short: "knHold", tip: "swRoleHoldTip", base: "hold", plan: true },
  { r: "assume", key: "swRoleAssume", one: "swRoleAssume", short: "knAssume", tip: "swRoleAssumeTip", base: "hold", plan: true },
  { r: "mc_seed", key: "swRoleMcSeed", one: "swRoleMcSeed", short: "swRoleMcSeed", tip: "swRoleMcSeedTip", base: "mc", plan: true },
  { r: "ident", key: "swRoleIdent", one: "swOneIdent", short: "swOneIdent", tip: "swRoleIdentTip", base: "id", plan: false },
  { r: "ignore", key: "swRoleIgnore", one: "swRoleIgnore", short: "swRoleIgnore", tip: "swRoleIgnoreTip", base: "ignore", plan: true },
];

/** The role columns of a screen, in order: a table opened shows them all, the definition leaves identifiers out. */
export const roleList = (where: "table" | "plan"): RoleEntry[] => (where === "plan" ? ROLES.filter((x) => x.plan) : ROLES);

/** The kinds as circles in each row (owner, 2026-12-28: they were "laid out and one only marks a circle"), in the order
 *  of their columns. The Monte Carlo seed is none of them: its own row, or the row's menu. Identifiers: a ready table. */
const CIRCLES: RoleChoice[] = ["param", "hold", "option", "assume", "output", "ident", "ignore"];
export const kindColumns = (where: "table" | "plan"): RoleEntry[] => CIRCLES.map((r) => ROLES.find((x) => x.r === r)!).filter((x) => where === "table" || x.plan);

/** A role's plain kind: a design choice is a parameter, a working assumption a scenario. */
export const baseOf = (r: RoleChoice): RoleEntry["base"] => ROLES.find((x) => x.r === r)!.base;

/** A column made a design choice, the same way on both screens: the root when there is no tree, else under the first
 *  value of the root (moved in Design choices beside the table). */
export function asOption(tree: OptionNode | null | undefined, column: string, values: (string | number)[]): OptionNode {
  const first = tree ? Object.keys(tree.values)[0] : undefined;
  return tree && first !== undefined ? addOption(tree, column, values, [[tree.column, first]]) : addOption(tree, column, values);
}
/** A role's names, from the one table: in full (lists, buttons) and short. */
export const roleName = (r: RoleChoice): { one: TKey; short: TKey } => ROLES.find((x) => x.r === r)!;
