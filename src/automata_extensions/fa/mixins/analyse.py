"""Graph and word analysis shared by DFA, NFA and GNFA (objectives 1–19, 33)."""

from __future__ import annotations

from collections import deque
from itertools import islice
from typing import Any, Dict, FrozenSet, Iterable, Iterator, List, Optional, Set, Tuple

from automata_extensions.utils.naming import natural_key, state_name

State = Any


class AnalyseMixin:
    """Traversals, accessibility, cycles, SCC, emptiness, finiteness, words.

    Everything here only needs ``states``, ``initial_state``, ``final_states``
    and ``iter_transitions()``, so it works on DFA, NFA (ε included) and GNFA.
    """

    __slots__ = ()

    # ------------------------------------------------------------ neighbours
    def successors_graph(self, state: State) -> FrozenSet[State]:
        """States reachable from ``state`` by one transition (any symbol).

        Named ``*_graph`` so it does not shadow automata-lib's word-level
        ``DFA.successors``.

        Complexity
        ----------
        O(1) after the O(|E|) graph is built once.
        """
        self._check_state(state)
        return self._succ()[state]

    def predecessors_graph(self, state: State) -> FrozenSet[State]:
        """States having a transition into ``state`` (objective 18).

        Complexity
        ----------
        O(1) after the O(|E|) reversed graph is built once.
        """
        self._check_state(state)
        return self._pred()[state]

    # ------------------------------------------------------------- traversals
    def bfs(self, start: Optional[State] = None) -> List[State]:
        """Breadth-first order of the states reachable from ``start`` (objective 2).

        Successors are visited in natural order so the result is deterministic.

        Complexity
        ----------
        O(|Q| + |E|).
        """
        start = self.initial_state if start is None else start
        self._check_state(start)
        succ = self._succ()
        order, seen, queue = [start], {start}, deque([start])
        while queue:
            q = queue.popleft()
            for p in sorted(succ[q], key=natural_key):
                if p not in seen:
                    seen.add(p)
                    order.append(p)
                    queue.append(p)
        return order

    def dfs(self, start: Optional[State] = None, *, recursive: bool = False) -> List[State]:
        """Depth-first (pre)order from ``start`` (objective 1).

        The iterative version uses an explicit stack, the recursive one the call
        stack; both give the same order.

        Complexity
        ----------
        O(|Q| + |E|).
        """
        start = self.initial_state if start is None else start
        self._check_state(start)
        succ = self._succ()
        order: List[State] = []
        seen: Set[State] = set()
        if recursive:

            def visit(q: State) -> None:
                seen.add(q)
                order.append(q)
                for p in sorted(succ[q], key=natural_key):
                    if p not in seen:
                        visit(p)

            visit(start)
            return order
        stack = [start]
        while stack:
            q = stack.pop()
            if q in seen:
                continue
            seen.add(q)
            order.append(q)
            for p in sorted(succ[q], key=natural_key, reverse=True):
                if p not in seen:
                    stack.append(p)
        return order

    def reachable_states(self, state: State) -> FrozenSet[State]:
        """States reachable from ``state`` (itself included) (objective 17).

        Complexity
        ----------
        O(|Q| + |E|).
        """
        return frozenset(self.bfs(state))

    # ----------------------------------------------------------- accessibility
    def accessible_states(self) -> FrozenSet[State]:
        """States reachable from the initial state (objective 3).

        Complexity
        ----------
        O(|Q| + |E|).

        References
        ----------
        Hopcroft, Motwani & Ullman, *Introduction to Automata Theory*.
        """
        return self._memo("accessible", lambda: frozenset(self.bfs()))

    def is_accessible(self, state: State) -> bool:
        """True if ``state`` is accessible (objective 4).

        Complexity
        ----------
        O(1) once the O(|Q| + |E|) accessibility search is cached.
        """
        self._check_state(state)
        return state in self.accessible_states()

    def coaccessible_states(self) -> FrozenSet[State]:
        """States from which a final state is reachable (objective 5).

        Search on the reversed graph starting from the final states.

        Complexity
        ----------
        O(|Q| + |E|).
        """

        def compute() -> FrozenSet[State]:
            pred = self._pred()
            seen = set(self.final_states)
            queue = deque(seen)
            while queue:
                q = queue.popleft()
                for p in pred[q]:
                    if p not in seen:
                        seen.add(p)
                        queue.append(p)
            return frozenset(seen)

        return self._memo("coaccessible", compute)

    def is_coaccessible(self, state: State) -> bool:
        """True if ``state`` is coaccessible (objective 6).

        Complexity
        ----------
        O(1) once the O(|Q| + |E|) coaccessibility search is cached.
        """
        self._check_state(state)
        return state in self.coaccessible_states()

    def useful_states(self) -> FrozenSet[State]:
        """Accessible and coaccessible states (objective 7).

        Complexity
        ----------
        O(|Q| + |E|).
        """
        return self.accessible_states() & self.coaccessible_states()

    def trim(self) -> Any:
        """Automaton restricted to its useful states (objective 8).

        If the language is empty no state is useful; the result is then the
        canonical empty automaton (the initial state alone, no transition).

        Complexity
        ----------
        O(|Q| + |E|).
        """
        base = self._plain()
        if base is not self:
            raise TypeError("trim() is not available on a GNFA; call to_nfa() first")
        if self.is_empty():
            return self._empty_like()
        return self._restricted(self.useful_states())

    def is_trim(self) -> bool:
        """True if every state is useful (objective 9).

        The canonical empty automaton (initial state alone, no transition) is
        also considered trim.

        Complexity
        ----------
        O(|Q| + |E|).
        """
        if self.useful_states() == self.states:
            return True
        return (
            self.is_empty()
            and self.states == frozenset({self.initial_state})
            and not any(True for _ in self.iter_transitions())
        )

    # -------------------------------------------------------------- SCC, cycles
    def strongly_connected_components(self) -> List[FrozenSet[State]]:
        """Strongly connected components, by Tarjan's algorithm (objective 10).

        Iterative version (no recursion limit). Components come in reverse
        topological order of the condensation graph.

        Complexity
        ----------
        O(|Q| + |E|).
        """

        def compute() -> Tuple[FrozenSet[State], ...]:
            succ = self._succ()
            index: Dict[State, int] = {}
            low: Dict[State, int] = {}
            on_stack: Set[State] = set()
            stack: List[State] = []
            result: List[FrozenSet[State]] = []
            counter = 0
            for root in self._sorted_states():
                if root in index:
                    continue
                index[root] = low[root] = counter
                counter += 1
                stack.append(root)
                on_stack.add(root)
                work = [(root, iter(sorted(succ[root], key=natural_key)))]
                while work:
                    v, it = work[-1]
                    descended = False
                    for w in it:
                        if w not in index:
                            index[w] = low[w] = counter
                            counter += 1
                            stack.append(w)
                            on_stack.add(w)
                            work.append((w, iter(sorted(succ[w], key=natural_key))))
                            descended = True
                            break
                        if w in on_stack:
                            low[v] = min(low[v], index[w])
                    if descended:
                        continue
                    work.pop()
                    if work:
                        parent = work[-1][0]
                        low[parent] = min(low[parent], low[v])
                    if low[v] == index[v]:
                        component = set()
                        while True:
                            w = stack.pop()
                            on_stack.discard(w)
                            component.add(w)
                            if w == v:
                                break
                        result.append(frozenset(component))
            return tuple(result)

        return list(self._memo("scc", compute))

    def is_strongly_connected(self) -> bool:
        """True if the transition graph has a single strongly connected component."""
        return len(self.strongly_connected_components()) == 1

    def _has_cycle_from_roots(self, roots: Iterable[State]) -> bool:
        succ = self._succ()
        color: Dict[State, int] = {}  # 1 = on the DFS path, 2 = finished
        for root in roots:
            if root in color:
                continue
            color[root] = 1
            stack = [(root, iter(succ[root]))]
            while stack:
                v, it = stack[-1]
                for w in it:
                    c = color.get(w)
                    if c == 1:
                        return True  # back edge
                    if c is None:
                        color[w] = 1
                        stack.append((w, iter(succ[w])))
                        break
                else:
                    color[v] = 2
                    stack.pop()
        return False

    def has_cycle(self) -> bool:
        """True if the transition graph contains a cycle (objective 11).

        Detects a back edge during an iterative DFS; a self-loop is a cycle.

        Complexity
        ----------
        O(|Q| + |E|).
        """
        return self._has_cycle_from_roots(self._sorted_states())

    def has_cycle_from(self, state: State) -> bool:
        """True if a cycle is reachable from ``state`` (objective 12).

        Complexity
        ----------
        O(|Q| + |E|).
        """
        self._check_state(state)
        return self._has_cycle_from_roots([state])

    # ------------------------------------------------------ language questions
    def is_empty(self) -> bool:
        """True if no accessible state is final (objective 13).

        Complexity
        ----------
        O(|Q| + |E|).
        """
        return not (self.accessible_states() & self.final_states)

    def is_finite(self) -> bool:
        """True if the language is finite (objective 14).

        The language is infinite iff a *useful* strongly connected component
        contains an edge labelled by a letter. (A cycle made only of ε-edges
        does not make the language infinite, hence the label test.)

        Complexity
        ----------
        O(|Q| + |E|).
        """
        base = self._plain()
        useful = base.useful_states()
        if not useful:
            return True
        component = {
            q: i for i, comp in enumerate(base.strongly_connected_components()) for q in comp
        }
        for p, q, a in base.iter_transitions():
            if a != "" and p in useful and q in useful and component[p] == component[q]:
                return False
        return True

    def induced_subautomaton(self, states: Iterable[State]) -> Any:
        """Sub-automaton induced by ``states`` (objective 19).

        Keeps the transitions between kept states and the kept final states. The
        initial state must be kept; a DFA result is partial.

        Complexity
        ----------
        O(|Q| + |E|).
        """
        keep = frozenset(states)
        if self._plain() is not self:
            raise TypeError("not available on a GNFA; call to_nfa() first")
        if not keep <= self.states:
            raise ValueError(f"unknown states {sorted(map(state_name, keep - self.states))}")
        if self.initial_state not in keep:
            raise ValueError("the initial state must belong to the induced sub-automaton")
        return self._restricted(keep)

    # ----------------------------------------------------------------- words
    def accepts(self, word: str) -> bool:
        """Word recognition (objective 15); alias of ``accepts_input``.

        Words with symbols outside the alphabet are rejected.

        Complexity
        ----------
        O(|w|·|Q|) (DFA: O(|w|)).
        """
        if not set(word) <= self.input_symbols:
            return False
        return self._plain().accepts_input(word)

    def trace(self, word: str) -> List[Tuple[Any, str, Any]]:
        """Alias of ``execution_trace`` (objective 16)."""
        return self._plain().execution_trace(word)

    def run(self, word: str) -> str:
        """One-line run, e.g. ``q0 → q1 → q4 → accept`` (objective 16).

        For an NFA each step shows the *set* of active states.

        Complexity
        ----------
        O(|w|·|Q|).
        """
        steps = self.trace(word)
        names = [state_name(steps[0][0])] if steps else [state_name(self._start_config())]
        for _, _, after in steps:
            if after is None:
                break
            names.append(state_name(after))
        verdict = "accept" if self.accepts(word) else "reject"
        return " → ".join(names + [verdict])

    def _start_config(self) -> Any:
        base = self._plain()
        return (
            base.initial_state if base.is_deterministic() else base._closure({base.initial_state})
        )

    def iter_shortest_words(self) -> Iterator[str]:
        """Yield every accepted word of minimal length, once each, in lexicographic order.

        Level-by-level search over *subsets* of states (no full determinisation)
        finds the minimal length ``m``; a backward table ``G[j]`` (states that
        can finish in exactly ``j`` letters) prunes the enumeration so each
        branch explored leads to at least one answer. ε-transitions do not
        count as letters.

        Complexity
        ----------
        Delay O(m·|Σ|·|Q|) per word; the search of m is O(#subsets visited).
        """
        base = self._plain()
        if base.is_empty():
            return
        alphabet = sorted(base.input_symbols)
        finals = base.final_states
        start = base._closure({base.initial_state})
        level, seen, m = {start}, {start}, 0
        while not any(s & finals for s in level):
            following = set()
            for s in level:
                for a in alphabet:
                    t = base._move(s, a)
                    if t and t not in seen:
                        seen.add(t)
                        following.add(t)
            level, m = following, m + 1
        table = base._table()
        good: List[FrozenSet[State]] = [frozenset(finals)]
        for j in range(m):
            good.append(
                frozenset(
                    q
                    for q in base.states
                    if any(base._closure(table[q].get(a, ())) & good[j] for a in alphabet)
                )
            )
        stack: List[Tuple[FrozenSet[State], str, int]] = [(start, "", 0)]
        while stack:
            s, prefix, k = stack.pop()
            if k == m:
                if s & finals:
                    yield prefix
                continue
            children = []
            for a in alphabet:
                t = base._move(s, a)
                if t & good[m - k - 1]:
                    children.append((t, prefix + a, k + 1))
            stack.extend(reversed(children))

    def shortest_words(self, limit: Optional[int] = None) -> List[str]:
        """Accepted words of minimal length (``[]`` if empty, ``[""]`` if ε accepted).

        Complexity
        ----------
        See :meth:`iter_shortest_words`; ``limit`` stops the enumeration early.
        """
        return list(islice(self.iter_shortest_words(), limit))
