"""3D view of an automaton (Panda3D): interactive window and offscreen PNG."""

from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

from automata_extensions.layout3d import GraphData, Vec3, force_layout_3d
from automata_extensions.utils.naming import natural_key, state_name

State = Any
_INSTALL_HINT = (
    "3D rendering needs Panda3D: pip install panda3d (or pip install 'automata-extended[3d]')"
)


def _viz3d() -> Any:
    try:
        from automata_extensions import viz3d
    except ImportError as error:  # panda3d (or its `direct` package) is not installed
        raise ImportError(_INSTALL_HINT) from error
    return viz3d


class Visualisation3DMixin:
    """``layout_3d``, ``show_3d`` and ``render_3d``."""

    __slots__ = ()

    def _graph_data_3d(self) -> GraphData:
        base = self._plain()
        states = tuple(base._sorted_states())
        edges: Dict[Tuple[State, State], list] = {}
        for p, q, a in base.iter_transitions():
            edges.setdefault((p, q), []).append(a)
        return GraphData(
            states=states,
            initial=base.initial_state,
            finals=frozenset(base.final_states),
            edges={k: sorted(v, key=natural_key) for k, v in edges.items()},
            names={q: state_name(q) for q in states},
        )

    def layout_3d(self, seed: int = 0, iterations: Optional[int] = None) -> Dict[State, Vec3]:
        """3D coordinates of the states (force-directed layout, deterministic for a seed).

        Works without Panda3D. The picture is centred on the origin, its longest
        direction is the X axis, the initial state is on the left, and no two states
        are closer than 1.9 units (spheres have radius 0.42).

        Parameters
        ----------
        seed:
            Seeds the small random jitter of the starting positions.
        iterations:
            Number of force iterations (default: automatic).

        Complexity
        ----------
        O(iterations·(|Q|² + |E|)).
        """
        data = self._graph_data_3d()
        return force_layout_3d(
            data.states, data.edges.keys(), seed, iterations, anchor=data.initial
        )

    def _scene_3d(self, seed: int) -> Any:
        viz = _viz3d()
        data = self._graph_data_3d()
        return viz.Scene3D(
            data, force_layout_3d(data.states, data.edges.keys(), seed, anchor=data.initial)
        )

    def show_3d(
        self,
        word: Optional[str] = None,
        *,
        seed: int = 0,
        size: Tuple[int, int] = (1100, 750),
        software: Optional[bool] = None,
        window_type: Optional[str] = None,
        run: bool = True,
    ) -> Any:
        """Open an interactive 3D view of the automaton (Panda3D).

        States are spheres (final states have a golden shell), transitions are arrows
        with their labels, the initial state has a green arrow. Drag with the mouse or
        use the arrow keys to rotate, the wheel to zoom, ``R`` to reset the view and
        ``S`` for a slow spin. If ``word`` is given, ``space`` / ``backspace`` step
        through its run and the active states turn yellow (a set of states for an NFA).
        ``Esc`` closes the window. The call blocks until the window is closed.

        Parameters
        ----------
        word:
            Optional word whose run can be replayed step by step.
        seed:
            Layout seed (another seed gives another arrangement).
        size:
            Window size in pixels.
        software:
            ``None`` (default): OpenGL, falling back to Panda3D's software renderer if no
            OpenGL window can be opened; ``True`` forces the software renderer, ``False``
            never falls back.
        window_type:
            ``None`` for a normal window; ``"offscreen"`` for tests.
        run:
            If False, return the :class:`~automata_extensions.viz3d.Viewer3D` without
            entering the event loop (the caller then drives it, e.g. in tests).

        Returns
        -------
        Viewer3D or None
            The viewer when ``run`` is False, else None once the window is closed.

        Complexity
        ----------
        O(|Q|² + |E|) to build the scene; rendering cost depends on the GPU.
        """
        import builtins

        viz = _viz3d()
        if getattr(builtins, "base", None) is not None:
            raise RuntimeError("a Panda3D window is already open in this process; close it first")
        scene = self._scene_3d(seed)
        configs = accepted = None
        if word is not None:
            configs = self._active_configurations(word)
            accepted = bool(configs[-1] & self._plain().final_states)
        attempts = [False, True] if software is None else [software]
        error: Optional[Exception] = None
        for use_software in attempts:
            viz.open_window(use_software, "Automaton 3D", size)
            try:
                viewer = viz.Viewer3D(
                    scene, configs, word or "", bool(accepted), window_type=window_type
                )
                break
            except Exception as failure:  # Panda3D raises a bare Exception without a window
                viz.discard_failed_base()
                error = failure
        else:
            raise RuntimeError(
                "could not open a 3D window (no display?); "
                "use render_3d(path) to write a PNG instead"
            ) from error
        if not run:
            return viewer
        try:
            viewer.run()
        finally:
            viewer.destroy()
        return None

    def render_3d(
        self,
        path: str,
        word: Optional[str] = None,
        step: Optional[int] = None,
        *,
        seed: int = 0,
        size: Tuple[int, int] = (1000, 700),
        azimuth: float = 35.0,
        elevation: float = 20.0,
        zoom: float = 1.0,
        software: Optional[bool] = None,
    ) -> str:
        """Render the 3D view into a PNG file, without opening a window.

        Handy for reports and for machines without a display: OpenGL is used when
        available, otherwise Panda3D's software renderer. With ``word``, the states
        active after ``step`` letters (default: after the whole word) are highlighted.

        Parameters
        ----------
        path:
            Output PNG file.
        word, step:
            Word whose run is shown, and the number of letters read so far.
        azimuth, elevation:
            Viewpoint in degrees; ``zoom`` > 1 moves the camera closer.
        software:
            ``None``: OpenGL when possible, else the software renderer; ``True``: always
            the software renderer (identical output on every machine, never depends on
            graphics drivers); ``False``: OpenGL only.

        Returns
        -------
        str
            ``path``.

        Complexity
        ----------
        O(|Q|² + |E|) to build the scene, plus one rendered frame.
        """
        viz = _viz3d()
        scene = self._scene_3d(seed)
        if word is not None:
            configs = self._active_configurations(word)
            index = len(configs) - 1 if step is None else max(0, min(len(configs) - 1, step))
            scene.set_active(configs[index])
        pipes = {
            None: ("pandagl", "p3headlessgl", "p3tinydisplay"),
            True: ("p3tinydisplay",),
            False: ("pandagl", "p3headlessgl"),
        }[software]
        return viz.render_to_png(scene, path, size, azimuth, elevation, zoom, pipes)
