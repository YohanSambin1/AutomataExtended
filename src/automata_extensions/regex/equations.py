"""Systems of language equations and Arden's lemma.

A *right-linear system* has one equation per unknown::

    X_i = A_i1 X_1 | A_i2 X_2 | ... | C_i

with regular coefficients ``A_ij`` and constants ``C_i``. Arden's lemma gives
the least solution of ``X = A X | B`` as ``X = A* B``.
"""

from __future__ import annotations

from typing import Any, Dict, Hashable, Iterable, List, Optional, Sequence

from automata_extensions.regex.ast import (
    EMPTY,
    EPSILON,
    EmptySet,
    Regex,
    light_concat,
    light_star,
    light_union,
)


def arden(a: Regex, b: Regex) -> Regex:
    """Least solution of ``X = A X | B``, namely ``A* B`` (Arden's lemma).

    The solution is unique when ``ε ∉ L(A)``; otherwise ``A* B`` is the least one.

    Complexity
    ----------
    O(|A| + |B|).
    """
    return light_concat(light_star(a), b)


class SystemOfEquations:
    """Right-linear system of regular-language equations (Gauss–Jordan + Arden)."""

    def __init__(self, variables: Iterable[Hashable]) -> None:
        self.variables: List[Hashable] = list(variables)
        self.coefficients: Dict[Hashable, Dict[Hashable, Regex]] = {v: {} for v in self.variables}
        self.constants: Dict[Hashable, Regex] = {v: EMPTY for v in self.variables}

    def add_term(self, variable: Hashable, target: Hashable, coefficient: Regex) -> None:
        """Add ``coefficient · target`` to the right-hand side of ``variable``."""
        row = self.coefficients[variable]
        row[target] = light_union(row.get(target, EMPTY), coefficient)

    def add_constant(self, variable: Hashable, constant: Regex) -> None:
        """Add a constant term (a regex without unknowns) to ``variable``."""
        self.constants[variable] = light_union(self.constants[variable], constant)

    def solve(self, order: Optional[Sequence[Hashable]] = None) -> Dict[Hashable, Regex]:
        """Solve the system by eliminating the unknowns in ``order``.

        For each unknown X: Arden removes its self-reference, then X is
        substituted in *every* other equation (Gauss–Jordan), so nothing is
        left to substitute at the end.

        Complexity
        ----------
        O(n³) regex operations for n unknowns (expression size may grow).
        """
        order = list(order) if order is not None else list(self.variables)
        if sorted(map(repr, order)) != sorted(map(repr, self.variables)):
            raise ValueError("order must be a permutation of the variables")
        coeff = {v: dict(row) for v, row in self.coefficients.items()}
        const = dict(self.constants)
        for x in order:
            loop = coeff[x].pop(x, None)
            if loop is not None and not isinstance(loop, EmptySet):
                head = light_star(loop)
                coeff[x] = {j: light_concat(head, c) for j, c in coeff[x].items()}
                const[x] = light_concat(head, const[x])
            for y in self.variables:
                if y == x:
                    continue
                a = coeff[y].pop(x, None)
                if a is None:
                    continue
                for j, c in coeff[x].items():
                    coeff[y][j] = light_union(coeff[y].get(j, EMPTY), light_concat(a, c))
                const[y] = light_union(const[y], light_concat(a, const[x]))
        assert all(not row for row in coeff.values())
        return const


class RegexSolver:
    """Solve the equation system attached to a finite automaton."""

    def __init__(self, automaton: Any) -> None:
        self.automaton = automaton

    def system(self) -> SystemOfEquations:
        """Build ``X_q = Σ a·X_p  (q -a-> p)  |  ε if q is final``."""
        from automata_extensions.utils.naming import natural_key

        fa = self.automaton
        states = sorted(fa.states, key=natural_key)
        system = SystemOfEquations(states)
        for p, q, label in fa._regex_edges():
            system.add_term(p, q, label)
        for q in fa.final_states:
            system.add_constant(q, EPSILON)
        return system

    def solve(self, order: Optional[Sequence[Hashable]] = None) -> Dict[Hashable, Regex]:
        """Return ``{state: regex of the language accepted from that state}``.

        Complexity
        ----------
        O(n³) regex operations for n unknowns (see :meth:`SystemOfEquations.solve`).
        """
        return self.system().solve(order)

    def solve_initial(self, order: Optional[Sequence[Hashable]] = None) -> Regex:
        """Regex of the automaton's whole language."""
        return self.solve(order)[self.automaton.initial_state]
