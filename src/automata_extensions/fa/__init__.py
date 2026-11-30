"""Extended finite automata: import everything from here.

>>> from automata_extensions.fa import ExtendedDFA
"""

from automata_extensions.fa.base import ExtendedFA
from automata_extensions.fa.dfa import ExtendedDFA
from automata_extensions.fa.gnfa import ExtendedGNFA
from automata_extensions.fa.nfa import ExtendedNFA

__all__ = ["ExtendedFA", "ExtendedDFA", "ExtendedNFA", "ExtendedGNFA"]
