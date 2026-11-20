"""Regular expression AST: nullable, Brzozowski derivatives, simplification,
Glushkov sets (firstpos / lastpos / followpos) and direct conversion to a DFA.

Syntax used when printing (compatible with automata-lib): ``|`` union,
juxtaposition for concatenation, ``*`` ``+`` ``?`` and ``()`` for the empty
word. The empty *language* has no syntax and is printed ``∅``.
"""

from __future__ import annotations

import itertools
from collections import defaultdict
from dataclasses import dataclass
from typing import (
    Any,
    Callable,
    Dict,
    FrozenSet,
    Iterable,
    List,
    Optional,
    Set,
    Tuple,
)

from automata_extensions.utils.naming import natural_key


class Regex:
    """Base class of all regular-expression nodes (immutable, hashable)."""

    __slots__ = ()

    # ------------------------------------------------------------ semantics
    def nullable(self) -> bool:
        """Return True if the empty word belongs to the language.

        Complexity
        ----------
        O(|r|).
        """
        if isinstance(self, (EmptySet, Literal)):
            return False
        if isinstance(self, (Epsilon, Star)):
            return True
        if isinstance(self, Concat):
            return self.left.nullable() and self.right.nullable()
        assert isinstance(self, Union)
        return self.left.nullable() or self.right.nullable()

    def derivative(self, symbol: str) -> "Regex":
        """Brzozowski derivative ``a⁻¹ r``: the residual language after ``a``.

        Rules: ``∅' = ε' = ∅``; ``b' = ε if b = a else ∅``;
        ``(r|s)' = r'|s'``; ``(rs)' = r's | ν(r)s'``; ``(r*)' = r' r*``.
        Union is kept in ACI normal form so the set of iterated derivatives is
        finite (Brzozowski's theorem).

        Complexity
        ----------
        O(|r|) up to the normalisation cost.
        """
        if isinstance(self, (EmptySet, Epsilon)):
            return EMPTY
        if isinstance(self, Literal):
            return EPSILON if self.symbol == symbol else EMPTY
        if isinstance(self, Union):
            return union(self.left.derivative(symbol), self.right.derivative(symbol))
        if isinstance(self, Concat):
            result = concat(self.left.derivative(symbol), self.right)
            if self.left.nullable():
                result = union(result, self.right.derivative(symbol))
            return result
        assert isinstance(self, Star)
        return concat(self.inner.derivative(symbol), self)

    def derivative_word(self, word: str) -> "Regex":
        """Derivative by a word: ``(uv)⁻¹ r = v⁻¹(u⁻¹ r)``.

        Complexity
        ----------
        O(|w|·|r|).
        """
        result: Regex = self
        for symbol in word:
            result = result.derivative(symbol)
        return result

    def matches(self, word: str) -> bool:
        """Return True if ``word`` belongs to the language (derivative method).

        Complexity
        ----------
        O(|w|·|r|).
        """
        return self.derivative_word(word).nullable()

    def symbols(self) -> FrozenSet[str]:
        """Set of the literals occurring in the expression."""
        if isinstance(self, Literal):
            return frozenset({self.symbol})
        if isinstance(self, (Concat, Union)):
            return self.left.symbols() | self.right.symbols()
        if isinstance(self, Star):
            return self.inner.symbols()
        return frozenset()

    def size(self) -> int:
        """Number of nodes of the syntax tree."""
        if isinstance(self, (Concat, Union)):
            return 1 + self.left.size() + self.right.size()
        if isinstance(self, Star):
            return 1 + self.inner.size()
        return 1

    def reverse(self) -> "Regex":
        """Expression of the mirror language ``{w̃ : w ∈ L}``.

        Complexity
        ----------
        O(|r|).
        """
        if isinstance(self, Concat):
            return Concat(self.right.reverse(), self.left.reverse())
        if isinstance(self, Union):
            return Union(self.left.reverse(), self.right.reverse())
        if isinstance(self, Star):
            return Star(self.inner.reverse())
        return self

    # --------------------------------------------------------- simplification
    def simplify(self) -> "Regex":
        """Return an equivalent, usually much shorter, expression.

        Applies ACI normalisation of unions, ``∅``/``ε`` identities,
        ``(r*)* = r*``, ``(ε|r)* = r*``, ``(r*|s)* = (r|s)*``, ``r*r* = r*``,
        absorption ``r | r* = r*`` and factoring of common prefixes/suffixes,
        until a fixed point is reached.

        Complexity
        ----------
        Polynomial in |r| for a bounded number of passes.
        """
        current: Regex = self
        for _ in range(12):
            nxt = _simplify_once(current)
            if nxt == current:
                return nxt
            current = nxt
        return current

    # ----------------------------------------------------------------- output
    def to_string(self) -> str:
        """Textual form accepted by ``NFA.from_regex`` (``∅`` excepted)."""
        return _fmt(self, 0)

    def __str__(self) -> str:
        return self.to_string()

    # ---------------------------------------------------------- Glushkov data
    def positions(self) -> Tuple[str, ...]:
        """Symbols of the literal occurrences, numbered 1..n left to right."""
        data = _glushkov(self)
        return tuple(data.symbols[p] for p in sorted(data.symbols))

    def firstpos(self) -> FrozenSet[int]:
        """Positions that can start a word (Aho–Sethi–Ullman).

        Complexity
        ----------
        O(|r|).
        """
        return _glushkov(self).first

    def lastpos(self) -> FrozenSet[int]:
        """Positions that can end a word."""
        return _glushkov(self).last

    def followpos(self) -> Dict[int, FrozenSet[int]]:
        """For each position, the positions that can follow it.

        Complexity
        ----------
        O(|r|·n), n = number of positions.
        """
        data = _glushkov(self)
        return {p: frozenset(data.follow.get(p, ())) for p in data.symbols}

    def to_dfa_params(self, input_symbols: Optional[Iterable[str]] = None) -> Dict[str, Any]:
        """Parameters of the complete DFA built directly with followpos.

        The expression is conceptually extended with an end marker ``#``; DFA
        states are sets of positions and a state is final iff it contains ``#``.
        The empty set is kept as an explicit sink so the DFA is complete.

        Complexity
        ----------
        O(2^n · |Σ| · n) worst case, n = number of positions.
        """
        data = _glushkov(self)
        alphabet = frozenset(input_symbols) if input_symbols is not None else self.symbols()
        end = len(data.symbols) + 1
        follow = {p: set(data.follow.get(p, ())) for p in data.symbols}
        for p in data.last:
            follow[p].add(end)
        start = set(data.first) | ({end} if data.nullable else set())
        initial = frozenset(start)
        states: Set[FrozenSet[int]] = {initial}
        transitions: Dict[Any, Dict[str, Any]] = {}
        queue = [initial]
        while queue:
            current = queue.pop(0)
            row: Dict[str, Any] = {}
            for a in sorted(alphabet):
                target = frozenset(
                    q for p in current if p != end and data.symbols[p] == a for q in follow[p]
                )
                row[a] = target
                if target not in states:
                    states.add(target)
                    queue.append(target)
            transitions[current] = row
        return dict(
            states=states,
            input_symbols=alphabet,
            transitions=transitions,
            initial_state=initial,
            final_states={s for s in states if end in s},
        )

    def to_dfa(self, input_symbols: Optional[Iterable[str]] = None) -> Any:
        """Direct conversion regex → DFA (followpos method) as ``ExtendedDFA``.

        Complexity
        ----------
        See :meth:`to_dfa_params`.
        """
        from automata_extensions.fa.dfa import ExtendedDFA

        return ExtendedDFA(**self.to_dfa_params(input_symbols))

    def to_brzozowski_dfa_params(
        self, input_symbols: Optional[Iterable[str]] = None
    ) -> Dict[str, Any]:
        """DFA whose states are the (ACI-normalised) derivatives of ``r``.

        Complexity
        ----------
        Finite by Brzozowski's theorem; exponential in |r| in the worst case.
        """
        alphabet = frozenset(input_symbols) if input_symbols is not None else self.symbols()
        start = normalize(self)
        names: Dict[Regex, str] = {}
        order: List[Regex] = [start]
        names[start] = start.to_string()
        transitions: Dict[str, Dict[str, str]] = {}
        index = 0
        while index < len(order):
            current = order[index]
            index += 1
            row: Dict[str, str] = {}
            for a in sorted(alphabet):
                d = current.derivative(a)
                if d not in names:
                    names[d] = d.to_string()
                    order.append(d)
                row[a] = names[d]
            transitions[names[current]] = row
        return dict(
            states=set(names.values()),
            input_symbols=alphabet,
            transitions=transitions,
            initial_state=names[start],
            final_states={names[r] for r in order if r.nullable()},
        )

    def to_brzozowski_dfa(self, input_symbols: Optional[Iterable[str]] = None) -> Any:
        """Brzozowski's derivative automaton as an ``ExtendedDFA``.

        Complexity
        ----------
        See :meth:`to_brzozowski_dfa_params`.
        """
        from automata_extensions.fa.dfa import ExtendedDFA

        return ExtendedDFA(**self.to_brzozowski_dfa_params(input_symbols))

    def to_nfa(self, input_symbols: Optional[Iterable[str]] = None) -> Any:
        """Thompson's construction as an ``ExtendedNFA``."""
        from automata_extensions.fa.nfa import ExtendedNFA

        return ExtendedNFA(**thompson_params(self, input_symbols))


