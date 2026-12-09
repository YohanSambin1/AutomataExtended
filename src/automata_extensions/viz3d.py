"""3D rendering of an automaton with Panda3D (optional dependency: ``pip install panda3d``).

The scene is built with ``panda3d.core`` only (no model files, no ShowBase), so it can
be rendered either in an interactive window (:class:`Viewer3D`) or into a PNG file
without any window (:func:`render_to_png`, which falls back to Panda3D's software
renderer when no GPU is available).

States are spheres (final states get a translucent golden shell), transitions are
arrows (curved when the opposite transition exists, loops are small circles), labels
are billboards that always face the camera, and the initial state has a green arrow.
"""

from __future__ import annotations

import math
from typing import Dict, FrozenSet, Hashable, Iterable, List, Optional, Sequence, Tuple

from direct.gui.OnscreenText import OnscreenText
from direct.showbase.ShowBase import ShowBase
from panda3d.core import (
    AmbientLight,
    Camera,
    ClockObject,
    DirectionalLight,
    Filename,
    FrameBufferProperties,
    Geom,
    GeomNode,
    GeomTriangles,
    GeomVertexData,
    GeomVertexFormat,
    GeomVertexWriter,
    GraphicsEngine,
    GraphicsPipe,
    GraphicsPipeSelection,
    LineSegs,
    LPoint3,
    NodePath,
    PerspectiveLens,
    TextNode,
    TransparencyAttrib,
    WindowProperties,
    loadPrcFileData,
)

from automata_extensions.layout3d import GraphData, Vec3, ascii_label, scene_radius

BACKGROUND = (0.07, 0.08, 0.10, 1.0)
STATE_COLOR = (0.30, 0.50, 0.90, 1.0)
ACTIVE_COLOR = (1.0, 0.85, 0.15, 1.0)
SHELL_COLOR = (1.0, 0.78, 0.20, 0.32)
EDGE_COLOR = (0.78, 0.80, 0.88, 1.0)
START_COLOR = (0.30, 0.90, 0.45, 1.0)
FOV = 55.0

State = Hashable


# --------------------------------------------------------------------------- geometry
def _mesh(
    name: str,
    vertices: Sequence[Vec3],
    normals: Sequence[Vec3],
    triangles: Sequence[Tuple[int, int, int]],
) -> NodePath:
    """A lit triangle mesh (two-sided, so the winding order does not matter)."""
    vdata = GeomVertexData(name, GeomVertexFormat.get_v3n3(), Geom.UH_static)
    vdata.set_num_rows(len(vertices))
    vertex, normal = GeomVertexWriter(vdata, "vertex"), GeomVertexWriter(vdata, "normal")
    for v, n in zip(vertices, normals):
        vertex.add_data3(*v)
        normal.add_data3(*n)
    prim = GeomTriangles(Geom.UH_static)
    for a, b, c in triangles:
        prim.add_vertices(a, b, c)
    prim.close_primitive()
    geom = Geom(vdata)
    geom.add_primitive(prim)
    node = GeomNode(name)
    node.add_geom(geom)
    path = NodePath(node)
    path.set_two_sided(True)
    return path


def make_sphere(radius: float = 1.0, rings: int = 14, segments: int = 22) -> NodePath:
    """UV sphere centred on the origin.

    Complexity
    ----------
    O(rings·segments).
    """
    vertices: List[Vec3] = []
    normals: List[Vec3] = []
    for i in range(rings + 1):
        theta = math.pi * i / rings
        for j in range(segments + 1):
            phi = 2 * math.pi * j / segments
            n = (math.sin(theta) * math.cos(phi), math.sin(theta) * math.sin(phi), math.cos(theta))
            normals.append(n)
            vertices.append((n[0] * radius, n[1] * radius, n[2] * radius))
    triangles = []
    stride = segments + 1
    for i in range(rings):
        for j in range(segments):
            a, b = i * stride + j, (i + 1) * stride + j
            triangles += [(a, b, a + 1), (a + 1, b, b + 1)]
    return _mesh("sphere", vertices, normals, triangles)


