/* A command as it is shown: each word on its own (<bdi>, left to right: `--name` keeps its dashes in front), so a column with a Hebrew name does not
   reorder the words around it. The text copied from it is the line itself - no marks are put into it. */
import { shellPieces } from "../../sweeps/commandPresets";

/** dim: the first word is a sample (no program typed yet). */
export function CommandText({ text, dim }: { text: string; dim?: boolean }) {
  return <>{shellPieces(text).map((w, i) => (/^\s+$/.test(w) ? w : <bdi key={i} dir="ltr" className={dim && !i ? "su-cmd-dim" : undefined}>{w}</bdi>))}</>;
}
