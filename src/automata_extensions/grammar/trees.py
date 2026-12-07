"""Parse (derivation) trees and word analysis for context-free grammars (objective 56)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple, Union

from automata_extensions.grammar.grammar import (
    Grammar,
    Nonterminal,
    Symbol,
    Terminal,
    symbols_of,
)


@dataclass(frozen=True)
class Leaf:
    """A terminal leaf of a parse tree."""

    symbol: str


@dataclass(frozen=True)
class Node:
    """An internal node: a nonterminal and its children (empty for ``A → ε``)."""

    symbol: str
    children: Tuple[Union["Node", Leaf], ...]


class ParseTree:
    """Derivation tree of a word. ``root`` is a :class:`Node`."""

    def __init__(self, root: Node) -> None:
        self.root = root

    # ------------------------------------------------------------------ yield
    def word(self) -> str:
        """The word at the frontier of the tree (left to right)."""

        def walk(n: Union[Node, Leaf]) -> str:
            return n.symbol if isinstance(n, Leaf) else "".join(walk(c) for c in n.children)

        return walk(self.root)

    # ------------------------------------------------------------ derivations
    def _derivation(self, leftmost: bool) -> List[Tuple[Symbol, ...]]:
        def sym(n: Union[Node, Leaf]) -> Symbol:
            return Terminal(n.symbol) if isinstance(n, Leaf) else Nonterminal(n.symbol)

        form: List[Union[Node, Leaf]] = [self.root]
        forms = [tuple(sym(n) for n in form)]
        while any(isinstance(n, Node) for n in form):
            positions = [i for i, n in enumerate(form) if isinstance(n, Node)]
            i = positions[0] if leftmost else positions[-1]
            node = form[i]
            form = form[:i] + list(node.children) + form[i + 1 :]  # type: ignore[union-attr]
            forms.append(tuple(sym(n) for n in form))
        return forms

    def leftmost_derivation(self) -> List[Tuple[Symbol, ...]]:
        """Sentential forms, always rewriting the leftmost nonterminal."""
        return self._derivation(True)

    def rightmost_derivation(self) -> List[Tuple[Symbol, ...]]:
        """Sentential forms, always rewriting the rightmost nonterminal."""
        return self._derivation(False)

    @staticmethod
    def format_derivation(forms: List[Tuple[Symbol, ...]]) -> str:
        """``S => a S b => a b`` presentation of a derivation."""

        def text(f):
            return " ".join(s.symbol if isinstance(s, Terminal) else s.name for s in f) or "ε"

        return " => ".join(text(f) for f in forms)

    # ---------------------------------------------------------------- drawing
    def draw(self) -> str:
        """ASCII drawing of the tree.

        Complexity
        ----------
        O(size of the tree).
        """
        lines: List[str] = []

        def walk(n: Union[Node, Leaf], prefix: str, last: bool, top: bool) -> None:
            label = n.symbol
            lines.append(label if top else prefix + ("└── " if last else "├── ") + label)
            if isinstance(n, Node):
                children: List[Union[Node, Leaf]] = list(n.children) or [Leaf("ε")]
                child_prefix = "" if top else prefix + ("    " if last else "│   ")
                for i, c in enumerate(children):
                    walk(c, child_prefix, i == len(children) - 1, False)

        walk(self.root, "", True, True)
        return "\n".join(lines)

    def to_dot(self) -> str:
        """Graphviz DOT source of the tree (pure text, no Graphviz needed).

        Complexity
        ----------
        O(size of the tree).
        """
        lines = ["digraph {", "\tnode [shape=plaintext]"]
        counter = [0]

        def walk(n: Union[Node, Leaf]) -> str:
            ident = f"n{counter[0]}"
            counter[0] += 1
            shape = "ellipse" if isinstance(n, Node) else "box"
            lines.append(f'\t{ident} [label="{n.symbol}" shape={shape}]')
            if isinstance(n, Node):
                children = list(n.children) or [Leaf("ε")]
                for c in children:
                    lines.append(f"\t{ident} -> {walk(c)}")
            return ident

        walk(self.root)
        lines.append("}")
        return "\n".join(lines)

    def to_svg(self) -> str:
        """SVG rendering (requires the Graphviz ``dot`` binary).

        Complexity
        ----------
        O(size of the tree) plus the Graphviz layout.
        """
        import graphviz

        return graphviz.Source(self.to_dot()).pipe(format="svg").decode("utf-8")

    def __repr__(self) -> str:
        return f"ParseTree(word={self.word()!r})"


def parse_word(grammar: Grammar, word: str) -> Optional[ParseTree]:
    """Find a parse tree of ``word`` or return None.

    Fixed-point recognition over spans: a fact ``(A, i, j)`` ("A derives
    ``word[i:j]``") is recorded together with the production and split points that
    proved it, using only facts already recorded — so back-pointers are acyclic and
    ε-productions, unit productions and left recursion need no special care.

    Complexity
    ----------
    O(|w|² · |P| · |w| · passes); at most O(|w|²·|N|) passes (small in practice).
    """
    n = len(word)
    proof: Dict[Tuple[str, int, int], Tuple[Any, List[Tuple[int, int]]]] = {}

    def matches(symbols: List[Symbol], i: int) -> List[Tuple[int, List[Tuple[int, int]]]]:
        """All ways to match ``symbols`` starting at i: (end, spans per symbol)."""
        states: List[Tuple[int, List[Tuple[int, int]]]] = [(i, [])]
        for s in symbols:
            nxt = []
            for pos, spans in states:
                if isinstance(s, Terminal):
                    if pos < n and word[pos] == s.symbol:
                        nxt.append((pos + 1, spans + [(pos, pos + 1)]))
                else:
                    for end in range(pos, n + 1):
                        if (s.name, pos, end) in proof:
                            nxt.append((end, spans + [(pos, end)]))
            states = nxt
            if not states:
                break
        return states

    changed = True
    while changed:
        changed = False
        for a, productions in grammar.productions.items():
            for p in productions:
                symbols = symbols_of(p)
                for i in range(n + 1):
                    for end, spans in matches(symbols, i):
                        if (a, i, end) not in proof:
                            proof[(a, i, end)] = (symbols, spans)
                            changed = True
    if (grammar.start, 0, n) not in proof:
        return None

    def build(a: str, i: int, j: int) -> Node:
        symbols, spans = proof[(a, i, j)]
        children: List[Union[Node, Leaf]] = []
        for s, (x, y) in zip(symbols, spans):
            children.append(Leaf(s.symbol) if isinstance(s, Terminal) else build(s.name, x, y))
        return Node(a, tuple(children))

    return ParseTree(build(grammar.start, 0, n))
