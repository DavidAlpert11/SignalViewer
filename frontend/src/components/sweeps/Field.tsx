import type { Ref } from "react";

/** A text field written when it is left; it shows the stored value again after an undo (key = the value).
 *  area (SM-E19): a few wrapping lines for a long command - still one line of text: Enter writes it, as in the field. */
export function Field({ value, onDone, label, ph, className, num, area, boxRef }: { value: string; onDone: (v: string) => void; label: string; ph?: string; className?: string; num?: boolean;
  area?: boolean; boxRef?: Ref<HTMLTextAreaElement> }) {
  const cls = `su-in${num ? " num" : ""}${className ? " " + className : ""}`;
  if (area) return <textarea key={value} ref={boxRef} rows={3} className={`${cls} su-area`} defaultValue={value} aria-label={label} placeholder={ph} dir="ltr" spellCheck={false}
    onBlur={(e) => { const v = e.target.value.replace(/\s*\n\s*/g, " "); if (v !== value) onDone(v); }}
    onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); (e.target as HTMLTextAreaElement).blur(); } }} />;
  return <input key={value} className={cls} defaultValue={value} aria-label={label} placeholder={ph}
    dir={num ? "ltr" : undefined} onBlur={(e) => { if (e.target.value !== value) onDone(e.target.value); }}
    onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }} />;
}
