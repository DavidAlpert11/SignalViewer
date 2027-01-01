/* What must be said on the map's picture, and which of it stands in the row when there is little room (MapNotes.tsx) */
export interface Note { key: string; text: string; /** in few words, where there is no room */ brief?: string; /** never behind the press */ keep?: boolean; title?: string; go?: () => void; /** goes on with the one before it: no dot between them */ more?: boolean; strong?: boolean }

/** Which of the notes stand in the row at this step of making room: all as they are, then the brief words, then one less at each step, the last first. */
export function notesAt(notes: Note[], step: number): { row: Note[]; away: Note[]; last: boolean } {
  const brief = notes.some((n) => n.brief), less = Math.max(0, step - (brief ? 1 : 0)), may = notes.filter((n, i) => i > 0 && !n.keep), away = new Set(may.slice(Math.max(0, may.length - less)));
  return { row: notes.filter((n) => !away.has(n)).map((n) => (brief && step > 0 && n.brief ? { ...n, text: n.brief, title: n.title ?? n.text } : n)), away: notes.filter((n) => away.has(n)), last: less >= may.length };
}
