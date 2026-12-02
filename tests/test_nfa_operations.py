import pytest

from automata_extensions.fa import ExtendedDFA, ExtendedGNFA, ExtendedNFA
from conftest import language


def test_epsilon_closure(n):
    assert n.epsilon_closure("p") == {"p", "r"} and n.epsilon_closure("q") == {"q"}
    assert n.epsilon_closure_of_set({"p", "q"}) == {"p", "q", "r"}
    with pytest.raises(ValueError):
        n.epsilon_closure("zz")


def test_epsilon_closure_chain_and_cycle():
    chain = ExtendedNFA(
        states={"a", "b", "c"},
        input_symbols={"x"},
        transitions={"a": {"": {"b"}}, "b": {"": {"c"}}, "c": {"": {"a"}}},
        initial_state="a",
        final_states={"c"},
    )
    assert chain.epsilon_closure("a") == {"a", "b", "c"} and chain.accepts("")


def test_determinize(n):
    dfa = n.determinize()
    assert dfa.is_complete() and dfa.is_deterministic() and dfa.is_equivalent(n)
    assert n.to_dfa() == dfa and not n.is_deterministic()
    assert all(isinstance(s, frozenset) for s in dfa.states)
    assert sorted(n.determinize(rename=True).states)[0].startswith("q")


def test_determinize_matches_brute_force(rnfa):
    assert language(rnfa.determinize()) == language(rnfa)


def test_remove_epsilon_transitions(n):
    free = n.remove_epsilon_transitions()
    assert all(a != "" for _, _, a in free.iter_transitions()) and free.is_equivalent(n)
    assert n.eliminate_lambda().accepts("a")


def test_remove_epsilon_matches_brute_force(rnfa):
    assert language(rnfa.remove_epsilon_transitions()) == language(rnfa)


def test_from_regex_thompson():
    nfa = ExtendedNFA.from_regex("(a|b)*a", input_symbols={"a", "b"})
    assert nfa.accepts("aba") and not nfa.accepts("ab")
    assert any(a == "" for _, _, a in nfa.iter_transitions())  # Thompson uses ε-transitions
    assert ExtendedNFA.from_regex("()", input_symbols={"a"}).accepts("")
    assert ExtendedNFA.from_regex("a?b+").accepts("abb") and ExtendedNFA.from_regex(
        "a.b", input_symbols={"a", "b", "c"}
    ).accepts("abb")


def test_from_regex_falls_back_to_automata_lib_syntax():
    inter = ExtendedNFA.from_regex("(a|b)*&a*", input_symbols={"a", "b"})  # '&' = intersection
    assert isinstance(inter, ExtendedNFA) and inter.accepts("aa") and not inter.accepts("ab")
    counted = ExtendedNFA.from_regex("a{2,3}", input_symbols={"a"})
    assert counted.accepts("aa") and counted.accepts("aaa") and not counted.accepts("a")


def test_reverse_concat_star_shuffle(d):
    r = d.reverse()
    assert isinstance(r, ExtendedNFA) and r.is_equivalent(d)
    ab = ExtendedNFA.from_regex("ab", input_symbols={"a", "b"})
    assert ab.reverse().accepts("ba") and not ab.reverse().accepts("ab")
    assert (
        ab.concatenation(ab).accepts("abab")
        and ab.kleene_star().accepts("")
        and ab.kleene_star().accepts("abab")
    )
    assert (
        ExtendedNFA.from_regex("a", input_symbols={"a", "b"})
        .shuffle(ExtendedNFA.from_regex("b", input_symbols={"a", "b"}))
        .accepts("ba")
    )
    assert ab.union(ExtendedNFA.from_regex("ba", input_symbols={"a", "b"})).accepts("ba")


def test_operations_on_dfa_return_nfa(d):
    assert isinstance(d.kleene_star(), ExtendedNFA) and d.concatenation(d).accepts("aaaaaa")
    assert d.kleene_star().accepts("") and d.union(d).accepts("aaa")


def test_reverse_matches_brute_force(rnfa):
    assert language(rnfa.reverse()) == {w[::-1] for w in language(rnfa)}


@pytest.mark.parametrize("word", ["", "a", "ab", "ba", "bb"])
def test_quotients_nfa_and_dfa(rnfa, rdfa, word):
    for auto in (rnfa, rdfa):
        lang = language(auto, 6 + len(word))
        left = {x[len(word) :] for x in lang if x.startswith(word) and len(x) - len(word) <= 6}
        right = {
            x[: len(x) - len(word)] for x in lang if x.endswith(word) and len(x) - len(word) <= 6
        }
        assert language(auto.left_quotient_word(word)) == left
        assert language(auto.right_quotient_word(word)) == right


def test_quotient_by_word_outside_alphabet(d):
    assert d.left_quotient_word("z").is_empty() and d.right_quotient_word("z").is_empty()