@dataclass(frozen=True)
class EmptySet(Regex):
    """The empty language ``∅``."""


@dataclass(frozen=True)
class Epsilon(Regex):
    """The language ``{ε}`` containing only the empty word."""


@dataclass(frozen=True)
class Literal(Regex):
    """A single alphabet symbol."""

    symbol: str


@dataclass(frozen=True)
class Concat(Regex):
    """Concatenation ``left · right``."""

    left: Regex
    right: Regex


@dataclass(frozen=True)
class Union(Regex):
    """Union ``left | right``."""

    left: Regex
    right: Regex


@dataclass(frozen=True)
class Star(Regex):
    """Kleene star ``inner*``."""

    inner: Regex


EMPTY = EmptySet()
EPSILON = Epsilon()


# --------------------------------------------------------------------------
# Constructors
# --------------------------------------------------------------------------
def _alternatives(r: Regex) -> List[Regex]:
    if isinstance(r, Union):
        return _alternatives(r.left) + _alternatives(r.right)
    return [r]


def _factors(r: Regex) -> List[Regex]:
    if isinstance(r, Concat):
        return _factors(r.left) + _factors(r.right)
    return [r]


def _sort_key(r: Regex) -> Tuple[bool, List[Any]]:
    return (isinstance(r, Epsilon), natural_key(r.to_string()))


