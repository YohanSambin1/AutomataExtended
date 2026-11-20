"""Utility helpers (naming, quiet errors, runtime patches)."""

from automata_extensions.utils.naming import fresh_name, natural_key, state_name
from automata_extensions.utils.patches import patch_cached_method
from automata_extensions.utils.quiet_errors import (
    QuietTracebackMixin,
    install_quiet_excepthook,
)

__all__ = [
    "fresh_name",
    "natural_key",
    "state_name",
    "patch_cached_method",
    "QuietTracebackMixin",
    "install_quiet_excepthook",
]
