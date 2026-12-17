---
term: catalog
ns: core
id: UB-8
---

A JSON or YAML inventory of [terms](term.md) that is not itself a glossary. Each entry
must resolve to a [glossary record](glossary-record.md) (E006). Optional `cover` globs require
every matching record to appear in the inventory (E007). Use this for files
like `plugin.json` that list a promoted set — do not glob them as records, or
they duplicate the real defining files.

A catalog may name a `glob` instead of a hand-kept list: every file the glob matches is
listed by definition, so a new file needs no catalog edit. A hand-written `file` beside a
glob keeps the entries for exceptions, and a glob that matches no file is an error.
