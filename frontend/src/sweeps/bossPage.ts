/* *Page for the boss* (T, J16): what the page asks the server for - the server makes it (svcore/sweep/boss_page.py), the same for the
   screen, its file, PDF and Word, the command line - and what a saved one told, to know that it is from before. */
import type { BossAsk } from "./api";
import { conclusionQuestion, fileOf, type Conclusion } from "./conclusion";
import { headedOf } from "./readyTables";
import { recordingsOf } from "./record";
import { wireQuestion, type Study } from "./state";
import { stem } from "./stripText";
import { studyFileName, useStudyPanel } from "./studyStore";

/** The page of the answer on screen, by the name the person knows it by (J2: never "merged (3 tables)"). */
export function bossAsk(s: Study, lang: "en" | "he", o: { name: string; mine: string; how: boolean }): BossAsk {
  const f = fileOf(s);
  return { id: s.tableId, question: conclusionQuestion(s), lang, title: s.studyTable ? f?.name || (f && studyFileName()) || stem(s.name) : headedOf(s), name: o.name.trim(), mine: o.mine.trim(), how: o.how };
}

/** What the page told, to know that a saved one is from before: the choice and its reason, the answer, the recordings. */
export const pageKey = (s: Study, c: Conclusion | null): { key: string; recorded: number } => ({ key: JSON.stringify([c?.chosen?.set, c?.chosen?.why, s.answer?.counts.rows, s.answer?.counts.holding, c?.best?.values, wireQuestion(s).goal, wireQuestion(s).conditions]),
  recorded: s.studyTable ? recordingsOf(useStudyPanel.getState().study).filter((x) => x.files?.length).length : 0 });

/** Inside the frame, which can reach nothing of the app: prints when asked, says how tall it is, now and when its width changes. A
 *  frame that was never in sight may have no height at first, and no observer that wakes: it looks again until it has one. */
export const FRAME = "<script>(function(){var m=document.querySelector('main');function say(){var h=Math.ceil(m.getBoundingClientRect().height);if(h)parent.postMessage({svBoss:h},'*');else setTimeout(say,40)}"
  + "addEventListener('message',function(e){if(e.data==='sv-print')print()});say();new ResizeObserver(say).observe(m)})()</script>";
