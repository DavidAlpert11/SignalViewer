/* MS-1: small helpers of the notes about a change in the middle of a study (components/sweeps/MidStudyNotes.tsx). */

/** Rounds as "1-3, 5". */
export function roundsText(rs: number[]): string {
  const out: string[] = [];
  for (let i = 0; i < rs.length; i++) {
    let j = i;
    while (j + 1 < rs.length && rs[j + 1] === rs[j] + 1) j++;
    out.push(j > i ? `${rs[i]}-${rs[j]}` : String(rs[i]));
    i = j;
  }
  return out.join(", ");
}

/** A value as typed: a number when it reads as one; null when empty. */
export const typed = (v: string): number | string | null => (v.trim() === "" ? null : Number.isFinite(Number(v)) ? Number(v) : v.trim());

/** The value of an input written in the command as it is: `gain 0.8`, `-gain 0.8`, `--gain=0.8`, `../model.xml:gain 0.8`. */
export function inCommand(submit: string[] | undefined, name: string): string | null {
  const num = /^[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?$/;
  for (const [i, a] of (submit ?? []).entries()) {
    const own = a.slice(a.lastIndexOf(":") + 1).replace(/^-+/, ""), next = submit![i + 1] ?? "";
    if (own === name && num.test(next)) return next;
    if (own.startsWith(`${name}=`) && num.test(own.slice(name.length + 1))) return own.slice(name.length + 1);
  }
  return null;
}
