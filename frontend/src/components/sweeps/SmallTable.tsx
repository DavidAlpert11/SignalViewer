import type { Small } from "../../sweeps/smallTable";

/** The one small table (sweeps/smallTable.ts): red is over a limit; a cell with a combination opens it. */
export default function SmallTable({ table, title = true, onPick }: { table: Small; title?: boolean; onPick?: (set: number) => void }) {
  return (
    <div className="smt" data-testid="sw-small">
      {title && <h2>{table.title}</h2>}
      <table>
        <thead><tr><th><bdi dir="ltr">{table.corner}</bdi></th>{table.head.map((h, i) => <th key={i}><bdi>{h.text}</bdi>{h.note && <small>{h.note}</small>}</th>)}</tr></thead>
        <tbody>{table.rows.map((r, k) => <tr key={k} data-who={r.mark || r.name}><th>{r.mark && <span className={`smt-mark${r.mark.startsWith("★") ? " ok" : ""}`}>{r.mark}</span>}<bdi>{r.name}</bdi></th>
          {r.cells.map((x, i) => <td key={i} className={x.ok === false ? "bad" : ""} data-ok={x.ok === null ? undefined : x.ok ? 1 : 0}>
            {x.set !== undefined && onPick ? <button className="linklike" onClick={() => onPick(x.set!)}>{x.text}</button> : <bdi>{x.text}</bdi>}{x.note && <small>{x.star && <span className="fr-star ok">★</span>}{x.note}</small>}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}
