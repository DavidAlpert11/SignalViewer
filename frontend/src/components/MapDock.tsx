import { useEffect, useRef, type ReactNode } from "react";

/* R48-E1: see useSmallPane.ts - on a small pane each card is a one-line chip that opens on click, one at a time. */

/** A dock card: shown as it is on a big pane; on a small one a one-line chip (`label`) that opens it on click. */
export function DockCard({ id, label, small, openId, setOpenId, children }: {
  id: string; label: ReactNode; small: boolean; openId: string | null; setOpenId: (id: string | null) => void; children: ReactNode;
}) {
  const body = useRef<HTMLDivElement>(null);
  const open = small && openId === id;
  useEffect(() => { if (open) body.current?.scrollIntoView({ block: "nearest" }); }, [open]);   // the dock scrolls on a tiny pane
  if (!small) return <>{children}</>;
  return (
    <>
      <button type="button" data-card={id} className={`dock-chip${open ? " on" : ""}`} aria-expanded={open} onClick={() => setOpenId(open ? null : id)}>
        <span className="dock-chip-label">{label}</span><span className={`caret-mark${open ? " up" : ""}`} aria-hidden="true" />
      </button>
      {open && <div ref={body} className="dock-open">{children}</div>}
    </>
  );
}
