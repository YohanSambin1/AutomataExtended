import pickle

import pytest

from automata_extensions.fa import ExtendedDFA, ExtendedFA, ExtendedGNFA, ExtendedNFA
from automata_extensions.utils import (
    QuietTracebackMixin,
    fresh_name,
    install_quiet_excepthook,
    natural_key,
    patch_cached_method,
    state_name,
)


def test_input_parameters_cover_the_whole_mro(d):
    assert sorted(d.input_parameters) == [
        "allow_partial",
        "final_states",
        "initial_state",
        "input_symbols",
        "states",
        "transitions",
    ]


def test_copy_is_equal_but_distinct_and_cache_is_not_copied(d):
    d.accessible_states()
    assert "_ext_cache" in d.__dict__
    c = d.copy()
    assert c == d and c is not d and "_ext_cache" not in c.__dict__


def test_pickle_roundtrip(d):
    assert pickle.loads(pickle.dumps(d)) == d


def test_cache_returns_same_object(d):
    assert d.accessible_states() is d.accessible_states()
    d.clear_extension_cache()
    assert "_ext_cache" not in d.__dict__


def test_methods_never_mutate_self(messy):
    before = messy.input_parameters
    for name in [
        "trim",
        "complete",
        "complement",
        "minimize",
        "reverse",
        "kleene_star",
        "relabeled",
        "to_grammar",
        "residual_automaton",
        "prefix_closed_sublanguage",
    ]:
        getattr(messy, name)()
    assert messy.input_parameters == before


def test_chained_call_on_temporary_does_not_crash(d):
    """Bug of the cached_method dependency: (d - d).isempty() used to raise RuntimeError."""
    assert (d - d).isempty()
    assert d.difference(d).isempty()
    assert patch_cached_method() is False  # already applied at import


def test_composable_chain(d):
    assert d.reverse().determinize().minimize().is_equivalent(d)
    assert d.trim().minimize().to_regex_optimum() == "(ab*ab*a|b)*"


def test_results_are_extended_classes(d, n):
    assert isinstance(d.reverse(), ExtendedNFA) and isinstance(n.determinize(), ExtendedDFA)
    assert isinstance(d.trim(), ExtendedDFA) and isinstance(n.trim(), ExtendedNFA)
    assert isinstance(d.concatenation(d), ExtendedNFA)


def test_extended_fa_is_the_common_base():
    assert all(issubclass(c, ExtendedFA) for c in (ExtendedDFA, ExtendedNFA, ExtendedGNFA))


def test_state_name_and_natural_key():
    assert state_name(frozenset({"b", "a"})) == "{a,b}" and state_name(("p", 1)) == "(p,1)"
    assert state_name("") == "ε" and state_name(frozenset()) == "∅"
    assert sorted(["q10", "q2", "q1"], key=natural_key) == ["q1", "q2", "q10"]
    assert fresh_name("sink", {"sink", "sink_1"}) == "sink_2"


def test_quiet_exception_is_still_an_exception():
    class Oops(QuietTracebackMixin, ValueError):
        pass

    with pytest.raises(ValueError):
        raise Oops("boom")
    assert Oops("boom")._render_traceback_() == ["Oops: boom"]
    assert install_quiet_excepthook() is False  # installed at import
