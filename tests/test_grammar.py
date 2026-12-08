import random

import pytest
from automata.fa.nfa import NFA

from automata_extensions.fa import ExtendedNFA
from automata_extensions.grammar import (
    ContextFreeGrammar,
    ContextSensitiveGrammar,
    Empty,
    Grammar,
    Nonterminal,
    NotStronglyRegularError,
    ParseError,
    ParseTree,
    RegularGrammar,
    Sequence,
    Terminal,
    TerminalAndNonterminal,
    TerminalOnly,
    UnrestrictedGrammar,
    grammar_to_pda,
    grammar_to_regex,
    grammar_to_regex_ast,
    parse,
    pda_trace,
    production_from_symbols,
    symbols_of,
)
from conftest import all_words, language

AB = {"a", "b"}


def lang_of(regex, n=6):
    nfa = NFA.from_regex(regex, input_symbols=AB)
    return {w for w in all_words(AB, n) if nfa.accepts_input(w)}


# ---------------------------------------------------------------------- parser
def test_spaced_and_compact_notations_agree():
    g, h = parse("S -> a A | b S\nA -> a A | ε"), parse("S -> aA | bS\nA -> aA | ε")
    assert g.productions == h.productions and sorted(h.terminals) == ["a", "b"]


def test_declaration_line_and_longest_name():
    g = parse("N: S AB A B\nS -> aAB | AB\nAB -> bb\nA -> a\nB -> c")
    assert sorted(g.nonterminals) == ["A", "AB", "B", "S"]
    assert str(g) == "S -> a AB | AB\nAB -> bb\nA -> a\nB -> c"
    split = parse("N: S AB A B\nS -> AB | A B\nA -> a\nB -> b\nAB -> cc")
    assert split.productions["S"] == [
        Sequence((Nonterminal("AB"),)),
        Sequence((Nonterminal("A"), Nonterminal("B"))),
    ]


def test_state_style_names():
    g = parse("q0 -> a q1 | ε\nq1 -> b q0")
    assert g.productions["q0"] == [TerminalAndNonterminal("a", "q1"), Empty()] and g.start == "q0"


def test_str_roundtrips_through_parse():
    g = parse("S -> aSb | AB | ε\nA -> a\nB -> b")
    assert parse(str(g)).productions == g.productions


@pytest.mark.parametrize(
    "text,fragment",
    [
        ("S -> AB | aA, A -> a, B -> b", "several rules on one line"),
        ("Start -> aStart | b", "glued"),
        ("N: S\nT -> a", "not listed"),
        ("S -> a |", "empty alternative"),
        ("S a", "missing"),
        ("", "empty grammar"),
    ],
)
def test_parse_errors_are_explicit(text, fragment):
    with pytest.raises(ParseError, match=fragment):
        parse(text)


def test_production_shapes():
    S, a = Nonterminal("S"), Terminal("a")
    assert production_from_symbols([a, S]) == TerminalAndNonterminal("a", "S")
    assert production_from_symbols([]) == Empty() and production_from_symbols(
        [a, a]
    ) == TerminalOnly("aa")
    assert isinstance(production_from_symbols([S]), Sequence) and isinstance(
        production_from_symbols([S, a]), Sequence
    )
    for p in [Empty(), TerminalOnly("ab"), TerminalAndNonterminal("ab", "S"), Sequence((S, a, S))]:
        assert production_from_symbols(symbols_of(p)) == p


# ------------------------------------------------------- automaton ↔ grammar
def test_to_grammar_of_dfa(d):
    g = d.to_grammar()
    assert type(g).__name__ == "Grammar" and g.is_right_linear() and g.start == "0"
    assert str(g) == "0 -> a 1 | b 0 | ε\n1 -> a 2 | b 1\n2 -> a 0 | b 2"
    assert ExtendedNFA.from_grammar(g).is_equivalent(d)


def test_grammar_roundtrip_on_random_nfa(rnfa):
    g = rnfa.to_grammar()
    assert language(ExtendedNFA.from_grammar(g)) == language(rnfa)
    regex = grammar_to_regex(g)
    assert (set() if regex is None else lang_of(regex)) == language(rnfa)


def test_from_grammar_string_compact_notation():
    a = ExtendedNFA.from_grammar_string("S -> abS | bcS | bbS | a | b")
    assert a.accepts("bcbba") and not a.accepts("bcbbc")
    assert sorted(a.states) == ["S", "S_1", "S_2", "S_3", "accept"]
    assert ExtendedNFA.from_grammar_string("S -> aS | b").accepts("aab")


def test_from_grammar_non_linear_goes_through_regex():
    n = ExtendedNFA.from_grammar(parse("S -> AB | aA\nA -> a\nB -> b"))
    assert sorted(w for w in ["", "a", "aa", "ab", "ba", "bb"] if n.accepts(w)) == ["aa", "ab"]
    declared = ExtendedNFA.from_grammar_string("N: S AB\nS -> AB b\nAB -> aAB | a")
    assert declared.accepts("aab") and not declared.accepts("b")


