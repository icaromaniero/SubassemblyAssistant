"""Reusable numeric reference operations. No SAC or engineering policy here."""
from dataclasses import dataclass
from math import isfinite

from .errors import EngineError


@dataclass(frozen=True)
class Face:
    x: float
    bottom: float
    top: float


def numbered_code(prefix, index, width=0):
    if type(index) is not int or not 0 <= index <= 1_000_000 or not 0 <= width <= 12:
        raise EngineError('Code numbering requires a nonnegative integer and width from 0 to 12')
    return prefix+str(index).zfill(width)


def first_valid(candidates, query, fallback):
    """Evaluate candidates lazily in order. None represents an invalid solution."""
    for candidate in candidates:
        result = query(candidate)
        if result is not None:
            return result
    return fallback


def horizontal_intersection(face, elevation, *, tolerance=1e-9):
    """Intersect a horizontal line with a bounded vertical segment."""
    if not all(map(isfinite, (face.x, face.bottom, face.top, tolerance))):
        raise EngineError('Face and tolerance must be finite')
    if face.bottom > face.top or tolerance < 0:
        raise EngineError('Invalid vertical face bounds or tolerance')
    if elevation is None or not isfinite(elevation):
        return None
    if face.bottom-tolerance <= elevation <= face.top+tolerance:
        return face.x, min(face.top, max(face.bottom, elevation))
    return None


def query_horizontal_intersection(face, distance, surface, *, direction=1):
    """Query the optional surface once at the offset and intersect the face."""
    if direction not in (-1, 1) or not isfinite(distance) or distance < 0:
        raise EngineError('Invalid surface query offset or direction')
    elevation = surface(face.x+direction*distance) if surface is not None else None
    return horizontal_intersection(face, elevation)
