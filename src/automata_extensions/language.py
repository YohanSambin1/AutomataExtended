"""A representation-independent view of a regular language.

A :class:`Language` wraps an automaton but exposes only language-level operations,
so the rest of a program manipulates *languages* and the automata, regular
expressions and grammars are interchangeable representations of them.
"""

from __future__ import annotations

from typing import Any, Iterable, Iterator, Optional

from automata_extensions.fa.convert import as_dfa, as_nfa


class Language:
    """A regular language, built from a regex, an automaton, a grammar or a word list."""

    __slots__ = ("_nfa",)

    def __init__(self, nfa: Any) -> None:
        object.__setattr__(self, "_nfa", as_nfa(nfa))

    def __setattr__(self, name: str, value: Any) -> None:
        raise AttributeError("Language is immutable")

    # ---------------------------------------------------------- constructors
    @classmethod
    def from_regex(cls, regex: str, input_symbols: Optional[Iterable[str]] = None) -> "Language":
        """Language of a regular expression (Thompson's construction)."""
        from automata_extensions.fa.nfa import ExtendedNFA

        return cls(ExtendedNFA.from_regex(regex, input_symbols=input_symbols))

    @classmethod
    def from_automaton(cls, automaton: Any) -> "Language":
        """Language recognised by a DFA, NFA or GNFA."""
        return cls(automaton)

    @classmethod
    def from_grammar(cls, grammar: Any) -> "Language":
        """Language of a (strongly) regular grammar."""
        from automata_extensions.fa.nfa import ExtendedNFA

        return cls(ExtendedNFA.from_grammar(grammar))

    @classmethod
    def from_words(
        cls, words: Iterable[str], alphabet: Optional[Iterable[str]] = None
    ) -> "Language":
        """Finite language made of the given words."""
        from automata.fa.dfa import DFA

        words = list(words)
        alphabet = set(alphabet) if alphabet is not None else {c for w in words for c in w}
        return cls(DFA.from_finite_language(alphabet, set(words)))

    # ------------------------------------------------------------ conversions
    @property
    def alphabet(self) -> frozenset:
        """The alphabet the language is considered over."""
        return frozenset(self._nfa.input_symbols)

    def to_nfa(self) -> Any:
        """An ``ExtendedNFA`` for the language."""
        return self._nfa

    def to_dfa(self, minimal: bool = True) -> Any:
        """A complete ``ExtendedDFA`` (minimal by default)."""
        dfa = self._nfa.determinize()
        return dfa.minimize() if minimal else dfa

    def to_regex(self) -> Optional[str]:
        """A regular expression (None for the empty language)."""
        return self._nfa.to_regex_optimum()

    def to_cfg(self) -> Any:
        """A right-linear context-free grammar generating the language."""
        return self._nfa.to_grammar()

    # -------------------------------------------------------------- questions
    def accepts(self, word: str) -> bool:
        """True if ``word`` is in the language."""
        return self._nfa.accepts(word)

    __contains__ = accepts

    def contains(self, word: str) -> bool:
        """Alias of :meth:`accepts`."""
        return self.accepts(word)

    def is_empty(self) -> bool:
        """True if the language has no word."""
        return self._nfa.is_empty()

    def is_finite(self) -> bool:
        """True if the language is finite."""
        return self._nfa.is_finite()

    def enumerate(self, max_length: Optional[int] = None) -> Iterator[str]:
        """Words by increasing length, alphabetical within a length (infinite if no bound).

        Complexity
        ----------
        O(|Σ|) per generated prefix after minimisation; only prefixes that can still
        reach a final state are explored.
        """
        dfa = self.to_dfa()
        live = dfa.coaccessible_states()
        symbols = sorted(dfa.input_symbols)
        level = [("", dfa.initial_state)]
        length = 0
        while level and (max_length is None or length <= max_length):
            for word, q in level:
                if q in dfa.final_states:
                    yield word
            level = [
                (w + a, dfa.transitions[q][a])
                for w, q in level
                for a in symbols
                if dfa.transitions[q][a] in live
            ]
            length += 1

    # ------------------------------------------------------------- operations
    def _other(self, other: "Language") -> Any:
        return other._nfa if isinstance(other, Language) else as_nfa(other)

    def union(self, other: "Language") -> "Language":
        """``L₁ ∪ L₂``."""
        return Language(self._nfa.union(self._other(other)))

    def concatenate(self, other: "Language") -> "Language":
        """``L₁·L₂``."""
        return Language(self._nfa.concatenation(self._other(other)))

    def star(self) -> "Language":
        """``L*``."""
        return Language(self._nfa.kleene_star())

    def reverse(self) -> "Language":
        """The mirror language."""
        return Language(self._nfa.reverse())

    def shuffle(self, other: "Language") -> "Language":
        """Shuffle product ``L₁ ⧢ L₂``."""
        return Language(self._nfa.shuffle(self._other(other)))

    def intersection(self, other: "Language") -> "Language":
        """``L₁ ∩ L₂`` (alphabets are unified first)."""
        a, b = self._unify(other)
        return Language(a.intersection(b))

    def complement(self) -> "Language":
        """Complement with respect to Σ* (Σ = the language's alphabet)."""
        return Language(self.to_dfa(minimal=False).complement())

    def _unify(self, other: "Language") -> tuple:
        alphabet = self.alphabet | other.alphabet
        return (
            as_dfa(_widen(self._nfa, alphabet)),
            as_dfa(_widen(self._other(other), alphabet)),
        )

    def is_subset(self, other: "Language") -> bool:
        """True if ``L₁ ⊆ L₂``."""
        a, b = self._unify(other)
        return a.is_included_in(b)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Language):
            return NotImplemented
        a, b = self._unify(other)
        return a.is_equivalent(b)

    __hash__ = None  # type: ignore[assignment]

    def __repr__(self) -> str:
        regex = self.to_regex()
        return f"Language({regex if regex is not None else '∅'!r})"


def _widen(nfa: Any, alphabet: frozenset) -> Any:
    if set(nfa.input_symbols) == set(alphabet):
        return nfa
    return nfa._build(nfa.states, nfa.transitions, nfa.initial_state, nfa.final_states, alphabet)