def make_cone(radius: float = 0.14, height: float = 0.4, segments: int = 14) -> NodePath:
    """Arrow head: base disc at ``y = 0``, tip at ``y = height`` (it points along +Y).

    Complexity
    ----------
    O(segments).
    """
    slope = math.hypot(height, radius)
    vertices: List[Vec3] = []
    normals: List[Vec3] = []
    triangles = []
    for j in range(segments):
        a0, a1 = 2 * math.pi * j / segments, 2 * math.pi * (j + 1) / segments
        base = len(vertices)
        for angle in (a0, a1):
            vertices.append((radius * math.cos(angle), 0.0, radius * math.sin(angle)))
            normals.append(
                (height * math.cos(angle) / slope, radius / slope, height * math.sin(angle) / slope)
            )
        mid = (a0 + a1) / 2
        vertices.append((0.0, height, 0.0))
        normals.append(
            (height * math.cos(mid) / slope, radius / slope, height * math.sin(mid) / slope)
        )
        triangles.append((base, base + 1, base + 2))
        cap = len(vertices)
        vertices += [(0.0, 0.0, 0.0), vertices[base], vertices[base + 1]]
        normals += [(0.0, -1.0, 0.0)] * 3
        triangles.append((cap, cap + 1, cap + 2))
    return _mesh("cone", vertices, normals, triangles)


def _unit(v: Sequence[float]) -> Vec3:
    length = math.sqrt(sum(c * c for c in v)) or 1.0
    return (v[0] / length, v[1] / length, v[2] / length)


def _cross(a: Sequence[float], b: Sequence[float]) -> Vec3:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _add(*terms: Tuple[float, Sequence[float]]) -> Vec3:
    return tuple(sum(k * v[c] for k, v in terms) for c in range(3))  # type: ignore[return-value]


