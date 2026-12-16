"""`ubiq terms --format vale-vocab` and `--format vale-swap` (decision 0032, a prototype)."""

import json
from pathlib import Path

import yaml

from ubiq.cli import main

CONFIG = "glossary:\n  - 'glossary/*.md'\n"
RECORDS = {
    "line-item.md": "---\nterm: line-item\naliases: [order line]\nuse_instead: [row, Order Row]\n---\nOne product on an order.\n",
    "order.md": "---\nterm: order\nuse_instead: [basket.new]\n---\nA purchase.\n",
}


def _repo(tmp_path, records=RECORDS):
    (tmp_path / "ubiq.yaml").write_text(CONFIG)
    (tmp_path / "glossary").mkdir()
    for name, text in records.items():
        (tmp_path / "glossary" / name).write_text(text)
    return tmp_path


def _run(capsys, root, fmt, *extra):
    assert main(["terms", "--format", fmt, "--root", str(root), *extra]) == 0
    return capsys.readouterr().out


def test_the_accept_list_has_each_spelling_of_each_term_and_alias_once_and_sorted(tmp_path, capsys):
    root = _repo(tmp_path, {**RECORDS, "z.md": "---\nterm: zed\naliases: [order]\n---\nZ.\n"})
    assert _run(capsys, root, "vale-vocab").splitlines() == ["line-item", "order", "order line", "zed"]


def test_the_accept_list_escapes_regular_expression_characters(tmp_path, capsys):
    root = _repo(tmp_path, {"c.md": "---\nterm: c++ (lang)\n---\nA language.\n"})
    assert _run(capsys, root, "vale-vocab") == "c\\+\\+ \\(lang\\)\n"


def test_the_swap_style_maps_each_use_instead_word_to_its_term_as_written(tmp_path, capsys):
    style = yaml.safe_load(_run(capsys, _repo(tmp_path), "vale-swap"))
    assert style["extends"] == "substitution" and style["ignorecase"] is True
    assert style["swap"] == {"Order Row": "line-item", "basket\\.new": "order", "row": "line-item"}


def test_the_swap_style_is_valid_with_no_use_instead_word(tmp_path, capsys):
    root = _repo(tmp_path, {"order.md": "---\nterm: order\n---\nA purchase.\n"})
    assert yaml.safe_load(_run(capsys, root, "vale-swap"))["swap"] == {}


def test_an_overlay_adds_use_instead_words_to_the_record(tmp_path, capsys):
    root = _repo(tmp_path, {"order.md": "---\nterm: order\nuse_instead: [basket]\n---\nA purchase.\n"})
    (root / ".ubiq").mkdir()
    (root / ".ubiq" / "o.md").write_text("---\nsource: glossary/order.md\nuse_instead: [cart]\n---\n")
    (root / "ubiq.yaml").write_text(CONFIG + "overlays:\n  - '.ubiq/*.md'\n")
    assert yaml.safe_load(_run(capsys, root, "vale-swap"))["swap"] == {"basket": "order", "cart": "order"}


def test_the_export_formats_take_a_namespace(tmp_path, capsys):
    root = _repo(tmp_path, {"a.md": "---\nterm: a\nns: x\n---\nA.\n", "b.md": "---\nterm: b\nns: y\n---\nB.\n"})
    assert _run(capsys, root, "vale-vocab", "--ns", "x") == "a\n"


def test_a_use_instead_list_must_not_be_empty(tmp_path, capsys):
    root = _repo(tmp_path, {"order.md": "---\nterm: order\nuse_instead: []\n---\nA purchase.\n"})
    schema = Path(__file__).parents[1] / ".ubiq/schemas/glossary-record.yaml"
    (root / "ubiq.yaml").write_text(CONFIG + f"schemas:\n  - schema: '{schema}'\n    files: ['glossary/*.md']\n")
    assert main(["check", "--root", str(root)]) == 1
    assert "use_instead" in capsys.readouterr().out


def test_a_vale_format_is_refused_with_refs(tmp_path, capsys):
    assert main(["terms", "--format", "vale-swap", "--refs", "x", "--root", str(_repo(tmp_path))]) == 2
    assert "--format needs the glossary list" in capsys.readouterr().err


def test_a_word_in_different_cases_is_one_swap_key(tmp_path, capsys):
    root = _repo(tmp_path, {"o.md": "---\nterm: order\nuse_instead: [Basket, basket]\n---\nA.\n"})
    assert yaml.safe_load(_run(capsys, root, "vale-swap"))["swap"] == {"Basket": "order"}


def _w030(root, capsys):
    main(["check", "--json", "--root", str(root)])
    report = json.loads(capsys.readouterr().out)
    return [(d["file"], d["message"]) for d in report["diagnostics"] if d["code"] == "W030"]


def test_a_use_instead_word_that_is_an_alias_or_term_is_reported(tmp_path, capsys):
    root = _repo(tmp_path, {
        "a.md": "---\nterm: line item\naliases: [order line]\nuse_instead: [Order-Line, cart]\n---\nA.\n",
        "b.md": "---\nterm: cart\nuse_instead: [basket]\n---\nB.\n"})
    found = _w030(root, capsys)
    assert [f for f, _ in found] == ["glossary/a.md", "glossary/a.md"]
    assert "'order line' of 'core:line item' is also a term or alias of 'core:line item'" in found[1][1]
    assert "'cart' of 'core:line item' is also a term or alias of 'core:cart'" in found[0][1]


def test_a_use_instead_word_that_two_records_list_is_reported_once_whatever_its_case(tmp_path, capsys):
    root = _repo(tmp_path, {"a.md": "---\nterm: a\nuse_instead: [Row]\n---\nA.\n",
                            "b.md": "---\nterm: b\nuse_instead: [row, row]\n---\nB.\n"})
    [(file, message)] = _w030(root, capsys)
    assert file == "glossary/a.md"
    assert message == "use_instead word 'row' is listed by 2 records ('core:a', 'core:b'); one word cannot name two replacements"


def test_distinct_use_instead_words_and_a_word_a_record_repeats_are_not_reported(tmp_path, capsys):
    assert _w030(_repo(tmp_path), capsys) == []
    (tmp_path / "x").mkdir()
    root = _repo(tmp_path / "x", {"a.md": "---\nterm: a\nuse_instead: [Row, row]\n---\nA.\n"})
    assert _w030(root, capsys) == []


def test_an_overlay_word_that_is_a_term_is_reported(tmp_path, capsys):
    root = _repo(tmp_path, {"a.md": "---\nterm: a\n---\nA.\n", "b.md": "---\nterm: b\n---\nB.\n"})
    (root / ".ubiq").mkdir()
    (root / ".ubiq" / "o.md").write_text("---\nsource: glossary/a.md\nuse_instead: [b]\n---\n")
    (root / "ubiq.yaml").write_text(CONFIG + "overlays:\n  - '.ubiq/*.md'\n")
    assert [f for f, _ in _w030(root, capsys)] == ["glossary/a.md"]
