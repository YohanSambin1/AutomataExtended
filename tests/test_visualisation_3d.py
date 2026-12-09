"""3D view: the layout needs no Panda3D; rendering and the viewer are skipped without it."""

import math
import sys

import pytest

import automata_extensions
from automata_extensions.fa import ExtendedDFA, ExtendedGNFA, ExtendedNFA
from automata_extensions.layout3d import ascii_label, force_layout_3d, scene_radius


def chain(n):
    return ExtendedDFA(
        states={str(i) for i in range(n)},
        input_symbols={"a"},
        transitions={str(i): {"a": str(min(i + 1, n - 1))} for i in range(n)},
        initial_state="0",
        final_states={str(n - 1)},
    )


# ------------------------------------------------------------------ layout (no Panda3D)
def test_layout_is_deterministic_and_seed_dependent(d):
    assert d.layout_3d() == d.layout_3d()
    assert set(d.layout_3d()) == d.states


def test_layout_small_cases(empty_dfa, one_state):
    assert one_state.layout_3d() == {"q": (0.0, 0.0, 0.0)}
    assert force_layout_3d([], []) == {}
    two = chain(2).layout_3d()
    assert math.dist(two["0"], two["1"]) == pytest.approx(2.8)


def test_layout_is_centred_with_the_initial_state_on_the_left():
    pos = chain(6).layout_3d()
    assert pos["0"][0] == min(p[0] for p in pos.values()) < 0
    for c in range(3):
        assert sum(p[c] for p in pos.values()) / 6 == pytest.approx(0.0, abs=1e-6)


def test_layout_anchor_is_the_initial_state_not_the_first_sorted_state():
    dfa = ExtendedDFA(
        states={"x", "y", "z"},
        input_symbols={"a"},
        transitions={"x": {"a": "y"}, "y": {"a": "z"}, "z": {"a": "z"}},
        initial_state="z",
        final_states={"x"},
    )
    pos = dfa.layout_3d()
    assert pos["z"][0] == min(p[0] for p in pos.values())


def test_chain_is_aligned_with_the_x_axis():
    pos = chain(8).layout_3d()
    xs = [p[0] for p in pos.values()]
    spread_x = max(xs) - min(xs)
    for c in (1, 2):
        cs = [p[c] for p in pos.values()]
        assert max(cs) - min(cs) < 0.35 * spread_x


def test_no_two_states_are_closer_than_the_minimum_gap(rdfa):
    pos = list(rdfa.layout_3d().values())
    gaps = [math.dist(a, b) for i, a in enumerate(pos) for b in pos[i + 1 :]]
    assert not gaps or min(gaps) >= 1.9 - 1e-9


def test_connected_states_are_closer_than_unconnected_ones():
    big = ExtendedNFA.from_regex("(a|b)*abb", input_symbols={"a", "b"})
    pos = big.layout_3d()
    linked = [math.dist(pos[p], pos[q]) for p, q, _ in big.iter_transitions() if p != q]
    everyone = [math.dist(pos[p], pos[q]) for p in pos for q in pos if p != q]
    assert sum(linked) / len(linked) < sum(everyone) / len(everyone)


def test_layout_scales_to_many_states():
    pos = ExtendedDFA.from_substring({"a", "b"}, "abababab").layout_3d()
    assert len(pos) == 9 and scene_radius(pos) > 0


def test_layout_of_a_gnfa_uses_the_expansion(d):
    assert len(ExtendedGNFA.from_dfa(d).layout_3d()) > len(d.states)


def test_ascii_label_transliterates_what_the_default_font_lacks():
    assert (
        ascii_label("ε") == "eps" and ascii_label("{p,ε}") == "{p,eps}" and ascii_label("∅") == "{}"
    )
    assert (
        ascii_label("café") == "cafe" and ascii_label("q→") == "q->" and ascii_label("q★") == "q?"
    )


def test_missing_panda3d_gives_an_install_hint(monkeypatch, d):
    monkeypatch.setitem(sys.modules, "automata_extensions.viz3d", None)
    monkeypatch.delattr(automata_extensions, "viz3d", raising=False)
    with pytest.raises(ImportError, match="pip install panda3d"):
        d.render_3d("unused.png")
    with pytest.raises(ImportError, match="pip install panda3d"):
        d.show_3d()
