# Architecture

This page says how the code in [src/ubiq](../src/ubiq) is laid out, for someone who
is about to change it. [Module map](module-map.md) draws every import between the
modules, so this page does not list them. [What ubiq makes checkable](checkable-prose.md)
gives the reasons for the design.

## The load path

A command such as `ubiq check` reads a repository in this order. The thick outlines in
the module map mark the same path.

1. [config.py](../src/ubiq/config.py) validates `ubiq.yaml` into one typed `Config`
   before any file is discovered.
2. [records.py](../src/ubiq/records.py) parses one glossary record, and
   [glossary.py](../src/ubiq/glossary.py) loads every record that the glossary rules and
   overlays select.
3. [schemas.py](../src/ubiq/schemas.py) validates frontmatter against the JSON Schemas
   that `ubiq.yaml` binds to files.
4. [index.py](../src/ubiq/index.py) reads and parses each file once for one command.
   Every later step reads through the same `Index`.
5. [build.py](../src/ubiq/build.py) builds the repository and the repositories it
   composes into a `Build`, then runs every check over it.
6. The checks are the modules that `build.py` calls. [check.py](../src/ubiq/check.py)
   resolves references, [graph.py](../src/ubiq/graph.py) follows edges between records,
   and [proof.py](../src/ubiq/proof.py) checks the tests that records cite. The packages
   below hold the rest.
7. A check returns `Diagnostic` objects from [base.py](../src/ubiq/base.py).
   [codes.py](../src/ubiq/codes.py) defines each code once, and
   [cli.py](../src/ubiq/cli.py) prints them and sets the exit status.

[cli.py](../src/ubiq/cli.py) parses the command line and calls these steps, so it is the
module that imports the most.

## Packages

<!-- ubiq:packages -->
- [`checked`](../src/ubiq/checked): The checks of a structure an author wrote under the `<!-- ubiq:check -->` marker: lists, outlines, tables, task lists, and table keys.
- [`tracking`](../src/ubiq/tracking): The modules that mirror records to GitHub: the sync, the adapter, landed work, and `ubiq next`.
<!-- /ubiq:packages -->

[scripts/module_map.py](../scripts/module_map.py) writes this list from the package
docstrings, and CI runs it with `--check`. A new package makes that check fail until
the page lists it. Run `python scripts/module_map.py` to rewrite it.

## Where a change goes

### A new check

1. Add a `Code` to [codes.py](../src/ubiq/codes.py) with a name and what it reports.
   A test fails when a source file emits a code that is not there, or when an entry is
   never emitted.
2. Write the check in its own module under [src/ubiq](../src/ubiq), as a function that
   takes the documents and the `Index` and returns `Diagnostic` objects.
   [repeated_steps.py](../src/ubiq/repeated_steps.py) is a small example.
   A check of an author-written structure goes in [checked](../src/ubiq/checked) instead.
3. Call it from `check()` in [build.py](../src/ubiq/build.py). A check that reads one
   repository's configuration can instead join `RULES` in the same file.
4. Add a feature record to [features](../src/ubiq/features) that lists the code and
   the tests that prove it, and describe the code in [spec.md](spec.md).
5. Run `ubiq maps --write` for the generated tables, and
   `python scripts/module_map.py` for the new import.

### A new generated block

A block is a list or table that a document keeps between `<!-- ubiq:... -->` markers.
[blocks.py](../src/ubiq/blocks.py) parses the markers.

1. If the block lists something the code already knows, add a view to
   [reference_blocks.py](../src/ubiq/reference_blocks.py): its name in `VIEWS` and a
   branch in `generate`. `ubiq check` reports W021 when the block is stale.
2. For a new kind of block, define a `Marker` in a new module, as
   [record_maps.py](../src/ubiq/record_maps.py) does. Give it a `check` function
   that `check()` in [build.py](../src/ubiq/build.py) calls, and a `generated`
   function that `_generated` in [cli.py](../src/ubiq/cli.py) calls for `ubiq maps --write`.
3. Add its code to [codes.py](../src/ubiq/codes.py), as in the recipe above.
4. Put the markers in the document, run `ubiq maps --write`, and commit the result.

### A new command

1. Write `cmd_<name>(args)` in [cli.py](../src/ubiq/cli.py), where most handlers are. A
   handler that needs much of one module's code can live in that module, as `cmd_next` does in
   [ready.py](../src/ubiq/tracking/ready.py). Return the exit status.
2. Add the subparser to `parser()` in [cli.py](../src/ubiq/cli.py) with
   `set_defaults(fn=cmd_<name>)`.
3. Add the command to [commands.json](../src/ubiq/commands.json) with its group and the
   features it implements. [commands.py](../src/ubiq/commands.py) orders `--help` from it.
4. Add or extend the feature record in [features](../src/ubiq/features).
5. Run `ubiq maps --write`, which regenerates the command list in
   [the guide](guide.md#commands-and-ci), and `python scripts/module_map.py`.
