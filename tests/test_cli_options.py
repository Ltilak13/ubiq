"""The options that every command shares are defined once, so they read the same everywhere."""
import argparse

from ubiq.cli import parser


def _commands():
    sub = next(a for a in parser()._actions if isinstance(a, argparse._SubParsersAction))
    return sub.choices


def _help_of(command, option):
    return [a.help for a in command._actions if option in a.option_strings]


def test_root_and_json_options_share_one_definition():
    """A command that reads `--root` or `--json` describes it with the one shared help text."""
    seen = {"--root": set(), "--json": set()}
    for name, command in _commands().items():
        for option, texts in seen.items():
            if name == "doctor":  # its --root names a directory inside the checkout
                continue
            found = _help_of(command, option)
            if option == "--json" and not found:  # compare and coverage keep it in an exclusive group
                found = [a.help for group in command._mutually_exclusive_groups
                         for a in group._group_actions if option in a.option_strings]
            texts.update(found)
    assert all(None not in texts and len(texts) == 1 for texts in seen.values()), seen


def test_help_groups_every_command_exactly_once():
    from ubiq.cli import COMMAND_GROUPS
    sub = next(a for a in parser()._actions if isinstance(a, argparse._SubParsersAction))
    grouped = [name for names in COMMAND_GROUPS.values() for name in names]
    assert sorted(grouped) == sorted(sub.choices)
    text = parser().format_help()
    positions = [text.index(f"{heading}:") for heading in COMMAND_GROUPS]
    assert positions == sorted(positions)
    assert "{init," not in text