# ---------------------------------------------------------- synchronised product
def machine_and_user():
    user = ExtendedNFA(
        states={"u0", "u1", "u2", "u3"},
        input_symbols={"p", "b", "r"},
        transitions={"u0": {"p": {"u1"}}, "u1": {"b": {"u2"}}, "u2": {"r": {"u3"}}, "u3": {}},
        initial_state="u0",
        final_states={"u3"},
    )
    machine = ExtendedNFA(
        states={"m0", "m1", "m2", "m3"},
        input_symbols={"p", "b", "c"},
        transitions={"m0": {"p": {"m1"}}, "m1": {"b": {"m2"}}, "m2": {"c": {"m3"}}, "m3": {}},
        initial_state="m0",
        final_states={"m3"},
    )
    return user, machine


def test_synchronized_product_coffee_machine():
    user, machine = machine_and_user()
    system = user.synchronized_product(machine)
    assert sorted(system.states) == [
        "(u0,m0)",
        "(u1,m1)",
        "(u2,m2)",
        "(u2,m3)",
        "(u3,m2)",
        "(u3,m3)",
    ]
    words = ["pbcr", "pbrc", "pcbr", "pbr", "pbc", "bpcr"]
    assert [w for w in words if system.accepts(w)] == ["pbcr", "pbrc"]


def test_synchronized_product_custom_names_and_finals():
    user, machine = machine_and_user()
    system = user.synchronized_product(
        machine, state_name=lambda p, q: f"{p}{q}", is_final=lambda p, q: q == "m3" and p != "u3"
    )
    assert system.final_states == {"u2m3"} and system.accepts("pbc") and not system.accepts("pbcr")
    with pytest.raises(ValueError):
        user.synchronized_product(machine, state_name=lambda p, q: "x")


def test_synchronized_product_limit_cases():
    sym = {"a", "b"}
    a = ExtendedNFA.from_regex("a(a|b)*", input_symbols=sym)
    b = ExtendedNFA.from_regex("(a|b)*b", input_symbols=sym)
    c = ExtendedNFA.from_regex("ab", input_symbols=sym)
    e = ExtendedNFA.from_regex("cc*", input_symbols={"c"})
    words = ["", "a", "ab", "ba", "abb", "abab"]
    assert all(a.synchronized_product(b).accepts(w) == a.intersection(b).accepts(w) for w in words)
    mixes = ["", "ab", "abc", "acb", "cab", "abcc", "cabc"]
    assert all(c.synchronized_product(e).accepts(w) == c.shuffle(e).accepts(w) for w in mixes)


def test_synchronized_product_dfa_and_epsilon():
    dfa = ExtendedDFA(
        states={"s0", "s1"},
        input_symbols={"a", "b"},
        transitions={"s0": {"a": "s1", "b": "s0"}, "s1": {"a": "s1", "b": "s1"}},
        initial_state="s0",
        final_states={"s1"},
    )
    nfa = ExtendedNFA(
        states={"q0", "q1"},
        input_symbols={"b", "c"},
        transitions={"q0": {"b": {"q1"}}, "q1": {"c": {"q1"}}},
        initial_state="q0",
        final_states={"q1"},
    )
    eps = ExtendedNFA(
        states={"x", "y"},
        input_symbols={"a"},
        transitions={"x": {"": {"y"}}, "y": {"a": {"y"}}},
        initial_state="x",
        final_states={"y"},
    )
    free = ExtendedNFA(
        states={"u"},
        input_symbols={"a"},
        transitions={"u": {"a": {"u"}}},
        initial_state="u",
        final_states={"u"},
    )
    assert dfa.synchronized_product(nfa).initial_state == "(s0,q0)"
    assert eps.synchronized_product(free).accepts("")


# ----------------------------------------------------------------------- morphisms
def test_morphisms(d):
    assert d.is_morphism_to(d, {"0": "0", "1": "1", "2": "2"})
    assert not d.is_morphism_to(d, {"0": "0", "1": "2", "2": "1"})
    assert not d.is_morphism_to(d, {"0": "0"})
    merged = d.quotient_by({"0": "0", "1": "0", "2": "2"})
    assert sorted(merged.states) == ["0", "2"] and isinstance(merged, ExtendedNFA)
    proj = d.project({"a": "x", "b": None})
    assert proj.accepts("xxx") and proj.input_symbols == {"x"} and proj.accepts("")


def test_strict_morphism_reflects_final_states():
    line = ExtendedDFA(
        states={"1", "2"},
        input_symbols={"a"},
        transitions={"1": {"a": "2"}, "2": {"a": "2"}},
        initial_state="1",
        final_states={"2"},
    )
    one = ExtendedDFA(
        states={"s"},
        input_symbols={"a"},
        transitions={"s": {"a": "s"}},
        initial_state="s",
        final_states={"s"},
    )
    assert line.is_morphism_to(one, {"1": "s", "2": "s"})
    assert not line.is_morphism_to(one, {"1": "s", "2": "s"}, strict=True)


# --------------------------------------------------------------------------- GNFA
def test_gnfa_is_supported(d):
    g = ExtendedGNFA.from_dfa(d)
    assert g.accepts("aaa") and not g.accepts("aab") and g.final_states == {g.final_state}
    assert g.to_regex_optimum() == "(ab*ab*a|b)*" and g.to_dfa().is_equivalent(d)
    assert g.is_empty() is False and g.is_finite() is False and g.accessible_states()
    with pytest.raises(TypeError):
        g.trim()
    assert g.to_nfa().is_equivalent(d)
