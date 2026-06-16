---
description: Validate an Open Knowledge Format (OKF) bundle for conformance with OKF v0.1.
argument-hint: <bundle dir> [--strict] [--json]
allowed-tools: Bash, Read
---

Validate the OKF bundle at the path given in **$ARGUMENTS** (default to the
current directory if no path is given). Run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/okf_validate.py" $ARGUMENTS
```

Then summarize the result for the user:

- State whether the bundle is **conformant** (OKF v0.1).
- List HARD errors (missing/empty `type`, unparseable frontmatter) — these
  break conformance and must be fixed.
- List warnings (missing recommended fields, broken cross-links, missing
  `index.md`) — these are soft guidance, not failures. Note that broken links
  and missing fields keep a bundle conformant.
- If there are fixable issues, offer to fix them (e.g. add `type`, run
  `okf_index.py` to generate missing indexes).
