"""automata_extensions — pedagogical extensions of automata-lib 9.2.0.

Importing the package applies two safe runtime fixes: the ``cached_method``
garbage-collection bug (see :mod:`automata_extensions.utils.patches`) and
one-line display of "quiet" exceptions.
"""

from automata_extensions.utils.patches import patch_cached_method
from automata_extensions.utils.quiet_errors import install_quiet_excepthook

patch_cached_method()
install_quiet_excepthook()

__all__ = ["patch_cached_method", "install_quiet_excepthook"]
