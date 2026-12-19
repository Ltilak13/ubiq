"""The command catalog (decision 0035): each top-level command, its `--help` group, and its features.

`commands.json` lists the groups in the order `--help` prints them, and one entry per command
with the feature records it `implements`. Within a group, commands sort by the adoption position
of the earliest feature each one implements, then by name; a command that implements no shipped
feature sorts after those that do. `--help`, the `view=commands` reference block, and
`ubiq adoption --plan` all read this order (`ubiq.plan.command_groups`).
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .base import LoadError
from .index import Index

CATALOG = Path(__file__).resolve().parent / "commands.json"


@dataclass(frozen=True)
class Command:
    name: str
    group: str
    implements: tuple[str, ...] = ()


@dataclass(frozen=True)
class Group:
    name: str
    heading: str
    commands: tuple[Command, ...]


def arrange(catalog: Mapping[str, Any], position: Mapping[str, int]) -> list[Group]:
    """The groups of `catalog` in their listed order, each with its commands in adoption order.

    `position` maps each shipped feature to its place in the adoption order.
    """
    commands = [Command(c["name"], c["group"], tuple(c.get("implements", ()))) for c in catalog["commands"]]
    last = len(position) + 1

    def key(command: Command) -> tuple[int, str]:
        return min((position.get(name, last) for name in command.implements), default=last), command.name

    return [Group(g["name"], g["heading"], tuple(sorted((c for c in commands if c.group == g["name"]), key=key)))
            for g in catalog["groups"]]


def read(index: Index) -> Mapping[str, Any]:
    """ubiq's command catalog, read through `index`."""
    data = index.entry(CATALOG).data
    if isinstance(data, LoadError):
        raise data
    return data[0]


def implementers(groups: Sequence[Group]) -> dict[str, tuple[str, ...]]:
    """Each feature that `groups` names, with the commands that implement it, in the order of `groups`."""
    out: dict[str, tuple[str, ...]] = {}
    for group in groups:
        for command in group.commands:
            for feature in command.implements:
                out[feature] = (*out.get(feature, ()), command.name)
    return out
