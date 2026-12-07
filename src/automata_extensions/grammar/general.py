"""Unrestricted and context-sensitive grammars (Chomsky hierarchy, types 0 and 1)."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Dict, FrozenSet, Iterable, List, Optional, Sequence, Tuple

Form = Tuple[str, ...]


@dataclass(frozen=True)
class Rule:
    """A rewriting rule ``lhs → rhs`` between sequences of symbols."""

    lhs: Form
    rhs: Form

    def __str__(self) -> str:
        return f"{' '.join(self.lhs)} -> {' '.join(self.rhs) or 'ε'}"


class UnrestrictedGrammar:
    """Type-0 grammar: rules ``α → β`` with ``α`` containing a nonterminal.

    Parameters
    ----------
    start:
        Axiom (a nonterminal).
    rules:
        ``(lhs, rhs)`` pairs of symbol sequences.
    nonterminals:
        Names of the nonterminals; every other symbol is a terminal.
    """

    def __init__(
        self,
        start: str,
        rules: Iterable[Tuple[Sequence[str], Sequence[str]]],
        nonterminals: Iterable[str],
    ) -> None:
        self.start = start
        self.nonterminals: FrozenSet[str] = frozenset(nonterminals) | {start}
        self.rules: Tuple[Rule, ...] = tuple(Rule(tuple(l), tuple(r)) for l, r in rules)
        for rule in self.rules:
            if not any(s in self.nonterminals for s in rule.lhs):
                raise ValueError(f"rule {rule}: the left-hand side must contain a nonterminal")
        self.terminals: FrozenSet[str] = frozenset(
            s for rule in self.rules for s in rule.lhs + rule.rhs if s not in self.nonterminals
        )

    def derive(self, form: Optional[Sequence[str]] = None) -> List[Form]:
        """All forms obtained from ``form`` by one rule application (default: the axiom).

        Complexity
        ----------
        O(|form|·|rules|).
        """
        form = tuple(form) if form is not None else (self.start,)
        out: List[Form] = []
        for rule in self.rules:
            k = len(rule.lhs)
            for i in range(len(form) - k + 1):
                if form[i : i + k] == rule.lhs:
                    out.append(form[:i] + rule.rhs + form[i + k :])
        return out

    def _is_terminal_form(self, form: Form) -> bool:
        return all(s not in self.nonterminals for s in form)

    def _bound(self, word: str) -> int:
        return len(word) + 1

    def derivation(self, word: str, max_forms: int = 20000) -> Optional[List[Form]]:
        """A derivation ``S ⇒* word`` found by breadth-first search, or None.

        The search is bounded: forms longer than ``|word| + 1`` are pruned when the
        grammar is length-non-decreasing (context-sensitive), which makes the answer
        exact; for general type-0 grammars the search stops after ``max_forms``
        forms and None then only means "not found".

        Complexity
        ----------
        O(max_forms · |form| · |rules|).
        """
        target: Form = tuple(word)
        start: Form = (self.start,)
        parent: Dict[Form, Optional[Form]] = {start: None}
        queue = deque([start])
        prune = all(len(r.rhs) >= len(r.lhs) for r in self.rules)
        while queue and len(parent) <= max_forms:
            form = queue.popleft()
            if form == target:
                path: List[Form] = []
                cur: Optional[Form] = form
                while cur is not None:
                    path.append(cur)
                    cur = parent[cur]
                return path[::-1]
            for nxt in self.derive(form):
                if prune and len(nxt) > len(target):
                    continue
                if nxt not in parent:
                    parent[nxt] = form
                    queue.append(nxt)
        return None

    def accepts(self, word: str) -> bool:
        """True if a derivation of ``word`` was found (see :meth:`derivation`)."""
        return self.derivation(word) is not None

    __contains__ = accepts


class ContextSensitiveGrammar(UnrestrictedGrammar):
    """Type-1 grammar: every rule satisfies ``|α| ≤ |β|`` (except ``S → ε`` when ``S``
    never appears on a right-hand side). Membership is then decidable and exact."""

    def __init__(
        self,
        start: str,
        rules: Iterable[Tuple[Sequence[str], Sequence[str]]],
        nonterminals: Iterable[str],
    ) -> None:
        super().__init__(start, rules, nonterminals)
        start_on_rhs = any(start in r.rhs for r in self.rules)
        for r in self.rules:
            allowed_epsilon = r.lhs == (start,) and r.rhs == () and not start_on_rhs
            if len(r.rhs) < len(r.lhs) and not allowed_epsilon:
                raise ValueError(f"rule {r} is not context-sensitive: |lhs| > |rhs|")
