"""The README opens with one plain sentence that says what ubiq does."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_readme_opens_with_a_single_sentence_statement():
    lines = (ROOT / "README.md").read_text().splitlines()
    assert lines[0] == "# ubiq"
    assert lines[1] == ""
    paragraph = []
    for line in lines[2:]:
        if not line.strip():
            break
        paragraph.append(line)
    sentence = " ".join(paragraph)
    assert sentence.startswith("Ubiq "), "state what ubiq does, not an instruction"
    assert sentence.endswith(".")
    assert not re.search(r"[.!?](\s|$)", sentence[:-1]), "one sentence only"
    assert "*" not in sentence and "[" not in sentence, "plain text, no markup"
    assert len(sentence.split()) <= 35
