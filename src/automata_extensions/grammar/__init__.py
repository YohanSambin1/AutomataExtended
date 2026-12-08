"""Grammars: regular, context-free, context-sensitive, unrestricted; parse trees."""

from automata_extensions.grammar.general import ContextSensitiveGrammar, Rule, UnrestrictedGrammar
from automata_extensions.grammar.grammar import (
    DerivationStep,
    Empty,
    Grammar,
    Nonterminal,
    Production,
    Sequence,
    Terminal,
    TerminalAndNonterminal,
    TerminalOnly,
    production_from_symbols,
    symbols_of,
)
from automata_extensions.grammar.parser import ParseError, parse
from automata_extensions.grammar.pda import grammar_to_pda, pda_trace
from automata_extensions.grammar.regular import (
    NotStronglyRegularError,
    grammar_to_regex,
    grammar_to_regex_ast,
)
from automata_extensions.grammar.trees import Leaf, Node, ParseTree, parse_word


class ContextFreeGrammar(Grammar):
    """A context-free grammar (alias class of :class:`Grammar`)."""


class RegularGrammar(Grammar):
    """A right-linear grammar: no general :class:`Sequence` production is allowed."""

    def __init__(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        super().__init__(*args, **kwargs)
        if not self.is_right_linear():
            raise ValueError("a regular grammar must be right-linear")


__all__ = [
    "ContextFreeGrammar",
    "ContextSensitiveGrammar",
    "DerivationStep",
    "Empty",
    "Grammar",
    "Leaf",
    "Node",
    "Nonterminal",
    "NotStronglyRegularError",
    "ParseError",
    "ParseTree",
    "Production",
    "RegularGrammar",
    "Rule",
    "Sequence",
    "Terminal",
    "TerminalAndNonterminal",
    "TerminalOnly",
    "UnrestrictedGrammar",
    "grammar_to_pda",
    "grammar_to_regex",
    "grammar_to_regex_ast",
    "parse",
    "parse_word",
    "pda_trace",
    "production_from_symbols",
    "symbols_of",
]
