"""Primitives shared by every algorithm (graph view, closures, cache, copy)."""

from __future__ import annotations

import copy as _copy
from collections import deque
from typing import Any, Callable, Dict, FrozenSet, Hashable, Iterable, Iterator, List, Tuple

from automata_extensions.regex.ast import EPSILON, Literal, Regex
from automata_extensions.utils.naming import natural_key

State = Hashable


class CoreMixin:
    """Low-level helpers: cached graph view, ε-closure, input parameters, copy.

    Every extended automaton is immutable, so results computed from its
    definition can be cached safely in the instance ``__dict__`` (copies start
    with an empty cache).
    """

    __slots__ = ()

    # ------------------------------------------------------------------ copy
    @property
    def input_parameters(self) -> Dict[str, Any]:
        """Public constructor arguments, collected over the whole MRO.

        automata-lib iterates ``self.__slots__``, which resolves to the first
        class of the MRO declaring one; on extended classes that is an empty
        tuple, hence the need to walk every class.

        Complexity
        ----------
        O(number of slots).
        """
        names: List[str] = []
        for cls in type(self).__mro__:
            for name in getattr(cls, "__slots__", ()):
                if not name.startswith("_") and name not in names:
                    names.append(name)
        return {name: getattr(self, name) for name in names}

    def copy(self) -> Any:
        """Deep copy of the automaton (the algorithm cache is not copied).

        Complexity
        ----------
        O(|Q| + |E|).
        """
        return _copy.deepcopy(self)

    # ----------------------------------------------------------------- cache
    def _memo(self, key: Hashable, compute: Callable[[], Any]) -> Any:
        """Return the cached value for ``key``, computing it on first use."""
        cache = self.__dict__.setdefault("_ext_cache", {})
        if key not in cache:
            cache[key] = compute()
        return cache[key]

    def clear_extension_cache(self) -> None:
        """Forget every cached algorithm result."""
        self.__dict__.pop("_ext_cache", None)

    # ------------------------------------------------------------ conversions
    def _plain(self) -> Any:
        """The DFA/NFA-shaped view used for language-level algorithms."""
        return self

    def _check_state(self, state: State) -> None:
        if state not in self.states:  # type: ignore[attr-defined]
            raise ValueError(f"unknown state {state!r}")

    def _sorted_states(self) -> List[State]:
        return self._memo(
            "sorted_states", lambda: sorted(self.states, key=natural_key)  # type: ignore[attr-defined]
        )

    # ------------------------------------------------------------ graph views
    def _succ(self) -> Dict[State, FrozenSet[State]]:
        """Successors of every state, whatever the label (ε included)."""

        def compute() -> Dict[State, FrozenSet[State]]:
            table: Dict[State, set] = {q: set() for q in self.states}  # type: ignore[attr-defined]
            for p, q, _ in self.iter_transitions():  # type: ignore[attr-defined]
                table[p].add(q)
            return {p: frozenset(t) for p, t in table.items()}

        return self._memo("succ", compute)

    def _pred(self) -> Dict[State, FrozenSet[State]]:
        """Predecessors of every state (reversed graph)."""

        def compute() -> Dict[State, FrozenSet[State]]:
            table: Dict[State, set] = {q: set() for q in self.states}  # type: ignore[attr-defined]
            for p, q, _ in self.iter_transitions():  # type: ignore[attr-defined]
                table[q].add(p)
            return {p: frozenset(t) for p, t in table.items()}

        return self._memo("pred", compute)

    def _regex_edges(self) -> Iterator[Tuple[State, State, Regex]]:
        """Edges ``(p, q, regex)``; the label of a DFA/NFA edge is a letter or ε."""
        for p, q, label in self.iter_transitions():  # type: ignore[attr-defined]
            yield p, q, (EPSILON if label == "" else Literal(label))

    # ------------------------------------------------- language-level helpers
    def _table(self) -> Dict[State, Dict[str, FrozenSet[State]]]:
        """``table[p][a]`` = set of targets (``a == ""`` for ε), for DFA/NFA views."""

        def compute() -> Dict[State, Dict[str, FrozenSet[State]]]:
            base = self._plain()
            table: Dict[State, Dict[str, set]] = {q: {} for q in base.states}
            for p, q, a in base.iter_transitions():
                table[p].setdefault(a, set()).add(q)
            return {p: {a: frozenset(t) for a, t in row.items()} for p, row in table.items()}

        return self._memo("table", compute)

    def _closure(self, states: Iterable[State]) -> FrozenSet[State]:
        """ε-closure of a set of states (BFS over ε-transitions)."""
        table = self._table()
        seen = set(states)
        queue = deque(seen)
        while queue:
            q = queue.popleft()
            for p in table[q].get("", ()):
                if p not in seen:
                    seen.add(p)
                    queue.append(p)
        return frozenset(seen)

    def _move(self, states: Iterable[State], symbol: str) -> FrozenSet[State]:
        """States reached from ``states`` by ``symbol`` followed by ε-moves."""
        table = self._table()
        targets = set()
        for q in states:
            targets |= table[q].get(symbol, frozenset())
        return self._closure(targets)

    def _active_configurations(self, word: str) -> List[FrozenSet[State]]:
        """Sets of active states before reading anything and after each letter of ``word``.

        ε-closed; a letter outside the alphabet empties the set. Used by the HTML
        animation and the 3D viewer.
        """
        base = self._plain()
        configs = [base._closure({base.initial_state})]
        for a in word:
            configs.append(base._move(configs[-1], a) if a in base.input_symbols else frozenset())
        return configs