def union(*parts: Regex) -> Regex:
    """Normalising union: flattened, deduplicated, ``∅``-free and sorted (ACI)."""
    alternatives: Set[Regex] = set()
    for part in parts:
        alternatives.update(a for a in _alternatives(part) if not isinstance(a, EmptySet))
    if not alternatives:
        return EMPTY
    ordered = sorted(alternatives, key=_sort_key)
    result = ordered[-1]
    for alt in reversed(ordered[:-1]):
        result = Union(alt, result)
    return result


def concat(*parts: Regex) -> Regex:
    """Normalising concatenation: ``∅`` absorbs, ``ε`` disappears, right-nested."""
    factors: List[Regex] = []
    for part in parts:
        for f in _factors(part):
            if isinstance(f, EmptySet):
                return EMPTY
            if not isinstance(f, Epsilon):
                factors.append(f)
    if not factors:
        return EPSILON
    result = factors[-1]
    for f in reversed(factors[:-1]):
        result = Concat(f, result)
    return result


def star(r: Regex) -> Regex:
    """Normalising star: ``∅* = ε* = ε`` and ``(r*)* = r*``."""
    if isinstance(r, (EmptySet, Epsilon)):
        return EPSILON
    if isinstance(r, Star):
        return r
    return Star(r)


def normalize(r: Regex) -> Regex:
    """Rebuild ``r`` with the normalising constructors (ACI, ``∅``/``ε`` rules)."""
    if isinstance(r, Union):
        return union(normalize(r.left), normalize(r.right))
    if isinstance(r, Concat):
        return concat(normalize(r.left), normalize(r.right))
    if isinstance(r, Star):
        return star(normalize(r.inner))
    return r


