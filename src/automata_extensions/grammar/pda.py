"""Grammar → pushdown automaton, and a readable PDA trace (stack at each step)."""

from __future__ import annotations

from typing import Any, Dict, List, Set, Tuple

from automata.pda.npda import NPDA

from automata_extensions.grammar.grammar import Grammar, Terminal, symbols_of


def grammar_to_pda(grammar: Grammar) -> NPDA:
    """NPDA (acceptance by final state) simulating the leftmost derivations of ``grammar``.

    Stack symbols are ``"N:<name>"`` for nonterminals, ``"T:<c>"`` for terminals and
    ``"$"`` for the bottom. The automaton pushes the axiom, repeatedly replaces the
    nonterminal on top by a production body (ε-move), matches a terminal on top with
    the input, and accepts when only ``$`` remains.

    Note: with a left-recursive grammar, simulation of *rejected* words may not
    terminate (the stack grows by ε-moves); use :func:`pda_trace` with ``max_steps``.

    Complexity
    ----------
    O(|P|) states and transitions.
    """
    transitions: Dict[str, Dict[str, Dict[str, Set[Tuple[str, Tuple[str, ...]]]]]] = {
        "start": {"": {"$": {("loop", ("N:" + grammar.start, "$"))}}},
        "loop": {},
        "accept": {},
    }
    loop = transitions["loop"]
    for a, productions in grammar.productions.items():
        for p in productions:
            push = tuple(
                ("T:" + s.symbol) if isinstance(s, Terminal) else ("N:" + s.name)
                for s in symbols_of(p)
            )
            loop.setdefault("", {}).setdefault("N:" + a, set()).add(("loop", push))
    for c in grammar.terminals:
        loop.setdefault(c, {}).setdefault("T:" + c, set()).add(("loop", ()))
    loop.setdefault("", {}).setdefault("$", set()).add(("accept", ("$",)))
    stack_symbols = (
        {"$"} | {"N:" + a for a in grammar.nonterminals} | {"T:" + c for c in grammar.terminals}
    )
    return NPDA(
        states={"start", "loop", "accept"},
        input_symbols=set(grammar.terminals),
        stack_symbols=stack_symbols,
        transitions=transitions,
        initial_state="start",
        initial_stack_symbol="$",
        final_states={"accept"},
        acceptance_mode="final_state",
    )


def pda_trace(
    pda: Any, word: str, max_steps: int = 200
) -> List[List[Tuple[Any, str, Tuple[str, ...]]]]:
    """Configurations ``(state, remaining input, stack from top to bottom)`` at each step.

    Wraps ``read_input_stepwise`` and stops after ``max_steps`` steps or when the word
    is rejected; useful to display the *contents of the stack* during a run.

    Complexity
    ----------
    O(max_steps · number of configurations per step).
    """
    from automata.base.exceptions import RejectionException

    steps: List[List[Tuple[Any, str, Tuple[str, ...]]]] = []
    try:
        for index, configurations in enumerate(pda.read_input_stepwise(word)):
            if index >= max_steps:
                break
            steps.append(
                sorted(
                    (
                        (c.state, c.remaining_input, tuple(reversed(tuple(c.stack))))
                        for c in configurations
                    ),
                    key=repr,
                )
            )
    except RejectionException:
        pass
    return steps
