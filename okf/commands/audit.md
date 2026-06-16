---
description: Audit a research repo for OKF knowledge drift — find source artifacts (papers, notebooks, code, experiments) not yet reflected in the bundle, then enrich them.
argument-hint: <repo root> --bundle <bundle dir> [--source '<glob>' ...]
allowed-tools: Bash, Read, Write, Edit, WebFetch, Glob, Grep
---

Audit whether the OKF bundle is an up-to-date, coherent reflection of the repo's
knowledge. Run the drift detector:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/okf_drift.py" $ARGUMENTS
```

(If `--source` globs are omitted it tracks common ML/DS dirs: `papers/`,
`notebooks/`, `src/`, `experiments/`, `ideas/`.)

The report classifies tracked sources as **new** (no concept yet), **changed**
(content differs since last audit), **stale** (source newer than its concept),
**missing** (concept points at a deleted file), and **orphan** (a concept with
no cross-links).

Then **close the drift** as the OKF enrichment agent (follow the
`open-knowledge-format` skill):

1. For each **new** source — read it (papers via WebFetch/Read, notebooks, code,
   experiment outputs) and author a concept that distills its knowledge; set the
   concept's `sources:` frontmatter to the artifact path(s).
2. For each **changed/stale** source — re-read it and update the documenting
   concept; refresh `timestamp`.
3. For each **missing** — fix or remove the dangling `sources:` entry.
4. For each **orphan** — add cross-links to/from related concepts, or remove it.
5. Finish with `okf_sync.py` (or `/okf:update`) to regenerate indexes, validate,
   and rebuild the visualization.

Report what you ingested and the resulting drift status.
