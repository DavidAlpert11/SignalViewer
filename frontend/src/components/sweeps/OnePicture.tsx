/* The one picture of Results, drawn to its room (sweeps/picture.ts): a point under the mouse says which combination it is, a
   click opens it. */
import { useEffect, useMemo, useRef, useState } from "react";
import { useT } from "../../i18n";
import { useApp } from "../../store";
import { drawPicture, nearest, scalesOf, type Picture } from "../../sweeps/picture";

const ink = (name: string) => `var(--${name})`;

export default function OnePicture({ picture, label, height, tip, onPick, waiting }: { /** runs are still to come: a value with none has no result yet - not "did not come back" */ waiting?: boolean; picture: Picture; label: string; height?: number; tip?: (i: number) => string; onPick?: (i: number) => void }) {
  const t = useT();
  const theme = useApp((s) => s.theme);
  const box = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ w: 0, h: 0, px: 13 });
  const [at, setAt] = useState<{ i: number; x: number; y: number } | null>(null);
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const read = () => setSize({ w: Math.round(el.clientWidth), h: Math.round(height ?? el.clientHeight), px: parseFloat(getComputedStyle(document.documentElement).fontSize) || 13 });
    const o = new ResizeObserver(read);
    o.observe(el); read();
    return () => o.disconnect();
  }, [height]);
  const svg = useMemo(() => (size.w > 40 && size.h > 40 ? drawPicture(picture, { ...size, ink, words: { limit: t("rvLimitLine"), lost: t(waiting || picture.kind === "xy" && picture.blank ? "rvBlank" : "rvLost") } }) : ""), [picture, waiting, size, t]);
  const find = (e: React.MouseEvent) => {
    if (picture.kind !== "xy" || !box.current) return -1;
    const r = box.current.getBoundingClientRect();
    return nearest(picture, scalesOf(picture, size.w, size.h, size.px), e.clientX - r.left, e.clientY - r.top);
  };
  return (
    <div className="op" ref={box} dir="ltr" role="img" aria-label={label} data-theme-of={theme} style={height ? { height } : undefined}
      onMouseMove={tip ? (e) => { const i = find(e), r = box.current!.getBoundingClientRect(); setAt(i < 0 ? null : { i, x: e.clientX - r.left, y: e.clientY - r.top }); } : undefined}
      onMouseLeave={() => setAt(null)} onClick={onPick ? (e) => { const i = find(e); if (i >= 0) onPick(i); } : undefined}>
      <div className="op-draw" dangerouslySetInnerHTML={{ __html: svg }} />
      {at && tip && <span className="op-tip" style={at.x > size.w / 2 ? { right: size.w - at.x + 12, top: at.y - 10 } : { left: at.x + 12, top: at.y - 10 }}>{tip(at.i)}</span>}
    </div>
  );
}
