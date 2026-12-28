/* What a button of the Run screen opened under the title, with its way back. */
import { useT } from "../../i18n";
import { Icon } from "../../icons";

export function Opened({ title, className, onClose, children }: { title: string; className: string; onClose: () => void; children: React.ReactNode }) {
  const t = useT();
  return (
    <section className={`card rm-panel ${className}`} aria-label={title} onKeyDown={(e) => { if (e.key === "Escape" && !e.defaultPrevented) { e.preventDefault(); e.stopPropagation(); onClose(); } }} ref={(el) => { if (el && !el.dataset.seen) { el.dataset.seen = "1"; el.scrollIntoView({ block: "nearest" }); } }}>
      <div className="rm-head"><b className="card-title">{title}</b><span className="spacer" />
        <button className="iconbtn sm rm-close" title={t("rxClose")} aria-label={t("rxClose")} onClick={onClose}><Icon.X width={13} height={13} /></button></div>
      {children}
    </section>);
}
