"""Runtime fixes for bugs found in automata-lib's dependencies."""

from __future__ import annotations

import functools
from typing import Any

import cached_method as _cm

_ORIGINAL_GET = _cm.cached_method.__get__
_PATCH_FLAG = "_automata_extensions_patched"


def patch_cached_method() -> bool:
    """Fix ``cached_method`` so chained calls on temporaries do not crash.

    The third-party descriptor returns a plain callable that only holds a *weak*
    reference to the instance. In ``(d - d).isempty()`` nothing else keeps the
    temporary automaton alive, so it can be collected between the attribute
    access and the call (``RuntimeError: Bound object has been garbage
    collected``). The patched ``__get__`` returns a wrapper that closes over the
    instance for the duration of the call; the cache itself keeps its weak
    reference, so no reference cycle is introduced.

    Returns
    -------
    bool
        True if the patch was applied by this call, False if already active.

    Complexity
    ----------
    O(1).
    """
    if getattr(_cm.cached_method, _PATCH_FLAG, False):
        return False

    def patched_get(self: Any, instance: Any, owner: Any = None) -> Any:
        method = _ORIGINAL_GET(self, instance, owner)
        if instance is None:
            return method

        @functools.wraps(method)
        def bound(*args: Any, **kwargs: Any) -> Any:
            _keepalive = instance  # strong reference while the call runs
            return method(*args, **kwargs)

        for name in ("cache_info", "cache_clear"):
            if hasattr(method, name):
                setattr(bound, name, getattr(method, name))
        return bound

    _cm.cached_method.__get__ = patched_get  # type: ignore[method-assign]
    setattr(_cm.cached_method, _PATCH_FLAG, True)
    return True
