"""Automaton ↔ regular grammar (objectives 55–56)."""

from __future__ import annotations

import re
from typing import Any, Dict, Hashable, List, Optional

from automata_extensions.grammar.grammar import (
    DerivationStep,
    Empty,
    Grammar,
    TerminalAndNonterminal,
    TerminalOnly,
)
from automata_extensions.regex.ast import thompson_params
from automata_extensions.utils.naming import fresh_name, natural_key, state_name

State = Hashable


class GrammaireMixin:
    """``to_grammar`` and ``derivation_tree`` for every finite automaton."""

    __slots__ = ()

    def _epsilon_free(self) -> Any:
        base = self._plain()
        if any(a == "" for _, _, a in base.iter_transitions()):
            return base.remove_epsilon_transitions()
        return base

    def _nonterminal_names(self, base: Any) -> Dict[State, str]:
        """Unique whitespace-free grammar name for every state of ``base``."""
        order = [base.initial_state] + [q for q in base._sorted_states() if q != base.initial_state]
        names: Dict[State, str] = {}
        used = set()
        for q in order:
            name = re.sub(r"[\s|]+", "_", state_name(q))
            if name in base.input_symbols or name == "ε":
                name = "q" + name
            name = fresh_name(name, used)
            used.add(name)
            names[q] = name
        return names

    def to_grammar(self) -> Grammar:
        """Right-linear (regular) grammar generating the language (objective 55).

        One nonterminal per state, ``p → a q`` for every transition ``p -a→ q`` and
        ``p → ε`` for every final state ``p``; ε-transitions are removed first so the
        result is really right-linear. The axiom is the initial state.

        Complexity
        ----------
        O(|Q| + |E|).
        """
        base = self._epsilon_free()
        names = self._nonterminal_names(base)
        table = base._table()
        productions: Dict[str, List[Any]] = {}
        for q, name in names.items():
            prods: List[Any] = []
            for a in sorted(base.input_symbols):
                for p in sorted(table[q].get(a, ()), key=natural_key):
                    prods.append(TerminalAndNonterminal(a, names[p]))
            if q in base.final_states:
                prods.append(Empty())
            productions[name] = prods
        return Grammar(
            names[base.initial_state],
            productions,
            terminals=base.input_symbols,
            nonterminals=names.values(),
        )

    def derivation_tree(self, word: str) -> Optional[DerivationStep]:
        """Right-linear derivation of ``word`` as a chain of sentential forms (objective 56).

        Finds an accepting path and presents it as ``S => aA => aaB => aa``. Returns
        None if the word is rejected. (For a real parse tree of a general grammar use
        :meth:`Grammar.parse`.)

        Complexity
        ----------
        O(|w|·|E|).
        """
        base = self._epsilon_free()
        if not set(word) <= set(base.input_symbols):
            return None
        names = self._nonterminal_names(base)
        table = base._table()
        layers: List[Dict[State, Optional[State]]] = [{base.initial_state: None}]
        for a in word:
            nxt: Dict[State, Optional[State]] = {}
            for q in sorted(layers[-1], key=natural_key):
                for p in sorted(table[q].get(a, ()), key=natural_key):
                    nxt.setdefault(p, q)
            layers.append(nxt)
        finals = [q for q in sorted(layers[-1], key=natural_key) if q in base.final_states]
        if not finals:
            return None
        path = [finals[0]]
        for i in range(len(word), 0, -1):
            path.append(layers[i][path[-1]])
        path.reverse()
        step: Optional[DerivationStep] = DerivationStep(word, None)
        for i in range(len(word), -1, -1):
            step = DerivationStep(word[:i], names[path[i]], step)
        return step


class GrammaireNFAMixin:
    """Class methods building an NFA from a grammar."""

    __slots__ = ()

    @classmethod
    def from_grammar(cls, grammar: Grammar) -> Any:
        """NFA of a grammar (objective 55).

        A right-linear grammar is read directly: nonterminals are states, a production
        ``A → w B`` becomes a chain of one-letter transitions through intermediate
        states ``A_1, A_2…``, ``A → w`` ends in a fresh ``accept`` state and ``A → ε``
        makes ``A`` final. Any other grammar is first translated to a regular
        expression (:func:`grammar_to_regex_ast`) then to an NFA by Thompson's
        construction; ``NotStronglyRegularError`` is raised if that is impossible.

        Complexity
        ----------
        O(|P|·max word length) for right-linear grammars.
        """
        if not grammar.is_right_linear():
            from automata_extensions.grammar.regular import grammar_to_regex_ast

            return cls(**thompson_params(grammar_to_regex_ast(grammar), grammar.terminals))
        states = set(grammar.nonterminals)
        table: Dict[Any, Dict[str, set]] = {}
        finals = set()
        accept = fresh_name("accept", states)
        counters: Dict[str, int] = {}
        used_accept = False

        def edge(p: Any, a: str, q: Any) -> None:
            table.setdefault(p, {}).setdefault(a, set()).add(q)

        def chain(source: str, word: str, target: Any) -> None:
            current: Any = source
            for k, c in enumerate(word):
                if k == len(word) - 1:
                    edge(current, c, target)
                else:
                    counters[source] = counters.get(source, 0) + 1
                    inner = fresh_name(f"{source}_{counters[source]}", states)
                    states.add(inner)
                    edge(current, c, inner)
                    current = inner

        for a in sorted(grammar.productions, key=natural_key):
            for p in grammar.productions[a]:
                if isinstance(p, Empty):
                    finals.add(a)
                elif isinstance(p, TerminalOnly):
                    used_accept = True
                    chain(a, p.terminal, accept)
                else:
                    chain(a, p.terminal, p.nonterminal)
        if used_accept:
            states.add(accept)
            finals.add(accept)
        return cls(
            states=states,
            input_symbols=set(grammar.terminals),
            transitions={q: table.get(q, {}) for q in states},
            initial_state=grammar.start,
            final_states=finals,
        )

    @classmethod
    def from_grammar_string(cls, text: str) -> Any:
        """NFA of a grammar written in the textual notation (see ``grammar.parser``).

        Complexity
        ----------
        See :meth:`from_grammar` (plus O(|text|) parsing).
        """
        from automata_extensions.grammar.parser import parse

        return cls.from_grammar(parse(text))
