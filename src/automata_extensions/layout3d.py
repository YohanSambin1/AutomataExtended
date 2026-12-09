"""Panda3D-free part of the 3D view: graph description and force-directed layout."""

from __future__ import annotations

import math
import random
import unicodedata
from dataclasses import dataclass
from typing import Dict, Hashable, Iterable, List, Optional, Sequence, Tuple

Vec3 = Tuple[float, float, float]
State = Hashable


@dataclass(frozen=True)
class GraphData:
    """Everything the 3D scene needs to know about an automaton.

    ``edges`` maps ``(source, target)`` to the labels of the parallel transitions
    (``""`` for ε); ``names`` gives the text displayed on each state.
    """

    states: Tuple[State, ...]
    initial: State
    finals: frozenset
    edges: Dict[Tuple[State, State], List[str]]
    names: Dict[State, str]


def ascii_label(text: str) -> str:
    """Panda3D's built-in font has no Greek or maths glyphs: transliterate to ASCII.

    ``ε`` becomes ``eps``, ``∅`` becomes ``{}`` and ``→`` becomes ``->``; other
    non-ASCII characters are reduced to their closest ASCII form (or ``?``).

    Complexity
    ----------
    O(len(text)).
    """
    text = text.replace("ε", "eps").replace("∅", "{}").replace("λ", "eps").replace("→", "->")
    out = []
    for ch in text:
        if ord(ch) < 128:
            out.append(ch)
        else:
            folded = unicodedata.normalize("NFKD", ch).encode("ascii", "ignore").decode()
            out.append(folded or "?")
    return "".join(out)


