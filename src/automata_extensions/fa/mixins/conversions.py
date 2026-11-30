"""Automaton → regular expression (objectives 39, 53, 54, 57, 58)."""

from __future__ import annotations

import random
from collections import defaultdict
from typing import Any, Callable, Dict, Hashable, List, Optional, Sequence, Tuple

from automata_extensions.regex.ast import (
    EMPTY,
    EPSILON,
    EmptySet,
    Regex,
    light_concat,
    light_star,
    light_union,
)
from automata_extensions.regex.equations import RegexSolver
from automata_extensions.utils.naming import natural_key

State = Hashable
_RESERVED = set("*|()?+.&^{}[]\\ \t")
_START, _FINAL = object(), object()


class ConversionMixin:
    """State elimination and Arden's lemma, plus "optimum" variants."""

    __slots__ = ()

    def _check_regex_alphabet(self) -> None:
        bad = sorted(a for a in self.input_symbols if len(a) != 1 or a in _RESERVED)
        if bad:
            raise ValueError(
                f"symbols {bad} cannot be written in a regular expression "
                "(they must be single non-reserved characters)"
            )

    def _check_order(self, order: Optional[Sequence[State]]) -> List[State]:
        states = self._sorted_states()
        if order is None:
            return list(states)
        order = list(order)
        if len(order) != len(states) or set(order) != set(states):
            raise ValueError("order must be a permutation of the states")
        return order

    # --------------------------------------------------- state elimination
    def to_regex_ast(self, order: Optional[Sequence[State]] = None) -> Regex:
        """Regex AST by state elimination (objectives 39, 53); ``EmptySet`` if ∅.

        A new initial and a new final state are added (the normalised ε-NFA /
        GNFA). Each original state is then ripped out in ``order``: for every pair
        of neighbours ``i → q → j`` the edge ``i → j`` receives
        ``R(i,q) · R(q,q)* · R(q,j)`` added to its label.

        Complexity
        ----------
        O(|Q|³) regex operations; the expression may grow exponentially.
        """
        self._check_regex_alphabet()
        order = self._check_order(order)
        edges: Dict[Tuple[Any, Any], Regex] = defaultdict(lambda: EMPTY)
        edges[(_START, self.initial_state)] = EPSILON
        for f in self.final_states:
            edges[(f, _FINAL)] = EPSILON
        for p, q, label in self._regex_edges():
            edges[(p, q)] = light_union(edges[(p, q)], label)
        for q in order:
            loop = edges.pop((q, q), EMPTY)
            middle = light_star(loop)
            incoming = [(i, r) for (i, j), r in edges.items() if j == q and i != q]
            outgoing = [(j, r) for (i, j), r in edges.items() if i == q and j != q]
            for key in [k for k in edges if q in k]:
                del edges[key]
            for i, a in incoming:
                for j, b in outgoing:
                    edges[(i, j)] = light_union(
                        edges[(i, j)], light_concat(light_concat(a, middle), b)
                    )
        return edges.get((_START, _FINAL), EMPTY)

    def to_regex(self, order: Optional[Sequence[State]] = None) -> Optional[str]:
        """Regular expression by state elimination, in lexicographic order of states.

        The output is deliberately close to the raw construction (every step can be
        traced). ``()`` is the empty word. Returns None for the empty language.

        Complexity
        ----------
        O(|Q|³) regex operations.

        References
        ----------
        Hopcroft, Motwani & Ullman, section 3.2.2.
        """
        ast = self.to_regex_ast(order)
        return None if isinstance(ast, EmptySet) else ast.to_string()

    # ----------------------------------------------------------------- Arden
    def to_regex_arden_ast(self, order: Optional[Sequence[State]] = None) -> Regex:
        """Regex AST from the system ``X_q = Σ a·X_p | [q final] ε`` (objectives 54, 57, 58).

        Complexity
        ----------
        O(|Q|³) regex operations.
        """
        self._check_regex_alphabet()
        order = self._check_order(order)
        return RegexSolver(self).solve_initial(order)

    def to_regex_arden(self, order: Optional[Sequence[State]] = None) -> Optional[str]:
        """Regular expression by Arden's lemma (one unknown per state, Gauss–Jordan).

        Complexity
        ----------
        O(|Q|³) regex operations.
        """
        ast = self.to_regex_arden_ast(order)
        return None if isinstance(ast, EmptySet) else ast.to_string()

    # --------------------------------------------------------------- optimum
    def _candidate_orders(self, tries: int, seed: int) -> List[Tuple[State, ...]]:
        states = list(self._sorted_states())
        pred, succ = self._pred(), self._succ()
        orders = {
            tuple(states),
            tuple(reversed(states)),
            tuple(sorted(states, key=lambda q: (len(pred[q]) * len(succ[q]), natural_key(q)))),
            tuple(sorted(states, key=lambda q: (-len(pred[q]) * len(succ[q]), natural_key(q)))),
        }
        rng = random.Random(seed)
        for _ in range(tries):
            shuffled = list(states)
            rng.shuffle(shuffled)
            orders.add(tuple(shuffled))
        return sorted(orders, key=lambda o: [natural_key(q) for q in o])

    def _optimum(
        self, builder: Callable[[Sequence[State]], Regex], tries: int, seed: int
    ) -> Optional[str]:
        best: Optional[Tuple[Tuple[int, str], str]] = None
        for order in self._candidate_orders(tries, seed):
            ast = builder(order)
            if isinstance(ast, EmptySet):
                return None
            text = ast.simplify().to_string()
            if best is None or (len(text), text) < best[0]:
                best = ((len(text), text), text)
        return best[1] if best else None

    def to_regex_optimum(self, tries: int = 12, seed: int = 0) -> Optional[str]:
        """Shortest expression found by trying several elimination orders and simplifying.

        Orders tried: lexicographic, reversed, two degree-based heuristics and
        ``tries`` seeded random ones. No guarantee of global minimality.

        Complexity
        ----------
        (tries + 4) × the cost of :meth:`to_regex` plus simplification.
        """
        return self._optimum(self.to_regex_ast, tries, seed)

    def to_regex_arden_optimum(self, tries: int = 12, seed: int = 0) -> Optional[str]:
        """Same as :meth:`to_regex_optimum`, using Arden's method.

        Complexity
        ----------
        (tries + 4) × the cost of :meth:`to_regex_arden` plus simplification.
        """
        return self._optimum(self.to_regex_arden_ast, tries, seed)
