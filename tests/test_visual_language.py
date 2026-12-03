import shutil

import pytest

from automata_extensions.exercises import (
    KINDS,
    generate_exercise,
    random_dfa,
    random_nfa,
    random_regex,
)
from automata_extensions.fa import ExtendedDFA, ExtendedNFA
from automata_extensions.language import Language


# ------------------------------------------------------------------ visualisation
def test_dot_is_exactly_the_documented_text(d):
    assert d.dot().splitlines() == [
        "digraph {",
        "\trankdir=LR",
        "\t__start__ [shape=point style=invis]",
        "\t__start__ -> s0",
        "\ts0 [label=0 shape=doublecircle]",
        "\ts1 [label=1 shape=circle]",
        "\ts2 [label=2 shape=circle]",
        "\ts0 -> s0 [label=b]",
        "\ts0 -> s1 [label=a]",
        "\ts1 -> s1 [label=b]",
        "\ts1 -> s2 [label=a]",
        "\ts2 -> s0 [label=a]",
        "\ts2 -> s2 [label=b]",
        "}",
    ]


def test_dot_merges_parallel_edges_and_names_epsilon(n):
    text = n.dot()
    assert 'label="ε"' in text
    both = ExtendedDFA(
        states={"x", "y"},
        input_symbols={"a", "b"},
        transitions={"x": {"a": "y", "b": "y"}, "y": {"a": "y", "b": "y"}},
        initial_state="x",
        final_states={"y"},
    )
    assert 's0 -> s1 [label="a,b"]' in both.dot()


def test_tikz_and_latex(d, n):
    code = d.tikz()
    assert code.startswith("\\begin{tikzpicture}") and code.endswith("\\end{tikzpicture}")
    assert (
        "initial" in code
        and "accepting" in code
        and "loop above" in code
        and "bend left" not in code
    )
    two_way = ExtendedDFA(
        states={"x", "y"},
        input_symbols={"a", "b"},
        transitions={"x": {"a": "y", "b": "x"}, "y": {"a": "y", "b": "x"}},
        initial_state="x",
        final_states={"y"},
    )
    assert "bend left" in two_way.tikz() and "edge[]" not in two_way.tikz()
    assert "\\varepsilon" in n.tikz()
    doc = d.latex()
    assert (
        doc.startswith("\\documentclass")
        and "\\usetikzlibrary{automata" in doc
        and doc.rstrip().endswith("\\end{document}")
    )


def test_tikz_escapes_latex_special_characters():
    odd = ExtendedDFA(
        states={"a_b", "c&d"},
        input_symbols={"x"},
        transitions={"a_b": {"x": "c&d"}, "c&d": {"x": "c&d"}},
        initial_state="a_b",
        final_states={"c&d"},
    )
    assert "a\\_b" in odd.tikz() and "c\\&d" in odd.tikz()


def test_animation_page_is_self_contained(d, n, tmp_path):
    page = d.animate("aab", path=str(tmp_path / "a.html"))
    assert (tmp_path / "a.html").read_text(encoding="utf-8") == page
    assert (
        page.startswith("<!DOCTYPE html>")
        and "<svg" in page
        and "rejected" in page
        and "https://" not in page
    )
    assert '"accepted": false' in page and '"accepted": true' in d.animate("aaa")
    assert '"accepted": true' in n.animate("a") and d.animate("")


@pytest.mark.skipif(shutil.which("dot") is None, reason="Graphviz binary not installed")
def test_graphviz_rendering(d, tmp_path):
    assert d.svg().lstrip().startswith("<?xml") or "<svg" in d.svg()
    assert d.png(str(tmp_path / "x.png"))[:4] == b"\x89PNG" and (tmp_path / "x.png").exists()
    assert d.pdf()[:4] == b"%PDF"


@pytest.mark.skipif(shutil.which("dot") is None, reason="Graphviz binary not installed")
def test_export_image_from_the_original_project(tmp_path):
    from automata_extended import DFAPlus

    dfa = DFAPlus(
        states={"q0", "q1"},
        input_symbols={"0", "1"},
        transitions={"q0": {"0": "q0", "1": "q1"}, "q1": {"0": "q0", "1": "q1"}},
        initial_state="q0",
        final_states={"q1"},
    )
    image = dfa.export_image(str(tmp_path / "out"))
    assert image.size[0] > 0 and (tmp_path / "out.png").exists()


# ---------------------------------------------------------------------- Language
def test_language_constructors_agree():
    by_regex = Language.from_regex("(a|b)*ab")
    by_words = Language.from_words(["ab", "aab", "bab"])
    assert by_words.is_subset(by_regex) and not by_regex.is_subset(by_words)
    assert by_regex == Language.from_automaton(ExtendedDFA.from_suffix({"a", "b"}, "ab"))
    assert by_regex == Language.from_grammar(by_regex.to_cfg())
    assert "bbab" in by_regex and by_regex.accepts("ab") and not by_regex.contains("ba")


