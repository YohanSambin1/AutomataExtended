"""Visite guidée : essaie toutes les fonctionnalités, l'une après l'autre.

    python examples/tour.py                  # tout enchaîner
    python examples/tour.py --pause          # attendre Entrée entre deux parties
    python examples/tour.py --no-gui         # pas de fenêtre 3D interactive
    python examples/tour.py --seconds 5      # fermer automatiquement chaque fenêtre 3D après 5 s
    python examples/tour.py --software       # rendu logiciel (si OpenGL pose problème)

Les fichiers produits (DOT, TikZ, SVG, PNG, HTML…) sont écrits dans examples/output/.
"""

import argparse
import shutil
from pathlib import Path

from automata_extensions.algebra import MyhillNerodePartition  # noqa: F401  (rappel de l'API)
from automata_extensions.exercises import KINDS, generate_exercise
from automata_extensions.fa import ExtendedDFA, ExtendedGNFA, ExtendedNFA
from automata_extensions.grammar import (
    ContextSensitiveGrammar,
    NotStronglyRegularError,
    ParseTree,
    grammar_to_pda,
    grammar_to_regex,
    parse,
    pda_trace,
)
from automata_extensions.language import Language
from automata_extensions.regex import Literal, SystemOfEquations, arden, parse_regex

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
parser.add_argument("--pause", action="store_true", help="attendre Entrée entre deux parties")
parser.add_argument("--no-gui", action="store_true", help="ne pas ouvrir la fenêtre 3D")
parser.add_argument(
    "--software",
    action="store_true",
    help="moteur de rendu logiciel de Panda3D (si OpenGL pose problème)",
)
parser.add_argument(
    "--seconds", type=float, default=0, help="fermer la fenêtre 3D après N secondes"
)
args = parser.parse_args()
OUT = Path(__file__).resolve().parent / "output"
OUT.mkdir(exist_ok=True)
counter = [0]


def section(title):
    counter[0] += 1
    if args.pause and counter[0] > 1:
        input("\n[Entrée pour continuer] ")
    print(f"\n{'=' * 74}\n{counter[0]}. {title}\n{'=' * 74}")


# --- automates utilisés partout ------------------------------------------------------------
d = ExtendedDFA(  # mots sur {a,b} dont le nombre de a est multiple de 3
    states={"0", "1", "2"},
    input_symbols={"a", "b"},
    transitions={"0": {"a": "1", "b": "0"}, "1": {"a": "2", "b": "1"}, "2": {"a": "0", "b": "2"}},
    initial_state="0",
    final_states={"0"},
)
n = ExtendedNFA(  # NFA avec une ε-transition
    states={"p", "q", "r"},
    input_symbols={"a", "b"},
    transitions={"p": {"a": {"p", "q"}, "": {"r"}}, "q": {"b": {"q"}}, "r": {"a": {"r"}}},
    initial_state="p",
    final_states={"q", "r"},
)
messy = ExtendedDFA(  # partiel : état inaccessible, état mort, deuxième composante
    states={"s", "t", "dead", "lost", "x", "y"},
    input_symbols={"a", "b"},
    transitions={
        "s": {"a": "t", "b": "dead"},
        "t": {"a": "t"},
        "dead": {"a": "dead", "b": "dead"},
        "lost": {"a": "s"},
        "x": {"a": "y"},
        "y": {},
    },
    initial_state="s",
    final_states={"t", "y"},
    allow_partial=True,
)
AB = {"a", "b"}

