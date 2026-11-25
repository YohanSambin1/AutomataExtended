"""``ExtendedDFA``: automata-lib's DFA plus all the extension algorithms."""

from __future__ import annotations

from automata.fa.dfa import DFA

from automata_extensions.fa.base import ExtendedFA
from automata_extensions.fa.mixins.deterministe import DeterministeMixin


class ExtendedDFA(DeterministeMixin, ExtendedFA, DFA):
    """Deterministic finite automaton with the extension algorithms.

    ``DeterministeMixin`` comes first, so DFA-specific versions (product-based
    ``union``, ``complete``, ``minimize``…) win over the generic ones.
    """

    __slots__ = ()
