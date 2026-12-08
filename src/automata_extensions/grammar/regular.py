"""Context-free grammar → regular expression (objectives 55, 57, 58).

Deciding whether a context-free language is regular is undecidable, so this module
applies a *correct* method to a precise class ("strongly regular" grammars) and
refuses the rest with :class:`NotStronglyRegularError`:

1. Clean the grammar (useless nonterminals removed).
2. Split the dependency graph "X uses Y" into strongly connected components and
   process them dependencies first. A non-recursive component is the union of its
   right-hand sides with solved nonterminals substituted. A recursive one is
   solved with Arden's lemma (and Gauss–Jordan elimination for several unknowns).
3. *Strongly regular*: in a recursive component each production mentions at most
   one nonterminal of the component, at an extremity — all last (right-linear
   system) or all first (left-linear, solved on reversed languages). A component
   with a single nonterminal may mix both sides: ``X = A X | X B | C ⇒ A* C B*``.

A refusal does not prove that the language is not regular: ``S -> S S | a`` is
refused although it generates ``a+``.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Set, Tuple

from automata_extensions.grammar.grammar import (
    Grammar,
    Nonterminal,
    Terminal,
    production_text,
    symbols_of,
)
from automata_extensions.regex.ast import (
    EMPTY,
    EPSILON,
    EmptySet,
    Literal,
    Regex,
    light_concat,
    light_star,
    light_union,
)
from automata_extensions.regex.equations import SystemOfEquations
from automata_extensions.utils.naming import natural_key
from automata_extensions.utils.quiet_errors import QuietTracebackMixin


class NotStronglyRegularError(QuietTracebackMixin, ValueError):
    """The grammar is outside the class handled by :func:`grammar_to_regex`."""


def _concat_all(parts: List[Regex]) -> Regex:
    result: Regex = EPSILON
    for part in parts:
        result = light_concat(result, part)
    return result


def _components(grammar: Grammar) -> List[List[str]]:
    """Strongly connected components of the dependency graph, dependencies first (Tarjan)."""
    deps: Dict[str, Set[str]] = {
        a: {s.name for p in ps for s in symbols_of(p) if isinstance(s, Nonterminal)}
        for a, ps in grammar.productions.items()
    }
    index: Dict[str, int] = {}
    low: Dict[str, int] = {}
    stack: List[str] = []
    on_stack: Set[str] = set()
    result: List[List[str]] = []
    counter = [0]

    def visit(v: str) -> None:
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        on_stack.add(v)
        for w in sorted(deps.get(v, ()), key=natural_key):
            if w not in grammar.productions:
                continue
            if w not in index:
                visit(w)
                low[v] = min(low[v], low[w])
            elif w in on_stack:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp = []
            while True:
                w = stack.pop()
                on_stack.discard(w)
                comp.append(w)
                if w == v:
                    break
            result.append(sorted(comp, key=natural_key))

    for a in sorted(grammar.productions, key=natural_key):
        if a not in index:
            visit(a)
    return result


def grammar_to_regex_ast(grammar: Grammar) -> Regex:
    """Regex AST of the language of ``grammar`` (``EmptySet`` if the language is empty).

    Raises
    ------
    NotStronglyRegularError
        If a recursive component is not strongly regular.

    Complexity
    ----------
    O(|P|) per component plus Gauss–Jordan elimination O(k³) on k-unknown components.
    """
    clean = grammar.simplify()
    if not clean.productions.get(clean.start):
        return EMPTY
    solved: Dict[str, Regex] = {}

    def constant_of(symbols: list, component: Set[str]) -> Regex:
        parts = []
        for s in symbols:
            parts.append(Literal(s.symbol) if isinstance(s, Terminal) else solved[s.name])
        return _concat_all(parts)

    for component in _components(clean):
        members = set(component)
        label = "{" + ", ".join(component) + "}"
        # classify every production of the component
        constants: Dict[str, Regex] = {x: EMPTY for x in component}
        rights: Dict[Tuple[str, str], Regex] = {}  # (X, Y): X -> prefix Y
        lefts: Dict[Tuple[str, str], Regex] = {}  # (X, Y): X -> Y suffix
        for x in component:
            for p in clean.productions[x]:
                symbols = symbols_of(p)
                rec = [
                    i
                    for i, s in enumerate(symbols)
                    if isinstance(s, Nonterminal) and s.name in members
                ]
                if not rec:
                    constants[x] = light_union(constants[x], constant_of(symbols, members))
                    continue
                if len(rec) > 1:
                    raise NotStronglyRegularError(
                        f"Component {label} is not strongly regular: production '{x} -> "
                        f"{production_text(p)}' mentions {len(rec)} nonterminals of its own "
                        "component, which makes it non-linear (not handled)."
                    )
                i = rec[0]
                target = symbols[i].name
                prefix, suffix = symbols[:i], symbols[i + 1 :]
                if prefix and suffix:
                    raise NotStronglyRegularError(
                        f"Component {label} is not strongly regular: in production '{x} -> "
                        f"{production_text(p)}' the recursive nonterminal is in the middle "
                        "(self-embedding), which typically generates a non-regular language "
                        "such as a^n b^n. (This does not prove the language is not regular.)"
                    )
                if not suffix:
                    key = (x, target)
                    rights[key] = light_union(rights.get(key, EMPTY), constant_of(prefix, members))
                if not prefix and suffix:
                    key = (x, target)
                    lefts[key] = light_union(lefts.get(key, EMPTY), constant_of(suffix, members))
        if not rights and not lefts:
            solved[component[0]] = constants[component[0]]
            continue
        if len(component) == 1:
            x = component[0]
            a = rights.get((x, x), EMPTY)
            b = lefts.get((x, x), EMPTY)
            solved[x] = light_concat(light_concat(light_star(a), constants[x]), light_star(b))
            continue
        if rights and lefts:
            raise NotStronglyRegularError(
                f"Component {label} is not strongly regular: it mixes right-recursive and "
                "left-recursive productions."
            )
        system = SystemOfEquations(component)
        if rights:
            for (x, y), coef in rights.items():
                system.add_term(x, y, coef)
            for x in component:
                system.add_constant(x, constants[x])
            solved.update(system.solve())
        else:  # left-linear: solve on the reversed languages
            for (x, y), coef in lefts.items():
                system.add_term(x, y, coef.reverse())
            for x in component:
                system.add_constant(x, constants[x].reverse())
            solved.update({x: r.reverse() for x, r in system.solve().items()})
    return solved[clean.start]


def grammar_to_regex(grammar: Grammar) -> Optional[str]:
    """Regular expression of the language of ``grammar``, or None if it is empty.

    ``()`` denotes ε. See the module docstring for the accepted class.

    Complexity
    ----------
    See :func:`grammar_to_regex_ast`.
    """
    ast = grammar_to_regex_ast(grammar)
    return None if isinstance(ast, EmptySet) else ast.to_string()
