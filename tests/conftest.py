"""Shared fixtures and helpers (automata-lib is used as an independent oracle)."""

import itertools
import random

import pytest
from automata.fa.dfa import DFA

from automata_extensions.exercises import random_dfa, random_nfa
from automata_extensions.fa import ExtendedDFA, ExtendedNFA


def all_words(alphabet, max_length):
    for k in range(max_length + 1):
        for w in itertools.product(sorted(alphabet), repeat=k):
            yield "".join(w)


def language(automaton, max_length=6):
    """Set of accepted words up to ``max_length`` (brute force)."""
    return {w for w in all_words(automaton.input_symbols, max_length) if automaton.accepts_input(w)}


def lib_dfa(extended_dfa):
    """The same DFA as a plain automata-lib object."""
    return DFA(**extended_dfa.input_parameters)


@pytest.fixture
def d():
    """Words over {a,b} whose number of a's is a multiple of 3 (minimal, complete)."""
    return ExtendedDFA(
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


@pytest.fixture
def n():
    """NFA with an ε-transition."""
    return ExtendedNFA(
        states={"p", "q", "r"},
        input_symbols={"a", "b"},
        transitions={"p": {"a": {"p", "q"}, "": {"r"}}, "q": {"b": {"q"}}, "r": {"a": {"r"}}},
        initial_state="p",
        final_states={"q", "r"},
    )


@pytest.fixture
def messy():
    """Partial DFA with an inaccessible state, a dead state and a second component."""
    return ExtendedDFA(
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


@pytest.fixture
def empty_dfa():
    return ExtendedDFA(
        states={"q"},
        input_symbols={"a", "b"},
        transitions={"q": {}},
        initial_state="q",
        final_states=set(),
        allow_partial=True,
    )


@pytest.fixture
def one_state():
    return ExtendedDFA(
        states={"q"},
        input_symbols={"a"},
        transitions={"q": {"a": "q"}},
        initial_state="q",
        final_states={"q"},
    )


SEEDS = list(range(25))


@pytest.fixture(params=SEEDS)
def rdfa(request):
    return random_dfa(random.Random(request.param).randint(1, 5), "ab", request.param)


@pytest.fixture(params=SEEDS)
def rnfa(request):
    return random_nfa(random.Random(request.param).randint(1, 5), "ab", request.param)
