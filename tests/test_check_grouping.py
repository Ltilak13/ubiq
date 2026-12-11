"""Text output of `ubiq check` folds repeated diagnostics; JSON and --no-group keep one per line."""

import json
from pathlib import Path

from test_ubiq import REC_SESSION, make_repo

from ubiq.check import Diagnostic, render_grouped
from ubiq.cli import main


def step(name: str, how: str = "tracks issue #1") -> Diagnostic:
    return Diagnostic("W017", f"plan p step {name} {how} but has no route to proof",
                      Path("plan.md"), 1)


def test_repeats_fold_under_one_header_with_the_varying_part_listed():
    diags = [step("a"), step("b"), step("c", "gets an issue"), Diagnostic("W012", "other", Path("plan.md"), 1)]
    assert render_grouped(diags) == [
        "plan.md:1: W017 ×3 plan p step … but has no route to proof",
        "  - a tracks issue #1",
        "  - b tracks issue #1",
        "  - c gets an issue",
        "plan.md:1: W012 other",
    ]


def test_two_repeats_stay_on_their_own_lines():
    diags = [step("a"), step("b")]
    assert render_grouped(diags) == [d.render() for d in diags]


def test_differing_lines_move_into_the_items():
    diags = [Diagnostic("E001", f"unresolved [[{t}]]", Path("doc.md"), n) for n, t in ((3, "x"), (5, "y"), (9, "z"))]
    assert render_grouped(diags) == [
        "doc.md: E001 ×3 unresolved …",
        "  - 3: [[x]]",
        "  - 5: [[y]]",
        "  - 9: [[z]]",
    ]


def test_identical_messages_print_only_the_count():
    diags = [Diagnostic("W002", "same", Path("doc.md"), 2)] * 3
    assert render_grouped(diags) == ["doc.md:2: W002 ×3 same"]


def test_check_groups_text_by_default_and_not_with_no_group_or_json(tmp_path, capsys):
    root = make_repo(tmp_path, {"session.md": REC_SESSION},
                     {"doc.md": "[[gone a]]\n\n[[gone b]]\n\n[[gone c]]\n"})
    assert main(["check", "--root", str(root)]) == 1
    grouped = capsys.readouterr().out
    assert "×3" in grouped and grouped.count("doc.md") == 1
    assert main(["check", "--root", str(root), "--no-group"]) == 1
    assert "×3" not in (flat := capsys.readouterr().out) and flat.count("doc.md:") == 3
    assert main(["check", "--root", str(root), "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert [d["line"] for d in report["diagnostics"] if d["file"] == "doc.md"] == [1, 3, 5]


def test_identical_messages_on_different_lines_keep_their_lines():
    diags = [Diagnostic("E002", "unresolved [[gone]]", Path("doc.md"), n) for n in (1, 3, 5)]
    assert render_grouped(diags) == ["doc.md: E002 ×3 unresolved [[gone]]", "  - 1", "  - 3", "  - 5"]


def test_a_message_that_is_only_the_shared_words_keeps_the_group_flat():
    diags = [Diagnostic("E002", m, Path("a.md"), 1) for m in ("x y", "x a y", "x b y")]
    assert render_grouped(diags) == [d.render() for d in diags]


def test_diagnostics_that_do_not_fold_keep_their_order():
    diags = [Diagnostic("E002", "a", Path("a.md"), 1), Diagnostic("W001", "b", Path("a.md"), 1),
             Diagnostic("E002", "c", Path("a.md"), 2)]
    assert render_grouped(diags) == [d.render() for d in diags]
