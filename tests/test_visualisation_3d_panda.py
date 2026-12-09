"""3D rendering and the interactive viewer (skipped when Panda3D is not installed)."""

import os
import sys

import pytest

pytest.importorskip("panda3d")
PIL_Image = pytest.importorskip("PIL.Image")

from automata_extensions.exercises import random_dfa  # noqa: E402
from automata_extensions.fa import ExtendedGNFA  # noqa: E402


def pixels(path):
    return PIL_Image.open(path).convert("RGB")


def count(image, predicate):
    data = image.tobytes()
    return sum(1 for i in range(0, len(data), 3) if predicate(tuple(data[i : i + 3])))


BACKGROUND = (18, 20, 26)
not_background = lambda px: max(abs(px[i] - BACKGROUND[i]) for i in range(3)) > 25  # noqa: E731
yellow = lambda px: px[0] > 200 and px[1] > 150 and px[2] < 110  # noqa: E731


def test_render_writes_a_png_with_the_graph_in_it(d, tmp_path):
    out = tmp_path / "d.png"
    assert d.render_3d(str(out), software=True) == str(out)
    image = pixels(out)
    assert image.size == (1000, 700) and count(image, not_background) > 1500


def test_render_size_and_viewpoint_arguments(d, tmp_path):
    d.render_3d(str(tmp_path / "a.png"), size=(400, 300), software=True)
    d.render_3d(str(tmp_path / "b.png"), size=(400, 300), azimuth=120, elevation=50, software=True)
    a, b = pixels(tmp_path / "a.png"), pixels(tmp_path / "b.png")
    assert a.size == b.size == (400, 300) and a.tobytes() != b.tobytes()


def test_zoom_makes_the_graph_bigger(d, tmp_path):
    d.render_3d(str(tmp_path / "far.png"), zoom=1.0, software=True)
    d.render_3d(str(tmp_path / "near.png"), zoom=1.8, software=True)
    assert count(pixels(tmp_path / "near.png"), not_background) > count(
        pixels(tmp_path / "far.png"), not_background
    )


def test_active_states_are_highlighted_and_follow_the_step(d, tmp_path):
    d.render_3d(str(tmp_path / "plain.png"), software=True)
    d.render_3d(str(tmp_path / "s0.png"), word="aab", step=0, software=True)
    d.render_3d(str(tmp_path / "s2.png"), word="aab", step=2, software=True)
    d.render_3d(str(tmp_path / "end.png"), word="aab", software=True)
    plain_yellow = count(pixels(tmp_path / "plain.png"), yellow)  # a few gold-shell pixels at most
    assert plain_yellow < 20 < 100 < count(pixels(tmp_path / "s0.png"), yellow) - plain_yellow
    assert pixels(tmp_path / "s0.png").tobytes() != pixels(tmp_path / "s2.png").tobytes()
    assert pixels(tmp_path / "s2.png").tobytes() == pixels(tmp_path / "end.png").tobytes()


def test_render_handles_every_kind_of_automaton(n, one_state, messy, tmp_path):
    for name, auto in {
        "nfa": n,
        "one": one_state,
        "partial": messy,
        "gnfa": ExtendedGNFA.from_dfa(random_dfa(3, "ab", 1)),
    }.items():
        out = tmp_path / f"{name}.png"
        auto.render_3d(str(out), size=(300, 200), software=True)
        assert count(pixels(out), not_background) > 100, name


def test_render_is_reproducible(d, tmp_path):
    d.render_3d(str(tmp_path / "1.png"), software=True)
    d.render_3d(str(tmp_path / "2.png"), software=True)
    assert (tmp_path / "1.png").read_bytes() == (tmp_path / "2.png").read_bytes()


