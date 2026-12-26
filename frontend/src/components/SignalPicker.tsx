import { useEffect, useMemo, useRef, useState } from "react";
import { tagStyle } from "../tagInk";
import { useT } from "../i18n";
import { Icon } from "../icons";
import { fuzzySort } from "../fuzzy";

export interface PickOption { id: string; label: string; group?: string; tag?: string; color?: string }   // tag / color: T46 file mark

/** What a field can do with a number typed in it: the words of the offer, and the act. */
export interface NumberTyped { say: (v: number) => string; use: (v: number) => void }

const LIMIT = 80;

/** Searchable signal chooser: replaces <select> lists that become unusable with
 *  thousands of signals. Type to filter (every word must match), arrows + Enter.
 *  MT5 (owner, 2026-12-08: "each field a smart search - just type"): typing on the closed field opens the search with
 *  what was typed; `suggest` - the words this field is about (lat / latitude for a latitude) - lists the names that
 *  have one of them first while nothing is typed. */
export default function SignalPicker({ value, options, onChange, placeholder, ariaLabel, compact, suggest, onNumber }: {
  value: string | null; options: PickOption[]; onChange: (id: string) => void;
  placeholder?: string; ariaLabel?: string; compact?: boolean; suggest?: string[]; onNumber?: NumberTyped;
}) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const [sel, setSel] = useState(0);
  const boxRef = useRef<HTMLDivElement>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  // MT5: opened by a typed letter - the caret after it, so the next letters follow
  useEffect(() => { const el = inputRef.current; if (open && el) { el.focus(); el.setSelectionRange(el.value.length, el.value.length); } }, [open]);
  const current = options.find((o) => o.id === value);

  const suggested = useMemo(() => {
    if (!suggest?.length) return new Set<string>();
    const words = new Set(suggest.map((w) => w.toLowerCase()));
    // a whole word of the name (nav.pos_x, GPS.Lat, posx): split at . / _ [ ] spaces and between a letter and a digit
    return new Set(options.filter((o) => o.label.toLowerCase().replace(/\s*\[[^\]]*\]$/, "").split(/[./_\s[\]-]+/).some((w) => words.has(w))).map((o) => o.id));
  }, [suggest, options]);
  const matches = useMemo(() => {
    const m = fuzzySort(options, (o) => o.label, q);      // signal names only
    return !q.trim() && suggested.size ? [...m.filter((o) => suggested.has(o.id)), ...m.filter((o) => !suggested.has(o.id))] : m;
  }, [q, options, suggested]);
  const shown = matches.slice(0, LIMIT);

  useEffect(() => { setSel(0); }, [q, open]);
  useEffect(() => {
    if (!open) return;
    const onDoc = (e: MouseEvent) => { if (!boxRef.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, [open]);
  useEffect(() => { listRef.current?.querySelector(".pick-item.on")?.scrollIntoView({ block: "nearest" }); }, [sel]);

  const number = onNumber && q.trim() && Number.isFinite(Number(q)) ? Number(q) : null;
  const takeNumber = () => { if (number !== null) { setOpen(false); setQ(""); onNumber!.use(number); } };
  const choose = (id: string) => { onChange(id); setOpen(false); setQ(""); };

  return (
    <div className={`picker${compact ? " compact" : ""}`} ref={boxRef}>
      <button type="button" className="picker-btn" aria-haspopup="listbox" aria-expanded={open} aria-label={ariaLabel}
        onClick={() => { if (!open) setQ(""); setOpen(!open); }}
        onKeyDown={(e) => {
          // MT5: a letter typed on the field starts the search with it (no click first); ↓ opens the list
          if (e.key.length === 1 && e.key !== " " && !e.ctrlKey && !e.metaKey && !e.altKey) { e.preventDefault(); setQ(e.key); setOpen(true); }
          else if (e.key === "ArrowDown" && !open) { e.preventDefault(); setQ(""); setOpen(true); }
        }} title={current ? `${current.label}${current.group ? ` · ${current.group}` : ""}` : undefined}>
        {current?.tag && <span className="file-tag" style={tagStyle(current.color)}>{current.tag}</span>}
        <span className="picker-val">{current ? current.label : <span className="ph">{placeholder ?? t("chooseX")}</span>}</span>
        <Icon.Chevron width={13} height={13} />
      </button>
      {open && (
        <div className="picker-pop" role="dialog">
          <input autoFocus value={q} ref={inputRef} onChange={(e) => setQ(e.target.value)} placeholder={t("searchSignals")} aria-label={t("searchSignals")}
            onKeyDown={(e) => {
              if (e.key === "Escape") { setOpen(false); e.stopPropagation(); }
              else if (e.key === "ArrowDown") { e.preventDefault(); setSel((s) => Math.min(shown.length - 1, s + 1)); }
              else if (e.key === "ArrowUp") { e.preventDefault(); setSel((s) => Math.max(0, s - 1)); }
              else if (e.key === "Enter" && number !== null && !shown.length) { e.preventDefault(); takeNumber(); }
              else if (e.key === "Enter" && shown[sel]) { e.preventDefault(); choose(shown[sel].id); }
            }} />
          <div className="picker-list" role="listbox" ref={listRef}>
            {!q.trim() && suggested.size > 0 && <p className="hint pick-suggested">{t("pickSuggested")}</p>}
            {number !== null && <button type="button" className="pick-item pick-number" onClick={takeNumber}>{onNumber!.say(number)}</button>}
            {shown.map((o, i) => (
              <button key={o.id} type="button" role="option" aria-selected={o.id === value}
                className={`pick-item${i === sel ? " on" : ""}${o.id === value ? " cur" : ""}${!q.trim() && suggested.has(o.id) ? " sug" : ""}`}
                onMouseEnter={() => setSel(i)} onClick={() => choose(o.id)}>
                {o.tag && <span className="file-tag" style={tagStyle(o.color)}>{o.tag}</span>}
                <span className="nm">{o.label}</span>{o.group && <span className="grp">{o.group}</span>}
              </button>
            ))}
            {!matches.length && <p className="hint pick-more">{t("noMatches", { q })}</p>}
            {matches.length > LIMIT && <p className="hint pick-more">{t("moreMatches", { n: matches.length - LIMIT })}</p>}
          </div>
        </div>
      )}
    </div>
  );
}
