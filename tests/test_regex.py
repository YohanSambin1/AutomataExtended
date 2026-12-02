import itertools

import pytest
from automata.fa.nfa import NFA

from automata_extensions.exercises import random_regex
from automata_extensions.regex import (
    EMPTY,
    EPSILON,
    Literal,
    RegexSolver,
    RegexSyntaxError,
    SystemOfEquations,
    UnsupportedRegexError,
    arden,
    concat,
    parse_regex,
    star,
    union,
)
from conftest import all_words, language

AB = {"a", "b"}


def lang_of(regex, n=6):
    return {w for w in all_words(AB, n) if NFA.from_regex(regex, input_symbols=AB).accepts_input(w)}


# ------------------------------------------------------------------ AST and parser
def test_parser_and_printer_roundtrip():
    for text in ["a", "ab", "a|b", "(a|b)*a", "a*b+", "a?b", "(ab)*", "()", "(a|b)+c"]:
        assert parse_regex(text, {"a", "b", "c"}).to_string() == text


@pytest.mark.parametrize("bad", ["(a", "a)", "|a", "a||b", "*a", ""])
def test_syntax_errors(bad):
    with pytest.raises(RegexSyntaxError):
        parse_regex(bad)


@pytest.mark.parametrize("unsupported", ["a&b", "a^b", "a{2}", "[ab]", "a b"])
def test_unsupported_features(unsupported):
    with pytest.raises(UnsupportedRegexError):
        parse_regex(unsupported)


def test_nullable_and_derivative():
    r = parse_regex("(a|b)*a(a|b)")
    assert not r.nullable() and parse_regex("a*").nullable() and parse_regex("a?").nullable()
    assert parse_regex("ab").derivative("a").to_string() == "b"
    assert parse_regex("ab").derivative("b") == EMPTY
    assert parse_regex("a*").derivative("a").to_string() == "a*"


def test_derivative_by_word_and_matching():
    r = parse_regex("(a|b)*abb")
    assert r.derivative_word("ab").matches("b") and r.matches("aabb") and not r.matches("abab")


def test_matches_agrees_with_library():
    for seed in range(40):
        r = random_regex(3, "ab", seed)
        nfa = NFA.from_regex(r.to_string(), input_symbols=AB)
        assert all(r.matches(w) == nfa.accepts_input(w) for w in all_words(AB, 5))


def test_smart_constructors():
    a, b = Literal("a"), Literal("b")
    assert union(a, a) == a and union(b, a) == union(a, b) and union(a, EMPTY) == a
    assert (
        concat(a, EPSILON) == a
        and concat(a, EMPTY) == EMPTY
        and star(star(a)) == star(a)
        and star(EMPTY) == EPSILON
    )


def test_simplify_examples():
    assert parse_regex("(a*|b)*").simplify().to_string() == "(a|b)*"
    assert parse_regex("(ab|ac)").simplify().to_string() == "a(b|c)"
    assert parse_regex("a|a").simplify().to_string() == "a"
    assert parse_regex("(a|())*").simplify().to_string() == "a*"
    assert parse_regex("()|aa*").simplify().to_string() == "a*"


def test_simplify_preserves_language_and_is_idempotent():
    for seed in range(60):
        r = random_regex(4, "ab", seed)
        s = r.simplify()
        assert s.simplify() == s
        assert all(r.matches(w) == s.matches(w) for w in all_words(AB, 5)), (r, s)
        assert s.size() <= r.size()


def test_reverse_regex():
    r = parse_regex("ab*c").reverse()
    assert r.matches("cb" "b" "a") and not r.matches("abc")


def test_glushkov_sets():
    r = parse_regex("(a|b)*a(a|b)")
    assert r.positions() == ("a", "b", "a", "a", "b")
    assert r.firstpos() == {1, 2, 3} and r.lastpos() == {4, 5}
    assert r.followpos()[3] == {4, 5} and r.followpos()[1] == {1, 2, 3}


