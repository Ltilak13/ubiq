---
name: apply-ubiq
description: Wire ubiq into a repo (glossary, overlays, delimiters, catalogs, and CI) without editing files the repo already owns.
disable-model-invocation: true
---

# Apply ubiq

ubiq is a **linter, not a migrator**. It never rewrites docs. Linker metadata lives in `ubiq.yaml` and `.ubiq/`. Owned files (`SKILL.md`, `plugin.json`, published docs) stay as the repo already writes them.

`ubiq init` does every inference that a path can carry. This skill runs it, reviews what it wrote, makes the judgment calls that a path cannot carry, and adds CI. Do not write the starter configuration by hand: `init` owns it.

Install: `python -m pip install 'git+https://github.com/Ltilak13/ubiq.git@v0.18.0'` (or `pip install -e <path-to-ubiq>`). Run `python3 -m ubiq.cli` if the script is not on `PATH`.

## 1. Run init

Run `ubiq init` at the repository root. It writes `ubiq.yaml`, `.ubiq/glossary/`, and the discovery snapshot `.ubiq/discovery.json`, and it prints how many Markdown files the first check scans.
It refuses to overwrite an existing configuration. For a repository that already has one, run `ubiq discover --json` and change the existing configuration through the steps below.

**Done when:** `ubiq.yaml` and `.ubiq/discovery.json` exist.

## 2. Review what init wrote

1. Read `ubiq.yaml`. Check that each glossary rule names a family that the repository has, and that `docs:` and `historical:` name files and folders that exist.
2. Read the proposals in `.ubiq/discovery.json`: schema proposals, `directory-candidate` namespaces, unknown naming fields, and scripts and hooks without records. They are proposals, not facts. Inspect representative files before you accept one.
3. Run `ubiq check`. Compare the scanned count with the Markdown files that the repository has.

Fix a wrong inference in `ubiq.yaml` or `.ubiq/`, not in an owned file. Use an overlay (`.ubiq/overlays/<name>.md` with `source:`) when a file has no naming field or needs an alias or `uses:`.

- Keep `docs:` narrow. List the guides and folders that hold prose, and never use `**/*.md`.
- Treat `CONTEXT.md` as a view of the glossary, not as a second glossary.
- Write the overlay key as `source:`, not `on:`. YAML 1.1 reads `on` as a boolean.

**Done when:** each glossary rule, docs root, and accepted proposal has evidence in the repository.

## 3. Reach green, then add CI

Follow the [validation procedure](../references/validate-changes.md); it uses /validate-change when installed. Run `ubiq check` until it exits 0. Never weaken a check to reach green.

Fix each error through the [diagnostic fixes](../references/fix-diagnostics.md).

Add CI before any domain modeling or context review. Use the GitHub Action:

```yaml
- uses: Ltilak13/ubiq@v0.18.0
```

Or run `ubiq check` in any job that already has Python. Gate merges on exit 1.

On pull requests, also run `ubiq compare --since BASE`, where `BASE` is the pull request's base branch. It lists the findings the pull request adds and resolves, so a reviewer sees what changed.

```yaml
- run: ubiq compare --since origin/${{ github.base_ref }} --markdown
```

Unlinked mentions (W002) are off by default. Offer them only when the owner wants ubiq links in their prose. If the owner agrees, set `unlinked_mentions: warn` and follow the [unlinked mention triage](../references/unlinked-mentions.md). The first runs on five skill repositories gave 38 to 1,731 warnings.

**Done when:** `ubiq check` exits 0 on this repo, and CI runs `ubiq check` and `ubiq compare --since BASE` on every PR.

## 4. Decide

Make the calls that a path cannot carry, once `ubiq check` passes and CI runs it. Ask the owner when the evidence does not decide.

- **Domain contexts.** Follow the [domain review procedure](../references/domain-review.md); it uses /domain-modeling when installed.
- **Catalogs from real manifests.** `init` writes no catalog. Find the manifests that list the repository's records, such as `.claude-plugin/plugin.json` or `.claude-plugin/marketplace.json`, and add a catalog for each one. Use a JSONPath `items` for an array of objects. Do not invent an inventory file, and do not glob a manifest as records.

  ```yaml
  catalogs:
    - file: ".claude-plugin/marketplace.json"
      items: "plugins[*].source"
      term: basename        # ./skills/tdd → tdd
      cover: ["skills/*/SKILL.md"]
  ```

  A missing entry is E006. A `cover` record that the manifest does not list is E007.
- **Schemas.** When adoption needs a new or changed type or domain schema, follow the [schema change workflow](../references/schema-workflow.md). Coverage needs schemas; this skill does not set up coverage.
- **Unlinked-mention exceptions.** See step 3.

**Done when:** each decision has evidence or the owner's answer.

Ongoing upkeep (unlinked mentions, orphans, and new terms) is the [maintain-ubiq](../maintain-ubiq/SKILL.md) skill.
