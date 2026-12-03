"""Numerical reference for r7e. It does not produce or alter a SAC workflow."""
from dataclasses import dataclass
from math import ceil, isfinite

from pkt_engine.errors import EngineError
from pkt_engine.parametric_geometry import Face, first_valid, query_horizontal_intersection

MAX_STEPS = 30
MARK_POINT = 'InicioEmbutimento'


@dataclass(frozen=True)
class PlatformSolution:
    step: int | None
    p500: tuple[float, float] | None
    p72: tuple[float, float] | None
    codigo_p99: str
    fallback_height: float | None


def select_platform(faces, surface, fixed_height, codigo_p99, *, distance=2.0, direction=1):
    """Test top-down faces independent of final wall height.

    For fixed-height fallback, the numerical reference returns just the height;
    the base workflow determines the corresponding geometry and target priorities.
    """
    if not isfinite(fixed_height) or fixed_height < 0 or not isinstance(codigo_p99, str):
        raise EngineError('Expected nonnegative fixed height and a String code')
    if not isfinite(distance) or distance < 0 or direction not in (-1, 1):
        raise EngineError('Invalid platform distance or direction')
    if len(faces) > MAX_STEPS:
        raise EngineError('The r7e search is limited to 30 faces')
    previous = float('inf')
    for face in faces:
        if not isinstance(face, Face) or not all(map(isfinite, (face.x, face.bottom, face.top))):
            raise EngineError('Expected finite vertical faces')
        if face.top < face.bottom or face.top > previous:
            raise EngineError('Faces must be supplied top-down with valid elevation bounds')
        previous = face.top

    def query(item):
        index, face = item
        p72 = query_horizontal_intersection(face, distance, surface, direction=direction)
        if p72 is None:
            return None
        return PlatformSolution(index, (face.x+direction*distance, p72[1]), p72, codigo_p99, None)

    return first_valid(enumerate(faces, 1), query,
                       PlatformSolution(None, None, None, codigo_p99, fixed_height))


def minimum_embedment(useful_height):
    """Minimum floor specified for r7e. Block-specific rules belong to the base."""
    if not isfinite(useful_height) or useful_height < 0:
        raise EngineError('Useful height must be finite and nonnegative')
    return max(0.40, 0.10*useful_height)


def profile_courses(exposed_height, block_height):
    """Return full courses to the profile and additional buried half courses."""
    if not isfinite(block_height) or block_height <= 0:
        raise EngineError('Block height must be finite and positive')
    minimum = minimum_embedment(exposed_height)
    exposed = ceil(round(exposed_height/block_height, 9))
    credited = max(0.0, exposed*block_height-exposed_height)
    buried = ceil(round(max(0.0, minimum-credited)/(block_height/2), 9))
    return exposed, buried


def profile_platform(profile_elevation, block_height, advance, horizontal_hit, *, direction=1, fallback_width=2.0):
    """Keep the profile elevation, using project width when there is no outward hit."""
    if (not all(map(isfinite, (profile_elevation, block_height, advance)))
            or block_height <= 0 or advance < 0 or direction not in (-1, 1)):
        raise EngineError('Invalid profile platform dimensions')
    if fallback_width is not None and (not isfinite(fallback_width) or fallback_width < 0):
        raise EngineError('Invalid fallback platform width')
    if not -MAX_STEPS*block_height <= profile_elevation < 0:
        return None
    course, _ = profile_courses(-profile_elevation, block_height)
    face_x = direction*(course-1)*advance
    outer_x = horizontal_hit(face_x, profile_elevation, direction) if horizontal_hit is not None else None
    if outer_x is None or not isfinite(outer_x) or direction*(outer_x-face_x) <= 0.000001:
        if not fallback_width:
            return None
        outer_x = face_x + direction*fallback_width
    return PlatformSolution(course, (outer_x, profile_elevation), (face_x, profile_elevation),
                            'E99' if direction < 0 else 'D99', None)
