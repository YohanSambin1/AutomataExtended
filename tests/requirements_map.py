"""The 62 objectives of the statement (§4.1) → the public API implementing each.

Used by ``tests/test_requirements.py`` (every entry must exist, be documented and
state its complexity) and by ``scripts/make_requirements.py`` (generates REQUIREMENTS.md).
"""

P = "automata_extensions"
FA = f"{P}.fa.ExtendedFA"
DFA = f"{P}.fa.ExtendedDFA"
NFA = f"{P}.fa.ExtendedNFA"
RX = f"{P}.regex.ast.Regex"
G = f"{P}.grammar.Grammar"

# number: (level, objective, [API paths])
OBJECTIVES = {
    1: (1, "DFS, iterative and recursive", [f"{FA}.dfs"]),
    2: (1, "BFS", [f"{FA}.bfs"]),
    3: (1, "Accessible states", [f"{FA}.accessible_states"]),
    4: (1, "Is a state accessible", [f"{FA}.is_accessible"]),
    5: (1, "Coaccessible states", [f"{FA}.coaccessible_states"]),
    6: (1, "Is a state coaccessible", [f"{FA}.is_coaccessible"]),
    7: (1, "Useful states", [f"{FA}.useful_states"]),
    8: (1, "Trim", [f"{FA}.trim"]),
    9: (1, "Is trim", [f"{FA}.is_trim"]),
    10: (1, "Strongly connected components (Tarjan)", [f"{FA}.strongly_connected_components"]),
    11: (1, "Cycle detection", [f"{FA}.has_cycle"]),
    12: (1, "Cycle detection from a state", [f"{FA}.has_cycle_from"]),
    13: (1, "Empty-language decision", [f"{FA}.is_empty"]),
    14: (1, "Infinite-language decision", [f"{FA}.is_finite"]),
    15: (1, "Word recognition", [f"{FA}.accepts"]),
    16: (1, "Execution trace", [f"{DFA}.execution_trace", f"{NFA}.execution_trace", f"{FA}.run"]),
    17: (1, "States reachable from a state", [f"{FA}.reachable_states"]),
    18: (1, "Predecessors of a state", [f"{FA}.predecessors_graph"]),
    19: (1, "Induced sub-automaton", [f"{FA}.induced_subautomaton"]),
    20: (1, "Is complete", [f"{DFA}.is_complete"]),
    21: (1, "Completion (sink state)", [f"{DFA}.complete"]),
    22: (1, "Complement", [f"{DFA}.complement"]),
    23: (1, "Cartesian product", [f"{DFA}.product"]),
    24: (1, "Language inclusion", [f"{FA}.is_included_in"]),
    25: (1, "Language equality", [f"{FA}.is_equivalent", f"{FA}.distinguishing_word"]),
    26: (1, "Isomorphism", [f"{DFA}.is_isomorphic_to", f"{DFA}.isomorphism_to"]),
    27: (1, "Is prefix-closed", [f"{DFA}.is_prefix_closed"]),
    28: (1, "Largest prefix-closed sub-language", [f"{DFA}.prefix_closed_sublanguage"]),
    29: (1, "Distinguishable states", [f"{DFA}.distinguishable_states", f"{DFA}.pair_table"]),
    30: (1, "Myhill–Nerode classes of states", [f"{DFA}.equivalence_classes"]),
    31: (1, "Is minimal", [f"{DFA}.is_minimal"]),
    32: (1, "Minimisation", [f"{DFA}.minimize"]),
    33: (1, "Is deterministic", [f"{NFA}.is_deterministic", f"{DFA}.is_deterministic"]),
    34: (1, "ε-closure", [f"{NFA}.epsilon_closure", f"{NFA}.epsilon_closure_of_set"]),
    35: (1, "Determinisation (subset construction)", [f"{NFA}.determinize"]),
    36: (1, "Reverse", [f"{FA}.reverse"]),
    37: (1, "ε-transition removal", [f"{NFA}.remove_epsilon_transitions"]),
    38: (1, "Universal-language decision", [f"{DFA}.is_universal"]),
    39: (1, "State elimination on a normalised ε-NFA", [f"{FA}.to_regex_ast"]),
    40: (1, "DOT export", [f"{FA}.dot", f"{FA}.graph"]),
    41: (
        1,
        "SVG / PDF / TikZ export",
        [f"{FA}.svg", f"{FA}.pdf", f"{FA}.png", f"{FA}.tikz", f"{FA}.latex"],
    ),
    42: (2, "Union", [f"{DFA}.union", f"{FA}.union"]),
    43: (2, "Intersection", [f"{DFA}.intersection"]),
    44: (2, "Difference", [f"{DFA}.difference"]),
    45: (2, "Concatenation", [f"{FA}.concatenation"]),
    46: (2, "Kleene star", [f"{FA}.kleene_star"]),
    47: (2, "Left quotient", [f"{DFA}.left_quotient_word", f"{NFA}.left_quotient_word"]),
    48: (2, "Right quotient", [f"{DFA}.right_quotient_word", f"{NFA}.right_quotient_word"]),
    49: (
        2,
        "Brzozowski derivatives",
        [f"{RX}.derivative", f"{RX}.derivative_word", f"{RX}.to_brzozowski_dfa"],
    ),
    50: (2, "Brzozowski automaton / minimisation", [f"{FA}.brzozowski_minimize"]),
    51: (2, "regex → NFA (Thompson)", [f"{NFA}.from_regex"]),
    52: (2, "NFA → DFA", [f"{NFA}.to_dfa"]),
    53: (2, "DFA → regex by state elimination", [f"{FA}.to_regex"]),
    54: (2, "DFA → regex by Arden's lemma", [f"{FA}.to_regex_arden"]),
    55: (
        3,
        "Automaton ↔ regular grammar",
        [f"{FA}.to_grammar", f"{NFA}.from_grammar", f"{NFA}.from_grammar_string"],
    ),
    56: (
        3,
        "Derivation trees",
        [f"{G}.parse", f"{FA}.derivation_tree", f"{G}.leftmost_derivation"],
    ),
    57: (3, "Arden's lemma", [f"{P}.regex.equations.arden"]),
    58: (
        3,
        "Systems of rational equations",
        [f"{P}.regex.equations.SystemOfEquations.solve", f"{P}.regex.equations.RegexSolver.solve"],
    ),
    59: (3, "Myhill–Nerode classes of the language", [f"{DFA}.myhill_nerode_partition"]),
    60: (3, "Residual automaton", [f"{DFA}.residual_automaton"]),
    61: (3, "Automaton morphisms", [f"{FA}.is_morphism_to", f"{FA}.quotient_by", f"{FA}.project"]),
    62: (3, "Syntactic monoid", [f"{DFA}.syntactic_monoid", f"{DFA}.transition_monoid"]),
}

