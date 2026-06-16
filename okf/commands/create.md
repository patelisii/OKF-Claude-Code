---
description: Author or enrich an Open Knowledge Format (OKF) knowledge bundle for a given source (dataset, codebase, paper, API, or domain).
argument-hint: <source/topic to document> [--out <bundle dir>]
allowed-tools: Read, Write, Edit, Bash, WebFetch, WebSearch, Glob, Grep
---

Act as an OKF enrichment agent. Build (or enrich) an Open Knowledge Format
bundle for: **$ARGUMENTS**

Follow the authoring workflow in the `open-knowledge-format` skill
(`${CLAUDE_PLUGIN_ROOT}/skills/open-knowledge-format/SKILL.md`); consult
`SPEC.md` in that same directory for any normative detail. In summary:

1. If `--out <dir>` is given, use it as the bundle root; otherwise propose a
   sensible directory and confirm with the user if ambiguous.
2. Gather the source material (read files, fetch docs/URLs). Capture concrete
   facts — schemas, formulas, results, citations — never hand-waving, never
   invented data or URLs.
3. Write one markdown concept per file. Every file needs at minimum a `type`
   in YAML frontmatter; add `title`, a one-sentence `description`, `tags`, and
   `resource` when applicable. Use structural body sections (`# Schema`,
   `# Method`, `# Results`, `# Examples`, `# Citations`, …).
4. Cross-link concepts with markdown links (prefer absolute `/path.md` form).
   Mint `references/<slug>.md` (`type: Reference`) for external works worth
   citing as first-class nodes.
5. Regenerate indexes:
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/okf_index.py" <bundle>`
6. Validate and fix hard errors:
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/okf_validate.py" <bundle>`
7. Offer to visualize:
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/okf_visualize.py" <bundle>`

Report what you created: number of concepts, directory layout, and any
remaining warnings.