def light_union(a: Regex, b: Regex) -> Regex:
    """Union that only removes ``∅`` and identical operands (keeps structure)."""
    if isinstance(a, EmptySet):
        return b
    if isinstance(b, EmptySet) or a == b:
        return a
    return Union(a, b)


def light_concat(a: Regex, b: Regex) -> Regex:
    """Concatenation with ``∅`` absorbing and ``ε`` neutral (keeps structure)."""
    if isinstance(a, EmptySet) or isinstance(b, EmptySet):
        return EMPTY
    if isinstance(a, Epsilon):
        return b
    if isinstance(b, Epsilon):
        return a
    return Concat(a, b)


def light_star(a: Regex) -> Regex:
    """Star with ``∅* = ε* = ε`` and ``(r*)* = r*`` only."""
    return star(a)


# --------------------------------------------------------------------------
# Printing
# --------------------------------------------------------------------------
def _fmt(r: Regex, ctx: int) -> str:
    """ctx: 0 = top / inside a union, 1 = inside a concatenation, 2 = under a postfix."""
    if isinstance(r, EmptySet):
        return "∅"
    if isinstance(r, Epsilon):
        return "()"
    if isinstance(r, Literal):
        return r.symbol
    if isinstance(r, Union):
        alts = _alternatives(r)
        if len(alts) > 1 and any(isinstance(a, Epsilon) for a in alts):
            rest = [a for a in alts if not isinstance(a, Epsilon)]
            core = (
                _fmt(rest[0], 2)
                if len(rest) == 1
                else "(" + "|".join(_fmt(a, 0) for a in rest) + ")"
            )
            text = core + "?"
            return "(" + text + ")" if ctx == 2 else text
        text = "|".join(_fmt(a, 0) for a in alts)
        return "(" + text + ")" if ctx >= 1 else text
    if isinstance(r, Concat):
        factors = _factors(r)
        pieces: List[str] = []
        i = 0
        while i < len(factors):
            f = factors[i]
            if (
                i + 1 < len(factors)
                and isinstance(factors[i + 1], Star)
                and factors[i + 1].inner == f
            ):
                pieces.append(_fmt(f, 2) + "+")
                i += 2
            else:
                pieces.append(_fmt(f, 1))
                i += 1
        text = "".join(pieces)
        return "(" + text + ")" if ctx == 2 else text
    assert isinstance(r, Star)
    inner = r.inner
    if isinstance(inner, Star):
        return "(" + _fmt(inner, 0) + ")*"
    return _fmt(inner, 2) + "*"


# --------------------------------------------------------------------------
# Simplification
# --------------------------------------------------------------------------
def _rebuild_union(alts: List[Regex]) -> Regex:
    return union(*alts)


def _covered_by_star(x: Regex, s: Star) -> bool:
    """Cheap sufficient test for ``L(x) ⊆ L(s)`` where ``s = t*``."""
    t = s.inner
    return isinstance(x, Epsilon) or x == t or x in _alternatives(t) or x == s


