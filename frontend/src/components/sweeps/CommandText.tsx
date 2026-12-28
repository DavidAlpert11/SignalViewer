/* A command as it is shown: each word on its own (<bdi>), the line left to right, so a column with a Hebrew name does not
   reorder the words around it. The text copied from it is the line itself - no marks are put into it. */
import { shellPieces } from "../../sweeps/commandPresets";

export function CommandText({ text }: { text: string }) {
  return <>{shellPieces(text).map((w, i) => (/^\s+$/.test(w) ? w : <bdi key={i}>{w}</bdi>))}</>;
}
