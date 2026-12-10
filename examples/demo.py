"""A guided tour of automata_extensions. Run with:  python examples/demo.py"""

from automata_extensions.fa import ExtendedDFA, ExtendedNFA
from automata_extensions.grammar import parse
from automata_extensions.language import Language
from automata_extensions.regex import parse_regex

# 1. A DFA: words over {a,b} whose number of a's is a multiple of 3 ----------------------------
d = ExtendedDFA(
    states={"0", "1", "2"},
    input_symbols={"a", "b"},
    transitions={
        "0": {"a": "1", "b": "0"},
        "1": {"a": "2", "b": "1"},
        "2": {"a": "0", "b": "2"},
    },
    initial_state="0",
    final_states={"0"},
)
print(
    "accessible:",
    sorted(d.accessible_states()),
    "| trim:",
    d.is_trim(),
    "| minimal:",
    d.is_minimal(),
)
print("run aaab :", d.run("aaab"))
print("regex    :", d.to_regex_optimum(), "  (Arden:", d.to_regex_arden_optimum() + ")")
print("grammar  :\n" + str(d.to_grammar()))
print("pair table (round at which each pair is distinguished):")
print(d.pair_table_str(show_round=True))

# 2. Immutability and chaining -----------------------------------------------------------------
m = d.reverse().determinize().minimize()  # reverse -> NFA, determinize -> DFA, minimize -> DFA
print("chain ok :", m.is_equivalent(d), "| original untouched:", len(d.states), "states")

# 3. NFA with ε-transitions ------------------------------------------------------------------------
n = ExtendedNFA.from_regex("(a|b)*a", input_symbols={"a", "b"})  # Thompson's construction
print(
    "Thompson :",
    len(n.states),
    "states | closure of the start:",
    sorted(n.epsilon_closure(n.initial_state)),
)
print("subset construction ->", len(n.determinize().minimize().states), "states after minimisation")
print("trace    :", n.run("aba"))

# 4. Comparing automata, with a counter-example --------------------------------------------------
other = ExtendedDFA.from_suffix({"a", "b"}, "ab")
print(
    "equivalent?",
    d.is_equivalent(other),
    "| shortest distinguishing word:",
    repr(d.distinguishing_word(other)),
)

# 5. Regular expressions: Brzozowski derivatives -----------------------------------------------
r = parse_regex("(a|b)*abb")
print("derivative by 'ab':", r.derivative_word("ab"), "| matches 'aabb':", r.matches("aabb"))
print(
    "derivative automaton:",
    len(r.to_brzozowski_dfa({"a", "b"}).states),
    "states;",
    "followpos automaton:",
    len(r.to_dfa({"a", "b"}).states),
    "states",
)

# 6. Grammars ----------------------------------------------------------------------------------
g = parse("S -> aSb | ε")
tree = g.parse("aabb")
print(tree.draw())
print("leftmost :", tree.format_derivation(tree.leftmost_derivation()))
print("regex of 'S -> aS | Sb | c':", parse("S -> aS | Sb | c").to_regex())

# 7. Languages, independent of their representation --------------------------------------------
lang = Language.from_regex("(a|b)*ab")
print(
    "enumerate:",
    list(lang.enumerate(3)),
    "| same language as the suffix DFA:",
    lang == Language.from_automaton(ExtendedDFA.from_suffix({"a", "b"}, "ab")),
)

# 8. Algebra -----------------------------------------------------------------------------------
monoid = d.syntactic_monoid()
print(
    "syntactic monoid:",
    len(monoid),
    "elements, group:",
    monoid.is_group(),
    "aperiodic:",
    monoid.is_aperiodic(),
)
print("Myhill-Nerode representatives:", d.myhill_nerode_partition().representatives)
