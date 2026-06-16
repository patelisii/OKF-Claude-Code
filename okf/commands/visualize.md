---
description: Render an OKF bundle as a self-contained interactive HTML graph viewer (viz.html).
argument-hint: <bundle dir> [--out <file.html>] [--name "<title>"]
allowed-tools: Bash, Read
---

Generate a self-contained, single-file interactive visualization of the OKF
bundle at the path in **$ARGUMENTS** (default: current directory). The viewer
is a force-directed graph of every concept (nodes colored by `type`, directed
edges from each cross-link), with a detail panel, "Cited by" backlinks, search,
type filter, and switchable layouts. No backend or install needed on the
viewing side. Run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/okf_visualize.py" $ARGUMENTS
```

Report the output path and the concept/edge counts. Tell the user they can open
the resulting `viz.html` in any browser.
