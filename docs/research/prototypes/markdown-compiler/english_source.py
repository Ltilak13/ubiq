#!/usr/bin/env python3
"""Write the frontmatter of a module record from the English of its Definitions section.

The prototype of decision 0008 (docs/decisions/0008-english-source.md): the English is the only
edited source of a module record, and the frontmatter is derived from it. This script reads the
record's heading, its first paragraph, and its Definitions section, and writes the frontmatter
that compile.py reads. Its grammar covers only the sentences that inventory.md uses, and it adds
no diagnostic code: each error uses a code of compile.py.

Usage:
    python english_source.py MODULE.md...            report diagnostics
    python english_source.py MODULE.md... --write    also write the frontmatter
    python english_source.py MODULE.md... --check    also fail with C015 when the frontmatter is stale
    python english_source.py MODULE.md... --adopt    one time: write the English from hand-written frontmatter

--adopt is for a record that has hand-written frontmatter and no English declaration yet. It writes
the heading, the first paragraph, and the Definitions section from the frontmatter, then marks the
frontmatter as derived. Nothing runs it but a person. It refuses a record that has opted in.

A record opts in with the comment that this script writes on the first line of its frontmatter.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

MARK = "# Derived from the English below by english_source.py. Do not edit it."
HEADER = MARK + "\n# Rewrite it with: python english_source.py RECORD --write"
TABLES = {
    ("Term", "Meaning", "Structure"): "types",
    ("Error", "Meaning"): "errors",
    ("Function", "Kind", "Step phrase", "Takes", "Returns", "Can fail with"): "functions",
}
NAME = r"[a-z][a-z ]*?"
ART = r"(?:a|an)"


@dataclass
class Diag:
    line: int
    code: str
    message: str


class SourceError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def split_list(text: str) -> list[str]:
    """Split "x, y, and z" or "x and y" at the top level, outside parentheses and quotes."""
    parts, depth, quoted, start, i = [], 0, False, 0, 0
    while i < len(text):
        c = text[i]
        if c == '"':
            quoted = not quoted
        elif not quoted and c == "(":
            depth += 1
        elif not quoted and c == ")":
            depth -= 1
        elif not quoted and depth == 0:
            for sep in (", and ", ", or ", ", ", " and ", " or "):
                if text.startswith(sep, i):
                    parts.append(text[start:i])
                    i = start = i + len(sep)
                    break
            else:
                i += 1
                continue
            continue
        i += 1
    parts.append(text[start:])
    return [p.strip() for p in parts]


def plural_of(word: str, names: set[str]) -> str | None:
    return word[:-1] if word.endswith("s") and word[:-1] in names else None


class Source:
    """The English of one module record, read into the frontmatter that compile.py reads."""

    def __init__(self, text: str):
        self.lines = text.splitlines()
        self.diags: list[Diag] = []
        if self.lines[:1] != ["---"] or "---" not in self.lines[1:]:
            raise SourceError("C012", "the record has no frontmatter block to write")
        self.fm_end = self.lines.index("---", 1)
        self.type_names: set[str] = set()
        self.types: dict[str, dict] = {}

    def err(self, line: int, code: str, message: str) -> None:
        self.diags.append(Diag(line, code, message))

    def current(self) -> str:
        return "\n".join(self.lines[1:self.fm_end])

    def opted_in(self) -> bool:
        return self.lines[1:2] == [MARK]

    # ---- the record around the Definitions section ----------------------
    def heading(self) -> tuple[int, str] | None:
        for i in range(self.fm_end + 1, len(self.lines)):
            if self.lines[i].startswith("# "):
                return i, self.lines[i][2:].strip()
        return None

    def blocks(self, start: int, stop: int) -> list[tuple[int, str, list[str]]]:
        """Paragraphs and tables between two line indexes, with the 1-based line of each."""
        out: list[tuple[int, str, list[str]]] = []
        i = start
        while i < stop:
            line = self.lines[i].strip()
            if not line or line.startswith("<!--"):
                i += 1
                continue
            kind = "table" if line.startswith("|") else "paragraph"
            first, body = i + 1, []
            while i < stop and self.lines[i].strip() and (self.lines[i].strip().startswith("|") == (kind == "table")):
                body.append(self.lines[i].strip())
                i += 1
            out.append((first, kind, body))
        return out

    def section(self, title: str) -> tuple[int, int] | None:
        start = next((i for i, line in enumerate(self.lines) if line.strip() == f"## {title}"), None)
        if start is None:
            return None
        stop = next((i for i in range(start + 1, len(self.lines)) if self.lines[i].startswith("## ")), len(self.lines))
        return start + 1, stop

    # ---- sentences -------------------------------------------------------
    def ref(self, name: str) -> dict:
        if name not in self.type_names:
            raise SourceError("C009", f'"{name}" is not a type in the Term column')
        return {"$ref": name}

    def field(self, text: str, params: bool = False) -> tuple[str, dict]:
        m = re.fullmatch(rf"{ART} ({NAME})", text)
        if m:
            return m.group(1), self.ref(m.group(1))
        m = re.fullmatch(rf"({NAME}) \({ART} ({NAME}) for each ({NAME})\)", text)
        if m and not params:
            return m.group(1), {"type": "object", "propertyNames": self.ref(m.group(3)),
                                "additionalProperties": self.ref(m.group(2))}
        m = re.fullmatch(rf"({NAME}) \(a list of ({NAME})\)", text)
        if m and not params:
            item = plural_of(m.group(2), self.type_names)
            if item is None:
                raise SourceError("C009", f'"{m.group(2)}" is not the plural of a type in the Term column')
            return m.group(1), {"type": "array", "items": {"$ref": item}}
        m = re.fullmatch(rf"({NAME}) \({ART} ({NAME})\)", text)
        if m:
            return m.group(1), self.ref(m.group(2))
        form = '"a <type>" or "<name> (a <type>)"' if params else \
            '"a <type>", "<name> (a <type>)", "<name> (a <type> for each <type>)", or "<name> (a list of <types>)"'
        raise SourceError("C003", f'"{text}" is not a field the language can read. Write {form}.')

    def fields(self, text: str) -> dict:
        props = dict(self.field(part) for part in split_list(text))
        return {"type": "object", "required": list(props), "properties": props}

    def structure(self, term: str, text: str) -> dict:
        subject = rf"{ART} {re.escape(term)}"
        if not re.match(rf"(?i){subject} (is|has|also) ", text):
            raise SourceError("C009", f'the structure of "{term}" does not start with "a {term}"')
        rest = re.sub(rf"(?i)^{subject} ", "", text)
        simple = {
            "is text.": {"type": "string"},
            "is text that is not empty.": {"type": "string", "minLength": 1},
            "is a whole number.": {"type": "integer"},
        }
        if rest in simple:
            return {"schema": simple[rest]}
        m = re.fullmatch(r"is a whole number that is (\d+) or more\.", rest)
        if m:
            return {"schema": {"type": "integer", "minimum": int(m.group(1))}}
        m = re.fullmatch(r"has (.+)\.", rest)
        if m:
            return {"schema": self.fields(m.group(1))}
        m = re.fullmatch(rf"is {ART} ({NAME})\. (?i:{subject}) also has (.+)\.", rest)
        if m:
            if m.group(1) not in self.type_names:
                raise SourceError("C009", f'"{term}" is a "{m.group(1)}", which is not a type in the Term column')
            return {"extends": m.group(1), "schema": self.fields(m.group(2))}
        m = re.fullmatch(r"is ([a-z_-]+(?:(?:, | or |, or )[a-z_-]+)+)\.", rest)
        if m:
            return {"schema": {"enum": split_list(m.group(1))}}
        raise SourceError("C003", f'"{text}" is not a structure the language can read. Patterns: is text | '
                                  "is text that is not empty | is a whole number that is <n> or more | "
                                  "has <fields> | is a <type>. A <term> also has <fields> | is <value> or <value>")

    # ---- tables ----------------------------------------------------------
    @staticmethod
    def cells(row: str) -> list[str]:
        return [c.strip() for c in row.strip().strip("|").split("|")]

    def table(self, line: int, rows: list[str], out: dict) -> None:
        header = tuple(self.cells(rows[0]))
        kind = TABLES.get(header)
        if kind is None:
            self.err(line, "C003", f"a table with the columns {', '.join(header)} is not a Definitions table. Tables: "
                     + "; ".join(", ".join(h) for h in TABLES))
            return
        for n, row in enumerate(rows[2:], start=line + 2):
            cells = self.cells(row)
            if len(cells) != len(header) or not all(cells):
                padded = cells + [""] * (len(header) - len(cells))
                missing = [h for h, c in zip(header, padded) if not c]
                self.err(n, "C012", f"the row needs {', '.join(missing) or 'one cell for each column'}")
                continue
            try:
                getattr(self, f"row_{kind}")(cells, out[kind])
            except SourceError as e:
                self.err(n, e.code, str(e))

    def row_types(self, cells: list[str], types: dict) -> None:
        term, means, structure = cells
        types[term] = {"means": means, **self.structure(term, structure)}

    def row_errors(self, cells: list[str], errors: dict) -> None:
        errors[cells[0]] = cells[1]

    def row_functions(self, cells: list[str], functions: dict) -> None:
        name, kind, phrase, takes, returns, fails = cells
        if kind not in ("action", "query"):
            raise SourceError("C003", f'"{kind}" is not a kind of function. Kinds: action, query')
        phrase = phrase.strip("`")
        fields = [] if takes == "nothing" else [self.field(p, params=True) for p in split_list(takes)]
        params = {f: s["$ref"] for f, s in fields}
        entry: dict = {"kind": kind, "phrase": phrase, "params": params}
        if kind == "query":
            m = re.fullmatch(rf"{ART} ({NAME})", returns)
            if returns == "nothing":
                raise SourceError("C012", f'query "{name}" needs a type in the Returns column')
            if not m:
                raise SourceError("C003", f'"{returns}" is not a result the language can read. Write "a <type>".')
            entry["result"] = self.ref(m.group(1))["$ref"]
        elif returns != "nothing":
            raise SourceError("C003", f'action "{name}" changes the state and returns nothing. Write "nothing".')
        if fails != "nothing":
            errors = split_list(fails)
            unknown = [e for e in errors if e not in self.errors]
            if unknown:
                raise SourceError("C009", f'"{unknown[0]}" is not an error in the Error table')
            entry["errors"] = errors
        slots = set(re.findall(r"\{([a-z][a-z ]*)\}", phrase))
        expected = set(params) | ({"result"} if kind == "query" else set())
        if slots != expected:
            raise SourceError("C016", f'the phrase of "{name}" has slots {sorted(slots)}, '
                                      f"but the function has {sorted(expected)}")
        functions[name] = entry

    # ---- paragraphs ------------------------------------------------------
    def paragraph(self, line: int, text: str, out: dict) -> None:
        m = re.fullmatch(rf"The state of the module is {ART} ({NAME})\.", text)
        if m:
            if m.group(1) not in self.type_names:
                self.err(line, "C009", f'the state "{m.group(1)}" is not a type in the Term column')
            out["state"] = m.group(1)
            return
        m = re.fullmatch(rf"The ({NAME}) is {ART} ({NAME}) with (.+)\.", text)
        if m:
            try:
                out["instances"][m.group(1)] = self.instance(m.group(2), m.group(3))
            except SourceError as e:
                self.err(line, e.code, str(e))
            return
        self.err(line, "C003", f'"{text}" is not a definition the language can read. Patterns: '
                 "The state of the module is a <type>. | The <name> is a <type> with <values>.")

    def props(self, t: str) -> dict:
        entry = self.types.get(t, {})
        parent = self.props(entry["extends"]) if "extends" in entry else {}
        return {**parent, **entry.get("schema", {}).get("properties", {})}

    def instance(self, t: str, text: str) -> dict:
        props = self.props(t)
        if not props:
            raise SourceError("C009", f'"{t}" is not a type with fields')
        value: dict = {}
        for part in split_list(text):
            m = re.fullmatch(rf'(-?\d+) ({NAME}) of "([^"]*)"', part)
            if m:
                if props.get(m.group(2), {}).get("type") != "object":
                    raise SourceError("C009", f'a {t} has no map named "{m.group(2)}"')
                value.setdefault(m.group(2), {})[m.group(3)] = int(m.group(1))
                continue
            m = re.fullmatch(rf"no ({NAME})", part)
            if m:
                if props.get(m.group(1), {}).get("type") not in ("array", "object"):
                    raise SourceError("C009", f'a {t} has no list or map named "{m.group(1)}"')
                value[m.group(1)] = [] if props[m.group(1)]["type"] == "array" else {}
                continue
            raise SourceError("C003", f'"{part}" is not a value the language can read. Write '
                                      '"<number> <map> of "<key>"" or "no <list>".')
        missing = [f for f in props if f not in value]
        if missing:
            raise SourceError("C012", f'a {t} needs {", ".join(missing)}')
        return {"type": t, "value": value}

    # ---- the whole record ------------------------------------------------
    def derive(self) -> dict | None:
        head = self.heading()
        if head is None:
            self.err(self.fm_end + 2, "C012", 'the record needs a "# <module name>" heading')
            return None
        at, title = head
        out: dict = {"name": "-".join(title.lower().split())}
        nxt = next((i for i in range(at + 1, len(self.lines)) if self.lines[i].startswith("#")), len(self.lines))
        paras = [b for b in self.blocks(at + 1, nxt) if b[1] == "paragraph"]
        if not paras:
            self.err(at + 1, "C012", "the module needs a summary: the first paragraph after its heading")
        else:
            out["summary"] = " ".join(paras[0][2])
        where = self.section("Definitions")
        if where is None:
            self.err(at + 1, "C012", 'the module needs a "## Definitions" section')
            return None
        blocks = self.blocks(*where)
        for line, kind, body in blocks:
            if kind == "table" and TABLES.get(tuple(self.cells(body[0]))) == "types":
                self.type_names |= {self.cells(r)[0] for r in body[2:] if self.cells(r)[0]}
        out.update(state=None, types=self.types, errors={}, functions={}, instances={})
        self.errors = out["errors"]
        order = list(TABLES.values())
        tables = [b for b in blocks if b[1] == "table"]
        for line, _, body in sorted(tables, key=lambda b: order.index(TABLES.get(tuple(self.cells(b[2][0])), "types"))):
            self.table(line, body, out)
        for line, kind, body in blocks:
            if kind == "paragraph":
                self.paragraph(line, " ".join(body), out)
        if out["state"] is None:
            self.err(where[0], "C012", 'the module needs a state: "The state of the module is a <type>."')
        if not out["instances"]:
            del out["instances"]
        return None if self.diags else out


class _Dumper(yaml.SafeDumper):
    """Writes a short collection of scalars on one line, as a person would, and the rest as blocks."""


def _flow(data: dict | list) -> bool:
    values = data.values() if isinstance(data, dict) else data
    if any(isinstance(v, (dict, list)) for v in values):
        return False
    return len(yaml.safe_dump(data, default_flow_style=True, sort_keys=False, width=1000)) <= 60


_Dumper.add_representer(dict, lambda d, data: d.represent_mapping("tag:yaml.org,2002:map", data.items(), _flow(data)))
_Dumper.add_representer(list, lambda d, data: d.represent_sequence("tag:yaml.org,2002:seq", data, _flow(data)))


def render(fm: dict) -> str:
    """The frontmatter block for a derived dict: a header that names this script, then YAML."""
    body = yaml.dump(fm, Dumper=_Dumper, sort_keys=False, width=1000, allow_unicode=True)
    return HEADER + "\n" + body.rstrip("\n")


# ---- the English of a frontmatter, for a record that adopts the English source ------------------
def article(word: str) -> str:
    return ("an " if word[0] in "aeiou" else "a ") + word


def join(parts: list[str], word: str = "and") -> str:
    return "" if not parts else parts[0] if len(parts) == 1 else f"{parts[0]} {word} {parts[1]}" if len(parts) == 2 \
        else f"{', '.join(parts[:-1])}, {word} {parts[-1]}"


def field_text(name: str, spec: dict) -> str:
    if "$ref" in spec:
        return article(name) if name == spec["$ref"] else f"{name} ({article(spec['$ref'])})"
    if spec["type"] == "array":
        return f"{name} (a list of {spec['items']['$ref']}s)"
    return f"{name} ({article(spec['additionalProperties']['$ref'])} for each {spec['propertyNames']['$ref']})"


def structure_text(term: str, entry: dict) -> str:
    schema, subject = entry["schema"], article(term).capitalize()
    if "enum" in schema:
        return f"{subject} is {join(schema['enum'], 'or')}."
    if schema["type"] == "string":
        return f"{subject} is text{' that is not empty' if schema.get('minLength') else ''}."
    if schema["type"] == "integer":
        return f"{subject} is a whole number" + (f" that is {schema['minimum']} or more." if "minimum" in schema else ".")
    has = f"has {join([field_text(f, s) for f, s in schema['properties'].items()])}."
    if "extends" in entry:
        return f"{subject} is {article(entry['extends'])}. {subject} also {has}"
    return f"{subject} {has}"


def instance_text(name: str, inst: dict) -> str:
    values = []
    for field, value in inst["value"].items():
        values += [f'{n} {field} of "{key}"' for key, n in value.items()] if value else [f"no {field}"]
    return f"The {name} is {article(inst['type'])} with {join(values)}."


def declaration(fm: dict) -> tuple[str, str, list[str]]:
    """The heading, the first paragraph, and the Definitions lines that read back into this frontmatter."""
    lines = [f"The state of the module is {article(fm['state'])}.", "",
             "| Term | Meaning | Structure |", "| --- | --- | --- |",
             *[f"| {t} | {e['means']} | {structure_text(t, e)} |" for t, e in fm["types"].items()], "",
             "| Error | Meaning |", "| --- | --- |", *[f"| {e} | {m} |" for e, m in fm["errors"].items()], "",
             "| Function | Kind | Step phrase | Takes | Returns | Can fail with |", "| --- | --- | --- | --- | --- | --- |"]
    for name, fn in fm["functions"].items():
        takes = join([field_text(f, {"$ref": t}) for f, t in fn["params"].items()]) or "nothing"
        returns = article(fn["result"]) if "result" in fn else "nothing"
        lines.append(f"| {name} | {fn['kind']} | `{fn['phrase']}` | {takes} | {returns} | "
                     f"{', '.join(fn.get('errors', [])) or 'nothing'} |")
    for name, inst in fm.get("instances", {}).items():
        lines += ["", instance_text(name, inst)]
    return " ".join(fm["name"].split("-")).capitalize(), fm["summary"], lines


def adopt(text: str) -> str:
    """Write the English of a record from its frontmatter, and mark the frontmatter as derived."""
    src = Source(text)
    fm = yaml.safe_load(src.current())
    title, summary, defs = declaration(fm)
    lines, head = src.lines, src.heading()
    if head is None:
        lines[src.fm_end + 1:src.fm_end + 1] = ["", f"# {title}", "", summary]
        src = Source("\n".join(lines))
        head = src.heading()
    at = head[0]
    where = src.section("Definitions")
    if where is None:
        nxt = next((i for i in range(at + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
        lines[nxt:nxt] = ["## Definitions", "", *defs, ""]
    else:
        lines[where[0]:where[1]] = ["", *defs, ""]
    nxt = next((i for i in range(at + 1, len(lines)) if lines[i].startswith("#")), len(lines))
    paras = [b for b in src.blocks(at + 1, nxt) if b[1] == "paragraph"]
    if paras:
        lines[paras[0][0] - 1:paras[0][0] - 1 + len(paras[0][2])] = [summary]
    else:
        lines[at + 1:at + 1] = ["", summary]
    lines[at] = f"# {title}"
    lines[1:src.fm_end] = [render(fm)]
    return "\n".join(lines) + "\n"


def derive(text: str) -> tuple[dict | None, list[Diag]]:
    try:
        src = Source(text)
    except SourceError as e:
        return None, [Diag(1, e.code, str(e))]
    return src.derive(), src.diags


def is_english_source(text: str) -> bool:
    try:
        return Source(text).opted_in()
    except SourceError:
        return False


def sync(path: Path, mode: str) -> tuple[bool, list[str]]:
    """Derive the frontmatter of one record. Write it, check it, or only report diagnostics."""
    text = path.read_text()
    fm, diags = derive(text)
    notes = [f"{path}:{d.line}: {d.code} error: {d.message}" for d in diags]
    if fm is None:
        return False, notes
    src = Source(text)
    block = render(fm)
    if block == src.current():
        return True, notes
    if mode == "write":
        path.write_text("\n".join(["---", block, *src.lines[src.fm_end:]]) + "\n")
        return True, [*notes, f"wrote the frontmatter of {path}"]
    if mode == "check":
        return False, [*notes, f"{path}:2: C015 error: the frontmatter does not match its English. "
                              "The frontmatter is derived, so do not edit it: edit the English, "
                              "then run english_source.py --write."]
    return True, notes


def adopt_all(paths: list[Path]) -> int:
    for path in paths:
        text = path.read_text()
        if is_english_source(text):
            print(f"{path}: the frontmatter is derived already. Edit the English and run --write.")
            return 1
        try:
            path.write_text(adopt(text))
        except (SourceError, yaml.YAMLError, KeyError) as e:
            print(f"{path}:1: C012 error: cannot write the English: {e}")
            return 1
        print(f"wrote the English of {path} from its frontmatter")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("modules", type=Path, nargs="+")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    group.add_argument("--adopt", action="store_true")
    a = ap.parse_args(argv)
    if a.adopt:
        return adopt_all(a.modules)
    mode = "write" if a.write else "check" if a.check else ""
    ok = True
    for path in a.modules:
        good, notes = sync(path, mode)
        ok &= good
        if notes:
            print("\n".join(notes))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