# 1 -------------------------------------------------------------------------------------------
section("Parcours, accessibilité, composantes, cycles (objectifs 1–19)")
print("BFS :", d.bfs(), "| DFS itératif :", d.dfs(), "| récursif :", d.dfs(recursive=True))
print("accessibles   :", sorted(messy.accessible_states()))
print("coaccessibles :", sorted(messy.coaccessible_states()))
print("utiles        :", sorted(messy.useful_states()), "| trim ->", sorted(messy.trim().states))
print(
    "prédécesseurs de s :",
    sorted(messy.predecessors_graph("s")),
    "| atteignables depuis lost :",
    sorted(messy.reachable_states("lost")),
)
print(
    "composantes fortement connexes :", [sorted(c) for c in messy.strongly_connected_components()]
)
print("cycle ?", messy.has_cycle(), "| depuis x ?", messy.has_cycle_from("x"))
print("langage vide ?", messy.is_empty(), "| fini ?", messy.is_finite())
print(
    "mots les plus courts de (a|b)*(ab|ba)(a|b)* :",
    ExtendedNFA.from_regex("(a|b)*(ab|ba)(a|b)*", input_symbols=AB).shortest_words(),
)
print("trace :", d.execution_trace("aab"))
print("run   :", d.run("aaab"), "| NFA :", n.run("a"))
print("sous-automate induit {0,1} :", sorted(d.induced_subautomaton({"0", "1"}).states))

# 2 -------------------------------------------------------------------------------------------
section("DFA : complétion, complémentaire, produit, relations (objectifs 20–28, 42–44)")
print(
    "complet ?",
    messy.is_complete(),
    "->",
    messy.complete().is_complete(),
    "| complémentaire accepte 'b' ?",
    messy.complement().accepts("b"),
)
print(
    "universel ?", d.is_universal(), "| d ∪ ¬d universel ?", d.union(d.complement()).is_universal()
)
print(
    "états du produit d×d (finals si égaux) :",
    sorted(d.product(d, is_final=lambda p, q: p == q).states),
)
print("union/inter/diff :", d.union(d) == d, d.intersection(d) == d, d.difference(d).is_empty())
suffix = ExtendedDFA.from_suffix(AB, "ab")
print(
    "inclus ?",
    d.is_included_in(suffix),
    "| équivalents ?",
    d.is_equivalent(suffix),
    "| mot contre-exemple :",
    repr(d.distinguishing_word(suffix)),
)
print("isomorphe à une copie renommée ?", d.is_isomorphic_to(d.relabeled("z")))
print(
    "préfixe-clos ?",
    d.is_prefix_closed(),
    "| plus grand sous-langage :",
    d.prefix_closed_sublanguage().accepts("bb"),
)

# 3 -------------------------------------------------------------------------------------------
section("Minimisation, Myhill–Nerode, monoïdes (objectifs 29–32, 50, 59–62)")
print(d.pair_table_str(show_round=True))
print("états distinguables :", sorted(map(sorted, d.distinguishable_states())))
red = ExtendedDFA(
    states={"q0", "q1", "q2", "q3"},
    input_symbols=AB,
    transitions={
        "q0": {"a": "q1", "b": "q2"},
        "q1": {"a": "q1", "b": "q1"},
        "q2": {"a": "q2", "b": "q2"},
        "q3": {"a": "q0", "b": "q0"},
    },
    initial_state="q0",
    final_states={"q1", "q2"},
)
print(
    "classes d'équivalence :",
    [sorted(c) for c in red.equivalence_classes()],
    "| minimal ?",
    red.is_minimal(),
    "->",
    red.minimize().is_minimal(),
)
print(
    "Brzozowski :",
    len(red.brzozowski_minimize().states),
    "états | minimize :",
    len(red.minimize().states),
)
print("automate résiduel :", sorted(d.residual_automaton().states))
print("partition de Myhill–Nerode :", d.myhill_nerode_partition())
m = d.syntactic_monoid()
print("monoïde syntaxique :", m, "| groupe ?", m.is_group(), "| apériodique ?", m.is_aperiodic())

