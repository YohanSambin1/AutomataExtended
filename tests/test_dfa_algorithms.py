"""The five tests named in the project statement, plus a few classics."""

import pytest

from automata_extensions.fa import ExtendedDFA


@pytest.fixture
def chain():
    # q0 -a-> q1 -b-> q2 -a-> q2 ; partial, so allow_partial=True is required
    return ExtendedDFA(
        states={"q0", "q1", "q2"},
        input_symbols={"a", "b"},
        transitions={"q0": {"a": "q1"}, "q1": {"b": "q2"}, "q2": {"a": "q2"}},
        initial_state="q0",
        final_states={"q2"},
        allow_partial=True,
    )


def test_accessible_states(chain):
    assert chain.accessible_states() == {"q0", "q1", "q2"}


def test_trim(messy):
    t = messy.trim()
    assert t.states == {"s", "t"} and t.is_trim() and t.is_equivalent(messy)


def test_complete(chain):
    assert not chain.is_complete()
    c = chain.complete()
    assert c.is_complete() and c.is_equivalent(chain) and len(c.states) == 4


def test_equivalence(d):
    assert d.is_equivalent(d.minimize()) and d.is_equivalent(d.complement().complement())
    assert not d.is_equivalent(d.complement())


def test_run(d):
    assert d.run("aab") == "0 → 1 → 2 → 2 → reject"
    assert d.run("aaa") == "0 → 1 → 2 → 0 → accept"
    assert d.run("") == "0 → accept"


def test_partial_dfa_without_allow_partial_is_rejected_by_the_library():
    from automata.base.exceptions import MissingSymbolError

    with pytest.raises(MissingSymbolError):
        ExtendedDFA(
            states={"q0", "q1"},
            input_symbols={"a", "b"},
            transitions={"q0": {"a": "q1"}, "q1": {"b": "q0"}},
            initial_state="q0",
            final_states={"q1"},
        )
