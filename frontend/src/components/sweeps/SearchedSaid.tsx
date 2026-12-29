/* RES-1 A1: under an input's values, how the rounds after the first search them: only the listed ones (with the switch
   *search between them too*), or anything from the least to the largest (sweeps/between.ts). */
import { fmtNum, useT } from "../../i18n";
import { useApp } from "../../store";
import { searchedAs, setBetween } from "../../sweeps/between";
import { useStudyPanel } from "../../sweeps/studyStore";

export default function SearchedSaid({ name, text }: { name: string; text: string }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const p = useStudyPanel((x) => x.study?.search?.params?.[name]);
  const got = !p || p.link ? null : searchedAs(text, !!p.between, !!(p as { fractions?: boolean }).fractions);
  if (!got) return null;
  const v = { n: got.n ?? 0, lo: fmtNum(got.lo, lang, 5), hi: fmtNum(got.hi, lang, 5) };
  const range = got.n === null ? t(got.whole ? "plAnyWhole" : "plAny", v) : t(got.whole ? "plFirstWhole" : "plFirst", v);
  return (
    <span className="hint pl-searched" data-searched={got.between ? "between" : "listed"}>
      <span>{got.between ? range : t("plOnly", v)}</span>
      {got.kind === "list" && <label><input type="checkbox" checked={got.between} onChange={(e) => setBetween(name, e.target.checked)} onMouseDown={(e) => e.preventDefault()} /> {t("plBetween")}</label>}
    </span>
  );
}