# wish-list items of §1 / §2.3–2.5 that are not among the 62 objectives
EXTRAS = {
    "Language interface (accepts, enumerate, conversions, rational operations)": [
        f"{P}.language.Language"
    ],
    "Regex AST, simplify, nullable, firstpos/lastpos/followpos, direct regex → DFA": [
        f"{RX}.simplify",
        f"{RX}.nullable",
        f"{RX}.firstpos",
        f"{RX}.followpos",
        f"{RX}.to_dfa",
    ],
    "Grammar classes (regular, context-free, context-sensitive, unrestricted)": [
        f"{P}.grammar.RegularGrammar",
        f"{P}.grammar.ContextFreeGrammar",
        f"{P}.grammar.ContextSensitiveGrammar",
        f"{P}.grammar.UnrestrictedGrammar",
    ],
    "Grammar: derive, derivations, parse, to_pda": [
        f"{G}.derive",
        f"{G}.rightmost_derivation",
        f"{G}.to_pda",
        f"{G}.simplify",
    ],
    "ParseTree / Node / Leaf with draw, to_dot, to_svg": [
        f"{P}.grammar.trees.ParseTree.draw",
        f"{P}.grammar.trees.ParseTree.to_dot",
        f"{P}.grammar.trees.ParseTree.to_svg",
    ],
    "Grammar → regex (strongly regular grammars)": [f"{P}.grammar.regular.grammar_to_regex"],
    "Counter-example word between two automata": [f"{FA}.distinguishing_word"],
    "Exercise generation": [f"{P}.exercises.generate_exercise"],
    "PDA trace (stack contents)": [f"{P}.grammar.pda.pda_trace"],
    "Synchronised product (different alphabets)": [f"{FA}.synchronized_product"],
    "Shortest words": [f"{FA}.shortest_words", f"{FA}.iter_shortest_words"],
    "Animated reading (HTML)": [f"{FA}.animate"],
    "3D view (Panda3D): interactive window, PNG render, layout": [
        f"{FA}.show_3d",
        f"{FA}.render_3d",
        f"{FA}.layout_3d",
        f"{P}.layout3d.force_layout_3d",
    ],
    "Transition monoid, Myhill–Nerode partition objects": [
        f"{P}.algebra.TransitionMonoid",
        f"{P}.algebra.MyhillNerodePartition",
    ],
    "Optimised regex conversions": [f"{FA}.to_regex_optimum", f"{FA}.to_regex_arden_optimum"],
}


def resolve(path):
    """Import ``package.module.Class.attr`` by trying the longest importable module prefix."""
    import importlib

    parts = path.split(".")
    for i in range(len(parts), 0, -1):
        try:
            obj = importlib.import_module(".".join(parts[:i]))
        except ImportError:
            continue
        for name in parts[i:]:
            obj = getattr(obj, name)
        return obj
    raise ImportError(path)
