/* A name offered in a save dialog, made from something the user typed for another purpose (a study's title such as
   "PID in wind: an exe per run"): the characters Windows refuses in a file name (< > : " / \ | ? * and control
   characters) become " -" or "_", and the dots / spaces Windows drops at the end go - so the name offered saves as it
   is on every system (the owner, 2026-12-14: "the save file name includes invalid characters"). */
export function safeFileName(name: string): string {
  const out = name
    .replace(/\s*:\s*/g, " - ")                         // "PID in wind: an exe" -> "PID in wind - an exe"
    .replace(/[<>"/\\|?*]/g, "_")
    .replace(/./gs, (c) => (c.charCodeAt(0) < 32 ? "_" : c))   // control characters (a tab, a new line)
    .replace(/\s+/g, " ")
    .trim();
  // the extension (".svstudy.json") is kept; only the name before it loses trailing dots / spaces
  const m = /^(.*?)((?:\.[A-Za-z0-9]+)*)$/.exec(out)!;
  const stem = m[1].replace(/[. ]+$/, "");
  return stem ? stem + m[2] : out.replace(/^[. ]+|[. ]+$/g, "");
}