def test_direct_conversions_agree_with_thompson():
    for seed in range(40):
        r = random_regex(3, "ab", seed)
        expected = lang_of(r.to_string())
        assert language(r.to_dfa(AB)) == expected
        assert language(r.to_brzozowski_dfa(AB)) == expected
        assert language(r.to_nfa(AB)) == expected


def test_brzozowski_dfa_is_finite_even_for_nested_stars():
    dfa = parse_regex("((a|b)*a)*").to_brzozowski_dfa({"a", "b"})
    assert len(dfa.states) < 10 and dfa.is_complete()
    assert dfa.minimize().is_equivalent(parse_regex("((a|b)*a)*").to_dfa({"a", "b"}))


# ------------------------------------------------------- automaton → regex
@pytest.mark.parametrize(
    "method", ["to_regex", "to_regex_arden", "to_regex_optimum", "to_regex_arden_optimum"]
)
def test_regex_conversions_dfa(rdfa, method):
    regex = getattr(rdfa, method)()
    got = set() if regex is None else lang_of(regex)
    assert got == language(rdfa)


@pytest.mark.parametrize("method", ["to_regex", "to_regex_arden", "to_regex_optimum"])
def test_regex_conversions_nfa_with_epsilon(rnfa, method):
    regex = getattr(rnfa, method)()
    got = set() if regex is None else lang_of(regex)
    assert got == language(rnfa)


def test_regex_of_counter_automaton(d):
    assert d.to_regex_optimum() == d.to_regex_arden_optimum() == "(ab*ab*a|b)*"
    assert len(d.to_regex_optimum()) <= len(d.to_regex())


def test_regex_of_empty_language_is_none(empty_dfa):
    assert empty_dfa.to_regex() is None and empty_dfa.to_regex_arden() is None
    assert empty_dfa.to_regex_optimum() is None


def test_regex_order_argument(d):
    assert lang_of(d.to_regex(order=["2", "1", "0"])) == language(d)
    with pytest.raises(ValueError):
        d.to_regex(order=["0", "1"])


def test_reserved_symbols_cannot_be_written():
    from automata_extensions.fa import ExtendedDFA

    weird = ExtendedDFA(
        states={"q"},
        input_symbols={"*"},
        transitions={"q": {"*": "q"}},
        initial_state="q",
        final_states={"q"},
    )
    with pytest.raises(ValueError):
        weird.to_regex()


# ------------------------------------------------------------- Arden, equations
def test_arden_lemma():
    assert arden(Literal("a"), Literal("b")).to_string() == "a*b"
    assert arden(EMPTY, Literal("b")).to_string() == "b"


def test_system_of_equations_solves_with_gauss_jordan():
    s = SystemOfEquations(["X", "Y"])
    s.add_term("X", "X", Literal("a"))
    s.add_term("X", "Y", Literal("b"))
    s.add_term("Y", "X", Literal("c"))
    s.add_constant("X", EPSILON)
    sol = s.solve()
    assert set(sol) == {"X", "Y"}
    # check by substitution: X = aX | bY | ε  and  Y = cX
    x, y = sol["X"], sol["Y"]
    for w in all_words({"a", "b", "c"}, 4):
        in_x = x.matches(w)
        rhs = (
            (w == "") or (w[:1] == "a" and x.matches(w[1:])) or (w[:1] == "b" and y.matches(w[1:]))
        )
        assert in_x == rhs
        assert y.matches(w) == (w[:1] == "c" and x.matches(w[1:]))


def test_solving_in_any_order_gives_the_same_language(d):
    solver = RegexSolver(d)
    reference = solver.solve_initial()
    for order in itertools.permutations(["0", "1", "2"]):
        other = solver.solve_initial(order)
        assert all(reference.matches(w) == other.matches(w) for w in all_words(AB, 6))


def test_order_must_be_a_permutation():
    with pytest.raises(ValueError):
        SystemOfEquations(["X", "Y"]).solve(["X"])
