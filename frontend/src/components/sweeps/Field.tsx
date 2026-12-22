/** A text field written when it is left; it shows the stored value again after an undo (key = the value).
 *  area (SM-E19): a few wrapping lines for a long command - still one line of text: Enter writes it, as in the field;
 *  onCaret: told where the caret was when it was left (Insert puts its text there). */
export function Field({ value, onDone, label, ph, className, num, area, onCaret }: { value: string; onDone: (v: string) => void; label: string; ph?: string; className?: string; num?: boolean;
  area?: boolean; onCaret?: (at: [number, number]) => void }) {
  const cls = `su-in${num ? " num" : ""}${className ? " " + className : ""}`;
  if (area) return <textarea key={value} rows={3} className={`${cls} su-area`} defaultValue={value} aria-label={label} placeholder={ph} dir="ltr" spellCheck={false}
    onBlur={(e) => { onCaret?.([e.target.selectionStart, e.target.selectionEnd]); const v = e.target.value.replace(/\s*\n\s*/g, " "); if (v !== value) onDone(v); }}
    onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); (e.target as HTMLTextAreaElement).blur(); } }} />;
  return <input key={value} className={cls} defaultValue={value} aria-label={label} placeholder={ph}
    dir={num ? "ltr" : undefined} onBlur={(e) => { if (e.target.value !== value) onDone(e.target.value); }}
    onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }} />;
}