# ------------------------------------------------------------------------------ scene
class Scene3D:
    """The 3D scene graph of an automaton (``root``) and its colour state."""

    NODE_RADIUS = 0.42

    def __init__(self, graph: GraphData, positions: Dict[State, Vec3]) -> None:
        self.graph = graph
        self.positions = positions
        self.radius = scene_radius(positions) + 1.5
        coords = list(positions.values())
        # the camera orbits the centre of the bounding box, so lopsided graphs stay centred
        self.center: Vec3 = (
            tuple(  # type: ignore[assignment]
                (min(p[c] for p in coords) + max(p[c] for p in coords)) / 2 for c in range(3)
            )
            if coords
            else (0.0, 0.0, 0.0)
        )
        self.root = NodePath("automaton")
        self.spheres: Dict[State, NodePath] = {}
        self.active: FrozenSet[State] = frozenset()
        self._centroid_dir = {
            q: _unit(p) if any(p) else (0.0, 0.0, 1.0) for q, p in positions.items()
        }
        for q in graph.states:
            self._build_state(q)
        self._build_edges()
        self._build_start_arrow()

    # ------------------------------------------------------------------ states
    def _build_state(self, state: State) -> None:
        x, y, z = self.positions[state]
        r = self.NODE_RADIUS
        node = self.root.attach_new_node(f"state-{self.graph.names[state]}")
        node.set_pos(x, y, z)
        sphere = make_sphere(r).copy_to(node)
        sphere.set_color(*STATE_COLOR)
        self.spheres[state] = sphere
        if state in self.graph.finals:
            shell = make_sphere(r * 1.32).copy_to(node)
            shell.set_color(*SHELL_COLOR)
            shell.set_transparency(TransparencyAttrib.M_alpha)
            shell.set_depth_write(False)
        self._label(self.graph.names[state], (x, y, z + r * 1.55), 0.34, parent=self.root)

    def _label(self, text: str, position: Vec3, scale: float, parent: NodePath) -> NodePath:
        """A billboard text that always faces the camera and is never hidden by geometry."""
        tn = TextNode("label")
        tn.set_text(ascii_label(text))
        tn.set_align(TextNode.A_center)
        tn.set_text_color(1, 1, 1, 1)
        tn.set_card_color(0.04, 0.05, 0.07, 0.78)
        tn.set_card_as_margin(0.18, 0.18, 0.06, 0.06)
        path = parent.attach_new_node(tn)
        path.set_pos(*position)
        path.set_scale(scale)
        path.set_billboard_point_eye()
        path.set_light_off()
        path.set_depth_test(False)
        path.set_depth_write(False)
        path.set_bin("fixed", 50)
        return path

    def set_active(self, states: Iterable[State]) -> None:
        """Highlight ``states`` (the current configuration of a run) in yellow.

        Complexity
        ----------
        O(|Q|).
        """
        self.active = frozenset(states)
        for q, sphere in self.spheres.items():
            sphere.set_color(*(ACTIVE_COLOR if q in self.active else STATE_COLOR))

    # ------------------------------------------------------------------- edges
    def _polyline(self, points: Sequence[Vec3]) -> None:
        lines = LineSegs("edge")
        lines.set_thickness(3.0)
        lines.set_color(*EDGE_COLOR)
        lines.move_to(*points[0])
        for p in points[1:]:
            lines.draw_to(*p)
        path = self.root.attach_new_node(lines.create())
        path.set_light_off()

    def _arrow_head(self, tip: Vec3, direction: Vec3, color: Sequence[float] = EDGE_COLOR) -> None:
        head = make_cone().copy_to(self.root)
        base = _add((1.0, tip), (-0.4, direction))
        head.set_pos(*base)
        head.look_at(LPoint3(*tip))
        head.set_color(*color)

    def _build_edges(self) -> None:
        r = self.NODE_RADIUS
        for (p, q), labels in self.graph.edges.items():
            text = ",".join(sorted(labels))
            if p == q:
                self._build_loop(p, text)
                continue
            a, b = self.positions[p], self.positions[q]
            d = _unit(_add((1, b), (-1, a)))
            ref = (0.0, 0.0, 1.0) if abs(d[2]) < 0.9 else (0.0, 1.0, 0.0)
            side = _unit(_cross(d, ref))
            bend = (q, p) in self.graph.edges
            dist = math.dist(a, b)
            control = _add((0.5, a), (0.5, b), (0.28 * dist if bend else 0.0, side))
            start_dir = _unit(_add((1, control), (-1, a))) if bend else d
            end_dir = _unit(_add((1, b), (-1, control))) if bend else d
            p0 = _add((1, a), (r, start_dir))
            tip = _add((1, b), (-r, end_dir))
            base = _add((1, tip), (-0.4, end_dir))
            points = [
                _add(((1 - t) ** 2, p0), (2 * (1 - t) * t, control), (t * t, base))
                for t in (i / 14 for i in range(15))
            ]
            self._polyline(points)
            self._arrow_head(tip, end_dir)
            middle = points[len(points) // 2]
            self._label(text, middle, 0.30, parent=self.root)

    def _build_loop(self, state: State, text: str) -> None:
        r, loop = self.NODE_RADIUS, 0.62
        centre_pos = self.positions[state]
        out = self._centroid_dir[state]
        ref = (0.0, 0.0, 1.0) if abs(out[2]) < 0.9 else (0.0, 1.0, 0.0)
        side = _unit(_cross(out, ref))
        d = r + 0.6 * loop
        cos_enter = (r * r - d * d - loop * loop) / (2 * d * loop)
        enter = math.acos(max(-1.0, min(1.0, cos_enter)))
        circle_centre = _add((1, centre_pos), (d, out))

        def at(angle: float) -> Vec3:
            return _add(
                (1, circle_centre), (loop * math.cos(angle), out), (loop * math.sin(angle), side)
            )

        angles = [enter - (2 * enter) * i / 20 for i in range(21)]
        points = [at(a) for a in angles]
        tangent = _unit(_add((1, points[-1]), (-1, points[-2])))
        self._polyline(points[:-1] + [_add((1, points[-1]), (-0.4, tangent))])
        self._arrow_head(points[-1], tangent)
        self._label(text, _add((1, circle_centre), (loop + 0.35, out)), 0.30, parent=self.root)

    def _build_start_arrow(self) -> None:
        q = self.graph.initial
        out = self._centroid_dir[q]
        ref = (0.0, 0.0, 1.0) if abs(out[2]) < 0.9 else (0.0, 1.0, 0.0)
        away = _unit(_add((0.8, out), (0.6, _unit(_cross(out, ref)))))
        tip = _add((1, self.positions[q]), (self.NODE_RADIUS, away))
        tail = _add((1, tip), (2.0, away))
        lines = LineSegs("start")
        lines.set_thickness(4.0)
        lines.set_color(*START_COLOR)
        lines.move_to(*tail)
        lines.draw_to(*_add((1, tip), (0.4, away)))
        self.root.attach_new_node(lines.create()).set_light_off()
        self._arrow_head(tip, _unit(_add((-1, away))), START_COLOR)
        label = self._label("start", _add((1, tail), (0.35, away)), 0.28, parent=self.root)
        label.node().set_text_color(*START_COLOR)

    # ------------------------------------------------------------------ lights
    def add_lights(self, render: NodePath, camera: NodePath) -> None:
        """Ambient light plus a directional light that follows the camera."""
        ambient = AmbientLight("ambient")
        ambient.set_color((0.50, 0.50, 0.55, 1))
        render.set_light(render.attach_new_node(ambient))
        sun = DirectionalLight("sun")
        sun.set_color((0.85, 0.85, 0.80, 1))
        sun_np = camera.attach_new_node(sun)
        sun_np.set_hpr(-25, -25, 0)
        render.set_light(sun_np)


def fit_distance(
    positions: Iterable[Vec3], pivot: NodePath, render: NodePath, aspect: float, margin: float = 1.4
) -> float:
    """Camera distance that keeps every node (plus ``margin`` for spheres and labels) in view.

    Nodes are expressed in the pivot's frame (X right, Y away from the camera, Z up),
    so the fit is tight for the actual viewpoint instead of using a bounding sphere.

    Complexity
    ----------
    O(n).
    """
    tan_h = math.tan(math.radians(FOV) / 2)
    tan_v = tan_h / max(aspect, 1e-6)
    distance = 3.0
    for p in positions:
        x, y, z = pivot.get_relative_point(render, LPoint3(*p))
        distance = max(distance, (abs(x) + margin) / tan_h - y, (abs(z) + margin) / tan_v - y)
    return distance


# ----------------------------------------------------------------------- PNG output
def render_to_png(
    scene: Scene3D,
    path: str,
    size: Tuple[int, int] = (1000, 700),
    azimuth: float = 35.0,
    elevation: float = 20.0,
    zoom: float = 1.0,
    pipes: Sequence[str] = ("pandagl", "p3headlessgl", "p3tinydisplay"),
) -> str:
    """Render ``scene`` into the PNG file ``path`` without opening any window.

    The first back-end that can create an offscreen buffer is used: OpenGL, headless
    EGL, then Panda3D's pure-software renderer (always available, slower).

    Complexity
    ----------
    O(scene size) per frame.
    """
    selection = GraphicsPipeSelection.get_global_ptr()
    engine = GraphicsEngine.get_global_ptr()
    props = FrameBufferProperties()
    props.set_rgba_bits(8, 8, 8, 8)
    props.set_depth_bits(24)
    buffer = None
    for name in pipes:
        pipe = selection.make_module_pipe(name)
        if pipe is None:
            continue
        buffer = engine.make_output(
            pipe,
            "automaton-3d",
            -2,
            props,
            WindowProperties.size(*size),
            GraphicsPipe.BF_refuse_window,
        )
        if buffer is not None:
            break
    if buffer is None:
        raise RuntimeError("no offscreen rendering back-end is available for Panda3D")
    try:
        render = NodePath("render")
        scene.root.reparent_to(render)
        pivot = render.attach_new_node("pivot")
        pivot.set_pos(*scene.center)
        pivot.set_hpr(azimuth, -elevation, 0)
        camera = pivot.attach_new_node(Camera("camera"))
        lens = PerspectiveLens()
        lens.set_fov(FOV)
        lens.set_aspect_ratio(size[0] / size[1])
        lens.set_near_far(0.1, 1000)
        camera.node().set_lens(lens)
        camera.set_pos(
            0, -fit_distance(scene.positions.values(), pivot, render, size[0] / size[1]) / zoom, 0
        )
        scene.add_lights(render, camera)
        region = buffer.make_display_region()
        region.set_camera(camera)
        buffer.set_clear_color(BACKGROUND)
        buffer.set_clear_color_active(True)
        engine.render_frame()
        engine.render_frame()
        if not buffer.save_screenshot(Filename.from_os_specific(path)):
            raise RuntimeError(f"could not write {path}")
    finally:
        engine.remove_window(buffer)
        scene.root.detach_node()
    return path


# ------------------------------------------------------------------ interactive window
HELP = "drag: rotate   wheel: zoom   arrows: rotate   R: reset view   S: spin   Esc: quit"
HELP_RUN = "   |   space: next step   backspace: previous   home: first"


class Viewer3D(ShowBase):
    """Interactive Panda3D window: orbit camera and optional step-by-step run.

    All interactions are plain methods (:meth:`rotate`, :meth:`zoom`, :meth:`step`…)
    bound to the mouse and keyboard, so they can also be driven from code.
    """

    def __init__(
        self,
        scene: Scene3D,
        configs: Optional[Sequence[FrozenSet[State]]] = None,
        word: str = "",
        accepted: bool = False,
        title: str = "Automaton 3D",
        window_type: Optional[str] = None,
    ) -> None:
        ShowBase.__init__(self, windowType=window_type)
        self.scene = scene
        self.configs = list(configs) if configs is not None else None
        self.word, self.accepted = word, accepted
        self.index = 0
        self.spinning = False
        self._dragging = False
        self._last: Optional[Tuple[float, float]] = None
        self.disable_mouse()
        self.set_background_color(*BACKGROUND)
        self.camLens.set_fov(FOV)
        scene.root.reparent_to(self.render)
        self.pivot = self.render.attach_new_node("pivot")
        self.camera.reparent_to(self.pivot)
        self.home_distance = self.distance = 10.0
        self.reset_view()
        scene.add_lights(self.render, self.camera)
        if self.win is not None and window_type != "offscreen":
            wp = WindowProperties()
            wp.set_title(title)
            self.win.request_properties(wp)
        self.help_message = HELP + (HELP_RUN if self.configs else "")
        self.help_text = OnscreenText(
            text=self.help_message,
            parent=self.a2dTopLeft,
            pos=(0.04, -0.07),
            scale=0.042,
            fg=(0.85, 0.87, 0.95, 1),
            align=TextNode.A_left,
            mayChange=False,
        )
        self.status_text = OnscreenText(
            text="",
            parent=self.a2dBottomLeft,
            pos=(0.04, 0.06),
            scale=0.06,
            fg=(1, 1, 1, 1),
            align=TextNode.A_left,
            mayChange=True,
        )
        self.goto(0)
        self._bind()
        self.taskMgr.add(self._orbit_task, "orbit-3d")

    # --- bindings -------------------------------------------------------------------
    def _bind(self) -> None:
        self.accept("mouse1", self._press)
        self.accept("mouse1-up", self._release)
        self.accept("wheel_up", self.zoom, [0.9])
        self.accept("wheel_down", self.zoom, [1.1])
        for key, (dh, dp) in {
            "arrow_left": (-6, 0),
            "arrow_right": (6, 0),
            "arrow_up": (0, 5),
            "arrow_down": (0, -5),
        }.items():
            self.accept(key, self.rotate, [dh, dp])
            self.accept(key + "-repeat", self.rotate, [dh, dp])
        self.accept("r", self.reset_view)
        self.accept("s", self.toggle_spin)
        self.accept("space", self.step, [1])
        self.accept("backspace", self.step, [-1])
        self.accept("home", self.goto, [0])
        self.accept("escape", self.taskMgr.stop)
        self.accept("q", self.taskMgr.stop)

    def _press(self) -> None:
        self._dragging, self._last = True, None

    def _release(self) -> None:
        self._dragging, self._last = False, None

    def _orbit_task(self, task):  # type: ignore[no-untyped-def]
        if self._dragging and self.mouseWatcherNode.has_mouse():
            m = self.mouseWatcherNode.get_mouse()
            if self._last is not None:
                self.rotate((m.x - self._last[0]) * 180, (m.y - self._last[1]) * 90)
            self._last = (m.x, m.y)
        if self.spinning:
            self.rotate(-12 * ClockObject.get_global_clock().get_dt(), 0)
        return task.cont

    # --- camera ---------------------------------------------------------------------
    def rotate(self, d_heading: float, d_pitch: float) -> None:
        """Orbit the camera around the scene (degrees; pitch is limited to ±89°)."""
        self.pivot.set_h(self.pivot.get_h() - d_heading)
        self.pivot.set_p(max(-89.0, min(89.0, self.pivot.get_p() + d_pitch)))

    def zoom(self, factor: float) -> None:
        """Multiply the camera distance by ``factor`` (< 1 comes closer)."""
        self.distance = max(2.0, min(self.home_distance * 8, self.distance * factor))
        self.camera.set_pos(0, -self.distance, 0)

    def reset_view(self) -> None:
        """Back to the initial viewpoint."""
        self.pivot.set_pos(*self.scene.center)
        self.pivot.set_hpr(35, -20, 0)
        self.home_distance = self.distance = fit_distance(
            self.scene.positions.values(), self.pivot, self.render, self.get_aspect_ratio()
        )
        self.camera.set_pos(0, -self.distance, 0)

    def toggle_spin(self) -> None:
        """Start / stop the slow automatic rotation."""
        self.spinning = not self.spinning

    # --- run ------------------------------------------------------------------------
    def goto(self, index: int) -> None:
        """Show step ``index`` of the run (0 = initial configuration)."""
        if self.configs is None:
            self.status_text.setText("")
            return
        self.index = max(0, min(len(self.configs) - 1, index))
        self.scene.set_active(self.configs[self.index])
        self.status_text.setText(self.status())

    def step(self, delta: int) -> None:
        """Move ``delta`` steps forward (or backward) in the run."""
        self.goto(self.index + delta)

    def status(self) -> str:
        """Text shown at the bottom: word with the reading position, and the verdict."""
        if self.configs is None:
            return ""
        read, rest = self.word[: self.index], self.word[self.index :]
        text = f"word: {read} > {rest}   step {self.index}/{len(self.configs) - 1}"
        if self.index == len(self.configs) - 1:
            text += "   ACCEPTED" if self.accepted else "   REJECTED"
        return ascii_label(text)


def open_window(software: bool, title: str, size: Tuple[int, int]) -> None:
    """Configure Panda3D's window before the first ``ShowBase`` is created."""
    loadPrcFileData("", f"win-size {size[0]} {size[1]}")
    loadPrcFileData("", f"window-title {title}")
    loadPrcFileData("", "audio-library-name null")  # no sound needed: avoids audio start-up errors
    if software:
        loadPrcFileData("", "load-display p3tinydisplay")


def discard_failed_base() -> None:
    """Remove the half-built ``ShowBase`` left behind when no window could be opened."""
    import builtins

    leftover = getattr(builtins, "base", None)
    if leftover is not None:
        try:
            leftover.destroy()
        except Exception:  # noqa: BLE001 - nothing sensible to do if destroy itself fails
            pass
        if getattr(builtins, "base", None) is not None:
            del builtins.base
