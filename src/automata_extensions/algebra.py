"""Algebraic objects attached to a DFA: transition / syntactic monoids and the
Myhill–Nerode partition (objectives 30, 59, 62)."""

from __future__ import annotations

from collections import deque
from typing import Any, Dict, Iterator, List, Mapping, Optional, Sequence, Tuple

Element = Tuple[int, ...]


class TransitionMonoid:
    """Monoid of the transformations ``q ↦ δ*(q, w)`` of a complete DFA.

    Elements are tuples ``t`` with ``t[i]`` the index of the image of state
    ``i``. The product ``x·y`` means "apply x, then y" so that the element of
    ``uv`` is ``elem(u)·elem(v)``. Each element remembers a shortest word
    producing it.

    Complexity of the construction
    ------------------------------
    O(|M|·|Σ|·|Q|) where |M| is the size of the monoid (at most |Q|^|Q|).
    """

    def __init__(self, states: Sequence[Any], letters: Mapping[str, Element]) -> None:
        self.states: Tuple[Any, ...] = tuple(states)
        self.letters: Dict[str, Element] = dict(letters)
        n = len(self.states)
        self.identity: Element = tuple(range(n))
        words: Dict[Element, str] = {self.identity: ""}
        queue = deque([self.identity])
        while queue:
            element = queue.popleft()
            for a in sorted(self.letters):
                image = tuple(self.letters[a][i] for i in element)
                if image not in words:
                    words[image] = words[element] + a
                    queue.append(image)
        self.words: Dict[Element, str] = words

    def __len__(self) -> int:
        return len(self.words)

    def __iter__(self) -> Iterator[Element]:
        return iter(self.words)

    def __contains__(self, element: object) -> bool:
        return element in self.words

    @property
    def elements(self) -> List[Element]:
        """Elements in order of (length, lexicographic) shortest word."""
        return sorted(self.words, key=lambda e: (len(self.words[e]), self.words[e]))

    def element_of(self, word: str) -> Element:
        """Element of the monoid associated with ``word``."""
        element = self.identity
        for a in word:
            element = tuple(self.letters[a][i] for i in element)
        return element

    def multiply(self, x: Element, y: Element) -> Element:
        """Product ``x·y`` (first x, then y)."""
        return tuple(y[i] for i in x)

    def idempotents(self) -> List[Element]:
        """Elements ``e`` with ``e·e = e``."""
        return [e for e in self.elements if self.multiply(e, e) == e]

    def is_commutative(self) -> bool:
        """True if ``x·y = y·x`` for all elements."""
        els = self.elements
        return all(self.multiply(x, y) == self.multiply(y, x) for x in els for y in els)

    def is_group(self) -> bool:
        """True if every element has an inverse (iff the identity is the only idempotent)."""
        return self.idempotents() == [self.identity]

    def is_aperiodic(self) -> bool:
        """True if every element ``x`` satisfies ``x^n = x^{n+1}`` for some n.

        Equivalent (Schützenberger) to the language being star-free.
        """
        for x in self.elements:
            seen = [x]
            power = x
            while True:
                power = self.multiply(power, x)
                if power == seen[-1]:
                    break
                if power in seen:
                    return False
                seen.append(power)
        return True

    def table(self) -> Dict[str, Dict[str, str]]:
        """Multiplication table indexed by shortest words (``""`` shown as ``ε``)."""

        def name(e):
            return self.words[e] or "ε"

        els = self.elements
        return {name(x): {name(y): name(self.multiply(x, y)) for y in els} for x in els}

    def __repr__(self) -> str:
        return f"{type(self).__name__}(size={len(self)}, generators={sorted(self.letters)})"


class SyntacticMonoid(TransitionMonoid):
    """Syntactic monoid of a regular language: the transition monoid of its
    *minimal complete* DFA. Two words are equal in it iff they have the same
    syntactic context."""


class NerodeClass:
    """One Myhill–Nerode class: a state of the minimal DFA with a shortest word."""

    __slots__ = ("state", "representative", "is_final")

    def __init__(self, state: Any, representative: str, is_final: bool) -> None:
        self.state, self.representative, self.is_final = state, representative, is_final

    def __repr__(self) -> str:
        return f"NerodeClass(representative={self.representative!r}, final={self.is_final})"


class MyhillNerodePartition:
    """Partition of Σ* by ``u ~ v ⇔ ∀w (uw ∈ L ⇔ vw ∈ L)``.

    Built from a minimal complete DFA: each state is one class; the number of
    classes is finite iff the language is regular (Myhill–Nerode theorem).
    """

    def __init__(self, minimal_dfa: Any, access_words: Mapping[Any, str]) -> None:
        self.dfa = minimal_dfa
        self.classes: Tuple[NerodeClass, ...] = tuple(
            NerodeClass(q, access_words[q], q in minimal_dfa.final_states)
            for q in sorted(access_words, key=lambda s: (len(access_words[s]), access_words[s]))
        )

    def __len__(self) -> int:
        return len(self.classes)

    def __iter__(self) -> Iterator[NerodeClass]:
        return iter(self.classes)

    @property
    def representatives(self) -> List[str]:
        """Shortest representative word of each class."""
        return [c.representative for c in self.classes]

    def class_of(self, word: str) -> NerodeClass:
        """The class containing ``word`` (words outside the alphabet go to no class)."""
        state = self.dfa.initial_state
        for a in word:
            state = self.dfa.transitions[state][a]
        return next(c for c in self.classes if c.state == state)

    def equivalent(self, u: str, v: str) -> bool:
        """True if ``u`` and ``v`` are Myhill–Nerode equivalent."""
        return self.class_of(u).state == self.class_of(v).state

    def distinguishing_suffix(self, u: str, v: str) -> Optional[str]:
        """Shortest ``w`` with exactly one of ``uw``, ``vw`` in L (None if equivalent)."""
        p, q = self.class_of(u).state, self.class_of(v).state
        if p == q:
            return None
        symbols = sorted(self.dfa.input_symbols)
        seen = {(p, q)}
        queue = deque([(p, q, "")])
        while queue:
            x, y, w = queue.popleft()
            if (x in self.dfa.final_states) != (y in self.dfa.final_states):
                return w
            for a in symbols:
                nxt = (self.dfa.transitions[x][a], self.dfa.transitions[y][a])
                if nxt not in seen:
                    seen.add(nxt)
                    queue.append((*nxt, w + a))
        return None

    def __repr__(self) -> str:
        return f"MyhillNerodePartition(classes={len(self)}, representatives={self.representatives})"
