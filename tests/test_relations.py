import random

import pytest

from automata_extensions.exercises import random_dfa
from automata_extensions.fa import ExtendedDFA, ExtendedNFA
from conftest import all_words, language, lib_dfa

SYMS = "ab"


def other_dfa(seed):
    return random_dfa(random.Random(seed + 1000).randint(1, 4), SYMS, seed + 1000)


# ------------------------------------------------------------ completion / complement
def test_complete_adds_a_named_sink(messy):
    c = messy.complete()
    assert c.is_complete() and "sink" in c.states and c.is_equivalent(messy)
    assert messy.complete(sink_name="Ω").states >= {"Ω"}


def test_complete_on_complete_is_equivalent(d):
    assert d.is_complete() and d.complete() == d


def test_complement_completes_first(messy):
    """Classic mistake: a missing transition must *accept* in the complement."""
    comp = messy.complement()
    assert comp.is_complete()
    for w in all_words(SYMS, 5):
        assert comp.accepts(w) != messy.accepts(w)


def test_complement_options(d):
    c = d.complement(minify=True, retain_names=True)
    assert c.states == {"0", "1", "2"} and c.is_complete()
    assert d.complement().complement() == d


def test_is_universal(d):
    assert not d.is_universal()
    assert ExtendedDFA.universal_language({"a", "b"}).is_universal()
    assert d.union(d.complement()).is_universal()


# ------------------------------------------------------------------ product & co
def test_product_states_are_reachable_pairs(d):
    p = d.product(d, is_final=lambda s1, s2: s1 == s2)
    assert p.states == {("0", "0"), ("1", "1"), ("2", "2")}


def test_product_state_name_and_collision(d):
    p = d.product(d, state_name=lambda x, y: f"{x}{y}")
    assert "00" in p.states
    with pytest.raises(ValueError):
        d.product(d, state_name=lambda x, y: "same")


def test_alphabet_mismatch_is_refused(d):
    other = ExtendedDFA.universal_language({"a", "b", "c"})
    for op in (
        d.product,
        d.union,
        d.intersection,
        d.difference,
        d.is_included_in,
        d.is_equivalent,
        d.is_disjoint,
        d.distinguishing_word,
    ):
        with pytest.raises(ValueError):
            op(other)


def test_boolean_operations_match_brute_force(rdfa):
    other = other_dfa(len(rdfa.states) * 7)
    a, b = language(rdfa), language(other)
    assert language(rdfa.union(other)) == a | b
    assert language(rdfa.intersection(other)) == a & b
    assert language(rdfa.difference(other)) == a - b
    assert language(rdfa.symmetric_difference(other)) == a ^ b
    assert language(rdfa.complement()) == set(all_words(SYMS, 6)) - a


def test_operators_still_work(d):
    assert (d | d) == d and (d & d) == d and (~d).accepts("a") and (d ^ d).is_empty()


def test_boolean_operations_on_partial_dfas(messy):
    full = messy.complete()
    assert messy.union(messy).is_equivalent(messy) and messy.difference(full).is_empty()


# ---------------------------------------------------------------------- relations
def test_inclusion_equivalence_disjointness_match_library(rdfa):
    other = other_dfa(len(rdfa.states) * 7)
    assert rdfa.is_included_in(other) == (lib_dfa(rdfa) <= lib_dfa(other))
    assert rdfa.is_equivalent(other) == (lib_dfa(rdfa) == lib_dfa(other))
    assert rdfa.is_disjoint(other) == lib_dfa(rdfa).isdisjoint(lib_dfa(other))
    assert rdfa.language_subset(other) == rdfa.is_included_in(other)


def test_distinguishing_word_is_a_shortest_counterexample(rdfa):
    other = other_dfa(len(rdfa.states) * 7)
    w = rdfa.distinguishing_word(other)
    if rdfa.is_equivalent(other):
        assert w is None
    else:
        assert rdfa.accepts(w) != other.accepts(w)
        assert all(rdfa.accepts(x) == other.accepts(x) for x in all_words(SYMS, len(w) - 1))


def test_relations_between_nfa_and_dfa(d):
    nfa = ExtendedNFA.from_regex("(b*ab*ab*a)*b*", input_symbols={"a", "b"})
    assert nfa.is_equivalent(d) and d.is_equivalent(nfa)


# -------------------------------------------------------------------- isomorphism
def test_isomorphism_on_renamed_copy(rdfa):
    assert rdfa.is_isomorphic_to(rdfa.relabeled("z"))
    mapping = rdfa.isomorphism_to(rdfa.relabeled("z"))
    assert mapping is not None and set(mapping) == set(rdfa.states)


def test_isomorphic_is_stronger_than_equivalent(d):
    bigger = ExtendedDFA(
        states={"0", "1", "2", "3"},
        input_symbols={"a", "b"},
        transitions={
            "0": {"a": "1", "b": "3"},
            "1": {"a": "2", "b": "1"},
            "2": {"a": "0", "b": "2"},
            "3": {"a": "1", "b": "3"},
        },
        initial_state="0",
        final_states={"0", "3"},
    )  # 3 is a clone of 0
    assert bigger.is_equivalent(d) and not bigger.is_isomorphic_to(d)
    assert d.is_isomorphic_to(d.minimize(keep_original_names=True))


def test_isomorphism_with_inaccessible_states_uses_backtracking(messy):
    twin = messy.relabeled("w")
    assert messy.is_isomorphic_to(twin)
    broken = ExtendedDFA(
        states=messy.states,
        input_symbols=messy.input_symbols,
        transitions={**{q: dict(r) for q, r in messy.transitions.items()}, "x": {"b": "y"}},
        initial_state="s",
        final_states=messy.final_states,
        allow_partial=True,
    )
    assert not messy.is_isomorphic_to(broken)


def test_different_alphabets_are_never_isomorphic(d):
    assert not d.is_isomorphic_to(ExtendedDFA.universal_language({"a"}))


# ------------------------------------------------------------------ prefix-closed
def test_prefix_closed(d, one_state, empty_dfa):
    assert (
        not d.is_prefix_closed() and one_state.is_prefix_closed() and empty_dfa.is_prefix_closed()
    )
    sub = d.prefix_closed_sublanguage()
    assert (
        sub.is_prefix_closed() and sub.accepts("") and sub.accepts("bb") and not sub.accepts("aaa")
    )


def test_largest_prefix_closed_sublanguage_by_brute_force(rdfa):
    sub = rdfa.prefix_closed_sublanguage()
    lang = language(rdfa)
    expected = {w for w in lang if all(w[:i] in lang for i in range(len(w) + 1))}
    assert language(sub) == expected and sub.is_prefix_closed()


def test_prefix_closed_when_initial_not_final(messy):
    assert not messy.is_prefix_closed() and messy.prefix_closed_sublanguage().is_empty()
