"""File and path helpers that the rules and commands share.

`display_path` names a file relative to the repository root when it is inside it.
"""

from pathlib import Path


def display_path(path: Path, root: Path, *, resolve: bool = False) -> str:
    """`path` relative to `root` with POSIX separators when it is inside `root`, else `path` as given.

    With `resolve`, `path` is resolved first and `root` is used as given. A link that leads
    outside `root` shows its real location. So does every path under a `root` reached through a
    symlink, because the resolved path is not inside the unresolved `root`.
    """
    if resolve:
        path = path.resolve()
    return path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)