def _factor_prefix(alts: List[Regex]) -> List[Regex]:
    groups: Dict[Regex, List[List[Regex]]] = {}
    order: List[Regex] = []
    for a in alts:
        fs = _factors(a)
        head = fs[0]
        if head not in groups:
            groups[head] = []
            order.append(head)
        groups[head].append(fs[1:])
    result: List[Regex] = []
    for head in order:
        rests = groups[head]
        if len(rests) == 1:
            result.append(concat(head, *rests[0]))
        else:
            result.append(concat(head, _simplify_once(union(*[concat(*r) for r in rests]))))
    return result


def _factor_suffix(alts: List[Regex]) -> List[Regex]:
    groups: Dict[Regex, List[List[Regex]]] = {}
    order: List[Regex] = []
    for a in alts:
        fs = _factors(a)
        tail = fs[-1]
        if tail not in groups:
            groups[tail] = []
            order.append(tail)
        groups[tail].append(fs[:-1])
    result: List[Regex] = []
    for tail in order:
        inits = groups[tail]
        if len(inits) == 1:
            result.append(concat(*inits[0], tail))
        else:
            result.append(concat(_simplify_once(union(*[concat(*i) for i in inits])), tail))
    return result


def _simplify_once(r: Regex) -> Regex:
    if isinstance(r, (EmptySet, Epsilon, Literal)):
        return r
    if isinstance(r, Star):
        inner = _simplify_once(r.inner)
        if isinstance(inner, (EmptySet, Epsilon)):
            return EPSILON
        if isinstance(inner, Star):
            return inner
        if isinstance(inner, Union):
            alts: List[Regex] = []
            for a in _alternatives(inner):
                if isinstance(a, Epsilon):
                    continue
                alts.append(a.inner if isinstance(a, Star) else a)
            return star(union(*alts)) if alts else EPSILON
        return Star(inner)
    if isinstance(r, Concat):
        factors = [_simplify_once(f) for f in _factors(r)]
        flat: List[Regex] = []
        for f in factors:
            flat.extend(_factors(f))
        if any(isinstance(f, EmptySet) for f in flat):
            return EMPTY
        flat = [f for f in flat if not isinstance(f, Epsilon)]
        merged: List[Regex] = []
        for f in flat:
            if merged and isinstance(f, Star) and merged[-1] == f:
                continue
            merged.append(f)
        return concat(*merged)
    assert isinstance(r, Union)
    alts = [a for a in _alternatives(r)]
    simplified: List[Regex] = []
    for a in alts:
        simplified.extend(_alternatives(_simplify_once(a)))
    unique = [a for a in dict.fromkeys(simplified) if not isinstance(a, EmptySet)]
    if not unique:
        return EMPTY
    if any(isinstance(a, Epsilon) for a in unique):
        # ε | r r*  =  r*     (the "plus" form absorbs the empty word)
        for i, a in enumerate(unique):
            if isinstance(a, Concat) and isinstance(a.right, Star) and a.right.inner == a.left:
                unique[i] = a.right
                unique = [x for x in unique if not isinstance(x, Epsilon)]
                break
    if any(isinstance(a, Epsilon) for a in unique) and any(
        a.nullable() for a in unique if not isinstance(a, Epsilon)
    ):
        unique = [a for a in unique if not isinstance(a, Epsilon)]
    stars = [a for a in unique if isinstance(a, Star)]
    unique = [
        a
        for a in unique
        if not any(a is not s and a != s and _covered_by_star(a, s) for s in stars)
    ]
    if len(unique) > 1:
        before = sum(a.size() for a in unique)
        for factor in (_factor_prefix, _factor_suffix):
            candidate = factor(unique)
            if sum(a.size() for a in candidate) <= before and len(candidate) < len(unique):
                unique = candidate
                break
    return _rebuild_union(unique)


# --------------------------------------------------------------------------
# Glushkov / Aho-Sethi-Ullman data
# --------------------------------------------------------------------------
@dataclass
class _GlushkovData:
    symbols: Dict[int, str]
    nullable: bool
    first: FrozenSet[int]
    last: FrozenSet[int]
    follow: Dict[int, Set[int]]


