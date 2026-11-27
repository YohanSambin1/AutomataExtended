"""Algorithms specific to nondeterministic automata with ε-transitions
(objectives 34, 35, 37, 51, 52)."""

from __future__ import annotations

from collections import deque
from typing import Any, Dict, FrozenSet, Hashable, Iterable, List, Optional, Tuple

from automata_extensions.regex.ast import thompson_params
from automata_extensions.regex.parser import UnsupportedRegexError, parse_regex
from automata_extensions.utils.naming import fresh_name

State = Hashable


class NonDeterministeMixin:
    """Methods of NFAs: ε-closure, subset construction, ε-removal, Thompson."""

    __slots__ = ()

    # ----------------------------------------------------------------- basics
    def is_deterministic(self) -> bool:
        """True if no ε-transition and at most one target per (state, symbol).

        Complexity
        ----------
        O(|E|).
        """
        return all(
            a != "" and len(targets) <= 1
            for row in self._table().values()
            for a, targets in row.items()
        )

    def epsilon_closure(self, state: State) -> FrozenSet[State]:
        """States reachable from ``state`` by ε-transitions only, itself included (objective 34).

        Complexity
        ----------
        O(|Q| + |E_ε|).
        """
        self._check_state(state)
        return self._closure({state})

    def epsilon_closure_of_set(self, states: Iterable[State]) -> FrozenSet[State]:
        """ε-closure of a set of states (objective 34).

        Complexity
        ----------
        O(|Q| + |E_ε|).
        """
        states = list(states)
        for q in states:
            self._check_state(q)
        return self._closure(states)

    # ----------------------------------------------------- builders (private)
    def _build(
        self,
        states: Iterable[State],
        transitions: Dict[State, Dict[str, Iterable[State]]],
        initial_state: State,
        final_states: Iterable[State],
        input_symbols: Optional[Iterable[str]] = None,
    ) -> Any:
        states = set(states)
        full = {q: {a: set(t) for a, t in transitions.get(q, {}).items() if t} for q in states}
        return type(self)(
            states=states,
            input_symbols=set(self.input_symbols if input_symbols is None else input_symbols),
            transitions=full,
            initial_state=initial_state,
            final_states=set(final_states),
        )

    def _restricted(self, keep: FrozenSet[State]) -> Any:
        return self._build(
            keep,
            {
                q: {a: {p for p in t if p in keep} for a, t in self.transitions[q].items()}
                for q in keep
                if q in self.transitions
            },
            self.initial_state,
            self.final_states & keep,
        )

    def _empty_like(self) -> Any:
        return self._build({self.initial_state}, {}, self.initial_state, set())

    # ----------------------------------------------------- subset construction
    def determinize(self, *, rename: bool = False) -> Any:
        """Subset construction (objectives 35 and 52).

        States of the DFA are the ε-closed *sets* of NFA states reachable from the
        closure of the initial state. The empty set is kept as an explicit sink so
        the DFA is complete. A set is final iff it contains a final state.

        Parameters
        ----------
        rename:
            Rename the subsets ``q0, q1, …`` instead of keeping frozensets.

        Complexity
        ----------
        O(2^|Q|·|Σ|) worst case; only reachable subsets are built.
        """
        from automata_extensions.fa.dfa import ExtendedDFA

        symbols = sorted(self.input_symbols)
        start = self._closure({self.initial_state})
        states = {start}
        transitions: Dict[FrozenSet[State], Dict[str, FrozenSet[State]]] = {}
        queue = deque([start])
        while queue:
            subset = queue.popleft()
            row = {}
            for a in symbols:
                target = self._move(subset, a)
                row[a] = target
                if target not in states:
                    states.add(target)
                    queue.append(target)
            transitions[subset] = row
        dfa = ExtendedDFA(
            states=states,
            input_symbols=self.input_symbols,
            transitions=transitions,
            initial_state=start,
            final_states={s for s in states if s & self.final_states},
        )
        return dfa.relabeled() if rename else dfa

    def to_dfa(self) -> Any:
        """Alias of :meth:`determinize` (objective 52).

        Complexity
        ----------
        See :meth:`determinize`.
        """
        return self.determinize()

    # --------------------------------------------------------- ε-transitions
    def remove_epsilon_transitions(self) -> Any:
        """Equivalent NFA without ε-transitions (objective 37).

        ``δ'(q,a) = ε-closure(δ(ε-closure(q), a))`` and ``q`` becomes final when its
        closure meets F. Inaccessible states of the result are dropped.

        Complexity
        ----------
        O(|Q|·|Σ|·|E|).
        """
        symbols = sorted(self.input_symbols)
        transitions: Dict[State, Dict[str, FrozenSet[State]]] = {}
        finals = set()
        for q in self.states:
            closure = self._closure({q})
            transitions[q] = {a: t for a in symbols if (t := self._move(closure, a))}
            if closure & self.final_states:
                finals.add(q)
        full = self._build(self.states, transitions, self.initial_state, finals)
        return full._restricted(full.accessible_states())

    def eliminate_lambda(self) -> Any:
        """automata-lib's name for :meth:`remove_epsilon_transitions` (kept compatible)."""
        return self.remove_epsilon_transitions()

    # ---------------------------------------------------------------- Thompson
    @classmethod
    def from_regex(cls, regex: str, *, input_symbols: Optional[Iterable[str]] = None) -> Any:
        """NFA of a regular expression by Thompson's construction (objective 51).

        Supports ``|``, concatenation, ``*``, ``+``, ``?``, ``()`` (the empty word) and
        ``.``. Expressions using automata-lib's richer syntax (``&``, ``^``, ``{n,m}``,
        classes…) are delegated to ``NFA.from_regex``.

        Complexity
        ----------
        O(|r|) states and transitions.
        """
        if regex != "":
            try:
                tree = parse_regex(regex, input_symbols)
            except UnsupportedRegexError:
                pass
            else:
                return cls(**thompson_params(tree, input_symbols))
        return super().from_regex(regex, input_symbols=input_symbols)  # type: ignore[misc]

    # ------------------------------------------------------------------ trace
    def execution_trace(self, word: str) -> List[Tuple[Any, str, Any]]:
        """Steps ``(active_states, symbol, next_active_states)`` of the run (objective 16).

        Complexity
        ----------
        O(|w|·|E|).
        """
        current = self._closure({self.initial_state})
        steps: List[Tuple[Any, str, Any]] = []
        for a in word:
            nxt = self._move(current, a) if a in self.input_symbols else frozenset()
            steps.append((current, a, nxt))
            if not nxt:
                break
            current = nxt
        return steps

    # --------------------------------------------------------------- quotients
    def left_quotient_word(self, word: str) -> Any:
        """NFA of ``w⁻¹L`` (objective 47): a fresh initial state ε-moves to ``δ*(q₀, w)``.

        Complexity
        ----------
        O(|w|·|E| + |Q|).
        """
        current = self._closure({self.initial_state})
        for a in word:
            current = self._move(current, a) if a in self.input_symbols else frozenset()
        new = fresh_name("q_init", self.states)
        transitions = {q: dict(row) for q, row in self.transitions.items()}
        transitions[new] = {"": set(current)} if current else {}
        return self._build(set(self.states) | {new}, transitions, new, self.final_states)

    def right_quotient_word(self, word: str) -> Any:
        """NFA of ``Lw⁻¹`` (objective 48): final states are those from which ``w`` leads to F.

        Complexity
        ----------
        O(|Q|·|w|·|E|).
        """
        finals = set()
        for q in self.states:
            current = self._closure({q})
            for a in word:
                current = self._move(current, a) if a in self.input_symbols else frozenset()
            if current & self.final_states:
                finals.add(q)
        return self._build(self.states, self.transitions, self.initial_state, finals)

    # ----------------------------------------------------------------- relabel
    def relabeled(self, prefix: str = "q") -> Any:
        """Same NFA with states renamed ``q0, q1, …`` (breadth-first order)."""
        order = list(self.bfs())
        order += [q for q in self._sorted_states() if q not in set(order)]
        name = {q: f"{prefix}{i}" for i, q in enumerate(order)}
        return self._build(
            set(name.values()),
            {
                name[q]: {a: {name[p] for p in t} for a, t in self.transitions.get(q, {}).items()}
                for q in order
            },
            name[self.initial_state],
            {name[q] for q in self.final_states},
        )