def test_language_operations():
    a, b = Language.from_regex("a*", {"a", "b"}), Language.from_regex("b*", {"a", "b"})
    assert a.union(b) == Language.from_regex("a*|b*", {"a", "b"})
    assert a.concatenate(b) == Language.from_regex("a*b*", {"a", "b"})
    assert a.star() == a and a.intersection(b) == Language.from_regex("()", {"a", "b"})
    assert Language.from_regex("ab", {"a", "b"}).reverse() == Language.from_regex("ba", {"a", "b"})
    assert Language.from_regex("a", {"a", "b"}).shuffle(
        Language.from_regex("b", {"a", "b"})
    ) == Language.from_words(["ab", "ba"])
    assert a.complement().accepts("ab") and not a.complement().accepts("aa")


def test_language_enumeration_and_properties():
    lang = Language.from_regex("(a|b)*ab")
    assert list(lang.enumerate(3)) == ["ab", "aab", "bab"]
    assert lang.alphabet == {"a", "b"} and not lang.is_empty() and not lang.is_finite()
    finite = Language.from_words(["b", "a", "ab"])
    assert list(finite.enumerate()) == ["a", "b", "ab"] and finite.is_finite()
    assert (
        Language.from_words([], {"a"}).is_empty()
        and repr(Language.from_words([], {"a"})) == "Language('∅')"
    )
    assert lang.to_dfa().is_complete() and lang.to_nfa().accepts("ab") and lang.to_regex()


def test_language_is_immutable_and_works_with_different_alphabets():
    lang = Language.from_regex("a")
    with pytest.raises(AttributeError):
        lang.foo = 1
    assert Language.from_regex("a", {"a"}) == Language.from_regex("a", {"a", "b"})  # same words
    assert Language.from_regex("a", {"a"}).is_subset(Language.from_regex("a|b", {"a", "b"}))


def test_automaton_language_shortcut(d):
    assert d.language().accepts("aaa") and d.language() == Language.from_regex(
        "(b*ab*ab*a)*b*", {"a", "b"}
    )


# --------------------------------------------------------------------- exercises
@pytest.mark.parametrize("kind", KINDS)
def test_exercises_have_a_correct_reference_solution(kind):
    for seed in range(8):
        ex = generate_exercise(kind, seed=seed)
        assert ex.kind == kind and ex.statement
        assert ex.check(ex.solution), (kind, seed)


def test_exercise_check_reports_counterexamples():
    ex = generate_exercise("automaton_to_regex", seed=1)
    guess = ExtendedNFA.from_regex("a*", input_symbols={"a", "b"})
    word = ex.problem.distinguishing_word(guess)
    result = ex.check("a*")
    if word is None:
        assert result
    else:
        assert not result and result.counterexample == word
    assert not ex.check("((")  # unreadable answer


def test_minimization_requires_a_minimal_answer():
    ex = next(
        e
        for e in (generate_exercise("minimization", seed=s) for s in range(30))
        if len(e.problem.states) > len(e.solution.states)
    )
    verdict = ex.check(ex.problem)
    assert not verdict and "minimal" in verdict.message and ex.check(ex.solution)


def test_determinization_requires_a_deterministic_answer():
    ex = generate_exercise("determinization", seed=5)
    verdict = ex.check(ex.problem)
    assert not verdict and "deterministic" in verdict.message
    assert ex.check(ex.problem.determinize())


def test_unknown_exercise_kind():
    with pytest.raises(ValueError):
        generate_exercise("nonsense")


def test_random_generators_are_reproducible():
    assert random_dfa(4, "ab", 3) == random_dfa(4, "ab", 3)
    assert random_dfa(4, "ab", 3).input_parameters == random_dfa(4, "ab", 3).input_parameters
    assert random_regex(3, "ab", 5) == random_regex(3, "ab", 5)
    assert random_nfa(4, "ab", 2).input_parameters == random_nfa(4, "ab", 2).input_parameters


# -------------------------------------------------------------- original DFAPlus API
def test_dfaplus_keeps_working_and_gains_the_algorithms():
    from automata_extended import DFAPlus

    dfa = DFAPlus(
        states={"q0", "q1", "q2"},
        input_symbols={"0", "1"},
        transitions={
            "q0": {"0": "q0", "1": "q1"},
            "q1": {"0": "q0", "1": "q2"},
            "q2": {"0": "q2", "1": "q1"},
        },
        initial_state="q0",
        final_states={"q1"},
    )
    assert isinstance(dfa, ExtendedDFA)
    assert dfa.minimize().is_minimal() and isinstance(dfa.minimize(), DFAPlus)
    assert dfa.pair_table_str(show_round=True).splitlines()[0].split() == ["q0", "q1"]
    assert dfa.complement().complement() == dfa
