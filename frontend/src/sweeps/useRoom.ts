import { useLayoutEffect, useState } from "react";

/** Room for the kinds as columns beside the values and the limits: the table's own width, whatever stands beside it. In
 *  less, the list of RoleSelect. The ref goes on the table's wrap. */
export function useRoom(min: number): [(el: HTMLDivElement | null) => void, boolean] {
  const [el, ref] = useState<HTMLDivElement | null>(null);
  const [wide, setWide] = useState(true);
  useLayoutEffect(() => {
    if (!el) return;
    const read = () => { if (el.clientWidth) setWide(el.clientWidth >= min); };
    read();
    const o = new ResizeObserver(read);
    o.observe(el);
    return () => o.disconnect();
  }, [el, min]);
  return [ref, wide];
}