def force_layout_3d(
    nodes: Sequence[State],
    edges: Iterable[Tuple[State, State]],
    seed: int = 0,
    iterations: Optional[int] = None,
    edge_length: float = 2.8,
    min_gap: float = 1.9,
    anchor: Optional[State] = None,
) -> Dict[State, Vec3]:
    """Fruchterman–Reingold layout in 3D, deterministic for a given ``seed``.

    Every pair of nodes repels with force ``k²/d`` and every edge attracts its two
    ends with ``d²/k`` (``k = 1``); displacements are capped by a temperature that
    cools linearly. Nodes start on a Fibonacci sphere in the given order, so the same
    automaton always gives the same picture. The result is centred on the origin,
    rotated so its longest direction is the X axis (the first node on the left), and
    scaled so that the median edge has length ``edge_length`` without any two nodes
    closer than ``min_gap``.

    Parameters
    ----------
    nodes:
        Nodes in a fixed order (the caller sorts them).
    edges:
        Pairs of nodes (direction is ignored, loops are skipped).
    seed:
        Seeds the small random jitter of the initial positions.
    iterations:
        Number of force iterations (default: 250 for small graphs, fewer for big ones).
    edge_length:
        Typical (median) edge length in scene units.
    min_gap:
        Minimum distance between two nodes (spheres have radius 0.42).
    anchor:
        Node placed on the negative-X (left) side, e.g. the initial state
        (default: the first node).

    Complexity
    ----------
    O(iterations·(n² + |E|)).
    """
    nodes = list(nodes)
    n = len(nodes)
    if n == 0:
        return {}
    if n == 1:
        return {nodes[0]: (0.0, 0.0, 0.0)}
    rng = random.Random(seed)
    index = {v: i for i, v in enumerate(nodes)}
    spring = {
        (min(index[a], index[b]), max(index[a], index[b]))
        for a, b in edges
        if a != b and a in index and b in index
    }
    radius = max(1.0, n ** (1 / 3))
    golden = math.pi * (3 - math.sqrt(5))
    pos: List[List[float]] = []
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n
        r = math.sqrt(max(0.0, 1 - z * z))
        a = golden * i
        pos.append(
            [
                radius * r * math.cos(a) + rng.uniform(-0.05, 0.05),
                radius * r * math.sin(a) + rng.uniform(-0.05, 0.05),
                radius * z + rng.uniform(-0.05, 0.05),
            ]
        )
    steps = iterations if iterations is not None else int(max(40, min(250, 60000 / (n * n))))
    temperature = 0.35 * radius
    for step in range(steps):
        disp = [[0.0, 0.0, 0.0] for _ in range(n)]
        for i in range(n):
            for j in range(i + 1, n):
                dx, dy, dz = (pos[i][c] - pos[j][c] for c in range(3))
                d2 = dx * dx + dy * dy + dz * dz
                if d2 < 1e-12:
                    dx, dy, dz, d2 = rng.uniform(-1e-3, 1e-3), 1e-3, 1e-3, 2e-6
                d = math.sqrt(d2)
                f = 1.0 / d2  # repulsion k²/d, divided by d to get the unit vector below
                for c, delta in enumerate((dx, dy, dz)):
                    disp[i][c] += delta * f
                    disp[j][c] -= delta * f
        for i, j in spring:
            dx, dy, dz = (pos[i][c] - pos[j][c] for c in range(3))
            d = math.sqrt(dx * dx + dy * dy + dz * dz) or 1e-9
            for c, delta in enumerate((dx, dy, dz)):  # attraction d²/k, i.e. d·delta/d
                disp[i][c] -= delta * d
                disp[j][c] += delta * d
        for i in range(n):
            length = math.sqrt(sum(c * c for c in disp[i])) or 1e-9
            cap = min(length, temperature)
            for c in range(3):
                pos[i][c] += disp[i][c] / length * cap
        temperature = 0.35 * radius * (1 - (step + 1) / steps)
    centre = [sum(p[c] for p in pos) / n for c in range(3)]
    pts = [tuple(p[c] - centre[c] for c in range(3)) for p in pos]
    pts = _align_to_principal_axes(pts, first=index[anchor] if anchor in index else 0)
    closest = min(math.dist(pts[i], pts[j]) for i in range(n) for j in range(i + 1, n))
    lengths = sorted(math.dist(pts[i], pts[j]) for i, j in spring)
    scale = min_gap / closest if closest > 1e-9 else 1.0
    if lengths and lengths[len(lengths) // 2] > 1e-9:
        scale = edge_length / lengths[len(lengths) // 2]  # typical edge = edge_length
        if closest * scale < min_gap:  # ...but never let two nodes get closer than min_gap
            scale = min_gap / closest
    return {nodes[i]: (pts[i][0] * scale, pts[i][1] * scale, pts[i][2] * scale) for i in range(n)}


def _jacobi_eigen(matrix: List[List[float]]) -> Tuple[List[float], List[List[float]]]:
    """Eigenvalues and eigenvectors (as columns) of a symmetric 3×3 matrix (Jacobi rotations)."""
    a = [row[:] for row in matrix]
    v = [[1.0 if i == j else 0.0 for j in range(3)] for i in range(3)]
    for _ in range(60):
        if sum(a[i][j] ** 2 for i in range(3) for j in range(i + 1, 3)) < 1e-20:
            break
        for p in range(2):
            for q in range(p + 1, 3):
                if abs(a[p][q]) < 1e-15:
                    continue
                theta = (a[q][q] - a[p][p]) / (2 * a[p][q])
                t = (1.0 if theta >= 0 else -1.0) / (abs(theta) + math.sqrt(theta * theta + 1))
                c = 1 / math.sqrt(t * t + 1)
                s = t * c
                for k in range(3):
                    a[k][p], a[k][q] = c * a[k][p] - s * a[k][q], s * a[k][p] + c * a[k][q]
                for k in range(3):
                    a[p][k], a[q][k] = c * a[p][k] - s * a[q][k], s * a[p][k] + c * a[q][k]
                for k in range(3):
                    v[k][p], v[k][q] = c * v[k][p] - s * v[k][q], s * v[k][p] + c * v[k][q]
    return [a[i][i] for i in range(3)], v


def _align_to_principal_axes(
    points: List[Tuple[float, ...]], first: int = 0
) -> List[Tuple[float, ...]]:
    """Rotate centred points so the longest direction is X, then Y, then Z.

    The sign is fixed for reproducibility: the ``first`` point (the initial state) ends
    up on the negative-X side, and the rotation is proper (no mirror image).
    """
    n = len(points)
    cov = [[sum(p[i] * p[j] for p in points) / n for j in range(3)] for i in range(3)]
    values, vectors = _jacobi_eigen(cov)
    order = sorted(range(3), key=lambda k: -values[k])
    axes = [[vectors[r][k] for r in range(3)] for k in order]  # three orthonormal rows
    if sum(points[first][c] * axes[0][c] for c in range(3)) > 0:
        axes[0] = [-x for x in axes[0]]
    y_coords = [sum(p[c] * axes[1][c] for c in range(3)) for p in points]
    if y_coords[max(range(n), key=lambda i: abs(y_coords[i]))] < 0:
        axes[1] = [-x for x in axes[1]]
    a0, a1 = axes[0], axes[1]
    axes[2] = [
        a0[1] * a1[2] - a0[2] * a1[1],
        a0[2] * a1[0] - a0[0] * a1[2],
        a0[0] * a1[1] - a0[1] * a1[0],
    ]
    return [tuple(sum(p[c] * ax[c] for c in range(3)) for ax in axes) for p in points]


def scene_radius(positions: Dict[State, Vec3]) -> float:
    """Distance from the origin to the farthest node (0 for an empty layout).

    Complexity
    ----------
    O(n).
    """
    return max((math.sqrt(x * x + y * y + z * z) for x, y, z in positions.values()), default=0.0)
