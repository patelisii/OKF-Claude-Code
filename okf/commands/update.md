---
description: Refresh an OKF bundle's generated artifacts in one step — regenerate indexes, validate conformance, and rebuild the HTML visualization.
argument-hint: <bundle dir> [--no-viz] [--strict]
allowed-tools: Bash, Read
---

Refresh the generated artifacts of the OKF bundle at the path in **$ARGUMENTS**
(default: current directory) after its markdown has changed. This regenerates
every `index.md`, re-validates conformance, and rebuilds `viz.html` in one pass:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/okf_sync.py" $ARGUMENTS
```

Then report: how many indexes were regenerated, whether the bundle is still
conformant (and any errors/warnings), and the refreshed concept/edge counts.

Note: this command only refreshes *generated* files — it does not author new
concept content. To add or enrich concepts as the project evolves, use
`/okf:create`. By default `okf_sync.py` is advisory (exits 0 even on warnings);
pass `--strict` to fail on validation problems, or `--no-viz` to skip the viewer.
