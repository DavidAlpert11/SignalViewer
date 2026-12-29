/* SAVE-1 B3: File ▾ *Pack the study to send…* - one zip with the study, its programs and templates and, as chosen, its
   results (svcore/study_pack.py). Both sizes and what cannot go in are said before it is written, and again after. */
import { joined, marked } from "../i18n/drawn";
import { useApp, pickPath } from "../store";
import type { TFn, TKey } from "../i18n";
import { fmtBytes } from "../linkText";
import { saveStudyDialog } from "../components/sweeps/StudyPanel";
import { studyApi, type PackSaid } from "./studyApi";
import { useStudyPanel } from "./studyStore";
import { ask } from "./studyAsk";
import { notify, notifyError } from "./notify";

const ltr = (s: string) => marked`\u2066${s}\u2069`;

/** What is not in the zip, and what in it only this computer has: a line each. */
export function packLines(t: TFn, p: PackSaid): string[] {
  const gone = p.not_in.map((x) => t(`svPk_${x.code}` as TKey, { path: ltr(x.path ?? ""), round: x.round ?? "" }));
  return [...(gone.length ? [t("svNotIn", { list: joined(gone, "; ") })] : []), ...(p.only_here.length ? [t("svOnlyHere", { list: joined(p.only_here.map(ltr), ", ") })] : [])];
}

export async function packStudy(t: TFn): Promise<void> {
  if (!useStudyPanel.getState().path && !(await saveStudyDialog(t))) return;
  const { study, path } = useStudyPanel.getState();
  if (!study || !path) return;
  try {
    const pre = await studyApi.packPreview(path, study);
    const lang = useApp.getState().lang;
    const answer = (value: "with" | "without", label: TKey) => ({ value, label: t(label, { size: fmtBytes(pre[value].bytes, lang) }),
      what: [t(value === "with" ? "svPackWithWhat" : "svPackWithoutWhat"), ...packLines(t, pre[value])].join("\n") });
    const how = await ask({ title: t("svPack"), text: t("svPackText"), value: "with", ok: t("svPackGo"), answers: [answer("with", "svPackWith"), answer("without", "svPackWithout")] });
    if (!how) return;
    const name = (path.split(/[\\/]/).pop() ?? "study").replace(/\.svstudy\.json$/i, "");
    const target = await pickPath({ mode: "save", title: t("svPack"), exts: [".zip"], defaultName: `${name}.zip` });
    if (!target) return;
    const got = await studyApi.pack(path, useStudyPanel.getState().study!, target, how === "with");
    notify([t("svPacked", { path: ltr(got.path), size: fmtBytes(got.bytes, lang) }), ...packLines(t, got)].join("\n"), "info", 30000);
  } catch (e) { notifyError(e); }
}