# 4 -------------------------------------------------------------------------------------------
section(
    "NFA : ε-fermeture, sous-ensembles, Thompson, opérations (objectifs 34–37, 45–48, 51–52, 61)"
)
print(
    "ε-fermeture de p :", sorted(n.epsilon_closure("p")), "| déterministe ?", n.is_deterministic()
)
print(
    "déterminisé :",
    len(n.determinize().states),
    "états | sans ε :",
    all(a != "" for _, _, a in n.remove_epsilon_transitions().iter_transitions()),
)
th = ExtendedNFA.from_regex("(a|b)*a", input_symbols=AB)
print(
    "Thompson de (a|b)*a :",
    len(th.states),
    "états ->",
    len(th.determinize().minimize().states),
    "minimisés",
)
ab = ExtendedNFA.from_regex("ab", input_symbols=AB)
print(
    "miroir/concat/étoile/shuffle :",
    ab.reverse().accepts("ba"),
    ab.concatenation(ab).accepts("abab"),
    ab.kleene_star().accepts(""),
    ab.shuffle(ExtendedNFA.from_regex("b", input_symbols=AB)).accepts("bab"),
)
print(
    "quotients de d par 'a' :",
    d.left_quotient_word("a").accepts("aa"),
    d.right_quotient_word("a").accepts("aa"),
)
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
system = user.synchronized_product(machine)
print(
    "produit synchronisé (machine à café) :",
    [w for w in ["pbcr", "pbrc", "pcbr"] if system.accepts(w)],
)
print(
    "morphisme identité ?",
    d.is_morphism_to(d, {"0": "0", "1": "1", "2": "2"}),
    "| projection a->x, b effacé :",
    d.project({"a": "x", "b": None}).accepts("xxx"),
)
g = ExtendedGNFA.from_dfa(d)
print("GNFA :", g.accepts("aaa"), "| regex :", g.to_regex_optimum())

# 5 -------------------------------------------------------------------------------------------
section("Expressions régulières : dérivées, Glushkov, Arden (objectifs 39, 49, 53–54, 57–58)")
r = parse_regex("(a|b)*abb")
print(
    "dérivée par a :",
    r.derivative("a"),
    "| par ab :",
    r.derivative_word("ab"),
    "| reconnaît aabb :",
    r.matches("aabb"),
)
print(
    "firstpos/lastpos :",
    set(r.firstpos()),
    set(r.lastpos()),
    "| followpos[1] :",
    set(r.followpos()[1]),
)
print(
    "DFA de Glushkov :",
    len(r.to_dfa(AB).states),
    "états | DFA des dérivées :",
    len(r.to_brzozowski_dfa(AB).states),
)
print("simplify((a*|b)*) =", parse_regex("(a*|b)*").simplify())
print("to_regex            :", d.to_regex())
print("to_regex_arden      :", d.to_regex_arden())
print("to_regex_optimum    :", d.to_regex_optimum(), "|", d.to_regex_arden_optimum())
print("lemme d'Arden X = aX | b  ->  X =", arden(Literal("a"), Literal("b")))
eq = SystemOfEquations(["X", "Y"])
eq.add_term("X", "X", Literal("a"))
eq.add_term("X", "Y", Literal("b"))
eq.add_term("Y", "X", Literal("c"))
eq.add_constant("X", parse_regex("()"))
print("système X=aX|bY|ε, Y=cX  ->", {k: str(v) for k, v in eq.solve().items()})

# 6 -------------------------------------------------------------------------------------------
section("Grammaires (objectifs 55–56)")
print(d.to_grammar())
print("dérivation de aaa :", d.derivation_tree("aaa").sequence())
print(
    "grammaire -> NFA :", ExtendedNFA.from_grammar_string("S -> abS | bcS | a | b").accepts("bcab")
)
for text in ["S -> aS | b", "S -> aS | Sb | c", "S -> aSb | ε"]:
    try:
        print(f"regex de {text!r} :", grammar_to_regex(parse(text)))
    except NotStronglyRegularError as error:
        print(f"{text!r} refusée :", str(error)[:70], "…")
