"""Parser for regular expressions (the subset used by Thompson's construction).

Grammar::

    union  := concat ('|' concat)*
    concat := postfix+
    postfix:= atom ('*' | '+' | '?')*
    atom   := symbol | '(' union ')' | '()' | '.'

``()`` is the empty word. ``&``, ``^``, ``{}``, ``[]``, ``\\`` and blanks belong to
automata-lib's richer syntax and raise :class:`UnsupportedRegexError`.
"""

from __future__ import annotations

from typing import Iterable, List, Optional

from automata_extensions.regex.ast import (
    EPSILON,
    Concat,
    Literal,
    Regex,
    Star,
    Union,
)

_SPECIAL = set("*|()?+.")
_UNSUPPORTED = set("&^{}[]\\ \t")


class RegexSyntaxError(ValueError):
    """The text is not a well-formed regular expression."""


class UnsupportedRegexError(RegexSyntaxError):
    """The text uses a feature outside the Thompson subset."""


def parse_regex(text: str, input_symbols: Optional[Iterable[str]] = None) -> Regex:
    """Parse ``text`` into a :class:`Regex` (raw tree, no normalisation).

    Parameters
    ----------
    text:
        The expression. ``""`` is rejected; write ``()`` for the empty word.
    input_symbols:
        Alphabet used to expand ``.``; without it ``.`` is unsupported.

    Complexity
    ----------
    O(|text|).
    """
    alphabet = sorted(input_symbols) if input_symbols is not None else None
    pos = 0

    def peek() -> Optional[str]:
        return text[pos] if pos < len(text) else None

    def take() -> str:
        nonlocal pos
        pos += 1
        return text[pos - 1]

    def parse_union() -> Regex:
        node = parse_concat()
        while peek() == "|":
            take()
            node = Union(node, parse_concat())
        return node

    def parse_concat() -> Regex:
        parts: List[Regex] = []
        while peek() is not None and peek() not in "|)":
            parts.append(parse_postfix())
        if not parts:
            raise RegexSyntaxError(f"empty alternative at position {pos} in {text!r}")
        node = parts[0]
        for part in parts[1:]:
            node = Concat(node, part)
        return node

    def parse_postfix() -> Regex:
        node = parse_atom()
        while peek() in ("*", "+", "?"):
            op = take()
            if op == "*":
                node = Star(node)
            elif op == "+":
                node = Concat(node, Star(node))
            else:
                node = Union(EPSILON, node)
        return node

    def parse_atom() -> Regex:
        char = peek()
        if char is None:
            raise RegexSyntaxError(f"unexpected end of expression {text!r}")
        if char in _UNSUPPORTED:
            raise UnsupportedRegexError(f"unsupported character {char!r} in {text!r}")
        if char == "(":
            take()
            if peek() == ")":
                take()
                return EPSILON
            node = parse_union()
            if peek() != ")":
                raise RegexSyntaxError(f"missing ')' in {text!r}")
            take()
            return node
        if char == ".":
            take()
            if not alphabet:
                raise UnsupportedRegexError("'.' needs an explicit alphabet")
            node = Literal(alphabet[0])
            for a in alphabet[1:]:
                node = Union(node, Literal(a))
            return node
        if char in _SPECIAL:
            raise RegexSyntaxError(f"unexpected {char!r} at position {pos} in {text!r}")
        return Literal(take())

    if text == "":
        raise RegexSyntaxError("empty expression (write '()' for the empty word)")
    result = parse_union()
    if pos != len(text):
        raise RegexSyntaxError(f"unexpected {text[pos]!r} at position {pos} in {text!r}")
    return result
