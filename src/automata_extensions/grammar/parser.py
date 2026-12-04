"""Text notation for grammars.

* One rule per line, alternatives separated by ``|``; no comma or semicolon between
  rules. The left-hand side of the first rule is the axiom. ``ε`` is the empty word.
* Without declaration, a nonterminal is either a whole word (separated by spaces)
  that is the left-hand side of a rule (``q0 -> a q1``) or an uppercase letter
  optionally followed by digits or primes (``S``, ``A1``, ``B'``). Any other
  character is a terminal read one at a time.
* With a first line ``N: S AB A B``, only the listed names are nonterminals; every
  other character is a terminal, and every left-hand side must be declared. The
  longest declared name wins (``AB`` is one symbol); a space forces a split.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Set

from automata_extensions.grammar.grammar import (
    Empty,
    Grammar,
    Nonterminal,
    Production,
    Symbol,
    Terminal,
    production_from_symbols,
)

_UPPER = re.compile(r"[A-Z][0-9']*")


class ParseError(ValueError):
    """The grammar text is malformed."""


def parse(text: str) -> Grammar:
    """Parse the textual notation of a grammar.

    Complexity
    ----------
    O(|text|·|N|).
    """
    raw = text.splitlines()
    numbered = [
        (i + 1, line.strip())
        for i, line in enumerate(raw)
        if line.strip() and not line.strip().startswith("#")
    ]
    declared: Optional[List[str]] = None
    if numbered and numbered[0][1].startswith("N:"):
        declared = numbered[0][1][2:].split()
        numbered = numbered[1:]
    for n, line in numbered:
        if line.startswith("N:"):
            raise ParseError(f"Line {n}: the 'N:' declaration must be the first line")
    if not numbered:
        raise ParseError("empty grammar")
    rules: List[tuple] = []
    for n, line in numbered:
        if line.count("->") > 1:
            raise ParseError(
                f"Line {n}: several rules on one line. Write one rule per line "
                "(rules are not separated by commas or semicolons)."
            )
        if "->" not in line:
            raise ParseError(f"Line {n}: missing '->'")
        lhs, rhs = (part.strip() for part in line.split("->"))
        if not lhs or len(lhs.split()) != 1:
            raise ParseError(
                f"Line {n}: the left-hand side must be a single nonterminal, got {lhs!r}"
            )
        if declared is not None and lhs not in declared:
            raise ParseError(
                f"Line {n}: left-hand side {lhs!r} is not listed in the 'N:' declaration "
                f"(in {declared})"
            )
        rules.append((n, lhs, [a.strip() for a in rhs.split("|")]))
    lhs_names: Set[str] = {lhs for _, lhs, _ in rules}
    nonterminal_names = set(declared) if declared is not None else lhs_names
    longest_first = sorted(nonterminal_names, key=len, reverse=True)

    def read_word(word: str, n: int) -> List[Symbol]:
        if word in nonterminal_names:
            return [Nonterminal(word)]
        out: List[Symbol] = []
        i = 0
        while i < len(word):
            if declared is not None:
                match = next((name for name in longest_first if word.startswith(name, i)), None)
                if match is not None:
                    out.append(Nonterminal(match))
                    i += len(match)
                    continue
            else:
                m = _UPPER.match(word, i)
                if m:
                    out.append(Nonterminal(m.group()))
                    i = m.end()
                    continue
            out.append(Terminal(word[i]))
            i += 1
        if declared is None and len(word) > 1:
            for name in lhs_names:
                if len(name) > 1 and not _UPPER.fullmatch(name) and name in word:
                    raise ParseError(
                        f"Line {n}: {word!r} contains the nonterminal {name!r} glued to other "
                        "characters; separate it with spaces or declare the names with an 'N:' line"
                    )
        return out

    productions: Dict[str, List[Production]] = {}
    for n, lhs, alternatives in rules:
        for alt in alternatives:
            if alt == "":
                raise ParseError(f"Line {n}: empty alternative (write ε for the empty word)")
            if alt == "ε":
                production: Production = Empty()
            else:
                symbols: List[Symbol] = []
                for word in alt.split():
                    symbols.extend(read_word(word, n))
                production = production_from_symbols(symbols)
            productions.setdefault(lhs, []).append(production)
    return Grammar(rules[0][1], productions, nonterminals=declared)