# ------------------------------------------------------------------ scene and viewer
def test_scene_has_one_sphere_per_state_and_tracks_the_active_set(n):
    from automata_extensions import viz3d

    scene = n._scene_3d(0)
    assert set(scene.spheres) == set(n.states)
    scene.set_active({"p"})
    assert (
        scene.active == {"p"} and scene.spheres["p"].get_color() != scene.spheres["q"].get_color()
    )
    scene.set_active(set())
    assert scene.spheres["p"].get_color() == scene.spheres["q"].get_color()
    assert viz3d.fit_distance([(0, 0, 0)], scene.root.attach_new_node("p"), scene.root, 1.5) >= 3.0


@pytest.fixture
def viewer(n):
    v = n.show_3d("aab", software=True, window_type="offscreen", run=False)
    yield v
    v.destroy()


def test_viewer_steps_through_the_run(viewer):
    assert viewer.status() == "word:  > aab   step 0/3"
    viewer.step(1)
    viewer.step(1)
    assert viewer.index == 2 and viewer.status().startswith("word: aa > b")
    assert viewer.scene.active == viewer.configs[2]
    viewer.step(10)
    assert viewer.index == 3 and viewer.status().endswith("ACCEPTED")
    viewer.step(-10)
    assert viewer.index == 0
    viewer.goto(2)
    assert viewer.index == 2


def test_viewer_reports_rejection(d):
    v = d.show_3d("aab", software=True, window_type="offscreen", run=False)
    try:
        v.goto(99)
        assert v.status().endswith("REJECTED") and "a" in v.status()
    finally:
        v.destroy()


def test_viewer_camera_controls(viewer):
    h0, p0 = viewer.pivot.get_h(), viewer.pivot.get_p()
    viewer.rotate(20, 10)
    assert viewer.pivot.get_h() == pytest.approx(h0 - 20) and viewer.pivot.get_p() == pytest.approx(
        p0 + 10
    )
    viewer.rotate(0, 500)
    assert viewer.pivot.get_p() == 89.0
    viewer.rotate(0, -1000)
    assert viewer.pivot.get_p() == -89.0
    start = viewer.distance
    viewer.zoom(0.5)
    assert viewer.distance == pytest.approx(start * 0.5) and viewer.camera.get_y() == pytest.approx(
        -viewer.distance
    )
    viewer.zoom(1e-6)
    assert viewer.distance == 2.0
    viewer.zoom(1e6)
    assert viewer.distance == viewer.home_distance * 8
    viewer.reset_view()
    assert viewer.distance == viewer.home_distance and viewer.pivot.get_hpr()[0] == 35


def test_viewer_spin_and_frames(viewer):
    viewer.toggle_spin()
    assert viewer.spinning
    viewer.taskMgr.step()
    viewer.toggle_spin()
    assert not viewer.spinning
    viewer.graphicsEngine.render_frame()


def test_viewer_without_a_word_has_no_run_controls(d):
    v = d.show_3d(software=True, window_type="offscreen", run=False)
    try:
        assert v.status() == "" and v.configs is None
        v.step(1)  # harmless
        assert "space" not in v.help_message
    finally:
        v.destroy()


def test_only_one_window_at_a_time_and_reopening_works(d):
    first = d.show_3d(software=True, window_type="offscreen", run=False)
    try:
        with pytest.raises(RuntimeError, match="already open"):
            d.show_3d(software=True, window_type="offscreen", run=False)
    finally:
        first.destroy()
    again = d.show_3d(software=True, window_type="offscreen", run=False)
    again.destroy()


@pytest.mark.skipif(
    not sys.platform.startswith("linux")
    or os.environ.get("DISPLAY")
    or os.environ.get("WAYLAND_DISPLAY"),
    reason="needs a Linux machine without any display (otherwise a real window would open)",
)
def test_show_3d_without_a_display_fails_cleanly_and_leaves_no_state(d):
    import builtins

    with pytest.raises(RuntimeError, match="could not open a 3D window"):
        d.show_3d(run=False)
    assert getattr(builtins, "base", None) is None  # the half-built ShowBase was discarded
    viewer = d.show_3d(software=True, window_type="offscreen", run=False)  # still usable afterwards
    viewer.destroy()
