/* DRV-1: what a made signal's tooltip says, the short name holding none of it: its file, what it is made from, the operation. */
import type { RunInfo } from "./api";
import { say, translate, type Lang } from "./i18n";
import { card } from "./operations";
import { fileLabel, fileMarks, signalName } from "./store/selectors";

export function madeTip(runs: RunInfo[], id: string, lang: Lang): string {
  const s = runs.find((r) => r.format === "derived")?.signals.find((x) => x.id === id);
  if (!s) return "";
  const files = fileMarks(runs, id).map((m) => fileLabel(runs, m.id)), src = s.sources ?? [], op = card(s.op);
  return [signalName(runs, id, false),
    ...(files.length ? [translate(lang, "dsTipFile", { list: files.join(", ") })] : []),
    ...(src.length ? [translate(lang, "dsTipFrom", { list: src.slice(0, 6).map((x) => signalName(runs, x, files.length > 1)).join(", ") + (src.length > 6 ? "…" : "") })] : []),
    op ? translate(lang, "dsTipOp", { op: say(lang, op.label[lang]) }) : s.formula ?? ""].filter(Boolean).join("\n");
}
