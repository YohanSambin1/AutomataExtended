"""Regenerate the diagrams of docs/images (needs the Graphviz `dot` binary)."""

from pathlib import Path

from automata_extensions.fa import ExtendedDFA, ExtendedNFA
from automata_extensions.grammar import parse

OUT = Path(__file__).resolve().parent.parent / "docs" / "images"
OUT.mkdir(parents=True, exist_ok=True)

d = ExtendedDFA(
    states={"0", "1", "2"},
    input_symbols={"a", "b"},
    transitions={"0": {"a": "1", "b": "0"}, "1": {"a": "2", "b": "1"}, "2": {"a": "0", "b": "2"}},
    initial_state="0",
    final_states={"0"},
)
d.svg(str(OUT / "compteur.svg"))

n = ExtendedNFA(
    states={"p", "q", "r"},
    input_symbols={"a", "b"},
    transitions={"p": {"a": {"p", "q"}, "": {"r"}}, "q": {"b": {"q"}}, "r": {"a": {"r"}}},
    initial_state="p",
    final_states={"q", "r"},
)
n.svg(str(OUT / "nfa_epsilon.svg"))

thompson = ExtendedNFA.from_regex("(a|b)*a", input_symbols={"a", "b"})
thompson.svg(str(OUT / "thompson.svg"))
thompson.determinize(rename=True).svg(str(OUT / "thompson_determinise.svg"))
thompson.determinize().minimize().relabeled().svg(str(OUT / "thompson_minimal.svg"))

redundant = ExtendedDFA(
    states={"q0", "q1", "q2", "q3"},
    input_symbols={"a", "b"},
    transitions={
        "q0": {"a": "q1", "b": "q2"},
        "q1": {"a": "q1", "b": "q1"},
        "q2": {"a": "q2", "b": "q2"},
        "q3": {"a": "q0", "b": "q0"},
    },
    initial_state="q0",
    final_states={"q1", "q2"},
)
redundant.svg(str(OUT / "minimisation_avant.svg"))
redundant.minimize(keep_original_names=True).svg(str(OUT / "minimisation_apres.svg"))

user = ExtendedNFA(
    states={"u0", "u1", "u2", "u3"},
    input_symbols={"p", "b", "r"},
    transitions={"u0": {"p": {"u1"}}, "u1": {"b": {"u2"}}, "u2": {"r": {"u3"}}, "u3": {}},
    initial_state="u0",
    final_states={"u3"},
)
machine = ExtendedNFA(
    states={"m0", "m1", "m2", "m3"},
    input_symbols={"p", "b", "c"},
    transitions={"m0": {"p": {"m1"}}, "m1": {"b": {"m2"}}, "m2": {"c": {"m3"}}, "m3": {}},
    initial_state="m0",
    final_states={"m3"},
)
user.synchronized_product(machine).svg(str(OUT / "produit_synchronise.svg"))

tree = parse("S -> aSb | ε").parse("aabb")
(OUT / "arbre_derivation.svg").write_text(tree.to_svg(), encoding="utf-8")

d.animate("aab", path=str(OUT / "animation_aab.html"))

try:  # 3D view (needs the optional panda3d package)
    ExtendedNFA.from_regex("(a|b)*abb", input_symbols={"a", "b"}).render_3d(
        str(OUT / "vue_3d.png"), word="abb", azimuth=-25, elevation=22, size=(1100, 650)
    )
except ImportError:
    print("panda3d not installed: 3D figure skipped")
print("figures written to", OUT)
