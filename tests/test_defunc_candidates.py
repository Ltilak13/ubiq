"""scripts/defunc_candidates.py reports code that picks among a closed set of outcomes."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from textwrap import dedent

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/defunc_candidates.py"


def _detector():
    spec = importlib.util.spec_from_file_location("defunc_candidates", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["defunc_candidates"] = module   # dataclasses resolve their module by name
    spec.loader.exec_module(module)
    return module


detector = _detector()


def codes(source, **more):
    sources = {"m.py": dedent(source), **{k: dedent(v) for k, v in more.items()}}
    return [(hit.path, hit.code) for hit in detector.scan(sources)]


def test_a_module_table_of_functions_is_a_candidate():
    assert codes("""
        def a(x): ...
        def b(x): ...
        def c(x): ...
        RULES = (a, b, c)
    """) == [("m.py", "FUNC_TABLE")]


def test_an_enum_keyed_dict_of_functions_is_a_candidate():
    assert codes("""
        def a(): ...
        def b(): ...
        TABLE = {Shape.A: a, Shape.B: b}
    """) == [("m.py", "FUNC_TABLE")]


def test_tables_of_plain_values_or_of_two_functions_are_not():
    assert codes("""
        def a(): ...
        def b(): ...
        NAMES = ("a", "b", "c")
        PAIR = (a, b)
        MIXED = (a, 1, 2, 3, 4)
    """) == []


def test_rows_that_pass_functions_are_a_candidate():
    assert codes("""
        def by_file(x): ...
        def by_id(x): ...
        def first(*fns): ...
        ROWS = {row.name: row for row in (Row("a", by_file), Row("b", first(by_file, by_id)), Row("c", by_id))}
    """) == [("m.py", "FUNC_ROW_CALL")]


def test_rows_of_plain_arguments_are_not():
    assert codes("""
        def by_file(x): ...
        ROWS = (Row("a", 1), Row("b", 2), Row("c", by_file))
    """) == []


def test_a_lambda_that_yields_a_field_or_none_is_a_candidate():
    assert codes("f = lambda item: item.priority if item.open else None") == [("m.py", "LAMBDA_OR_NONE")]
    assert codes("f = lambda item: None if item.closed else item.priority") == [("m.py", "LAMBDA_OR_NONE")]


def test_other_lambdas_are_not():
    assert codes("""
        f = lambda item: item.a if item.open else item.b
        g = lambda item: 0 if item.open else None
        h = lambda item: item.a
    """) == []


def test_an_elif_chain_on_one_subject_is_a_candidate():
    assert codes("""
        def f(r):
            if r.kind == "a":
                return 1
            elif r.kind == "b":
                return 2
            elif r.kind in ("c", "d"):
                return 3
            return 0
    """) == [("m.py", "STR_CHAIN")]


def test_sibling_ifs_on_one_subject_count_as_a_chain():
    assert codes("""
        def f(kind):
            if kind == "a":
                return 1
            if kind == "b":
                return 2
            if kind == "c":
                return 3
    """) == [("m.py", "STR_CHAIN")]


def test_short_chains_and_mixed_subjects_are_not():
    assert codes("""
        def f(r, s):
            if r.kind == "a":
                return 1
            elif r.kind == "b":
                return 2
            if r.kind == "a":
                return 1
            elif s.kind == "b":
                return 2
            elif r.kind == "c":
                return 3
            if r.n > 1:
                return 4
            elif r.n > 2:
                return 5
            elif r.n > 3:
                return 6
    """) == []


def test_a_string_keyed_dict_of_functions_is_a_candidate():
    assert codes("""
        def a(): ...
        def b(): ...
        def run(name):
            return {"a": a, "b": b, "c": lambda: 1}[name]()
    """) == [("m.py", "STR_DICT_FUNC")]


def test_a_string_keyed_dict_of_values_is_not():
    assert codes("""
        def a(): ...
        D = {"a": 1, "b": 2, "c": a}
    """) == []


def test_a_callable_parameter_fed_from_a_few_functions_is_a_candidate():
    assert codes("""
        from typing import Callable
        def run(x, hook: Callable[[int], int]): ...
        def a(n): ...
        def b(n): ...
        run(1, a)
        run(2, hook=b)
    """) == [("m.py", "CALLABLE_PARAM")]


def test_a_callable_parameter_with_one_function_or_a_lambda_is_not():
    assert codes("""
        from typing import Callable
        def run(x, hook: Callable[[int], int]): ...
        def a(n): ...
        run(1, a)
        run(2, a)
        run(3, lambda n: n)
    """) == []


def test_a_callable_parameter_is_tracked_across_files():
    assert codes("""
        from typing import Callable
        def run(hook: Callable[[int], int]): ...
        """, **{"n.py": """
        def a(n): ...
        def b(n): ...
        run(a)
        run(b)
        """}) == [("m.py", "CALLABLE_PARAM")]


def test_a_reviewed_hit_is_silenced_by_its_comment():
    assert codes("""
        def a(): ...
        def b(): ...
        def c(): ...
        RULES = (a, b, c)  # defunc: ok
    """) == []


def test_text_output_and_the_max_option(tmp_path, capsys):
    (tmp_path / "m.py").write_text("f = lambda i: i.x if i.y else None\n", encoding="utf-8")
    assert detector.main(["m.py"], root=tmp_path) == 0
    assert "m.py:1: LAMBDA_OR_NONE: " in capsys.readouterr().out
    assert detector.main(["m.py", "--max", "1"], root=tmp_path) == 0
    assert detector.main(["m.py", "--max", "0"], root=tmp_path) == 1


def test_json_output(tmp_path, capsys):
    (tmp_path / "m.py").write_text("f = lambda i: i.x if i.y else None\n", encoding="utf-8")
    assert detector.main(["m.py", "--json"], root=tmp_path) == 0
    [hit] = json.loads(capsys.readouterr().out)
    assert (hit["path"], hit["line"], hit["code"]) == ("m.py", 1, "LAMBDA_OR_NONE")


def test_a_syntax_error_is_reported(tmp_path, capsys):
    (tmp_path / "m.py").write_text("def (:\n", encoding="utf-8")
    assert detector.main(["m.py"], root=tmp_path) == 2
    assert capsys.readouterr().err


@pytest.mark.repo
def test_the_script_runs_on_the_package_and_exits_zero():
    done = subprocess.run([sys.executable, str(SCRIPT)], cwd=ROOT, capture_output=True, text=True, check=False)
    assert done.returncode == 0
    assert "candidate(s)" in done.stdout
