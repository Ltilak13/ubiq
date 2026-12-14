"""Verify incremental adoption using the installed release wheel in a fresh repository."""

import json
import os
import re
import subprocess
import sys
import tempfile
import venv
from pathlib import Path
from zipfile import ZipFile

RECORDS = Path(__file__).resolve().parents[1] / "src" / "ubiq" / "features"
FIELD_RE = re.compile(r"^(name|status|requires):[ \t]*(.*?)[ \t]*$", re.MULTILINE)


def read_records(records: Path) -> dict[str, tuple[str, set[str]]]:
    """Each feature's status and requirements, read from its frontmatter.

    Kept independent of the ubiq package so the check does not grade the wheel
    with the wheel's own planner.
    """
    features = {}
    for path in sorted(records.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        if not text.startswith("---\n"):
            raise SystemExit(f"{path.name}: no frontmatter")
        fields = dict(FIELD_RE.findall(text[4:text.index("\n---", 4)]))
        requires = fields.get("requires", "[]")
        if not (requires.startswith("[") and requires.endswith("]")):
            raise SystemExit(f"{path.name}: requires must be a flow list")
        needs = {need.strip() for need in requires[1:-1].split(",") if need.strip()}
        features[fields["name"]] = (fields.get("status", "shipped"), needs)
    return features


def expected_next(records: Path, used: list[str]) -> list[str]:
    """Shipped, unused features whose requirements are all used."""
    return sorted(name for name, (status, needs) in read_records(records).items()
                  if status == "shipped" and name not in used and needs <= set(used))


def check_feature_records(wheel: Path, records: Path) -> None:
    expected = {f"ubiq/features/{record.name}" for record in records.glob("*.md")}
    with ZipFile(wheel) as archive:
        missing = expected.difference(archive.namelist())
    if not expected:
        raise SystemExit(f"No feature records at {records}")
    if missing:
        raise SystemExit(f"{wheel.name} is missing bundled feature records: {', '.join(sorted(missing))}")


def check_adoption(cli: Path, repo: Path, used: list[str], expected: list[str]) -> None:
    subprocess.run([cli, "check"], cwd=repo, check=True)
    result = subprocess.run(
        [cli, "adoption", "--plan", "--next", "--json"], cwd=repo, text=True, stdout=subprocess.PIPE, check=False,
    )
    if result.returncode:
        raise SystemExit(f"ubiq adoption --plan --next failed ({result.returncode}): {result.stdout.strip()}")
    plan = json.loads(result.stdout)
    names = sorted(feature["name"] for feature in plan["features"])
    if plan["used"] != used or names != expected:
        raise SystemExit(
            f"Expected used={used} and next={expected}, got used={plan['used']} and next={names}"
        )
    print(f"With {', '.join(used)} adopted, next steps are {', '.join(names)}", flush=True)


def main(wheel: Path, records: Path = RECORDS) -> None:
    check_feature_records(wheel, records)
    # Keep an inherited source checkout off the installed CLI's import path.
    os.environ.pop("PYTHONPATH", None)
    os.environ.pop("PYTHONHOME", None)
    with tempfile.TemporaryDirectory(prefix="ubiq-release-", dir=os.environ.get("RUNNER_TEMP")) as tmp:
        outside_checkout = Path(tmp)
        environment = outside_checkout / "venv"
        venv.EnvBuilder(with_pip=True).create(environment)
        binaries = environment / "bin"
        subprocess.run(
            [binaries / "python", "-I", "-m", "pip", "install", str(wheel)],
            cwd=outside_checkout, check=True,
        )
        repo = outside_checkout / "repo"
        subprocess.run(["git", "init", "--quiet", repo], cwd=outside_checkout, check=True)
        (repo / "glossary").mkdir()
        (repo / "glossary" / "widget.md").write_text(
            "---\nterm: widget\nns: example\n---\n\nA tracked item.\n", encoding="utf-8",
        )
        config = repo / "ubiq.yaml"
        glossary_config = "glossary: ['glossary/*.md']\n"
        config.write_text(glossary_config, encoding="utf-8")
        used = ["glossary"]
        check_adoption(binaries / "ubiq", repo, used, expected_next(records, used))

        (repo / "glossary.schema.json").write_text(
            '{"type":"object","required":["term"],"properties":{"term":{"type":"string"}}}\n',
            encoding="utf-8",
        )
        config.write_text(
            glossary_config + """schemas:
  - schema: glossary.schema.json
    files: ['glossary/*.md']
    format: frontmatter
""",
            encoding="utf-8",
        )
        used = ["glossary", "frontmatter-schemas"]
        check_adoption(binaries / "ubiq", repo, used, expected_next(records, used))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]) if len(sys.argv) > 2 else RECORDS)
