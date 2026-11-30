"""Automatic generation of exercises with checkable answers.

Four kinds: ``automaton_to_regex``, ``regex_to_automaton``, ``minimization`` and
``determinization``. Every exercise carries a reference solution and a ``check``
method that compares the student's answer with it *semantically* (language
equivalence) and returns a counter-example word when it is wrong.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any, Optional

from automata_extensions.fa.dfa import ExtendedDFA
from automata_extensions.fa.nfa import ExtendedNFA
from automata_extensions.regex.ast import (
    Concat,
    Literal,
    Regex,
    Star,
    Union,
)

KINDS = ("automaton_to_regex", "regex_to_automaton", "minimization", "determinization")


@dataclass
class CheckResult:
    """Outcome of :meth:`Exercise.check`."""

    correct: bool
    message: str
    counterexample: Optional[str] = None

    def __bool__(self) -> bool:
        return self.correct


@dataclass
class Exercise:
    """A generated exercise: statement, given object, reference solution."""

    kind: str
    statement: str
    problem: Any
    solution: Any
    alphabet: str = "ab"

    def check(self, answer: Any) -> CheckResult:
        """Check ``answer`` (a regex string or an automaton, depending on the kind)."""
        try:
            candidate = self._as_automaton(answer)
        except (ValueError, TypeError) as error:
            return CheckResult(False, f"could not read the answer: {error}")
        reference = (
            self.solution
            if self.kind in ("regex_to_automaton", "minimization", "determinization")
            else self.problem
        )
        if set(candidate.input_symbols) != set(reference.input_symbols):
            return CheckResult(False, "the answer uses a different alphabet")
        word = reference.distinguishing_word(candidate)
        if word is not None:
            return CheckResult(
                False, f"wrong language: {word!r} is accepted by exactly one of them", word
            )
        if self.kind == "minimization" and len(as_dfa_for_check(candidate).states) != len(
            self.solution.states
        ):
            return CheckResult(False, "correct language, but the automaton is not minimal")
        if self.kind == "determinization" and not candidate.is_deterministic():
            return CheckResult(False, "correct language, but the automaton is not deterministic")
        return CheckResult(True, "correct")

    def _as_automaton(self, answer: Any) -> Any:
        if answer is None:  # "the language is empty" (to_regex returns None for ∅)
            return ExtendedNFA(
                states={"q"},
                input_symbols=set(self.alphabet),
                transitions={"q": {}},
                initial_state="q",
                final_states=set(),
            )
        if isinstance(answer, str):
            return ExtendedNFA.from_regex(answer, input_symbols=set(self.alphabet))
        return answer


def as_dfa_for_check(automaton: Any) -> Any:
    from automata_extensions.fa.convert import as_dfa

    return as_dfa(automaton)


def random_dfa(n_states: int = 4, alphabet: str = "ab", seed: Optional[int] = None) -> ExtendedDFA:
    """Random complete DFA with at least one final state."""
    rng = random.Random(seed)
    states = [f"q{i}" for i in range(n_states)]
    finals = {s for s in states if rng.random() < 0.4} or {rng.choice(states)}
    return ExtendedDFA(
        states=set(states),
        input_symbols=set(alphabet),
        transitions={s: {a: rng.choice(states) for a in alphabet} for s in states},
        initial_state=states[0],
        final_states=finals,
    )


def random_nfa(
    n_states: int = 4, alphabet: str = "ab", seed: Optional[int] = None, epsilon: bool = True
) -> ExtendedNFA:
    """Random NFA (with a few ε-transitions if ``epsilon``)."""
    rng = random.Random(seed)
    states = [f"p{i}" for i in range(n_states)]
    transitions = {s: {} for s in states}
    for s in states:
        for a in alphabet + ("" if epsilon else ""):
            if rng.random() < 0.55:
                transitions[s][a] = set(rng.sample(states, rng.randint(1, min(2, n_states))))
        if epsilon and rng.random() < 0.3:
            transitions[s][""] = {rng.choice(states)}
    finals = {s for s in states if rng.random() < 0.4} or {rng.choice(states)}
    return ExtendedNFA(
        states=set(states),
        input_symbols=set(alphabet),
        transitions=transitions,
        initial_state=states[0],
        final_states=finals,
    )


def random_regex(depth: int = 3, alphabet: str = "ab", seed: Optional[int] = None) -> Regex:
    """Random regular expression AST."""
    rng = random.Random(seed)

    def build(d: int) -> Regex:
        if d == 0 or rng.random() < 0.2:
            return Literal(rng.choice(alphabet))
        choice = rng.random()
        if choice < 0.4:
            return Concat(build(d - 1), build(d - 1))
        if choice < 0.7:
            return Union(build(d - 1), build(d - 1))
        return Star(build(d - 1))

    return build(depth)


def _redundant_dfa(seed: Optional[int], alphabet: str) -> ExtendedDFA:
    """A non-minimal DFA: a random DFA where some states are duplicated."""
    base = random_dfa(3, alphabet, seed)
    rng = random.Random(seed)
    states = sorted(base.states)
    clones = {s: s + "'" for s in states if rng.random() < 0.7} or {states[0]: states[0] + "'"}
    all_states = set(states) | set(clones.values())
    transitions = {}
    for s in states:
        transitions[s] = {
            a: (clones[t] if t in clones and rng.random() < 0.5 else t)
            for a, t in base.transitions[s].items()
        }
    for s, c in clones.items():
        transitions[c] = dict(transitions[s])
    return ExtendedDFA(
        states=all_states,
        input_symbols=set(alphabet),
        transitions=transitions,
        initial_state=base.initial_state,
        final_states=set(base.final_states) | {clones[s] for s in clones if s in base.final_states},
    )


def generate_exercise(kind: str, seed: Optional[int] = None, alphabet: str = "ab") -> Exercise:
    """Generate an exercise of the given kind (see :data:`KINDS`).

    Parameters
    ----------
    kind:
        One of ``KINDS``.
    seed:
        Makes the exercise reproducible.
    alphabet:
        Letters used (single, non-reserved characters).

    Complexity
    ----------
    O(cost of the reference solution), e.g. O(|Q|³·|Σ|) for a minimisation exercise.
    """
    if kind == "automaton_to_regex":
        dfa = random_dfa(3, alphabet, seed)
        return Exercise(
            kind,
            "Give a regular expression for the language accepted by this automaton.",
            dfa,
            dfa.to_regex_optimum(),
            alphabet,
        )
    if kind == "regex_to_automaton":
        regex = random_regex(3, alphabet, seed)
        text = regex.simplify().to_string()
        nfa = ExtendedNFA.from_regex(text, input_symbols=set(alphabet))
        return Exercise(
            kind,
            f"Build an automaton for the regular expression {text}.",
            text,
            nfa.determinize().minimize(),
            alphabet,
        )
    if kind == "minimization":
        dfa = _redundant_dfa(seed, alphabet)
        return Exercise(kind, "Minimise this DFA.", dfa, dfa.minimize(), alphabet)
    if kind == "determinization":
        nfa = random_nfa(3, alphabet, seed)
        return Exercise(kind, "Determinise this NFA.", nfa, nfa.determinize(), alphabet)
    raise ValueError(f"unknown kind {kind!r}; choose among {KINDS}")
