/* The guide pages' text as the app uses it (GuideDialog): kept apart from the dialog so the component file exports
   components only. */

/** The page as the app shows it: without the docs site's front matter, and without the line that points to the page in
 *  the other language and to where it is in the app ("(Hebrew: … Inside the app: …)") - the app shows the page in its
 *  own language, and the reader is already there. */
export function forTheApp(md: string): string {
  return md.replace(/^---\n[\s\S]*?\n---\n/, "").replace(/ ?\((?:Hebrew|English|באנגלית|בעברית):[\s\S]*?\*\)/, "");
}

/** a heading's anchor as the docs site makes it (MkDocs' toc: lower case, no punctuation, spaces to "-") */
export const guideSlug = (s: string) => s.replace(/[`*]/g, "").toLowerCase().replace(/[^\p{L}\p{N}_\s-]/gu, "").trim().replace(/\s+/g, "-");
