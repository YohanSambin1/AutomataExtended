"""Original DFAPlus class, now a thin layer over ``automata_extensions``.

``DFAPlus`` keeps its name and its ``export_image`` method, and gets every
algorithm of :class:`automata_extensions.fa.ExtendedDFA` for free — including the
``minimize`` and ``print_pair_table`` methods that used to be empty stubs.
"""

from automata_extensions.fa import ExtendedDFA


class DFAPlus(ExtendedDFA):
    """An ``ExtendedDFA`` under the name used by the first version of the project."""

    __slots__ = ()
