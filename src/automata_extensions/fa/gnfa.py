"""``ExtendedGNFA``: generalised NFA (regex-labelled edges) with the extensions."""

from __future__ import annotations

from typing import Any, Dict, Iterator, Tuple

from automata.fa.gnfa import GNFA

from automata_extensions.fa.base import ExtendedFA
from automata_extensions.regex.ast import EPSILON, Regex, build_thompson_fragment
from automata_extensions.regex.parser import parse_regex


class ExtendedGNFA(ExtendedFA, GNFA):
    """Generalised NFA whose edges carry regular expressions.

    A GNFA has a single ``final_state``; ``final_states`` (a one-element set) is
    also available so the generic algorithms apply unchanged. Language-level
    algorithms work on :meth:`to_nfa`, the Thompson expansion of every edge.
    """

    __slots__ = ()

    def _regex_edges(self) -> Iterator[Tuple[Any, Any, Regex]]:
        for p, q, label in self.iter_transitions():
            yield p, q, (EPSILON if label == "" else parse_regex(label, self.input_symbols))

    def _as_nfa(self) -> Any:
        from automata_extensions.fa.nfa import ExtendedNFA

        def compute() -> Any:
            states = set(self.states)
            table: Dict[Any, Dict[str, set]] = {q: {} for q in states}

            def new_state() -> Any:
                n = ("t", len(states))
                states.add(n)
                table[n] = {}
                return n

            def add_edge(p: Any, a: str, q: Any) -> None:
                table[p].setdefault(a, set()).add(q)

            for p, q, regex in self._regex_edges():
                start, accept = build_thompson_fragment(regex, new_state, add_edge)
                add_edge(p, "", start)
                add_edge(accept, "", q)
            return ExtendedNFA(
                states=states,
                input_symbols=self.input_symbols,
                transitions=table,
                initial_state=self.initial_state,
                final_states={self.final_state},
            )

        return self._memo("as_nfa", compute)

    def _plain(self) -> Any:
        return self._as_nfa()

    def accepts_input(self, input_str: str) -> bool:
        """Acceptance through the Thompson expansion (a GNFA cannot read input itself)."""
        return self._as_nfa().accepts_input(input_str)

    def determinize(self, *, rename: bool = False) -> Any:
        """Subset construction on the Thompson expansion."""
        return self._as_nfa().determinize(rename=rename)

    def to_dfa(self) -> Any:
        """Alias of :meth:`determinize`."""
        return self.determinize()

    def is_deterministic(self) -> bool:
        """A GNFA is never deterministic."""
        return False

    @classmethod
    def from_fa(cls, fa: Any) -> Any:
        """GNFA equivalent to a DFA or NFA (adds a fresh initial and final state)."""
        from automata.fa.dfa import DFA

        return cls.from_dfa(fa) if isinstance(fa, DFA) else cls.from_nfa(fa)
