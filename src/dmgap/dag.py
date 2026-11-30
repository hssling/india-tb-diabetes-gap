"""The v4 causal diagram and back-door adjustment sets (plan Task 4; docs/dag_v4.md).

d-separation is tested on the moralised ancestral graph; adjustment sets follow the back-door
criterion (no descendant of the exposure; d-separation of exposure and outcome once the
exposure's outgoing edges are removed). Sets are minimal by inclusion and built only from
observed nodes.
"""
from __future__ import annotations

from itertools import combinations

Edges = tuple[tuple[str, str], ...]

# The study diagram (State-year level). Each edge is justified in docs/dag_v4.md.
EDGES: Edges = (
    ("urban", "dm_prev"), ("urban", "prog_quality"), ("urban", "deaths"),
    ("dm_prev", "identified"), ("dm_prev", "deaths"),
    ("prog_quality", "screening_real"), ("prog_quality", "screening_recorded"),
    ("prog_quality", "linkage"), ("prog_quality", "deaths"), ("prog_quality", "deaths_dr"),
    ("prog_quality", "recording"),
    ("screening_real", "screening_recorded"), ("screening_real", "identified"),
    ("identified", "linkage"),
    ("linkage", "deaths"),
    ("hiv", "deaths"), ("hiv", "deaths_dr"),
    ("recording", "deaths"), ("recording", "deaths_dr"),
)
# screening_real is not observed; prog_quality is measured by proxies (HIV testing coverage,
# loss to follow-up; ledger pre-flight ruling).
OBSERVED = frozenset({"urban", "dm_prev", "prog_quality", "screening_recorded", "identified",
                      "linkage", "deaths", "deaths_dr", "hiv", "recording"})
# The set used in P3 (dm_prev and urban are time-invariant within the study years and are
# absorbed by State fixed effects; identified and prog_quality vary by year).
P3_ADJUST = frozenset({"identified", "prog_quality"})


def _parents(edges: Edges) -> dict[str, set[str]]:
    par: dict[str, set[str]] = {}
    for a, b in edges:
        par.setdefault(b, set()).add(a)
        par.setdefault(a, set())
    return par


def ancestors(edges: Edges, nodes: set[str]) -> set[str]:
    par = _parents(edges)
    out, todo = set(nodes), list(nodes)
    while todo:
        for p in par.get(todo.pop(), ()):
            if p not in out:
                out.add(p)
                todo.append(p)
    return out


def descendants(edges: Edges, node: str) -> set[str]:
    ch: dict[str, set[str]] = {}
    for a, b in edges:
        ch.setdefault(a, set()).add(b)
    out, todo = set(), [node]
    while todo:
        for c in ch.get(todo.pop(), ()):
            if c not in out:
                out.add(c)
                todo.append(c)
    return out


def d_separated(edges: Edges, x: str, y: str, given: set[str] | frozenset[str],
                drop_out_of: str | None = None) -> bool:
    """True if x and y are d-separated given `given` (optionally after removing the
    outgoing edges of `drop_out_of`)."""
    e = tuple((a, b) for a, b in edges if a != drop_out_of)
    keep = ancestors(e, {x, y} | set(given))
    sub = [(a, b) for a, b in e if a in keep and b in keep]
    adj: dict[str, set[str]] = {n: set() for n in keep}
    for a, b in sub:
        adj[a].add(b)
        adj[b].add(a)
    for ps in _parents(sub).values():
        for p, q in combinations(sorted(ps), 2):
            adj[p].add(q)
            adj[q].add(p)
    seen, todo = {x}, [x]
    while todo:
        for n in adj.get(todo.pop(), ()):
            if n in given or n in seen:
                continue
            if n == y:
                return False
            seen.add(n)
            todo.append(n)
    return True


def minimal_adjustment_sets(edges: Edges, exposure: str, outcome: str,
                            observed: set[str] | frozenset[str] | None = None) -> list[frozenset[str]]:
    nodes = {n for e in edges for n in e}
    obs = nodes if observed is None else set(observed)
    cand = sorted((obs & nodes) - {exposure, outcome} - descendants(edges, exposure))
    found: list[frozenset[str]] = []
    for k in range(len(cand) + 1):
        for z in combinations(cand, k):
            zs = frozenset(z)
            if any(f <= zs for f in found):
                continue
            if d_separated(edges, exposure, outcome, zs, drop_out_of=exposure):
                found.append(zs)
    return sorted(found, key=lambda s: (len(s), sorted(s)))
