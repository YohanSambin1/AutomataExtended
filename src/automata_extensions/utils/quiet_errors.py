"""Exceptions displayed without a traceback (normal answers of the library)."""

from __future__ import annotations

import sys
from types import TracebackType
from typing import List, Optional, Type

_installed = False


class QuietTracebackMixin:
    """Mixin for exceptions that should print as one line when uncaught.

    Put it *before* the base exception class. The exception stays an ordinary
    exception: it can be raised, caught and tested with ``pytest.raises``.
    IPython, Jupyter and Spyder call ``_render_traceback_`` to print it.
    """

    def _render_traceback_(self) -> List[str]:
        return [f"{type(self).__name__}: {self}"]


def install_quiet_excepthook() -> bool:
    """Wrap ``sys.excepthook`` so quiet exceptions print as ``Name: message``.

    Returns
    -------
    bool
        True if the hook was installed by this call, False if it was already
        installed. Other exceptions are forwarded to the previous hook.

    Complexity
    ----------
    O(1).
    """
    global _installed
    if _installed:
        return False
    previous = sys.excepthook

    def quiet_excepthook(
        exc_type: Type[BaseException],
        exc: BaseException,
        tb: Optional[TracebackType],
    ) -> None:
        if isinstance(exc, QuietTracebackMixin):
            print(f"{exc_type.__name__}: {exc}", file=sys.stderr)
        else:
            previous(exc_type, exc, tb)

    sys.excepthook = quiet_excepthook
    _installed = True
    return True
