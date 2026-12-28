/* T46 / DRV-1: which file a signal is from, before its name - the file's badge in its colour (two or more files open; one for
   each file of a signal made from several) and ƒ for a signal made here. The one look of it: the legend, the Inspector, the list. */
import { fileMarks, showFileTags } from "../store";
import { tagStyle } from "../tagInk";
import { useApp } from "../store";
import { madeTip } from "../madeTip";
import type { RunInfo } from "../api";

export function FileTag({ runs, sig }: { runs: RunInfo[]; sig: string }) {
  if (!showFileTags(runs)) return null;
  return <>{fileMarks(runs, sig).filter((m) => m.tag).map((m) => <span key={m.id} className="file-tag" style={tagStyle(m.color, { marginInlineEnd: 4 })}
    title={runs.find((r) => r.id === m.id)?.name}>{m.tag}</span>)}</>;
}
export function MadeMark({ runs, sig }: { runs: RunInfo[]; sig: string }) {
  const lang = useApp((s) => s.lang);
  return sig.startsWith("derived/") ? <span className="made-fx" title={madeTip(runs, sig, lang)}>ƒ</span> : null;
}
