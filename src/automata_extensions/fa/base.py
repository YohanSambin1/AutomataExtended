"""``ExtendedFA``: the common layer shared by ExtendedDFA / ExtendedNFA / ExtendedGNFA."""

from __future__ import annotations

from automata.fa.fa import FA

from automata_extensions.fa.mixins.analyse import AnalyseMixin
from automata_extensions.fa.mixins.conversions import ConversionMixin
from automata_extensions.fa.mixins.core import CoreMixin
from automata_extensions.fa.mixins.grammaire import GrammaireMixin
from automata_extensions.fa.mixins.operations import OperationsMixin
from automata_extensions.fa.mixins.visualisation import VisualisationMixin
from automata_extensions.fa.mixins.visualisation_3d import Visualisation3DMixin


class ExtendedFA(
    AnalyseMixin,
    ConversionMixin,
    GrammaireMixin,
    OperationsMixin,
    VisualisationMixin,
    Visualisation3DMixin,
    CoreMixin,
    FA,
):
    """Abstract base of the extended finite automata.

    About 95 % of the algorithms live here (or in its mixins), written once for
    DFA, NFA and GNFA. Only what depends on determinism or ε-transitions is
    specialised in ``ExtendedDFA`` / ``ExtendedNFA``. No method mutates ``self``:
    transformations return a *new* extended automaton so calls can be chained,
    e.g. ``dfa.reverse().determinize().minimize()``.
    """

    __slots__ = ()
