"""Four-way routes on an observed board.

Python port of Voice Inbox's findWay in live-engine/prelude.mjs, 9cad5c6.
See THIRD_PARTY_NOTICES.md. The reachability and escape tests are local to ZeroDive.
"""
from __future__ import annotations

from collections import deque
from typing import NamedTuple

SIDES = ((0, -1, "up"), (1, 0, "right"), (0, 1, "down"), (-1, 0, "left"))


class Step(NamedTuple):
    c: int
    r: int
    key: str


def _search(cells, start, to, free, *, explore=False):
    """Breadth-first search with the same clockwise tie breaking as findWay."""
    rows, cols = len(cells), len(cells[0]) if cells else 0
    if not (0 <= start[0] < cols and 0 <= start[1] < rows) or any(len(row) != cols for row in cells):
        raise ValueError("expected a rectangular grid and an in-bounds start")
    kinds = free if isinstance(free, (list, tuple, set, frozenset)) else (free,)
    def target(x, y):
        return to(x, y, cells[y][x]) if callable(to) else (x, y) == to

    start = tuple(start)
    queue, came = deque([start]), {start: None}
    end, far, depth = None, start, 0
    while queue:
        c, r = far = queue.popleft()
        if to is not None and end is None and target(c, r):
            end = far
            if not explore:
                break
        for dc, dr, key in SIDES:
            x, y = c + dc, r + dr
            if not (0 <= x < cols and 0 <= y < rows) or (x, y) in came:
                continue
            kind = cells[y][x]
            if (free(kind, x, y) if callable(free) else kind in kinds) or (to is not None and target(x, y)):
                came[x, y] = c, r, key
                queue.append((x, y))
    if to is None and len(came) > 1:
        end = far
    if explore:
        p = far
        while came[p]:
            p = came[p][:2]
            depth += 1
    if end is None:
        return None, len(came), depth
    route = []
    while end != start:
        x, y, key = came[end]
        route.append(Step(*end, key))
        end = x, y
    route.reverse()
    return route, len(came), depth


def find_way(cells, start, to=None, free=0):
    """Steps to a cell, a matching predicate or the farthest free cell. None if unreachable."""
    return _search(cells, start, to, free)[0]


def steer(head, goal, body, way, wide, high, walls=()):
    """Check escape space as well as path length before committing to a turn."""
    if not (0 < wide <= 256 and 0 < high <= 256) or goal in walls or goal in body:
        return None
    cells = [[0] * wide for _ in range(high)]
    for x, y in (*body, *walls, head):
        if 0 <= x < wide and 0 <= y < high:
            cells[y][x] = 1
    options = []
    for dx, dy, _ in SIDES:
        step = dx, dy
        if way and step == (-way[0], -way[1]):
            continue
        x, y = first = head[0] + dx, head[1] + dy
        if not (0 <= x < wide and 0 <= y < high) or cells[y][x]:
            continue
        path, space, depth = _search(cells, first, goal, 0, explore=True)
        # The old body can move away. The last part of the route will still
        # be occupied when the head arrives and the body grows by one cell.
        safe = space >= max(2, len(body))
        if path is not None:
            occupied = set(([first] + [s[:2] for s in path])[-len(body)-1:])
            exits = ((goal[0] + a, goal[1] + b) for a, b, _ in SIDES)
            escape = any(0 <= a < wide and 0 <= b < high and (a, b) not in occupied and not cells[b][a] for a, b in exits)
        else:
            escape = False
        rank = (safe, escape, -len(path) if escape else 0, step == way if escape else False, space, depth, step == way)
        options.append((rank, step))
    return max(options, key=lambda pair: pair[0])[1] if options else None
