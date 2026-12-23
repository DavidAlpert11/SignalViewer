/* SM-E20: a Hebrew sentence that holds a command line, a path or a flag ("program.py -o ../stat/round_1 -per <n>",
   "../model/config.xml:distance") - its technical runs found, so the screen can isolate each left to right
   (<bdi dir="ltr">). Without it the bidi algorithm turns "-o", "<n>" and "../" around. A text with no Hebrew
   letter is one plain part. */

export interface TextPart { text: string; ltr: boolean }

const HEBREW = /[\u0590-\u05FF]/;
const open = (x: string, a: string, b: string) => x.split(a).length - x.split(b).length;

/** One stretch between two Hebrew words: what is before its technical run, the run, and what is after it. */
function cut(chunk: string, glued: boolean): TextPart[] {
  if (!/[A-Za-z]/.test(chunk)) return [{ text: chunk, ltr: false }];
  // "ב-bin": the hyphen belongs to the Hebrew prefix; " -o": it is the flag's own
  let a = (glued ? /^-?[\s\u200e\u200f,;:]*/ : /^[\s\u200e\u200f,;:]*/).exec(chunk)![0].length;
  let b = chunk.length - /[\s\u200e\u200f.,;:!?]*$/.exec(chunk)![0].length;
  // a bracket of the sentence, not of the command: "(כאן sweep.py" / "kd)."
  for (;;) {
    const core = chunk.slice(a, b);
    if (core.startsWith("(") && open(core, "(", ")") > 0) a += 1 + /^[\s\u200e\u200f]*/.exec(core.slice(1))![0].length;
    else if (core.endsWith(")") && open(core, "(", ")") < 0) b -= 1 + /[\s\u200e\u200f.,;:!?]*$/.exec(core.slice(0, -1))![0].length;
    else if (core.endsWith("(") && open(core, "(", ")") > 0) b -= 1 + /[\s\u200e\u200f]*$/.exec(core.slice(0, -1))![0].length;
    else if (core.startsWith(")") && open(core, "(", ")") < 0) a += 1 + /^[\s\u200e\u200f.,;:]*/.exec(core.slice(1))![0].length;
    else if (/[,;]\s+[\d.,%\s]+$/.test(core)) b -= /[,;]\s+[\d.,%\s]+$/.exec(core)![0].length;      // ", 3 בכל פעם": the sentence's number
    else break;
  }
  if (b <= a) return [{ text: chunk, ltr: false }];
  return [{ text: chunk.slice(0, a), ltr: false }, { text: chunk.slice(a, b), ltr: true }, { text: chunk.slice(b), ltr: false }].filter((p) => p.text);
}

export function ltrRuns(text: string): TextPart[] {
  if (!HEBREW.test(text)) return [{ text, ltr: false }];
  const out: TextPart[] = [];
  const push = (p: TextPart) => { const last = out[out.length - 1]; if (last && !last.ltr && !p.ltr) last.text += p.text; else out.push({ ...p }); };
  let at = 0;
  for (const m of text.matchAll(/[^\u0590-\u05FF]+/g)) {
    if (m.index > at) push({ text: text.slice(at, m.index), ltr: false });
    cut(m[0], m.index > 0).forEach(push);
    at = m.index + m[0].length;
  }
  if (at < text.length) push({ text: text.slice(at), ltr: false });
  return out;
}
