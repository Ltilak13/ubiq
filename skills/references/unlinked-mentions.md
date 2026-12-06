---
term: unlinked mention triage
---

# Triage unlinked mentions

Unlinked mentions (W002) need `unlinked_mentions: warn` in `ubiq.yaml`. Turn them on
only when the owner wants ubiq links in their prose. Otherwise, list doc changes for a
human and do not edit owned docs.

1. Run `ubiq check --json` and count the warnings per term.
2. Decide each term before its lines:
   - **The word is ordinary here** (`PR` for a skill named `pr`, "implement" for a
     skill named `implement`): add the term to `unlinked_except` once. Don't link
     around it file by file.
   - **The term is the repository's core noun** (`skill` in a skills repository,
     `record` in ubiq) and warns in most sections: add it to `unlinked_except`. A
     link in every section is noise.
3. Decide each remaining warning:
   - **The mention means the term:** link it at the reported line, in the style the
     repository already uses: a Markdown link to the record, `[[term]]`, or `/slug`.
     Link only the first mention in the section and leave the rest plain.
   - **The mention is a literal the reader must keep as written:** leave it. Examples:
     a quoted name in an agent instruction (`call the Skill tool with "tdd"`), a
     command argument, a label string.
   - **Unclear:** leave it and list it for a human.

Don't add links inside headings, code, or quoted text. A SKILL.md body is an agent
prompt: link there only where the link helps the agent find the record.
