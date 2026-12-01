import pytest

from automata_extensions.algebra import MyhillNerodePartition, SyntacticMonoid, TransitionMonoid
from automata_extensions.fa import ExtendedDFA
from conftest import language, lib_dfa


def test_pair_table_of_minimal_dfa(d):
    assert d.distinguishable_states() == {
        frozenset({"0", "1"}),
        frozenset({"0", "2"}),
        frozenset({"1", "2"}),
    }
    assert d.pair_table() == {
        frozenset({"0", "1"}): 0,
        frozenset({"0", "2"}): 0,
        frozenset({"1", "2"}): 1,
    }
    assert d.pair_table_str(show_round=True) == "  0 1\n1 0\n2 0 1"
    assert d.pair_table_str() == "  0 1\n1 x\n2 x x"


def test_print_pair_table(d, capsys):
    d.print_pair_table(show_round=True)
    assert capsys.readouterr().out.splitlines()[1] == "1 0"


@pytest.fixture
def redundant():
    # q1 and q2 are equivalent (both final, loop on a/b); q3 is inaccessible
    return ExtendedDFA(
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


def test_equivalence_classes_and_minimize(redundant):
    assert {frozenset(c) for c in redundant.equivalence_classes()} == {
        frozenset({"q0"}),
        frozenset({"q1", "q2"}),
        frozenset({"q3"}),
    }
    assert not redundant.is_minimal()
    m = redundant.minimize()
    assert len(m.states) == 2 and m.is_minimal() and m.is_equivalent(redundant)
    assert redundant.minimize(keep_original_names=True).states <= redundant.states


def test_minimize_keeps_complete_dfa_complete_and_partial_partial(messy):
    m = messy.minimize()
    assert not m.is_complete() and m.states == {frozenset({"s"}), frozenset({"t"})}
    c = messy.complete().minimize()
    assert c.is_complete() and len(c.states) == 3  # s, t, sink


def test_minimize_matches_library(rdfa):
    ours, lib = rdfa.minimize(), lib_dfa(rdfa).minify()
    assert len(ours.states) == len(lib.states) and language(ours) == language(rdfa)
    assert ours.minimize().is_isomorphic_to(ours) and ours.is_minimal()


def test_minimize_empty_language_partial(messy):
    dead = ExtendedDFA(
        states={"a", "b"},
        input_symbols={"x"},
        transitions={"a": {}, "b": {"x": "a"}},
        initial_state="a",
        final_states=set(),
        allow_partial=True,
    )
    assert len(dead.minimize().states) == 1 and dead.minimize().is_empty()


def test_brzozowski_matches_minimize(rdfa):
    b = rdfa.brzozowski_minimize()
    assert b.is_equivalent(rdfa) and len(b.states) == len(lib_dfa(rdfa).minify().states)


def test_residual_automaton(d):
    r = d.residual_automaton()
    assert sorted(r.states) == ["q0", "q1", "q2"] and r.is_equivalent(d) and r.initial_state == "q0"


def test_myhill_nerode_partition(d):
    p = d.myhill_nerode_partition()
    assert isinstance(p, MyhillNerodePartition) and len(p) == 3
    assert p.representatives == ["", "a", "aa"]
    assert p.equivalent("b", "") and p.equivalent("aaa", "") and not p.equivalent("a", "aa")
    assert p.distinguishing_suffix("a", "aa") == "a" and p.distinguishing_suffix("b", "") is None
    assert p.class_of("aaa").is_final


# ------------------------------------------------------------------------ monoids
def test_syntactic_monoid_of_modular_counter(d):
    m = d.syntactic_monoid()
    assert isinstance(m, SyntacticMonoid) and len(m) == 3 and m.is_group() and m.is_commutative()
    assert not m.is_aperiodic() and m.words[m.identity] == ""
    assert m.element_of("aaa") == m.identity and m.element_of("b") == m.identity


def test_syntactic_monoid_of_a_star_free_language():
    d = ExtendedDFA.from_substring({"a", "b"}, "ab")
    m = d.syntactic_monoid()
    assert m.is_aperiodic() and not m.is_group() and len(m.idempotents()) >= 2
    assert m.multiply(m.identity, m.element_of("ab")) == m.element_of("ab")


def test_syntactic_monoid_is_invariant_under_redundancy(redundant):
    assert len(redundant.syntactic_monoid()) == len(redundant.minimize().syntactic_monoid())
    assert len(redundant.transition_monoid()) >= len(redundant.syntactic_monoid())
    assert isinstance(redundant.transition_monoid(), TransitionMonoid)


def test_monoid_table_is_closed(d):
    t = d.syntactic_monoid().table()
    names = set(t)
    assert all(set(row) == names and set(row.values()) <= names for row in t.values())


def test_monoid_homomorphism_property(rdfa):
    m = rdfa.syntactic_monoid()
    for u, v in [("a", "b"), ("ab", "ba"), ("aab", "b")]:
        assert m.multiply(m.element_of(u), m.element_of(v)) == m.element_of(u + v)
