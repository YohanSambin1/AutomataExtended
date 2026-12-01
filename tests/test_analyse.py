import pytest

from automata_extensions.fa import ExtendedDFA, ExtendedNFA


# ------------------------------------------------------------------ traversals
def test_bfs_dfs_orders(d):
    assert d.bfs() == ["0", "1", "2"]
    assert d.dfs() == d.dfs(recursive=True) == ["0", "1", "2"]


def test_dfs_iterative_equals_recursive_on_random(rdfa):
    assert rdfa.dfs() == rdfa.dfs(recursive=True)
    assert set(rdfa.dfs()) == set(rdfa.bfs()) == rdfa.accessible_states()


def test_bfs_levels_on_tree():
    t = ExtendedDFA(
        states={"r", "x", "y", "z"},
        input_symbols={"a", "b"},
        transitions={"r": {"a": "x", "b": "y"}, "x": {"a": "z"}, "y": {}, "z": {}},
        initial_state="r",
        final_states={"z"},
        allow_partial=True,
    )
    assert t.bfs() == ["r", "x", "y", "z"] and t.dfs() == ["r", "x", "z", "y"]


def test_unknown_state_is_rejected(d):
    with pytest.raises(ValueError):
        d.bfs("nope")
    with pytest.raises(ValueError):
        d.is_accessible("nope")


# --------------------------------------------------------------- accessibility
def test_accessibility_on_messy(messy):
    assert messy.accessible_states() == {"s", "t", "dead"}
    assert messy.coaccessible_states() == {"s", "t", "lost", "x", "y"}
    assert messy.useful_states() == {"s", "t"}
    assert messy.is_accessible("t") and not messy.is_accessible("lost")
    assert messy.is_coaccessible("lost") and not messy.is_coaccessible("dead")
    assert not messy.is_trim() and messy.trim().is_trim()


def test_reachable_states_and_neighbours(messy):
    assert messy.reachable_states("lost") == {"lost", "s", "t", "dead"}
    assert messy.successors_graph("s") == {"t", "dead"}
    assert messy.predecessors_graph("s") == {"lost"}


def test_one_state_and_empty_automata(one_state, empty_dfa):
    assert one_state.is_trim() and one_state.trim().states == {"q"}
    assert (
        empty_dfa.is_empty()
        and empty_dfa.trim().is_trim()
        and empty_dfa.useful_states() == frozenset()
    )


def test_trim_of_empty_language_keeps_only_the_initial_state(messy):
    dead = ExtendedDFA(
        states={"a", "b"},
        input_symbols={"x"},
        transitions={"a": {"x": "b"}, "b": {"x": "b"}},
        initial_state="a",
        final_states=set(),
    )
    t = dead.trim()
    assert t.states == {"a"} and t.is_empty() and not list(t.iter_transitions())


def test_nfa_accessibility_follows_epsilon(n):
    assert n.accessible_states() == {"p", "q", "r"}
    assert n.is_trim()


def test_induced_subautomaton(d):
    sub = d.induced_subautomaton({"0", "1"})
    assert sub.states == {"0", "1"} and sub.transitions["0"] == {"a": "1", "b": "0"}
    with pytest.raises(ValueError):
        d.induced_subautomaton({"1"})  # no initial state
    with pytest.raises(ValueError):
        d.induced_subautomaton({"0", "zz"})


# ------------------------------------------------------------------- SCC, cycles
def test_scc(d, messy):
    assert d.strongly_connected_components() == [frozenset({"0", "1", "2"})]
    assert d.is_strongly_connected() and not messy.is_strongly_connected()
    comps = messy.strongly_connected_components()
    assert {frozenset({"t"}), frozenset({"dead"}), frozenset({"s"})} <= set(comps)
    assert sum(len(c) for c in comps) == len(messy.states)


def test_scc_partition_property(rnfa):
    comps = rnfa.strongly_connected_components()
    assert sorted(q for c in comps for q in c) == sorted(rnfa.states)
    for c in comps:  # mutual reachability inside a component
        for p in c:
            assert c <= rnfa.reachable_states(p)


def test_cycles(d, messy):
    assert d.has_cycle() and d.has_cycle_from("0")
    assert (
        messy.has_cycle_from("s")
        and not messy.has_cycle_from("x")
        and not messy.has_cycle_from("y")
    )
    dag = ExtendedDFA(
        states={"a", "b"},
        input_symbols={"x"},
        transitions={"a": {"x": "b"}, "b": {}},
        initial_state="a",
        final_states={"b"},
        allow_partial=True,
    )
    assert not dag.has_cycle()


