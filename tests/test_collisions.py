"""`ubiq impact --collisions`: open pull requests that touch the same feature, symbol, or diagnostic code (decision 0004)."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from conftest import git
from test_feature_impact import feature, repository  # noqa: F401
from test_sync import Fake

from ubiq.cli import main
from ubiq.collisions import Footprint, cmd_collisions, collide

ROOT = Path(__file__).resolve().parents[1]
PULLS = ("GET", "https://api.github.com/repos/o/r/pulls?state=open&per_page=100&page=1")


def open_pull(root: Path, number: int, files: dict[str, str], parent: dict | None = None) -> dict:
    """Commit `files` on a new branch from main, or from the branch of `parent`, and describe the pull request."""
    base = parent["head"]["sha"] if parent else git(root, "rev-parse", "main")
    git(root, "checkout", "-q", "-b", f"pr{number}", base)
    for name, text in files.items():
        (root / name).write_text(text)
    git(root, "add", "-A")
    git(root, "commit", "-qm", f"change {number}")
    sha = git(root, "rev-parse", "HEAD")
    git(root, "checkout", "-q", "main")
    return {"number": number, "head": {"sha": sha}, "base": {"sha": base}}


def count(value: int) -> dict[str, str]:
    return {"src/demo/base.py": f"def count() -> int:\n    return {value}\n"}


def codes(name: str, code: str) -> dict[str, str]:
    return {f"features/{name}.md": feature(name).replace("codes: []", f"codes: [{code}]")}


def report(root: Path, pulls: list[dict], monkeypatch, capsys, fetch: bool = False) -> dict:
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    args = SimpleNamespace(root=str(root), repo="o/r", json=True, markdown=False, fetch=fetch)
    assert cmd_collisions(args, Fake({PULLS: pulls})) == 0
    return json.loads(capsys.readouterr().out)


def test_two_pull_requests_adding_the_same_code_are_reported_with_both_numbers(repository, monkeypatch, capsys):  # noqa: F811
    pulls = [open_pull(repository, 7, codes("lonely", "E901")),
             open_pull(repository, 9, codes("user", "E901")),
             open_pull(repository, 8, codes("core", "E902"))]
    found = report(repository, pulls, monkeypatch, capsys)
    assert found["collisions"] == [{"pulls": [7, 9], "kind": "code", "item": "E901"}]
    assert found["compared"] == [7, 8, 9]


def test_shared_features_and_symbols_are_reported_with_the_shared_item_named(repository, monkeypatch, capsys):  # noqa: F811
    pulls = [open_pull(repository, 3, count(2)), open_pull(repository, 4, count(3)),
             open_pull(repository, 5, {"src/demo/user.py": "def total() -> int:\n    return 5\n"})]
    found = report(repository, pulls, monkeypatch, capsys)
    assert found["collisions"] == [{"pulls": [3, 4], "kind": "feature", "item": "feature:core"},
                                   {"pulls": [3, 4], "kind": "symbol", "item": "demo.base.count"}]


def test_a_pull_request_stacked_on_another_does_not_collide_with_it(repository, monkeypatch, capsys):  # noqa: F811
    first = open_pull(repository, 3, count(2))
    second = open_pull(repository, 4, count(3), parent=first)
    third = open_pull(repository, 5, count(4))
    found = report(repository, [first, second, third], monkeypatch, capsys)
    # #4 contains the change of #3, so only the pull request that is on neither collides with both
    assert {tuple(c["pulls"]) for c in found["collisions"]} == {(3, 5), (4, 5)}


def test_a_pull_request_whose_commits_are_missing_is_named_and_skipped(repository, monkeypatch, capsys):  # noqa: F811
    pulls = [open_pull(repository, 3, count(2)), {"number": 6, "head": {"sha": "0" * 40}, "base": {"sha": "1" * 40}}]
    found = report(repository, pulls, monkeypatch, capsys)
    assert found["compared"] == [3] and found["collisions"] == []
    assert "--fetch" in found["skipped"]["6"]


def test_fetch_brings_in_the_commits_of_pull_requests_the_checkout_lacks(repository, tmp_path, monkeypatch, capsys):  # noqa: F811
    pulls = [open_pull(repository, 3, count(2)), open_pull(repository, 4, count(3))]
    git(repository, "config", "uploadpack.allowAnySHA1InWant", "true")
    clone = tmp_path / "clone"
    git(tmp_path, "clone", "-q", "--single-branch", "--branch", "main", f"file://{repository}", str(clone))
    assert git(clone, "branch", "--all", "--list", "*pr3*") == ""
    assert report(clone, pulls, monkeypatch, capsys)["compared"] == []
    found = report(clone, pulls, monkeypatch, capsys, fetch=True)
    assert [c["item"] for c in found["collisions"]] == ["feature:core", "demo.base.count"]


def test_the_report_reads_as_text_and_markdown_and_never_fails_without_github(repository, monkeypatch, capsys):  # noqa: F811
    pulls = [open_pull(repository, 3, count(2)), open_pull(repository, 4, count(3))]
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    for markdown in (False, True):
        args = SimpleNamespace(root=str(repository), repo="o/r", json=False, markdown=markdown, fetch=False)
        assert cmd_collisions(args, Fake({PULLS: pulls})) == 0
        out = capsys.readouterr().out
        assert ("| #3 and #4 | symbol | `demo.base.count` |" if markdown else "#3 #4  symbol demo.base.count") in out
    monkeypatch.delenv("GITHUB_TOKEN")
    assert cmd_collisions(SimpleNamespace(root=str(repository), repo="o/r", json=False, markdown=False, fetch=False)) == 0
    captured = capsys.readouterr()
    assert captured.out == "" and "GITHUB_TOKEN" in captured.err
    assert main(["impact", "--collisions", "--root", str(repository)]) == 0
    assert "GITHUB_TOKEN" in capsys.readouterr().err
    for argv in (["--fetch"], ["--repo", "o/r", "--since", "main"], ["--markdown"], []):
        assert main(["impact", "--root", str(repository), *argv]) == 2
        assert capsys.readouterr().err.startswith("error: ")


def test_footprints_that_share_nothing_do_not_collide():
    a = Footprint(1, frozenset({"feature:a"}), frozenset({"x.f"}), frozenset({"E1"}))
    b = Footprint(2, frozenset({"feature:b"}), frozenset({"x.g"}), frozenset({"E2"}))
    assert collide([a, b]) == []
    assert [c.kind for c in collide([a, Footprint(3, a.features, a.symbols, a.codes)])] == ["code", "feature", "symbol"]


@pytest.mark.repo
def test_ci_and_the_scheduled_drift_job_report_the_collisions_without_failing():
    workflows = {name: yaml.safe_load((ROOT / f".github/workflows/{name}.yml").read_text())
                 for name in ("ci", "github-sync")}
    for name, job in (("ci", "coverage"), ("github-sync", "drift")):
        steps = workflows[name]["jobs"][job]["steps"]
        [index] = [i for i, step in enumerate(steps) if "ubiq impact --collisions" in step.get("run", "")]
        step = steps[index]
        assert "--markdown" in step["run"] and '"$GITHUB_STEP_SUMMARY"' in step["run"]
        assert step["continue-on-error"] is True
        assert step["env"]["GITHUB_TOKEN"] == "${{ github.token }}"
        assert "--fetch" in step["run"]
        assert step.get("with", {}).get("fetch-depth", 0) == 0
        assert steps[0]["with"]["fetch-depth"] == 0


def test_the_ci_collisions_step_times_out_well_before_the_coverage_job_does():
    job = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())["jobs"]["coverage"]
    [step] = [s for s in job["steps"] if "ubiq impact --collisions" in s.get("run", "")]
    assert step["timeout-minutes"] <= job["timeout-minutes"] - 3


def test_one_commit_that_cannot_be_fetched_skips_only_its_own_pull_request(repository, tmp_path, monkeypatch, capsys):  # noqa: F811
    pulls = [open_pull(repository, 3, count(2)), open_pull(repository, 4, count(3)), open_pull(repository, 5, count(4))]
    pulls[2]["head"]["sha"] = "0" * 40  # a head that origin does not have
    git(repository, "config", "uploadpack.allowAnySHA1InWant", "true")
    clone = tmp_path / "clone"
    git(tmp_path, "clone", "-q", "--single-branch", "--branch", "main", f"file://{repository}", str(clone))
    found = report(clone, pulls, monkeypatch, capsys, fetch=True)
    assert [c["item"] for c in found["collisions"]] == ["feature:core", "demo.base.count"]
    assert set(found["skipped"]) == {"5"}


def count_builds(monkeypatch) -> list[Path]:
    """Every root that `collisions` builds, in order."""
    from ubiq import collisions
    built: list[Path] = []
    real = collisions.build

    def counting(root, *args, **kwargs):
        built.append(root)
        return real(root, *args, **kwargs)
    monkeypatch.setattr(collisions, "build", counting)
    return built


def test_pull_requests_that_share_a_merge_base_build_it_once(repository, monkeypatch, capsys):  # noqa: F811
    pulls = [open_pull(repository, 3, count(2)), open_pull(repository, 4, count(3)),
             open_pull(repository, 5, {"src/demo/user.py": "def total() -> int:\n    return 5\n"})]
    built = count_builds(monkeypatch)
    found = report(repository, pulls, monkeypatch, capsys)
    assert len(built) == 1 + 3  # the shared base, then each head
    assert found["compared"] == [3, 4, 5]


def test_a_shared_base_gives_each_pull_request_the_footprint_it_has_alone(repository, monkeypatch):  # noqa: F811
    from ubiq import collisions
    from ubiq.revision import Baseline, resolve_baseline
    pulls = [open_pull(repository, 3, count(2)), open_pull(repository, 4, count(3)),
             open_pull(repository, 5, codes("lonely", "E901"))]
    pulls = [{"number": p["number"], "head": p["head"]["sha"], "base": p["base"]["sha"]} for p in pulls]
    prints, _, skipped = collisions.measure(repository, pulls)
    top = resolve_baseline(repository, "HEAD")
    alone = [collisions.footprint(p["number"], Baseline(p["base"], p["base"], top.toplevel, top.prefix), p["head"])
             for p in pulls]
    assert skipped == {} and prints == alone
    assert {p.number: p.items() for p in prints}[5]["code"] == {"E901"}


def measured(root, pulls, monkeypatch, scanning: bool | None = None):
    """The footprints of `pulls` and the roots built to get them; `scanning` forces what `scans` answers."""
    from ubiq import collisions
    flat = [{"number": p["number"], "head": p["head"]["sha"], "base": p["base"]["sha"]} for p in pulls]
    with monkeypatch.context() as patch:
        built = count_builds(patch)
        if scanning is not None:
            patch.setattr(collisions.BaseSide, "scans", lambda self, prefix, changed: scanning)
        prints, _, skipped = collisions.measure(root, flat)
    assert skipped == {}
    return prints, built


UNSCANNED = {"scripts-notes.txt": "nothing here is read by ubiq\n", ".github-ci.yml": "on: push\n"}


def test_a_pull_request_that_changes_no_scanned_file_builds_nothing_and_has_no_footprint(repository, monkeypatch):  # noqa: F811
    pulls = [open_pull(repository, 3, UNSCANNED)]
    prints, built = measured(repository, pulls, monkeypatch)
    assert prints == [Footprint(3)] and built == []


def test_skipping_unscanned_pull_requests_gives_the_footprints_of_building_all_of_them(repository, monkeypatch):  # noqa: F811
    pulls = [open_pull(repository, 3, UNSCANNED), open_pull(repository, 4, count(3)),
             open_pull(repository, 5, {**UNSCANNED, **codes("lonely", "E901")}),
             open_pull(repository, 6, count(4))]
    skipping, built = measured(repository, pulls, monkeypatch)
    everything, all_built = measured(repository, pulls, monkeypatch, scanning=True)
    assert skipping == everything
    assert len(built) == len(all_built) - 1  # only pull request 3 is not built, its base is shared
    assert [p.number for p in skipping if p == Footprint(p.number)] == [3]


def test_a_diagnostic_code_added_in_a_file_ubiq_does_not_scan_is_still_a_footprint_item(repository, monkeypatch):  # noqa: F811
    pulls = [open_pull(repository, 3, {"scripts-notes.txt": "+ x\n    Code('E907', 'a new one')\n"})]
    skipping, _ = measured(repository, pulls, monkeypatch)
    everything, _ = measured(repository, pulls, monkeypatch, scanning=True)
    assert skipping == everything


@pytest.mark.repo
def test_a_slow_collision_step_times_out_before_the_job_and_says_so():
    job = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())["jobs"]["coverage"]
    [step] = [s for s in job["steps"] if "ubiq impact --collisions" in s.get("run", "")]
    assert step["timeout-minutes"] < job["timeout-minutes"]
    [notice] = [s for s in job["steps"] if step["id"] in s.get("if", "")]
    assert notice["if"] == f"steps.{step['id']}.outcome != 'success'"
    assert "GITHUB_STEP_SUMMARY" in notice["run"] and "not compared" in notice["run"]
    assert job["steps"].index(notice) == job["steps"].index(step) + 1


def test_the_records_a_footprint_reads_are_the_records_of_the_full_symbol_analysis(repository):  # noqa: F811
    from ubiq import collisions
    from ubiq.build import build
    built = build(repository)
    assert built.symbols().records and collisions._records(built).records == built.symbols().records
    assert collisions._records(built).uses == ()


def test_measuring_merge_bases_at_once_gives_the_footprints_of_measuring_them_one_at_a_time(repository, monkeypatch):  # noqa: F811
    from ubiq import collisions
    first = open_pull(repository, 3, count(2))
    pulls = [first, open_pull(repository, 4, count(3)), open_pull(repository, 5, codes("lonely", "E901"), first),
             open_pull(repository, 6, UNSCANNED)]
    flat = [{"number": p["number"], "head": p["head"]["sha"], "base": p["base"]["sha"]} for p in pulls]
    assert len({p["base"] for p in flat}) == 2  # a stacked pull request has the base of its own
    assert collisions.measure(repository, flat, jobs=3) == collisions.measure(repository, flat, jobs=1)
    assert main(["impact", "--root", str(repository), "--jobs", "2"]) == 2
