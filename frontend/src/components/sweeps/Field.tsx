/** A text field written when it is left; it shows the stored value again after an undo (key = the value). */
export function Field({ value, onDone, label, ph, className, num }: { value: string; onDone: (v: string) => void; label: string; ph?: string; className?: string; num?: boolean }) {
  return <input key={value} className={`su-in${num ? " num" : ""}${className ? " " + className : ""}`} defaultValue={value} aria-label={label} placeholder={ph}
    dir={num ? "ltr" : undefined} onBlur={(e) => { if (e.target.value !== value) onDone(e.target.value); }}
    onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }} />;
}