big = parse("1 -> a 2 | b 3\n2 -> a 2 | b 3 | ε\n3 -> a 3 | b 3")
print(
    "simplify :",
    str(big.simplify()).replace("\n", " ; "),
    "| +ε+fusion :",
    str(big.simplify(eliminate_epsilon=True, merge_equivalent=True)).replace("\n", " ; "),
)
anbn = parse("S -> aSb | ε")
tree = anbn.parse("aabb")
print(tree.draw())
print("dérivation gauche :", ParseTree.format_derivation(tree.leftmost_derivation()))
print(
    "pile de l'automate à pile (début) :",
    [cfg[0][2] for cfg in pda_trace(grammar_to_pda(anbn), "ab")[:4]],
)
cs = ContextSensitiveGrammar(
    "S",
    [
        (["S"], ["a", "S", "B", "C"]),
        (["S"], ["a", "B", "C"]),
        (["C", "B"], ["B", "C"]),
        (["a", "B"], ["a", "b"]),
        (["b", "B"], ["b", "b"]),
        (["b", "C"], ["b", "c"]),
        (["c", "C"], ["c", "c"]),
    ],
    nonterminals={"S", "B", "C"},
)
print("contextuelle a^n b^n c^n :", cs.accepts("aabbcc"), cs.accepts("aabbc"))

# 7 -------------------------------------------------------------------------------------------
section("Interface Language et génération d'exercices")
lang = Language.from_regex("(a|b)*ab")
print(lang, "| mots :", list(lang.enumerate(3)), "| ==", lang == Language.from_automaton(suffix))
print(
    "union/étoile/miroir :",
    lang.union(Language.from_words(["b"])).accepts("b"),
    lang.star().accepts("abab"),
    lang.reverse().accepts("ba"),
)
for kind in KINDS:
    ex = generate_exercise(kind, seed=3)
    print(
        f"[{kind}] {ex.statement[:58]}… | solution de référence correcte :",
        bool(ex.check(ex.solution)),
    )

# 8 -------------------------------------------------------------------------------------------
section("Visualisation : DOT, TikZ, LaTeX, SVG/PNG/PDF, animation HTML (objectifs 40–41)")
(OUT / "compteur.dot").write_text(d.dot(), encoding="utf-8")
(OUT / "compteur.tex").write_text(d.latex(), encoding="utf-8")
d.animate("aab", path=str(OUT / "animation.html"))
print("écrits : compteur.dot, compteur.tex (TikZ), animation.html (ouvrir dans un navigateur)")
if shutil.which("dot"):
    d.svg(str(OUT / "compteur.svg"))
    d.png(str(OUT / "compteur.png"))
    d.pdf(str(OUT / "compteur.pdf"))
    print("écrits : compteur.svg, compteur.png, compteur.pdf (Graphviz)")
else:
    print("Graphviz (dot) introuvable : SVG/PNG/PDF sautés")

# 9 -------------------------------------------------------------------------------------------
section("Vue 3D (Panda3D)")
positions = th.layout_3d()
print(
    "layout_3d :",
    len(positions),
    "états, état initial à x =",
    round(positions[th.initial_state][0], 1),
)
soft = True if args.software else None
try:
    th.render_3d(str(OUT / "vue_3d.png"), word="aba", azimuth=-25, elevation=22, software=soft)
    d.render_3d(str(OUT / "compteur_3d.png"), word="aab", step=2, software=soft)
    print("écrits : vue_3d.png, compteur_3d.png")
    if args.no_gui:
        print("--no-gui : fenêtre interactive sautée")
    else:
        print(
            "Fenêtre 3D : glisser = tourner, molette = zoom, espace = pas suivant, Échap = fermer"
        )
        viewer = th.show_3d("aba", run=False, software=soft)
        if args.seconds:
            viewer.taskMgr.do_method_later(
                args.seconds, lambda task: viewer.taskMgr.stop(), "auto-close"
            )
        try:
            viewer.run()
        finally:
            viewer.destroy()
except ImportError as error:
    print("sauté :", error)

print("\nVisite terminée. Fichiers dans", OUT)