def test_from_grammar_with_empty_language_and_epsilon_only():
    assert ExtendedNFA.from_grammar(parse("S -> aS")).is_empty()
    assert ExtendedNFA.from_grammar(parse("S -> ε")).accepts("")


def test_derivation_tree_chain(d):
    step = d.derivation_tree("aaa")
    assert step.sequence() == "0 => a1 => aa2 => aaa0 => aaa" and step.word() == "aaa"
    assert d.derivation_tree("aab") is None and d.derivation_tree("zz") is None


# ------------------------------------------------------------ grammar → regex
@pytest.mark.parametrize(
    "text,expected",
    [
        ("S -> aS | b", "a*b"),
        ("S -> Sab | c", "c(ab)*"),
        ("S -> aS | Sb | c", "a*cb*"),
        ("S -> XY\nX -> aX | b\nY -> Yc | d", "a*bdc*"),
    ],
)
def test_grammar_to_regex_examples(text, expected):
    assert grammar_to_regex(parse(text)) == expected


def test_grammar_to_regex_substitution_and_systems():
    assert lang_of(grammar_to_regex(parse("S -> AB | aA\nA -> a\nB -> b"))) == {"aa", "ab"}
    system = grammar_to_regex(parse("S -> A | B\nA -> aA | bB | ε\nB -> cA"))
    nfa = ExtendedNFA.from_grammar(parse("S -> A | B\nA -> aA | bB | ε\nB -> cA"))
    for w in all_words({"a", "b", "c"}, 5):
        assert nfa.accepts(w) == NFA.from_regex(
            system, input_symbols={"a", "b", "c"}
        ).accepts_input(w)


def test_left_linear_grammar_is_handled():
    import re

    regex = grammar_to_regex(parse("S -> Sa | Tb\nT -> Ta | ε"))  # T = a*, S = a*ba*
    assert lang_of(regex) == {w for w in all_words(AB, 6) if re.fullmatch("a*ba*", w)}


def test_empty_language_gives_none():
    assert grammar_to_regex(parse("S -> aS")) is None


@pytest.mark.parametrize(
    "text,fragment",
    [
        ("S -> aSb | ε", "middle"),
        ("S -> SS | a", "non-linear"),
        ("S -> aA\nA -> Sb | c", "mixes"),
    ],
)
def test_not_strongly_regular_is_refused_with_explanation(text, fragment):
    with pytest.raises(NotStronglyRegularError, match=fragment):
        grammar_to_regex(parse(text))
    with pytest.raises(ValueError):  # still an ordinary ValueError
        grammar_to_regex(parse(text))


def test_quiet_error_renders_one_line():
    try:
        grammar_to_regex(parse("S -> aSb | ε"))
    except NotStronglyRegularError as error:
        (line,) = error._render_traceback_()
        assert line.startswith("NotStronglyRegularError: Component {S}")


def test_regex_ast_of_simple_grammar():
    ast = grammar_to_regex_ast(parse("S -> aS | b"))
    assert (
        type(ast).__name__ == "Concat"
        and type(ast.left).__name__ == "Star"
        and ast.right.symbol == "b"
    )


# ---------------------------------------------------------------- simplification
def test_simplify_examples_from_the_doc():
    g = parse("1 -> a 2 | b 3\n2 -> a 2 | b 3 | ε\n3 -> a 3 | b 3")
    assert str(g.simplify()) == "1 -> a 2\n2 -> a 2 | ε"
    assert str(g.simplify(eliminate_epsilon=True)) == "1 -> a | a 2\n2 -> a | a 2"
    assert str(g.simplify(eliminate_epsilon=True, merge_equivalent=True)) == "1 -> a | a 1"
    h = parse("S -> A B | a\nA -> B\nB -> b | ε\nC -> c")
    assert (
        str(h.simplify(eliminate_epsilon=True, eliminate_unit=True))
        == "S -> A B | a | b | ε\nA -> b\nB -> b"
    )


def test_simplify_does_not_modify_the_original():
    g = parse("S -> aS | b\nT -> c")
    before = str(g)
    g.simplify(eliminate_epsilon=True, eliminate_unit=True, merge_equivalent=True)
    assert str(g) == before


@pytest.mark.parametrize(
    "options",
    [
        {},
        {"eliminate_epsilon": True},
        {"eliminate_unit": True},
        {"merge_equivalent": True},
        {"eliminate_epsilon": True, "eliminate_unit": True},
        {"eliminate_epsilon": True, "eliminate_unit": True, "merge_equivalent": True},
    ],
)
def test_simplify_preserves_language_and_is_idempotent(options):
    rng = random.Random(7)
    names = ["S", "A", "B", "C"]
    for _ in range(80):
        lines = []
        for name in names:
            alts = []
            for _ in range(rng.randint(1, 3)):
                body = [rng.choice(names + ["a", "b"]) for _ in range(rng.randint(0, 3))]
                alts.append(" ".join(body) if body else "ε")
            lines.append(f"{name} -> " + " | ".join(alts))
        g = parse("\n".join(lines))
        s = g.simplify(**options)
        assert s.words(5) == g.words(5), (str(g), str(s))
        assert str(s.simplify(**options)) == str(s)
        if options.get("eliminate_epsilon"):
            assert all(
                not any(isinstance(p, Empty) for p in ps)
                for a, ps in s.productions.items()
                if a != s.start
            )


