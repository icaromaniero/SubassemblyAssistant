"""Axis-aligned boxes and deterministic connector routing for Flowchart layout."""
from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import pairwise
from math import inf

from .errors import EngineError


@dataclass(frozen=True)
class Box:
    x: float
    y: float
    width: float
    height: float

    @property
    def right(self):
        return self.x + self.width

    @property
    def bottom(self):
        return self.y + self.height

    @property
    def center(self):
        return self.x + self.width/2, self.y + self.height/2

    def move(self, dx, dy):
        return Box(self.x+dx, self.y+dy, self.width, self.height)

    def overlaps(self, other):
        return (self.x < other.right and other.x < self.right
                and self.y < other.bottom and other.y < self.bottom)

    def padded(self, amount):
        return Box(self.x-amount, self.y-amount, self.width+2*amount, self.height+2*amount)

    def intersects(self, a, b):
        """Check whether a segment enters the box interior."""
        if a[0] == b[0]:
            return self.x < a[0] < self.right and max(a[1], b[1]) > self.y and min(a[1], b[1]) < self.bottom
        if a[1] == b[1]:
            return self.y < a[1] < self.bottom and max(a[0], b[0]) > self.x and min(a[0], b[0]) < self.right
        lower, upper = 0.0, 1.0
        for start, end, lo, hi in zip(a, b, (self.x, self.y), (self.right, self.bottom)):
            first, last = sorted(((lo-start)/(end-start), (hi-start)/(end-start)))
            lower, upper = max(lower, first), min(upper, last)
        return lower < upper

    def on_perimeter(self, point):
        x, y = point
        tol = 1e-7
        column = self.x-tol <= x <= self.right+tol
        row = self.y-tol <= y <= self.bottom+tol
        return (column and min(abs(y-self.y), abs(y-self.bottom)) <= tol
                or row and min(abs(x-self.x), abs(x-self.right)) <= tol)


def compact(points):
    result = []
    for point in points:
        if result and result[-1] == point:
            continue
        if len(result) > 1:
            a, b = result[-2:]
            if any(a[i] == b[i] == point[i] and min(a[1-i], point[1-i]) <= b[1-i] <= max(a[1-i], point[1-i])
                   for i in (0, 1)):
                result.pop()
        result.append(point)
    return tuple(result)


def _distance(a, b):
    return abs(a[0]-b[0]) + abs(a[1]-b[1])


def _clear(a, b, obstacles):
    return not any(box.intersects(a, b) for box in obstacles)


def find_route(start, end, obstacles):
    """Find an orthogonal route through the visibility grid of obstacle boundaries."""
    sx, sy = start
    ex, ey = end
    middle = (sy+ey)/2
    candidates = [
        (start, (sx, middle), (ex, middle), end),
        (start, (sx, ey), end),
        (start, (ex, sy), end),
    ]
    for points in candidates:
        if all(_clear(a, b, obstacles) for a, b in pairwise(points)):
            return compact(points)

    xs = sorted({sx, ex} | {x for box in obstacles for x in (box.x, box.right)})
    ys = sorted({sy, ey} | {y for box in obstacles for y in (box.y, box.bottom)})
    source = (xs.index(sx), ys.index(sy), 0)
    destination = (xs.index(ex), ys.index(ey))
    queue = [(_distance(start, end), 0, source)]
    previous = {}
    best = {source: 0}
    while queue:
        _, cost, state = heappop(queue)
        if cost != best[state]:
            continue
        i, j, direction = state
        a = xs[i], ys[j]
        if (i, j) == destination:
            points = [a]
            while state != source:
                state = previous[state]
                points.append((xs[state[0]], ys[state[1]]))
            return compact(reversed(points))
        for k, l, axis in ((i, j-1, 1), (i-1, j, 2), (i, j+1, 1), (i+1, j, 2)):
            if not (0 <= k < len(xs) and 0 <= l < len(ys)):
                continue
            b = xs[k], ys[l]
            next_state = k, l, axis
            next_cost = cost+_distance(a, b)+(8 if direction and direction != axis else 0)
            if next_cost >= best.get(next_state, inf) or not _clear(a, b, obstacles):
                continue
            best[next_state] = next_cost
            previous[next_state] = state
            heappush(queue, (next_cost+_distance(b, end), next_cost, next_state))
    raise EngineError(f'No orthogonal route between {start} and {end}')
