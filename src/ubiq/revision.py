"""Read a git repository at a revision.

Two adapters serve two kinds of reader:

- `checkout` writes a commit's whole tree to a temporary directory the way a
  checkout would (smudge and eol filters apply) and points committed symlinks
  that leave the repository at their real targets. Change review and pinned
  dependency snapshots read it like a working tree.
- `files` reads only the regular files a caller chooses, with `git show`, and
  never writes a symlink, so nothing in the revision can point outside the
  directory. The sync reads its records this way.

`git` runs every command here. A failure is a `RevisionError`.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path


class RevisionError(RuntimeError):
    """A revision cannot be read: no git work tree, an unknown rev, or a failed git command."""

    def __init__(self, message: str, stderr: str = ""):
        super().__init__(message)
        self.stderr = stderr  # git's whole error output, when a command failed


def run_git(cwd: Path, *args: str, env: dict | None = None,
            stdin: bytes | None = None) -> subprocess.CompletedProcess[bytes]:
    """Run `git *args` in `cwd` and return the finished process, whatever its exit code.

    The one place that starts git. `OSError` (no git) is the caller's to handle.
    """
    return subprocess.run(["git", *args], check=False, cwd=cwd, capture_output=True, env=env, input=stdin)


def git(cwd: Path, *args: str, env: dict | None = None, data: bool = False):
    """Run `git *args` in `cwd`: its output as text, or as bytes with `data`."""
    proc = run_git(cwd, *args, env=env)
    if proc.returncode:
        stderr = proc.stderr.decode(errors="replace").strip()
        lines = stderr.splitlines()
        raise RevisionError(lines[-1] if lines else f"git {args[0]} failed", stderr)
    return proc.stdout if data else proc.stdout.decode()


@dataclass(frozen=True)
class Baseline:
    rev: str
    commit: str
    toplevel: Path
    prefix: str  # root relative to the repository top level, "" at the top

    def as_json(self) -> dict:
        return {"rev": self.rev, "commit": self.commit}


def resolve_baseline(root: Path, rev: str) -> Baseline:
    """`git merge-base <rev> HEAD` for the work tree holding `root`."""
    try:
        top = Path(git(root, "rev-parse", "--show-toplevel").strip()).resolve()
    except (RevisionError, OSError) as exc:
        raise RevisionError(f"{root} is not inside a git work tree ({exc})") from exc
    try:
        if rev.startswith("-"):  # never let a rev read as an option
            raise RevisionError(rev)
        commit = git(root, "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}").strip()
    except RevisionError:
        raise RevisionError(f"'{rev}' names no commit") from None
    commit = git(root, "merge-base", commit, "HEAD").strip()
    try:
        prefix = root.resolve().relative_to(top).as_posix()
    except ValueError:
        raise RevisionError(f"{root} is not inside git work tree {top}") from None
    return Baseline(rev, commit, top, "" if prefix == "." else prefix)


def renames(baseline: Baseline) -> dict[str, str]:
    """Each file that git sees as moved since the baseline, from its old path to its new one, both
    relative to the root. A file that moved out of the root is left out."""
    found: dict[str, str] = {}
    lead = baseline.prefix + "/" if baseline.prefix else ""
    for line in git(baseline.toplevel, "diff", "--name-status", "-M", "--diff-filter=R", baseline.commit).splitlines():
        _, old, new = line.split("\t")
        if old.startswith(lead) and new.startswith(lead):
            found[old.removeprefix(lead)] = new.removeprefix(lead)
    return found


@contextmanager
def checkout(baseline: Baseline) -> Iterator[Path]:
    """The baseline tree in a temporary directory; yields the root inside it."""
    tmp = Path(tempfile.mkdtemp(prefix="ubiq-baseline-"))
    try:
        # A throwaway index and checkout-index write the tree the way a checkout
        # would: smudge and eol filters apply, export attributes do not.
        tree = tmp / "tree"
        env = {**os.environ, "GIT_INDEX_FILE": str(tmp / "index")}
        git(baseline.toplevel, "read-tree", baseline.commit, env=env)
        git(baseline.toplevel, "checkout-index", "--all", "--force",
            f"--prefix={tree}/", env=env)
        _retarget_outside_links(tree, baseline.toplevel)
        root = tree / baseline.prefix if baseline.prefix else tree
        root.mkdir(parents=True, exist_ok=True)
        yield root.resolve()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _retarget_outside_links(tree: Path, toplevel: Path) -> None:
    """Point committed relative symlinks that leave the repository at the place
    they reach from the real checkout. Links inside the repository keep reading
    the baseline tree; paths outside it are read in their current state."""
    for dirpath, dirnames, filenames in os.walk(tree):
        for name in [*dirnames, *filenames]:
            link = Path(dirpath) / name
            if not link.is_symlink() or os.path.isabs(target := os.readlink(link)):
                continue
            real = Path(os.path.normpath(toplevel / link.parent.relative_to(tree) / target))
            if not real.is_relative_to(toplevel):
                link.unlink()
                link.symlink_to(real)


class Files:
    """Chosen files of one revision, written on request into `root`, a temporary directory."""

    def __init__(self, repository: Path, rev: str, root: Path):
        self.repository = repository
        self.rev = rev
        self.root = root

    def _git(self, *args: str) -> bytes:
        try:
            return git(self.repository, *args, data=True)
        except RevisionError as exc:
            raise RevisionError(f"cannot read revision {self.rev}: {exc.stderr}", exc.stderr) from exc

    def has(self, path: str) -> bool:
        """Whether the revision has an entry at `path`."""
        return bool(self._git("ls-tree", "--name-only", self.rev, path).strip())

    def regular(self) -> set[str]:
        """The paths of the revision's regular files; symlinks and submodules are not among them."""
        listing = self._git("ls-tree", "-r", "-z", self.rev).decode().split("\0")
        entries = [entry.split("\t", 1) for entry in filter(None, listing)]
        return {path for meta, path in entries if meta.startswith("100")}

    def fetch(self, path: str) -> None:
        """Write the revision's `path` under `root`."""
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(self._git("show", f"{self.rev}:{path}"))


@contextmanager
def files(repository: Path, rev: str) -> Iterator[Files]:
    """An empty temporary directory for files of `rev`, which must name a commit.
    The repository itself is not touched."""
    with tempfile.TemporaryDirectory() as name:
        found = Files(repository, rev, Path(name))
        found._git("rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}")
        yield found
