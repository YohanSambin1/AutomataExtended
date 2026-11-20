"""Helpers to name and order automaton states deterministically."""

from __future__ import annotations

import re
from typing import Any, List

_DIGITS = re.compile(r"(\d+)")


def state_name(state: Any) -> str:
    """Return a readable, deterministic string for any hashable state.

    Sets are printed sorted (``{a,b}``), tuples as ``(p,q)``, the empty string
    as ``ε`` and the empty set as ``∅``.

    Complexity
    ----------
    O(size of the state).
    """
    if isinstance(state, str):
        return state if state else "ε"
    if isinstance(state, (frozenset, set)):
        if not state:
            return "∅"
        inner = ",".join(state_name(s) for s in sorted(state, key=natural_key))
        return "{" + inner + "}"
    if isinstance(state, tuple):
        return "(" + ",".join(state_name(s) for s in state) + ")"
    return str(state)


def natural_key(state: Any) -> List[Any]:
    """Sort key giving a total, human-friendly order (``q2`` < ``q10``).

    Complexity
    ----------
    O(size of the state name).
    """
    parts = _DIGITS.split(state_name(state))
    return [int(p) if i % 2 else p for i, p in enumerate(parts)]


def fresh_name(base: str, taken: Any) -> str:
    """Return ``base`` or ``base_1``, ``base_2``… so that it is not in ``taken``.

    Complexity
    ----------
    O(number of collisions).
    """
    name, i = base, 0
    while name in taken:
        i += 1
        name = f"{base}_{i}"
    return name
