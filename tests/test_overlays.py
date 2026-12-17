"""A skill declares its README entry and routes in its own frontmatter, so it needs no overlay."""

import shutil
from pathlib import Path

from test_field_values import check

ROOT = Path(__file__).resolve().parents[1]
START = "<!-- ubiq:readme:start -->\n"
END = "<!-- ubiq:readme:end -->\n"
SKILL = ("---\nname: {name}\ndescription: Keeps {name} honest.\nreadme: root\n"
         "routes: [skill:other]\n---\n\n# {name}\n")
CONFIG = ('glossary: [{glob: "skills/*/SKILL.md", term_field: name, ns: skill}]\n'
          'docs: ["README.md", "skills/**/*.md"]\nref_fields: [uses, routes]\n'
          'schemas:\n  - schema: ".ubiq/schemas/skill.yaml"\n'
          '    files: ["skills/*/SKILL.md"]\n    format: frontmatter\n')


def repo(tmp_path, readme):
    shutil.copytree(ROOT / ".ubiq" / "schemas", tmp_path / ".ubiq" / "schemas")
    (tmp_path / "ubiq.yaml").write_text(CONFIG)
    for name in ("other", "new"):
        path = tmp_path / "skills" / name / "SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_text(SKILL.format(name=name).replace("routes: [skill:other]\n", "")
                        if name == "other" else SKILL.format(name=name))
    (tmp_path / "README.md").write_text(readme)


def test_a_skill_without_an_overlay_is_listed_in_the_readme(tmp_path, capsys):
    entries = "".join(f"- **{n}**: [Keeps {n} honest.](skills/{n}/SKILL.md#description)\n"
                      for n in ("other", "new"))
    repo(tmp_path, START + entries + END)
    status, diags = check(tmp_path, capsys)
    assert status == 0, diags
    assert not (tmp_path / ".ubiq" / "overlays").exists()

    # Its own `readme: root` still requires the entry, and `routes:` is still a reference.
    (tmp_path / "README.md").write_text(START + entries.splitlines(True)[0] + END)
    status, diags = check(tmp_path, capsys)
    assert status == 1
    [diag] = [d for d in diags if d["code"] == "E015"]
    assert diag["file"] == "skills/new/SKILL.md"

    (tmp_path / "skills" / "new" / "SKILL.md").write_text(
        SKILL.format(name="new").replace("skill:other", "skill:missing"))
    (tmp_path / "README.md").write_text(START + entries + END)
    status, diags = check(tmp_path, capsys)
    assert status == 1
    assert any("missing" in d["message"] for d in diags), diags
