"""Algorithms specific to deterministic automata (objectives 20–32, 38, 47–48, 59–62)."""

from __future__ import annotations

import itertools
from collections import deque
from typing import Any, Callable, Dict, FrozenSet, Hashable, List, Optional, Tuple

from automata_extensions.algebra import (
    MyhillNerodePartition,
    SyntacticMonoid,
    TransitionMonoid,
)
from automata_extensions.utils.naming import fresh_name, natural_key, state_name

State = Hashable


class _Sink:
    """Sentinel standing for the implicit sink of a partial DFA."""

    def __repr__(self) -> str:
        return "∅sink"


SINK = _Sink()


class DeterministeMixin:
    """Methods that only make sense on a DFA (``transitions[q][a]`` is a state)."""

    __slots__ = ()

    # ---------------------------------------------------------- basic facts
    def is_deterministic(self) -> bool:
        """Always True for a DFA (objective 33).

        Complexity
        ----------
        O(1).
        """
        return True

    def to_dfa(self) -> Any:
        """A DFA is already deterministic (immutable, so ``self`` is returned)."""
        return self

    def determinize(self) -> Any:
        """Determinisation of a DFA is the DFA itself."""
        return self

    # ----------------------------------------------------- builders (private)
    def _restricted(self, keep: FrozenSet[State]) -> Any:
        transitions = {q: {a: p for a, p in self.transitions[q].items() if p in keep} for q in keep}
        return type(self)(
            states=keep,
            input_symbols=self.input_symbols,
            transitions=transitions,
            initial_state=self.initial_state,
            final_states=self.final_states & keep,
            allow_partial=True,
        )

    def _empty_like(self) -> Any:
        q = self.initial_state
        return type(self)(
            states={q},
            input_symbols=self.input_symbols,
            transitions={q: {}},
            initial_state=q,
            final_states=set(),
            allow_partial=True,
        )

    def _total(self) -> Tuple[List[Any], Dict[Any, Dict[str, Any]], bool]:
        """(states, total transition function, was_partial); adds ``SINK`` if needed."""

        def compute() -> Tuple[List[Any], Dict[Any, Dict[str, Any]], bool]:
            symbols = sorted(self.input_symbols)
            states: List[Any] = list(self._sorted_states())
            delta = {q: {a: self.transitions[q].get(a) for a in symbols} for q in states}
            partial = any(p is None for row in delta.values() for p in row.values())
            if partial:
                for row in delta.values():
                    for a in symbols:
                        if row[a] is None:
                            row[a] = SINK
                states.append(SINK)
                delta[SINK] = {a: SINK for a in symbols}
            return states, delta, partial

        return self._memo("total", compute)

    # ------------------------------------------------------------ completion
    def is_complete(self) -> bool:
        """True if every state has a transition for every symbol (objective 20).

        Complexity
        ----------
        O(|Q|·|Σ|).
        """
        return all(len(self.transitions[q]) == len(self.input_symbols) for q in self.states)

    def complete(self, sink_name: Optional[Hashable] = None) -> Any:
        """Equivalent complete DFA: add a sink state and the missing transitions (objective 21).

        Complexity
        ----------
        O(|Q|·|Σ|).
        """
        if sink_name is None:
            sink_name = fresh_name("sink", self.states)
        return self.to_complete(sink_name)

    def complement(self, *, retain_names: bool = False, minify: bool = False) -> Any:
        """Complement language: complete first, then swap final and non-final (objective 22).

        Forgetting to complete is the classic mistake: a missing transition means
        *rejection* in the original and must become *acceptance* in the complement.

        Parameters
        ----------
        retain_names:
            With ``minify=True``, name each class by one of its original states
            instead of a frozenset.
        minify:
            Minimise the result with this project's :meth:`minimize`
            (default False, unlike automata-lib).

        Complexity
        ----------
        O(|Q|·|Σ|) (plus minimisation if requested).
        """
        full = self.complete()
        result = type(self)(
            states=full.states,
            input_symbols=full.input_symbols,
            transitions=full.transitions,
            initial_state=full.initial_state,
            final_states=full.states - full.final_states,
            allow_partial=False,
        )
        return result.minimize(keep_original_names=retain_names) if minify else result

    def is_universal(self) -> bool:
        """True if the DFA accepts Σ*: complement, then emptiness (objective 38).

        Complexity
        ----------
        O(|Q|·|Σ|).
        """
        return self.complement().is_empty()

    # --------------------------------------------------------------- products
    def product(
        self,
        other: Any,
        is_final: Optional[Callable[[Any, Any], bool]] = None,
        *,
        state_name: Optional[Callable[[Any, Any], Hashable]] = None,
    ) -> Any:
        """Cartesian product, built lazily from the reachable pairs (objective 23).

        Both operands are completed first. ``is_final(p, q)`` receives the two
        states and decides which pairs are final (default: both final, i.e.
        intersection). Operands must share the same alphabet.

        Complexity
        ----------
        O(|Q₁|·|Q₂|·|Σ|).
        """
        from automata_extensions.fa.convert import as_dfa

        other = as_dfa(other)
        if self.input_symbols != other.input_symbols:
            raise ValueError(
                f"alphabets differ: {sorted(self.input_symbols)} vs {sorted(other.input_symbols)}"
            )
        a, b = self.complete(), other.complete()
        symbols = sorted(a.input_symbols)
        if is_final is None:

            def is_final(p, q):
                return p in a.final_states and q in b.final_states

        name = state_name if state_name is not None else (lambda p, q: (p, q))
        start = (a.initial_state, b.initial_state)
        names: Dict[Tuple[Any, Any], Any] = {start: name(*start)}
        transitions: Dict[Any, Dict[str, Any]] = {}
        finals = set()
        queue = deque([start])
        while queue:
            pair = queue.popleft()
            p, q = pair
            row = {}
            for s in symbols:
                target = (a.transitions[p][s], b.transitions[q][s])
                if target not in names:
                    names[target] = name(*target)
                    queue.append(target)
                row[s] = names[target]
            transitions[names[pair]] = row
            if is_final(p, q):
                finals.add(names[pair])
        if len(set(names.values())) != len(names):
            raise ValueError("state_name gave the same name to two different pairs")
        return type(self)(
            states=set(names.values()),
            input_symbols=a.input_symbols,
            transitions=transitions,
            initial_state=names[start],
            final_states=finals,
        )

    def _boolean_operation(
        self, other: Any, operation: Callable[[bool, bool], bool], retain_names: bool, minify: bool
    ) -> Any:
        from automata_extensions.fa.convert import as_dfa

        other = as_dfa(other)
        a, b = self.complete(), other.complete()
        result = a.product(
            b, is_final=lambda p, q: operation(p in a.final_states, q in b.final_states)
        )
        return result.minimize(keep_original_names=retain_names) if minify else result

    def union(self, other: Any, *, retain_names: bool = False, minify: bool = False) -> Any:
        """Union by product, final when either component is final (objective 42).

        Complexity
        ----------
        O(|Q₁|·|Q₂|·|Σ|).
        """
        return self._boolean_operation(other, lambda x, y: x or y, retain_names, minify)

    def intersection(self, other: Any, *, retain_names: bool = False, minify: bool = False) -> Any:
        """Intersection by product, final when both components are final (objective 43).

        Complexity
        ----------
        O(|Q₁|·|Q₂|·|Σ|).
        """
        return self._boolean_operation(other, lambda x, y: x and y, retain_names, minify)

    def difference(self, other: Any, *, retain_names: bool = False, minify: bool = False) -> Any:
        """``L₁ \\ L₂`` = ``L₁ ∩ ¬L₂`` (objective 44).

        Complexity
        ----------
        O(|Q₁|·|Q₂|·|Σ|).
        """
        return self._boolean_operation(other, lambda x, y: x and not y, retain_names, minify)

    def symmetric_difference(
        self, other: Any, *, retain_names: bool = False, minify: bool = False
    ) -> Any:
        """Words accepted by exactly one of the two automata.

        Complexity
        ----------
        O(|Q₁|·|Q₂|·|Σ|).
        """
        return self._boolean_operation(other, lambda x, y: x != y, retain_names, minify)

    # ------------------------------------------------------------ isomorphism
    def isomorphism_to(self, other: Any) -> Optional[Dict[State, State]]:
        """State bijection preserving initial/final states and transitions (objective 26).

        The accessible part is matched deterministically by propagation from the
        initial states; inaccessible states, if any, are matched by backtracking.

        Returns
        -------
        dict or None
            The mapping ``self.states → other.states``, or None.

        Complexity
        ----------
        O(|Q|·|Σ|) when all states are accessible; exponential worst case otherwise.
        """
        from automata_extensions.fa.convert import as_dfa

        other = as_dfa(other)
        if (
            self.input_symbols != other.input_symbols
            or len(self.states) != len(other.states)
            or len(self.final_states) != len(other.final_states)
        ):
            return None
        symbols = sorted(self.input_symbols)
        mine, theirs = self._sorted_states(), other._sorted_states()

        def propagate(phi: Dict[State, State], inv: Dict[State, State], p: State, q: State) -> bool:
            stack = [(p, q)]
            while stack:
                x, y = stack.pop()
                if x in phi or y in inv:
                    if phi.get(x) != y or inv.get(y) != x:
                        return False
                    continue
                if (x in self.final_states) != (y in other.final_states):
                    return False
                phi[x], inv[y] = y, x
                for a in symbols:
                    tx, ty = self.transitions[x].get(a), other.transitions[y].get(a)
                    if (tx is None) != (ty is None):
                        return False
                    if tx is not None:
                        stack.append((tx, ty))
            return True

        def search(
            phi: Dict[State, State], inv: Dict[State, State]
        ) -> Optional[Dict[State, State]]:
            free = next((p for p in mine if p not in phi), None)
            if free is None:
                return dict(phi)
            for q in theirs:
                if q in inv:
                    continue
                phi2, inv2 = dict(phi), dict(inv)
                if propagate(phi2, inv2, free, q):
                    found = search(phi2, inv2)
                    if found is not None:
                        return found
            return None

        phi: Dict[State, State] = {}
        inv: Dict[State, State] = {}
        if not propagate(phi, inv, self.initial_state, other.initial_state):
            return None
        return search(phi, inv)

    def is_isomorphic_to(self, other: Any) -> bool:
        """True if the two DFAs are equal up to renaming of states (objective 26).

        Complexity
        ----------
        O(|Q|·|Σ|) if all states are accessible; exponential worst case otherwise.
        """
        return self.isomorphism_to(other) is not None

    is_isomorphic = is_isomorphic_to

    # ----------------------------------------------------------- prefix-closed
    def is_prefix_closed(self) -> bool:
        """True if every prefix of an accepted word is accepted (objective 27).

        Equivalent to: every useful state is final.

        Complexity
        ----------
        O(|Q| + |E|).
        """
        return self.useful_states() <= self.final_states

    def prefix_closed_sublanguage(self) -> Any:
        """DFA of the largest prefix-closed sub-language (objective 28).

        Keep only the transitions that stay inside the final states, starting from
        the initial state; if the initial state is not final the language is empty.

        Complexity
        ----------
        O(|Q| + |E|).
        """
        if self.initial_state not in self.final_states:
            return self._empty_like()
        seen = {self.initial_state}
        queue = deque([self.initial_state])
        while queue:
            q = queue.popleft()
            for p in self.transitions[q].values():
                if p in self.final_states and p not in seen:
                    seen.add(p)
                    queue.append(p)
        return self._restricted(frozenset(seen))

    # ------------------------------------------------------------ minimisation
    def _pair_rounds(self) -> Tuple[Dict[FrozenSet[Any], int], List[Any]]:
        """Table-filling algorithm: round at which each distinguishable pair is marked."""

        def compute() -> Tuple[Dict[FrozenSet[Any], int], List[Any]]:
            states, delta, _ = self._total()
            symbols = sorted(self.input_symbols)
            pairs = [frozenset(c) for c in itertools.combinations(states, 2)]
            rounds: Dict[FrozenSet[Any], int] = {}
            for pair in pairs:  # round 0: one final, one not
                p, q = tuple(pair)
                if (p in self.final_states) != (q in self.final_states):
                    rounds[pair] = 0
            r, changed = 0, True
            while changed:
                changed, r = False, r + 1
                marked_now = []
                for pair in pairs:
                    if pair in rounds:
                        continue
                    p, q = tuple(pair)
                    for a in symbols:
                        target = frozenset((delta[p][a], delta[q][a]))
                        if len(target) == 2 and rounds.get(target, r) < r:
                            marked_now.append(pair)
                            break
                for pair in marked_now:
                    rounds[pair] = r
                    changed = True
            return rounds, states

        return self._memo("pair_rounds", compute)

    def pair_table(self) -> Dict[FrozenSet[State], Optional[int]]:
        """For each pair of states, the round it was marked distinguishable (None if equivalent).

        Round 0 means "one state is final, the other is not".

        Complexity
        ----------
        O(|Q|³·|Σ|) with the naive repeated scan (at most |Q| rounds of |Q|² pairs).
        """
        rounds, states = self._pair_rounds()
        real = [q for q in states if q is not SINK]
        return {frozenset(c): rounds.get(frozenset(c)) for c in itertools.combinations(real, 2)}

    def distinguishable_states(self) -> FrozenSet[FrozenSet[State]]:
        """Set of pairs of distinguishable states (objective 29).

        Complexity
        ----------
        O(|Q|³·|Σ|).
        """
        return frozenset(pair for pair, r in self.pair_table().items() if r is not None)

    def pair_table_str(self, show_round: bool = False) -> str:
        """Triangular ASCII rendering of the table (``x`` / round number, ``.`` = equivalent)."""
        states = self._sorted_states()
        table = self.pair_table()
        names = [state_name(q) for q in states]
        width = max((len(n) for n in names), default=1)

        def cell(p: State, q: State) -> str:
            r = table[frozenset((p, q))]
            return "." if r is None else (str(r) if show_round else "x")

        lines = [" ".join([" " * width] + [n.rjust(width) for n in names[:-1]]).rstrip()]
        for i in range(1, len(states)):
            row = [names[i].rjust(width)] + [
                cell(states[j], states[i]).rjust(width) for j in range(i)
            ]
            lines.append(" ".join(row))
        return "\n".join(lines)

    def print_pair_table(self, show_round: bool = False) -> None:
        """Print :meth:`pair_table_str`."""
        print(self.pair_table_str(show_round))

    def _classes_with_sink(self) -> List[List[Any]]:
        def compute() -> List[List[Any]]:
            rounds, states = self._pair_rounds()
            classes: List[List[Any]] = []
            for s in states:
                for c in classes:
                    if frozenset((s, c[0])) not in rounds:
                        c.append(s)
                        break
                else:
                    classes.append([s])
            return classes

        return self._memo("classes_with_sink", compute)

    def equivalence_classes(self) -> List[FrozenSet[State]]:
        """Myhill–Nerode equivalence classes of the states (objective 30).

        Two states are equivalent iff no word distinguishes them, i.e. their pair is
        never marked. Classes are listed by increasing smallest state.

        Complexity
        ----------
        O(|Q|³·|Σ|).
        """
        result = []
        for c in self._classes_with_sink():
            real = frozenset(q for q in c if q is not SINK)
            if real:
                result.append(real)
        return result

    def minimize(self, *, keep_original_names: bool = False) -> Any:
        """Minimal DFA: drop inaccessible states, merge equivalent ones (objective 32).

        A complete DFA stays complete (its dead class is kept). A partial DFA stays
        partial: dead states are dropped. Each merged state is named by the
        frozenset of its class, or by one representative if ``keep_original_names``.

        Complexity
        ----------
        O(|Q|³·|Σ|).
        """
        accessible = self.accessible_states()
        base = self if accessible == self.states else self._restricted(accessible)
        states, delta, partial = base._total()
        classes = base._classes_with_sink()
        sink_class = next((c for c in classes if SINK in c), None)
        if sink_class is not None and base.initial_state in sink_class:
            return self._empty_like()
        kept = [c for c in classes if c is not sink_class]

        def name(c):
            return min(c, key=natural_key) if keep_original_names else frozenset(c)

        class_of = {q: name(c) for c in kept for q in c}
        symbols = sorted(self.input_symbols)
        transitions = {}
        for c in kept:
            rep = c[0]
            transitions[name(c)] = {
                a: class_of[delta[rep][a]] for a in symbols if delta[rep][a] in class_of
            }
        return type(self)(
            states={name(c) for c in kept},
            input_symbols=self.input_symbols,
            transitions=transitions,
            initial_state=class_of[base.initial_state],
            final_states={name(c) for c in kept if c[0] in self.final_states},
            allow_partial=self.allow_partial or partial,
        )

    def is_minimal(self) -> bool:
        """True if the DFA is minimal (objective 31).

        Minimal means: all states accessible, no two equivalent (and, for a partial
        DFA, no dead state). Tested by comparing with :meth:`minimize`.

        Complexity
        ----------
        O(|Q|³·|Σ|).
        """
        return len(self.minimize().states) == len(self.states)

    # --------------------------------------------------------------- residuals
    def _minimal_complete(self) -> Any:
        return self._memo("minimal_complete", lambda: self.complete().minimize())

    def _access_words(self, dfa: Any) -> Dict[State, str]:
        words = {dfa.initial_state: ""}
        queue = deque([dfa.initial_state])
        while queue:
            q = queue.popleft()
            for a in sorted(dfa.input_symbols):
                p = dfa.transitions[q].get(a)
                if p is not None and p not in words:
                    words[p] = words[q] + a
                    queue.append(p)
        return words

    def myhill_nerode_partition(self) -> MyhillNerodePartition:
        """Myhill–Nerode classes of Σ*, with shortest representatives (objective 59).

        Complexity
        ----------
        O(|Q|³·|Σ|) (minimisation).
        """
        minimal = self._minimal_complete()
        return MyhillNerodePartition(minimal, self._access_words(minimal))

    def residual_automaton(self) -> Any:
        """Automaton whose states are the residuals ``u⁻¹L``, named ``q0, q1, …`` (objective 60).

        State ``qi`` is the i-th residual met by a breadth-first search from the
        residual ``L`` itself (``q0``), letters taken in alphabetical order.

        Complexity
        ----------
        O(|Q|³·|Σ|).
        """
        minimal = self._minimal_complete()
        words = self._access_words(minimal)
        order = sorted(words, key=lambda s: (len(words[s]), words[s]))
        name = {q: f"q{i}" for i, q in enumerate(order)}
        return type(self)(
            states=set(name.values()),
            input_symbols=minimal.input_symbols,
            transitions={
                name[q]: {a: name[p] for a, p in minimal.transitions[q].items()} for q in order
            },
            initial_state=name[minimal.initial_state],
            final_states={name[q] for q in order if q in minimal.final_states},
        )

    # ------------------------------------------------------------------ monoids
    def _monoid_data(self, dfa: Any) -> Tuple[List[Any], Dict[str, Tuple[int, ...]]]:
        states, delta, _ = dfa._total()
        index = {q: i for i, q in enumerate(states)}
        letters = {a: tuple(index[delta[q][a]] for q in states) for a in sorted(dfa.input_symbols)}
        return states, letters

    def transition_monoid(self) -> TransitionMonoid:
        """Transition monoid of this DFA (completed if partial).

        Complexity
        ----------
        O(|M|·|Σ|·|Q|), |M| size of the monoid.
        """
        return TransitionMonoid(*self._monoid_data(self))

    def syntactic_monoid(self) -> SyntacticMonoid:
        """Syntactic monoid of the language (objective 62): transition monoid of the minimal DFA.

        Complexity
        ----------
        O(|Q|³·|Σ|) for the minimisation, then O(|M|·|Σ|·|Q|).
        """
        return SyntacticMonoid(*self._monoid_data(self._minimal_complete()))

    # --------------------------------------------------------------- quotients
    def left_quotient_word(self, word: str) -> Any:
        """DFA of ``w⁻¹L = {u : wu ∈ L}`` (objective 47): move the initial state to ``δ*(q₀, w)``.

        Named ``*_word`` so it does not shadow automata-lib's quotient by an automaton.

        Complexity
        ----------
        O(|w| + |Q|).
        """
        q = self.initial_state
        for a in word:
            q = self.transitions[q].get(a) if a in self.input_symbols else None
            if q is None:
                return self._empty_like()
        return type(self)(
            states=self.states,
            input_symbols=self.input_symbols,
            transitions=self.transitions,
            initial_state=q,
            final_states=self.final_states,
            allow_partial=True,
        )

    def right_quotient_word(self, word: str) -> Any:
        """DFA of ``Lw⁻¹ = {u : uw ∈ L}`` (objective 48): new finals lead to F by ``w``.

        Complexity
        ----------
        O(|Q|·|w|).
        """
        finals = set()
        for q in self.states:
            p: Optional[State] = q
            for a in word:
                p = (
                    self.transitions[p].get(a)
                    if (a in self.input_symbols and p is not None)
                    else None
                )
                if p is None:
                    break
            if p is not None and p in self.final_states:
                finals.add(q)
        return type(self)(
            states=self.states,
            input_symbols=self.input_symbols,
            transitions=self.transitions,
            initial_state=self.initial_state,
            final_states=finals,
            allow_partial=True,
        )

    # -------------------------------------------------------------------- trace
    def execution_trace(self, word: str) -> List[Tuple[Any, str, Optional[Any]]]:
        """Steps ``(state, symbol, next_state)`` of the run on ``word`` (objective 16).

        The trace stops at the first missing transition (``next_state`` is None).

        Complexity
        ----------
        O(|w|).
        """
        steps: List[Tuple[Any, str, Optional[Any]]] = []
        q = self.initial_state
        for a in word:
            nxt = self.transitions[q].get(a) if a in self.input_symbols else None
            steps.append((q, a, nxt))
            if nxt is None:
                break
            q = nxt
        return steps

    # ----------------------------------------------------------------- relabel
    def relabeled(self, prefix: str = "q") -> Any:
        """Same DFA with states renamed ``q0, q1, …`` in breadth-first order."""
        words = self._access_words(self)
        order = [q for q in sorted(words, key=lambda s: (len(words[s]), words[s]))]
        order += [q for q in self._sorted_states() if q not in words]
        name = {q: f"{prefix}{i}" for i, q in enumerate(order)}
        return type(self)(
            states=set(name.values()),
            input_symbols=self.input_symbols,
            transitions={
                name[q]: {a: name[p] for a, p in self.transitions[q].items()} for q in order
            },
            initial_state=name[self.initial_state],
            final_states={name[q] for q in self.final_states},
            allow_partial=self.allow_partial,
        )
