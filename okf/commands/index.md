---
description: (Re)generate progressive-disclosure index.md files for every directory in an OKF bundle.
argument-hint: <bundle dir>
allowed-tools: Bash, Read
---

Regenerate the `index.md` files for the OKF bundle at the path in
**$ARGUMENTS** (default: current directory). Index files give humans and agents
progressive disclosure — a per-directory listing of concepts grouped by `type`
with each concept's one-sentence `description`. They are generated, never
hand-written. Run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/okf_index.py" $ARGUMENTS
```

Report which `index.md` files were written. If the bundle has no concept
documents yet, say so.
