"""Operations and relations common to all finite automata (objectives 24–25, 36, 42–50, 61)."""

from __future__ import annotations

from collections import deque
from typing import Any, Callable, Dict, Hashable, Mapping, Optional, Tuple

from automata.fa.dfa import DFA
from automata.fa.nfa import NFA

from automata_extensions.utils.naming import state_name

State = Hashable


def _plain_table(fa: Any) -> Dict[State, Dict[str, set]]:
    """Transition table of any DFA/NFA (extended or not); DFA targets are single states."""
    table: Dict[State, Dict[str, set]] = {q: {} for q in fa.states}
    for p, q, a in fa.iter_transitions():
        table[p].setdefault(a, set()).add(q)
    return table


class OperationsMixin:
    """Rational operations, relations between automata, morphisms, Brzozowski."""

    __slots__ = ()

    # ------------------------------------------------------------ conversions
    def to_nfa(self) -> Any:
        """An ``ExtendedNFA`` accepting the same language (a GNFA is expanded)."""
        from automata_extensions.fa.convert import as_nfa

        return as_nfa(self)

    # -------------------------------------------------- rational operations
    def reverse(self) -> Any:
        """NFA of the mirror language: reverse the edges, swap initial/final (objective 36).

        A fresh initial state ε-moves to the old final states (wrapper of
        ``NFA.reverse``, which already does exactly this).

        Complexity
        ----------
        O(|Q| + |E|).
        """
        return NFA.reverse(self.to_nfa())

    def union(self, other: Any) -> Any:
        """NFA of ``L₁ ∪ L₂`` (new initial state with two ε-transitions) (objective 42).

        On a DFA this is overridden by the product construction and returns a DFA.

        Complexity
        ----------
        O(|Q₁| + |Q₂| + |E₁| + |E₂|).
        """
        from automata_extensions.fa.convert import as_nfa

        return NFA.union(self.to_nfa(), as_nfa(other))

    def concatenation(self, other: Any) -> Any:
        """NFA of ``L₁·L₂``: ε-moves from the finals of the first to the second (objective 45).

        Complexity
        ----------
        O(|Q₁| + |Q₂| + |E₁| + |E₂|).
        """
        from automata_extensions.fa.convert import as_nfa

        return NFA.concatenate(self.to_nfa(), as_nfa(other))

    def kleene_star(self) -> Any:
        """NFA of ``L*``: new initial/final state and ε-transitions (objective 46).

        Complexity
        ----------
        O(|Q| + |E|).
        """
        return NFA.kleene_star(self.to_nfa())

    def shuffle(self, other: Any) -> Any:
        """NFA of the shuffle (interleavings) of the two languages.

        Complexity
        ----------
        O(|Q₁|·|Q₂|·|Σ|).
        """
        from automata_extensions.fa.convert import as_nfa

        return NFA.shuffle_product(self.to_nfa(), as_nfa(other))

    # --------------------------------------------------- synchronised product
    def synchronized_product(
        self,
        other: Any,
        *,
        state_name: Optional[Callable[[Any, Any], Hashable]] = None,
        is_final: Optional[Callable[[Any, Any], bool]] = None,
    ) -> Any:
        """Parallel composition of two automata over possibly different alphabets.

        A letter common to both alphabets must be read by both at the same time; a
        letter known to one automaton only moves that automaton alone; ε-moves are
        private to each automaton. Same alphabet gives the intersection, disjoint
        alphabets give the shuffle. DFAs and NFAs are handled through their
        transition triples, never by guessing from the type of a value.

        Parameters
        ----------
        state_name:
            ``(p, q) → name`` of the product state (default ``"(p,q)"``); two
            different pairs must not share a name (``ValueError``).
        is_final:
            ``(p, q) → bool`` replacing "both final".

        Returns
        -------
        ExtendedNFA
            NFA over the union of the alphabets; states are the reachable pairs.

        Complexity
        ----------
        O(|Q₁|·|Q₂|·|Σ|).
        """
        from automata_extensions.fa.convert import as_nfa
        from automata_extensions.fa.nfa import ExtendedNFA

        a = self if isinstance(self, (DFA, NFA)) else as_nfa(self)
        b = other if isinstance(other, (DFA, NFA)) else as_nfa(other)
        ta, tb = _plain_table(a), _plain_table(b)
        shared = set(a.input_symbols) & set(b.input_symbols)
        alphabet = set(a.input_symbols) | set(b.input_symbols)
        label = state_name if state_name is not None else (lambda p, q: f"({_name(p)},{_name(q)})")
        final_test = (
            is_final
            if is_final is not None
            else (lambda p, q: p in a.final_states and q in b.final_states)
        )
        start = (a.initial_state, b.initial_state)
        names: Dict[Tuple[Any, Any], Any] = {}
        owner: Dict[Any, Tuple[Any, Any]] = {}

        def name_of(pair: Tuple[Any, Any]) -> Any:
            if pair not in names:
                n = label(*pair)
                if n in owner and owner[n] != pair:
                    raise ValueError(f"state_name gave the name {n!r} to two different pairs")
                names[pair], owner[n] = n, pair
            return names[pair]

        transitions: Dict[Any, Dict[str, set]] = {}
        queue = deque([start])
        seen = {start}
        name_of(start)

        def push(src: Tuple[Any, Any], symbol: str, dst: Tuple[Any, Any]) -> None:
            transitions[name_of(src)].setdefault(symbol, set()).add(name_of(dst))
            if dst not in seen:
                seen.add(dst)
                queue.append(dst)

        while queue:
            p, q = queue.popleft()
            transitions.setdefault(name_of((p, q)), {})
            for p2 in ta[p].get("", ()):
                push((p, q), "", (p2, q))
            for q2 in tb[q].get("", ()):
                push((p, q), "", (p, q2))
            for s in alphabet:
                if s in shared:
                    for p2 in ta[p].get(s, ()):
                        for q2 in tb[q].get(s, ()):
                            push((p, q), s, (p2, q2))
                elif s in a.input_symbols:
                    for p2 in ta[p].get(s, ()):
                        push((p, q), s, (p2, q))
                else:
                    for q2 in tb[q].get(s, ()):
                        push((p, q), s, (p, q2))
        return ExtendedNFA(
            states=set(names.values()),
            input_symbols=alphabet,
            transitions=transitions,
            initial_state=names[start],
            final_states={names[pq] for pq in names if final_test(*pq)},
        )

    # ------------------------------------------------------------- Brzozowski
    def _reverse_determinize(self) -> Any:
        """Subset construction applied to the *reversed* automaton, in one pass.

        The reversed automaton has *several* initial states (the old final ones), so
        the construction starts from that set. (Using ``reverse()`` would add an
        artificial initial state which then pollutes every subset and breaks
        minimality.) The empty set is kept as an explicit sink.
        """
        from automata_extensions.fa.dfa import ExtendedDFA

        base = self._plain()
        if any(a == "" for _, _, a in base.iter_transitions()):
            base = base.remove_epsilon_transitions()
        symbols = sorted(base.input_symbols)
        predecessors: Dict[str, Dict[State, set]] = {
            a: {q: set() for q in base.states} for a in symbols
        }
        for p, q, a in base.iter_transitions():
            predecessors[a][q].add(p)
        start = frozenset(base.final_states)
        states, queue, transitions = {start}, deque([start]), {}
        while queue:
            subset = queue.popleft()
            row = {}
            for a in symbols:
                target = frozenset(p for q in subset for p in predecessors[a][q])
                row[a] = target
                if target not in states:
                    states.add(target)
                    queue.append(target)
            transitions[subset] = row
        return ExtendedDFA(
            states=states,
            input_symbols=base.input_symbols,
            transitions=transitions,
            initial_state=start,
            final_states={s for s in states if base.initial_state in s},
        )

    def brzozowski_minimize(self) -> Any:
        """Minimal complete DFA by Brzozowski's algorithm (objective 50).

        Reverse and determinise, twice: determinising the reverse of an *accessible*
        automaton gives the minimal DFA of the reversed language (Brzozowski, 1962).
        States of the result are renamed ``q0, q1, …``.

        Complexity
        ----------
        Exponential worst case; often competitive in practice.
        """
        return self._reverse_determinize()._reverse_determinize().relabeled()

    # -------------------------------------------------------------- relations
    def _require_same_alphabet(self, other: Any) -> None:
        if set(self.input_symbols) != set(other.input_symbols):
            raise ValueError(
                f"alphabets differ: {sorted(self.input_symbols)} vs {sorted(other.input_symbols)}"
            )

    def is_included_in(self, other: Any) -> bool:
        """True if ``L(self) ⊆ L(other)`` — emptiness of ``L₁ ∩ ¬L₂`` (objective 24).

        Complexity
        ----------
        O(|Q₁|·|Q₂|·|Σ|) after determinisation.
        """
        from automata_extensions.fa.convert import as_dfa

        self._require_same_alphabet(other)
        return as_dfa(self).difference(as_dfa(other)).is_empty()

    def is_equivalent(self, other: Any) -> bool:
        """True if both automata accept the same language — double inclusion (objective 25).

        Complexity
        ----------
        O(|Q₁|·|Q₂|·|Σ|) after determinisation.
        """
        return self.is_included_in(other) and _as_extended(other).is_included_in(self)

    def is_disjoint(self, other: Any) -> bool:
        """True if the two languages have no common word.

        Complexity
        ----------
        O(|Q₁|·|Q₂|·|Σ|).
        """
        from automata_extensions.fa.convert import as_dfa

        self._require_same_alphabet(other)
        return as_dfa(self).intersection(as_dfa(other)).is_empty()

    language_subset = is_included_in
    language_equals = is_equivalent
    language_disjoint = is_disjoint

    def distinguishing_word(self, other: Any) -> Optional[str]:
        """A shortest word accepted by exactly one automaton, or None if equivalent.

        Gives a counter-example when two automata are not equivalent.

        Complexity
        ----------
        O(|Q₁|·|Q₂|·|Σ|).
        """
        from automata_extensions.fa.convert import as_dfa

        self._require_same_alphabet(other)
        words = as_dfa(self).symmetric_difference(as_dfa(other)).shortest_words(limit=1)
        return words[0] if words else None

    # ---------------------------------------------------------------- morphisms
    def is_morphism_to(
        self, other: Any, state_map: Mapping[State, State], *, strict: bool = False
    ) -> bool:
        """True if ``state_map`` is an automaton morphism ``self → other`` (objective 61).

        It must map the initial state to the initial state, final states to final
        states and every transition ``p -a→ q`` to a transition ``φ(p) -a→ φ(q)``.
        With ``strict=True`` the final states must also be reflected
        (``φ(q)`` final ⇒ ``q`` final), which makes the languages equal.

        Complexity
        ----------
        O(|E|).
        """
        if set(state_map) != set(self.states) or not set(state_map.values()) <= set(other.states):
            return False
        if state_map[self.initial_state] != other.initial_state:
            return False
        if not all(state_map[q] in other.final_states for q in self.final_states):
            return False
        if strict and any(
            state_map[q] in other.final_states and q not in self.final_states for q in self.states
        ):
            return False
        edges = set(other.iter_transitions())
        return all((state_map[p], state_map[q], a) in edges for p, q, a in self.iter_transitions())

    def project(self, mapping: Mapping[str, Optional[str]]) -> Any:
        """Relabel letters through ``mapping``; ``None`` erases a letter (objective 61).

        Letters missing from ``mapping`` are kept. Erased letters become
        ε-transitions, so the result is an NFA (a letter homomorphism applied to
        the language).

        Complexity
        ----------
        O(|E|).
        """
        nfa = self.to_nfa()
        new_alphabet = {mapping.get(a, a) for a in nfa.input_symbols} - {None}
        transitions: Dict[State, Dict[str, set]] = {q: {} for q in nfa.states}
        for p, q, a in nfa.iter_transitions():
            image = "" if a == "" else mapping.get(a, a)
            transitions[p].setdefault("" if image is None else image, set()).add(q)
        return nfa._build(
            nfa.states, transitions, nfa.initial_state, nfa.final_states, new_alphabet
        )

    def quotient_by(self, state_map: Mapping[State, State]) -> Any:
        """Merge states according to ``state_map`` (objective 61).

        Unlike :meth:`minimize`, the merge need not be a congruence, so the result
        is an NFA that may accept more words. States missing from the map stay as
        they are.

        Complexity
        ----------
        O(|E|).
        """
        nfa = self.to_nfa()

        def image(q):
            return state_map.get(q, q)

        transitions: Dict[State, Dict[str, set]] = {}
        for p, q, a in nfa.iter_transitions():
            transitions.setdefault(image(p), {}).setdefault(a, set()).add(image(q))
        return nfa._build(
            {image(q) for q in nfa.states},
            transitions,
            image(nfa.initial_state),
            {image(q) for q in nfa.final_states},
        )

    # ----------------------------------------------------------------- language
    def language(self) -> Any:
        """This automaton seen as a :class:`~automata_extensions.language.Language`."""
        from automata_extensions.language import Language

        return Language.from_automaton(self)


def _name(state: Any) -> str:
    return state_name(state)


def _as_extended(fa: Any) -> Any:
    from automata_extensions.fa.convert import as_nfa

    return fa if isinstance(fa, OperationsMixin) else as_nfa(fa)