def _glushkov(regex: Regex) -> _GlushkovData:
    symbols: Dict[int, str] = {}
    follow: Dict[int, Set[int]] = defaultdict(set)

    def walk(r: Regex) -> Tuple[bool, FrozenSet[int], FrozenSet[int]]:
        if isinstance(r, EmptySet):
            return False, frozenset(), frozenset()
        if isinstance(r, Epsilon):
            return True, frozenset(), frozenset()
        if isinstance(r, Literal):
            pos = len(symbols) + 1
            symbols[pos] = r.symbol
            return False, frozenset({pos}), frozenset({pos})
        if isinstance(r, Union):
            n1, f1, l1 = walk(r.left)
            n2, f2, l2 = walk(r.right)
            return n1 or n2, f1 | f2, l1 | l2
        if isinstance(r, Concat):
            n1, f1, l1 = walk(r.left)
            n2, f2, l2 = walk(r.right)
            for p in l1:
                follow[p] |= f2
            return (
                n1 and n2,
                f1 | (f2 if n1 else frozenset()),
                l2 | (l1 if n2 else frozenset()),
            )
        assert isinstance(r, Star)
        n, f, l = walk(r.inner)
        for p in l:
            follow[p] |= f
        return True, f, l

    nullable, first, last = walk(regex)
    return _GlushkovData(symbols, nullable, first, last, dict(follow))


# --------------------------------------------------------------------------
# Thompson's construction
# --------------------------------------------------------------------------
def build_thompson_fragment(
    regex: Regex,
    new_state: Callable[[], Any],
    add_edge: Callable[[Any, str, Any], None],
) -> Tuple[Any, Any]:
    """Build a Thompson fragment and return its ``(start, accept)`` states.

    ``new_state`` allocates fresh state names, ``add_edge(p, a, q)`` records the
    transition ``p --a--> q`` (``a == ""`` is an ε-transition).
    """

    def build(r: Regex) -> Tuple[Any, Any]:
        if isinstance(r, Concat):
            s1, f1 = build(r.left)
            s2, f2 = build(r.right)
            add_edge(f1, "", s2)
            return s1, f2
        start = new_state()
        if isinstance(r, Union):
            s1, f1 = build(r.left)
            s2, f2 = build(r.right)
            accept = new_state()
            add_edge(start, "", s1)
            add_edge(start, "", s2)
            add_edge(f1, "", accept)
            add_edge(f2, "", accept)
            return start, accept
        if isinstance(r, Star):
            s1, f1 = build(r.inner)
            accept = new_state()
            add_edge(start, "", s1)
            add_edge(start, "", accept)
            add_edge(f1, "", s1)
            add_edge(f1, "", accept)
            return start, accept
        accept = new_state()
        if isinstance(r, Literal):
            add_edge(start, r.symbol, accept)
        elif isinstance(r, Epsilon):
            add_edge(start, "", accept)
        return start, accept

    return build(regex)


def thompson_params(regex: Regex, input_symbols: Optional[Iterable[str]] = None) -> Dict[str, Any]:
    """Parameters of the ε-NFA of Thompson's construction (states are ints)."""
    alphabet = frozenset(input_symbols) if input_symbols is not None else regex.symbols()
    unknown = regex.symbols() - alphabet
    if unknown:
        raise ValueError(f"symbols {sorted(unknown)} are not in the alphabet")
    counter = itertools.count()
    table: Dict[int, Dict[str, Set[int]]] = defaultdict(lambda: defaultdict(set))

    def new_state() -> int:
        n = next(counter)
        table[n]  # make sure the state exists
        return n

    def add_edge(p: int, a: str, q: int) -> None:
        table[p][a].add(q)

    start, accept = build_thompson_fragment(regex, new_state, add_edge)
    return dict(
        states=set(table),
        input_symbols=alphabet,
        transitions={p: {a: set(t) for a, t in row.items()} for p, row in table.items()},
        initial_state=start,
        final_states={accept},
    )