# ---------------------------------------------------------------- parse trees
@pytest.fixture
def anbn():
    return parse("S -> aSb | ε")


def test_parse_tree_and_derivations(anbn):
    tree = anbn.parse("aabb")
    assert isinstance(tree, ParseTree) and tree.word() == "aabb"
    left = ParseTree.format_derivation(tree.leftmost_derivation())
    right = ParseTree.format_derivation(tree.rightmost_derivation())
    assert left == right == "S => a S b => a a S b b => a a b b"
    assert tree.draw().splitlines()[0] == "S" and "ε" in tree.draw()
    assert (
        tree.to_dot().startswith("digraph") and tree.to_dot().count("->") == 7
    )  # 8 nodes, 7 edges


def test_leftmost_and_rightmost_differ_with_two_nonterminals():
    g = parse("S -> A B\nA -> a\nB -> b")
    tree = g.parse("ab")
    assert ParseTree.format_derivation(tree.leftmost_derivation()) == "S => A B => a B => a b"
    assert ParseTree.format_derivation(tree.rightmost_derivation()) == "S => A B => A b => a b"
    assert g.leftmost_derivation("ba") is None and g.rightmost_derivation("ab")


def test_parse_handles_ambiguity_epsilon_unit_and_left_recursion():
    assert parse("S -> SS | a | ε").accepts("aaa")
    assert parse("E -> E + T | T\nT -> T * F | F\nF -> ( E ) | x").accepts("x+x*(x+x)")
    assert parse("S -> A\nA -> B\nB -> b").accepts("b") and not parse(
        "S -> A\nA -> B\nB -> b"
    ).accepts("bb")
    assert "aab" not in parse("S -> aSb | ε") and "" in parse("S -> aSb | ε")


def test_derive_and_words(anbn):
    first = anbn.derive()
    assert len(first) == 2 and anbn.derive(first[0]) != []
    assert anbn.derive(leftmost=True) == first
    assert anbn.words(6) == {"", "ab", "aabb", "aaabbb"}
    assert parse("S -> SS | a").words(3) == {"a", "aa", "aaa"}


def test_grammar_to_nfa_and_classes():
    g = parse("S -> aS | b")
    assert g.to_nfa().accepts("aab") and RegularGrammar("S", g.productions).is_right_linear()
    with pytest.raises(ValueError):
        RegularGrammar("S", parse("S -> aSb | ε").productions)
    assert isinstance(ContextFreeGrammar("S", g.productions), Grammar)
    assert g != parse("S -> a") and g == parse("S -> b | aS")


# --------------------------------------------------------------------------- PDA
def test_grammar_to_pda_accepts_the_language(anbn):
    pda = grammar_to_pda(anbn)
    assert pda.accepts_input("aabb") and pda.accepts_input("") and not pda.accepts_input("aab")


def test_pda_trace_shows_the_stack():
    pda = grammar_to_pda(parse("S -> aSb | ε"))
    steps = pda_trace(pda, "ab")
    assert steps[0] == [("start", "ab", ("$",))]
    assert steps[1] == [("loop", "ab", ("N:S", "$"))]  # axiom on top of the bottom marker
    assert any(cfg[2] == ("T:a", "N:S", "T:b", "$") for step in steps for cfg in step)
    assert len(pda_trace(pda, "ba", max_steps=50)) <= 50  # rejected word: the trace is bounded


# ------------------------------------------------------------ Chomsky hierarchy
def test_context_sensitive_grammar_anbncn():
    # classic: a^n b^n c^n
    g = ContextSensitiveGrammar(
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
    assert g.accepts("abc") and g.accepts("aabbcc") and g.accepts("aaabbbccc")
    assert not g.accepts("aabbc") and not g.accepts("abcabc") and not g.accepts("")
    derivation = g.derivation("aabbcc")
    assert derivation[0] == ("S",) and derivation[-1] == tuple("aabbcc")


def test_context_sensitive_rejects_shrinking_rules():
    with pytest.raises(ValueError):
        ContextSensitiveGrammar("S", [(["S"], ["a", "S"]), (["a", "S"], ["a"])], nonterminals={"S"})
    ContextSensitiveGrammar(
        "S", [(["S"], []), (["S"], ["a"])], nonterminals={"S"}
    )  # S -> ε allowed


def test_unrestricted_grammar_needs_a_nonterminal_on_the_left():
    with pytest.raises(ValueError):
        UnrestrictedGrammar("S", [(["a"], ["b"])], nonterminals={"S"})
    g = UnrestrictedGrammar(
        "S", [(["S"], ["a", "S"]), (["S"], ["b"]), (["a", "S"], ["b"])], nonterminals={"S"}
    )
    assert g.accepts("b") and g.derive() == [("a", "S"), ("b",)]
