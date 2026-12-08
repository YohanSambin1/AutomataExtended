"""``ExtendedNFA``: automata-lib's NFA plus all the extension algorithms."""

from __future__ import annotations

from automata.fa.nfa import NFA

from automata_extensions.fa.base import ExtendedFA
from automata_extensions.fa.mixins.grammaire import GrammaireNFAMixin
from automata_extensions.fa.mixins.non_deterministe import NonDeterministeMixin


class ExtendedNFA(GrammaireNFAMixin, NonDeterministeMixin, ExtendedFA, NFA):
    """Nondeterministic finite automaton (ε-transitions allowed) with the extensions."""

    __slots__ = ()
