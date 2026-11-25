"""Conversions between automata-lib objects and their extended counterparts."""

from __future__ import annotations

from typing import Any

from automata.fa.dfa import DFA
from automata.fa.gnfa import GNFA
from automata.fa.nfa import NFA


def as_nfa(fa: Any) -> Any:
    """Return an ``ExtendedNFA`` accepting the language of any finite automaton.

    Accepts automata-lib or extended DFA/NFA/GNFA; a GNFA is expanded with
    Thompson's construction.
    """
    from automata_extensions.fa.gnfa import ExtendedGNFA
    from automata_extensions.fa.nfa import ExtendedNFA

    if isinstance(fa, ExtendedNFA):
        return fa
    if isinstance(fa, ExtendedGNFA):
        return fa._as_nfa()
    if isinstance(fa, DFA):
        return ExtendedNFA.from_dfa(fa)
    if isinstance(fa, NFA):
        return ExtendedNFA(**fa.input_parameters)
    if isinstance(fa, GNFA):
        return ExtendedGNFA(**fa.input_parameters)._as_nfa()
    raise TypeError(f"not a finite automaton: {type(fa).__name__}")


def as_dfa(fa: Any) -> Any:
    """Return an ``ExtendedDFA`` accepting the language of any finite automaton."""
    from automata_extensions.fa.dfa import ExtendedDFA

    if isinstance(fa, ExtendedDFA):
        return fa
    if isinstance(fa, DFA):
        return ExtendedDFA(**fa.input_parameters)
    return as_nfa(fa).determinize()
