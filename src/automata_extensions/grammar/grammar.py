"""Context-free grammars: productions, derivations, simplification (objectives 55–56).

Productions are stored in the most precise form: :class:`Empty`,
:class:`TerminalOnly`, :class:`TerminalAndNonterminal` (right-linear shapes) or a
general :class:`Sequence`. A grammar is *right-linear* (regular) when no
production is a :class:`Sequence`.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass
from typing import (
    Any,
    Dict,
    FrozenSet,
    Iterable,
    List,
    Mapping,
    Optional,
    Set,
    Tuple,
    Union,
)
from typing import Sequence as Seq

from automata_extensions.utils.naming import natural_key


@dataclass(frozen=True)
class Terminal:
    """A terminal symbol (one character)."""

    symbol: str


@dataclass(frozen=True)
class Nonterminal:
    """A nonterminal symbol."""

    name: str


Symbol = Union[Terminal, Nonterminal]


@dataclass(frozen=True)
class Empty:
    """Production ``A → ε``."""


@dataclass(frozen=True)
class TerminalOnly:
    """Production ``A → w`` with ``w`` a non-empty string of terminals."""

    terminal: str


@dataclass(frozen=True)
class TerminalAndNonterminal:
    """Production ``A → w B`` (right-linear): terminals then one nonterminal."""

    terminal: str
    nonterminal: str


@dataclass(frozen=True)
class Sequence:
    """General production: any sequence of terminals and nonterminals."""

    symbols: Tuple[Symbol, ...]


Production = Union[Empty, TerminalOnly, TerminalAndNonterminal, Sequence]


def symbols_of(production: Production) -> List[Symbol]:
    """View any production as a list of :class:`Terminal` / :class:`Nonterminal`.

    Complexity
    ----------
    O(size of the production).
    """
    if isinstance(production, Empty):
        return []
    if isinstance(production, TerminalOnly):
        return [Terminal(c) for c in production.terminal]
    if isinstance(production, TerminalAndNonterminal):
        return [Terminal(c) for c in production.terminal] + [Nonterminal(production.nonterminal)]
    return list(production.symbols)


def production_from_symbols(symbols: Seq[Symbol]) -> Production:
    """Most precise production for a list of symbols (inverse of :func:`symbols_of`).

    Complexity
    ----------
    O(len(symbols)).
    """
    symbols = list(symbols)
    if not symbols:
        return Empty()
    if all(isinstance(s, Terminal) for s in symbols):
        return TerminalOnly("".join(s.symbol for s in symbols))  # type: ignore[union-attr]
    *head, last = symbols
    if isinstance(last, Nonterminal) and head and all(isinstance(s, Terminal) for s in head):
        return TerminalAndNonterminal("".join(s.symbol for s in head), last.name)  # type: ignore[union-attr]
    return Sequence(tuple(symbols))


def _symbol_text(s: Symbol) -> str:
    return s.symbol if isinstance(s, Terminal) else s.name


def production_text(production: Production) -> str:
    """Spaced notation of a production (``ε`` for the empty one)."""
    if isinstance(production, Empty):
        return "ε"
    if isinstance(production, TerminalOnly):
        return production.terminal
    if isinstance(production, TerminalAndNonterminal):
        return f"{production.terminal} {production.nonterminal}"
    return " ".join(_symbol_text(s) for s in production.symbols)


@dataclass(frozen=True)
class DerivationStep:
    """One sentential form of a right-linear derivation, chained to the next.

    ``prefix`` is the word already produced and ``nonterminal`` the symbol still
    to expand (None on the last step).
    """

    prefix: str
    nonterminal: Optional[str]
    child: Optional["DerivationStep"] = None

    def word(self) -> str:
        """The word obtained at the end of the derivation."""
        step = self
        while step.child is not None:
            step = step.child
        return step.prefix

    def sequence(self) -> str:
        """Classical presentation ``S => aA => aaA => aa``."""
        forms = []
        step: Optional[DerivationStep] = self
        while step is not None:
            forms.append(step.prefix + (step.nonterminal or ""))
            step = step.child
        return " => ".join(forms)


class Grammar:
    """A context-free grammar ``(N, Σ, P, S)``; immutable by convention.

    Parameters
    ----------
    start:
        The axiom.
    productions:
        ``{nonterminal: [production, …]}``.
    terminals, nonterminals:
        Optional; deduced from the productions when omitted.
    """

    def __init__(
        self,
        start: str,
        productions: Mapping[str, Iterable[Production]],
        terminals: Optional[Iterable[str]] = None,
        nonterminals: Optional[Iterable[str]] = None,
    ) -> None:
        self.start: str = start
        self.productions: Dict[str, List[Production]] = {
            a: list(dict.fromkeys(ps)) for a, ps in productions.items()
        }
        self.productions.setdefault(start, [])
        mentioned_t: Set[str] = set()
        mentioned_n: Set[str] = set(self.productions)
        for ps in self.productions.values():
            for p in ps:
                for s in symbols_of(p):
                    if isinstance(s, Terminal):
                        mentioned_t.add(s.symbol)
                    else:
                        mentioned_n.add(s.name)
        self.terminals: FrozenSet[str] = (
            frozenset(terminals) if terminals is not None else frozenset(mentioned_t)
        )
        self.nonterminals: FrozenSet[str] = (
            frozenset(nonterminals) | mentioned_n
            if nonterminals is not None
            else frozenset(mentioned_n)
        )

    # ----------------------------------------------------------------- display
    def __str__(self) -> str:
        names = [self.start] + [a for a in self.productions if a != self.start]
        lines = []
        for a in names:
            ps = self.productions.get(a, [])
            if ps:
                lines.append(f"{a} -> " + " | ".join(production_text(p) for p in ps))
        return "\n".join(lines)

    def __repr__(self) -> str:
        return f"{type(self).__name__}(start={self.start!r}, productions={self.productions!r})"

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, Grammar)
            and self.start == other.start
            and {a: set(ps) for a, ps in self.productions.items()}
            == {a: set(ps) for a, ps in other.productions.items()}
        )

    __hash__ = None  # type: ignore[assignment]

    # ------------------------------------------------------------------ shape
    def is_right_linear(self) -> bool:
        """True if no production is a general :class:`Sequence` (the grammar reads as an automaton).

        Complexity
        ----------
        O(|P|).
        """
        return not any(isinstance(p, Sequence) for ps in self.productions.values() for p in ps)

    def to_regex(self) -> Optional[str]:
        """Shortcut for :func:`~automata_extensions.grammar.regular.grammar_to_regex`."""
        from automata_extensions.grammar.regular import grammar_to_regex

        return grammar_to_regex(self)

    def to_nfa(self) -> Any:
        """NFA of the grammar (see ``ExtendedNFA.from_grammar``)."""
        from automata_extensions.fa.nfa import ExtendedNFA

        return ExtendedNFA.from_grammar(self)

    def to_pda(self) -> Any:
        """NPDA accepting the language by empty-stack simulation of leftmost derivations.

        Complexity
        ----------
        O(|P|).
        """
        from automata_extensions.grammar.pda import grammar_to_pda

        return grammar_to_pda(self)

    # ------------------------------------------------------------- derivations
    def derive(
        self, form: Optional[Seq[Symbol]] = None, *, leftmost: bool = False
    ) -> List[Tuple[Symbol, ...]]:
        """All sentential forms obtained from ``form`` by one derivation step.

        Parameters
        ----------
        form:
            A sequence of symbols (default: the axiom alone).
        leftmost:
            Only rewrite the leftmost nonterminal.

        Complexity
        ----------
        O(|form|·|P|).
        """
        form = tuple(form) if form is not None else (Nonterminal(self.start),)
        results: List[Tuple[Symbol, ...]] = []
        for i, s in enumerate(form):
            if isinstance(s, Nonterminal):
                for p in self.productions.get(s.name, []):
                    results.append(form[:i] + tuple(symbols_of(p)) + form[i + 1 :])
                if leftmost:
                    break
        return results

    def words(self, max_length: int) -> FrozenSet[str]:
        """All words of the language of length ≤ ``max_length``.

        Fixed-point computation of ``L_n(A) = {w ∈ L(A) : |w| ≤ n}`` for every
        nonterminal until nothing new appears.

        Complexity
        ----------
        Exponential in ``max_length`` in general (it lists the words).
        """
        lang: Dict[str, Set[str]] = {a: set() for a in self.nonterminals}
        changed = True
        while changed:
            changed = False
            for a, ps in self.productions.items():
                for p in ps:
                    partial: Set[str] = {""}
                    for s in symbols_of(p):
                        if isinstance(s, Terminal):
                            partial = {w + s.symbol for w in partial if len(w) < max_length}
                        else:
                            partial = {
                                w + v
                                for w in partial
                                for v in lang.get(s.name, ())
                                if len(w) + len(v) <= max_length
                            }
                        if not partial:
                            break
                    new = partial - lang[a]
                    if new:
                        lang[a] |= new
                        changed = True
        return frozenset(lang[self.start])

    def parse(self, word: str) -> Optional[Any]:
        """A :class:`~automata_extensions.grammar.trees.ParseTree` of ``word`` or None (obj. 56).

        Complexity
        ----------
        O(|w|³·|P|·|w|) with the span fixed-point algorithm (see ``trees.parse_word``).
        """
        from automata_extensions.grammar.trees import parse_word

        return parse_word(self, word)

    def accepts(self, word: str) -> bool:
        """True if the grammar generates ``word``."""
        return self.parse(word) is not None

    __contains__ = accepts

    def leftmost_derivation(self, word: str) -> Optional[List[Tuple[Symbol, ...]]]:
        """Sentential forms of a leftmost derivation of ``word`` (None if not generated).

        Complexity
        ----------
        See :meth:`parse` (the derivation is read off the parse tree).
        """
        tree = self.parse(word)
        return None if tree is None else tree.leftmost_derivation()

    def rightmost_derivation(self, word: str) -> Optional[List[Tuple[Symbol, ...]]]:
        """Sentential forms of a rightmost derivation of ``word`` (None if not generated).

        Complexity
        ----------
        See :meth:`parse` (the derivation is read off the parse tree).
        """
        tree = self.parse(word)
        return None if tree is None else tree.rightmost_derivation()

    # ----------------------------------------------------------- simplification
    def nullable_nonterminals(self) -> FrozenSet[str]:
        """Nonterminals that derive ε (fixed point).

        Complexity
        ----------
        O(|P|·|N|).
        """
        nullable: Set[str] = set()
        changed = True
        while changed:
            changed = False
            for a, ps in self.productions.items():
                if a in nullable:
                    continue
                if any(
                    all(isinstance(s, Nonterminal) and s.name in nullable for s in symbols_of(p))
                    for p in ps
                ):
                    nullable.add(a)
                    changed = True
        return frozenset(nullable)

    def simplify(
        self,
        *,
        eliminate_epsilon: bool = False,
        eliminate_unit: bool = False,
        merge_equivalent: bool = False,
    ) -> "Grammar":
        """Equivalent, simpler grammar (the original is not modified).

        Always removes unproductive and unreachable nonterminals and duplicate
        productions. Options, applied in this order: ε-elimination (the axiom
        keeps its ε if ε is in the language), unit-production elimination, useless
        symbols removal, merging of equivalent nonterminals (partition
        refinement). Alternatives are listed in canonical order, ε last, so the
        operation is idempotent. The alphabet is never reduced.

        Complexity
        ----------
        O(|P|·|N|) per pass; ε-elimination can multiply productions by 2^k.
        """
        rules: Dict[str, Set[Tuple[Symbol, ...]]] = {
            a: {tuple(symbols_of(p)) for p in ps} for a, ps in self.productions.items()
        }
        order = list(self.productions)
        if eliminate_epsilon:
            rules = _eliminate_epsilon(rules, self.nullable_nonterminals(), self.start)
        if eliminate_unit:
            rules = _eliminate_unit(
                rules, self.start, keep_epsilon_everywhere=not eliminate_epsilon
            )
        rules = _remove_useless(rules, self.start)
        if merge_equivalent:
            rules, order = _merge_equivalent(rules, self.start, order)
        return self._from_rules(rules, order)

    def _from_rules(self, rules: Dict[str, Set[Tuple[Symbol, ...]]], order: List[str]) -> "Grammar":
        def key(symbols: Tuple[Symbol, ...]) -> Tuple[bool, List[Any]]:
            return (len(symbols) == 0, natural_key(" ".join(_symbol_text(s) for s in symbols)))

        productions: Dict[str, List[Production]] = {}
        for a in [self.start] + [x for x in order if x != self.start]:
            if a in rules:
                productions[a] = [
                    production_from_symbols(list(s)) for s in sorted(rules[a], key=key)
                ]
        productions.setdefault(self.start, [])
        return Grammar(self.start, productions, terminals=self.terminals)


# --------------------------------------------------------------------------
# simplification helpers
# --------------------------------------------------------------------------
Rules = Dict[str, Set[Tuple[Symbol, ...]]]


def _eliminate_epsilon(rules: Rules, nullable: FrozenSet[str], start: str) -> Rules:
    result: Rules = {}
    for a, rhss in rules.items():
        new: Set[Tuple[Symbol, ...]] = set()
        for rhs in rhss:
            slots = [
                i for i, s in enumerate(rhs) if isinstance(s, Nonterminal) and s.name in nullable
            ]
            for k in range(len(slots) + 1):
                for omitted in itertools.combinations(slots, k):
                    variant = tuple(s for i, s in enumerate(rhs) if i not in omitted)
                    if variant:
                        new.add(variant)
        if a == start and start in nullable:
            new.add(())
        result[a] = new
    return result


def _eliminate_unit(rules: Rules, start: str, keep_epsilon_everywhere: bool) -> Rules:
    def is_unit(rhs: Tuple[Symbol, ...]) -> bool:
        return len(rhs) == 1 and isinstance(rhs[0], Nonterminal)

    result: Rules = {}
    for a in rules:
        reach, stack = {a}, [a]
        while stack:
            x = stack.pop()
            for rhs in rules.get(x, ()):
                if is_unit(rhs) and rhs[0].name not in reach:  # type: ignore[union-attr]
                    reach.add(rhs[0].name)  # type: ignore[union-attr]
                    stack.append(rhs[0].name)  # type: ignore[union-attr]
        new: Set[Tuple[Symbol, ...]] = set()
        for b in reach:
            for rhs in rules.get(b, ()):
                if is_unit(rhs):
                    continue
                if rhs == () and not (keep_epsilon_everywhere or a == start):
                    continue
                new.add(rhs)
        result[a] = new
    return result


def _remove_useless(rules: Rules, start: str) -> Rules:
    productive: Set[str] = set()
    changed = True
    while changed:
        changed = False
        for a, rhss in rules.items():
            if a not in productive and any(
                all(isinstance(s, Terminal) or s.name in productive for s in rhs) for rhs in rhss
            ):
                productive.add(a)
                changed = True
    kept = {
        a: {
            rhs for rhs in rhss if all(isinstance(s, Terminal) or s.name in productive for s in rhs)
        }
        for a, rhss in rules.items()
        if a in productive
    }
    if start not in kept:
        return {start: set()}
    reachable, stack = {start}, [start]
    while stack:
        a = stack.pop()
        for rhs in kept.get(a, ()):
            for s in rhs:
                if isinstance(s, Nonterminal) and s.name not in reachable:
                    reachable.add(s.name)
                    stack.append(s.name)
    return {a: rhss for a, rhss in kept.items() if a in reachable}


def _merge_equivalent(rules: Rules, start: str, order: List[str]) -> Tuple[Rules, List[str]]:
    names = [a for a in order if a in rules]
    block = {a: 0 for a in names}
    while True:

        def signature(a: str) -> FrozenSet[Tuple[Any, ...]]:
            return frozenset(
                tuple(
                    ("T", s.symbol) if isinstance(s, Terminal) else ("N", block[s.name])
                    for s in rhs
                )
                for rhs in rules[a]
            )

        sigs: Dict[Tuple[int, FrozenSet[Any]], int] = {}
        new_block = {}
        for a in names:
            new_block[a] = sigs.setdefault((block[a], signature(a)), len(sigs))
        if len(set(new_block.values())) == len(set(block.values())):
            block = new_block
            break
        block = new_block
    representative: Dict[int, str] = {}
    for a in [start] + names:
        representative.setdefault(block[a], a)
    rename = {a: representative[block[a]] for a in names}
    merged: Rules = {}
    for a in names:
        if rename[a] != a:
            continue
        merged[a] = {
            tuple(Nonterminal(rename[s.name]) if isinstance(s, Nonterminal) else s for s in rhs)
            for rhs in rules[a]
        }
    return merged, [a for a in names if a in merged]
