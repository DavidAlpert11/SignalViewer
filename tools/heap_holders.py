"""Who holds it: the way from the page's roots to each object of a heap snapshot that a test found still in memory.

    from heap_holders import holders
    print("\\n".join(holders(cdp)))         # by default the WebGL contexts that measure_maps.PROBE counted

`cdp`: a CDP session of the page. Some seconds and a few hundred MB: for a check that has failed already, or by hand.
"""
import json
from collections import deque


def snapshot(cdp) -> dict:
    parts: list[str] = []
    take = lambda e: parts.append(e["chunk"])                          # noqa: E731
    cdp.on("HeapProfiler.addHeapSnapshotChunk", take)
    try:
        cdp.send("HeapProfiler.takeHeapSnapshot", {"reportProgress": False})
    finally:
        cdp.remove_listener("HeapProfiler.addHeapSnapshotChunk", take)
    return json.loads("".join(parts))


def ways(snap: dict, mark: str) -> list[str]:
    """The shortest way from the roots to each object that has a property named `mark`, weak ones aside; one line each."""
    meta, strings, nodes, edges = snap["snapshot"]["meta"], snap["strings"], snap["nodes"], snap["edges"]
    nf, ef = meta["node_fields"], meta["edge_fields"]
    NF, EF, name, count = len(nf), len(ef), nf.index("name"), nf.index("edge_count")
    ty, lab, to = ef.index("type"), ef.index("name_or_index"), ef.index("to_node")
    kinds = meta["edge_types"][ty]
    weak, numbered = kinds.index("weak"), {kinds.index(k) for k in ("element", "hidden")}
    first, at = [], 0
    for n in range(0, len(nodes), NF):
        first.append(at)
        at += nodes[n + count] * EF
    first.append(at)

    def label(e):
        v = edges[e + lab]
        return f"[{v}]" if edges[e + ty] in numbered else strings[v]
    came: dict[int, tuple[int, int] | None] = {0: None}
    line, found = deque([0]), []
    while line:
        n = line.popleft()
        for e in range(first[n // NF], first[n // NF + 1], EF):
            if edges[e + ty] == weak:
                continue
            m = edges[e + to]
            if edges[e + ty] not in numbered and strings[edges[e + lab]] == mark and n not in found:
                found.append(n)
            if m not in came:
                came[m] = (n, e)
                line.append(m)
    out = []
    for n in found:
        way, k = [], n
        while came[k]:
            p, e = came[k]                                             # type: ignore[misc]
            way.append(f"{label(e)}: {strings[nodes[k + name]][:60]}")
            k = p
        out.append(" > ".join(reversed(way)))
    return out


def holders(cdp, mark: str = "__svCounted") -> list[str]:
    return ways(snapshot(cdp), mark)