# ----------------------------------------------------------- empty / finite
def test_is_empty_and_is_finite(d, messy, empty_dfa):
    assert not d.is_empty() and not d.is_finite()
    assert empty_dfa.is_empty() and empty_dfa.is_finite()
    assert not messy.is_empty() and not messy.is_finite()  # t loops on a
    finite = ExtendedDFA.from_finite_language({"a", "b"}, {"a", "ab"})
    assert finite.is_finite() and not finite.is_empty()


def test_epsilon_cycle_does_not_make_the_language_infinite():
    n = ExtendedNFA(
        states={"p", "q"},
        input_symbols={"a"},
        transitions={"p": {"": {"q"}}, "q": {"": {"p"}, "a": {"q"}}},
        initial_state="p",
        final_states={"q"},
    )
    assert not n.is_finite()  # q loops on 'a'
    only_eps = ExtendedNFA(
        states={"p", "q"},
        input_symbols={"a"},
        transitions={"p": {"": {"q"}}, "q": {"": {"p"}}},
        initial_state="p",
        final_states={"q"},
    )
    assert only_eps.has_cycle() and only_eps.is_finite() and only_eps.shortest_words() == [""]


def test_is_empty_and_is_finite_agree_with_library(rdfa):
    from conftest import lib_dfa

    assert rdfa.is_empty() == lib_dfa(rdfa).isempty()
    assert rdfa.is_finite() == lib_dfa(rdfa).isfinite()


# ------------------------------------------------------------------- words
def test_accepts_and_foreign_symbols(d):
    assert d.accepts("aaa") and not d.accepts("aab") and not d.accepts("abz")


def test_trace_dfa_and_nfa(d, n, messy):
    assert d.execution_trace("aab") == [("0", "a", "1"), ("1", "a", "2"), ("2", "b", "2")]
    assert messy.execution_trace("ab")[-1] == ("t", "b", None)
    steps = n.trace("a")
    assert steps == [(frozenset({"p", "r"}), "a", frozenset({"p", "q", "r"}))]
    assert n.run("a") == "{p,r} → {p,q,r} → accept"
    assert n.run("") == "{p,r} → accept"


def test_shortest_words(n, messy, empty_dfa, one_state):
    assert ExtendedNFA.from_regex(
        "(a|b)*(ab|ba)(a|b)*", input_symbols={"a", "b"}
    ).shortest_words() == ["ab", "ba"]
    assert empty_dfa.shortest_words() == [] and one_state.shortest_words() == [""]
    three = ExtendedNFA.from_regex("(a|b)(a|b)(a|b)", input_symbols={"a", "b"})
    assert len(three.shortest_words()) == 8 and three.shortest_words(limit=3) == [
        "aaa",
        "aab",
        "aba",
    ]
    assert next(three.iter_shortest_words()) == "aaa"
    ambiguous = ExtendedNFA(
        states={"q0", "q1", "q2"},
        input_symbols={"a"},
        transitions={"q0": {"a": {"q1", "q2"}}, "q1": {}, "q2": {}},
        initial_state="q0",
        final_states={"q1", "q2"},
    )
    assert ambiguous.shortest_words() == ["a"]  # no duplicates
    eps = ExtendedNFA(
        states={"q0", "q1", "q2"},
        input_symbols={"a"},
        transitions={"q0": {"": {"q1"}, "a": {"q2"}}, "q1": {}, "q2": {}},
        initial_state="q0",
        final_states={"q1", "q2"},
    )
    assert eps.shortest_words() == [""]  # ε does not lengthen the word


def test_shortest_words_do_not_determinise_everything():
    size = 14
    states = {f"q{i}" for i in range(size + 1)} | {"zf"}
    trans = {s: {} for s in states}
    trans["q0"] = {"a": {"q0", "q1"}, "b": {"q0"}, "c": {"zf"}}
    for i in range(1, size):
        trans[f"q{i}"] = {"a": {f"q{i+1}"}, "b": {f"q{i+1}"}}
    big = ExtendedNFA(
        states=states,
        input_symbols={"a", "b", "c"},
        transitions=trans,
        initial_state="q0",
        final_states={f"q{size}", "zf"},
    )
    assert big.shortest_words() == ["c"]


def test_shortest_words_agree_with_brute_force(rnfa):
    from conftest import language

    lang = language(rnfa, 8)
    expected = sorted(w for w in lang if len(w) == min(map(len, lang))) if lang else []
    assert rnfa.shortest_words() == expected
