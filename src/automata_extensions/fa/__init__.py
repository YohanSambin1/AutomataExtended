"""Extended finite automata: import everything from here.

>>> from automata_extensions.fa import ExtendedDFA
"""

from automata_extensions.fa.base import ExtendedFA
from automata_extensions.fa.dfa import ExtendedDFA

__all__ = ["ExtendedFA", "ExtendedDFA"]
