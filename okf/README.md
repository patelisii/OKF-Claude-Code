# OKF — Open Knowledge Format plugin for Claude Code

A Claude-Code-native replication of Google Cloud's **Open Knowledge Format**
reference tooling (from the `knowledge-catalog` repo). OKF represents knowledge
as a directory of plain markdown files with YAML frontmatter — human-readable,
agent-parseable, diffable in git, portable across tools.

Where the upstream reference ships a Gemini/ADK *enrichment agent* as the
producer, this plugin makes **Claude** the producer: a skill teaches the OKF
spec and the authoring workflow, and a set of dependency-light Python scripts
handle the deterministic mechanics — validation, indexing, visualization, and
keeping a bundle in sync as a repository evolves.

## What's inside

- **Skill** `open-knowledge-format` — teaches Claude the OKF v0.1 spec and the
  produce/consume workflow. Bundles the full normative `SPEC.md`.

- **Commands**
  | Command | Purpose |
  |---------|---------|
  | `/okf:create <source>` | Author or enrich a bundle for a dataset, codebase, paper, API, or domain. |
  | `/okf:update <bundle>` | Refresh generated artifacts in one step — regenerate indexes, validate, rebuild the viewer. |
  | `/okf:audit <repo> --bundle <dir>` | Detect knowledge drift between a repo and its bundle, then enrich the gaps. |
  | `/okf:index <bundle>` | (Re)generate progressive-disclosure `index.md` files. |
  | `/okf:validate <bundle>` | Check conformance with OKF v0.1. |
  | `/okf:visualize <bundle>` | Render a self-contained interactive HTML graph. |

- **Scripts** (`scripts/`, pure Python, only dependency is PyYAML)
  | Script | Purpose |
  |--------|---------|
  | `okf_lib.py` | Importable core: parse/serialize/validate documents, concept-id↔path mapping, deterministic index regeneration. |
  | `okf_index.py` | (Re)generate `index.md` in every directory. |
  | `okf_validate.py` | Conformance check (`--strict`, `--json`). |
  | `okf_visualize.py` | Self-contained interactive HTML graph viewer. |
  | `okf_sync.py` | One-step refresh: index → validate → visualize. |
  | `okf_drift.py` | Detect when the repo's knowledge has outrun the bundle (new/changed/stale/missing sources, orphan concepts). |
  | `viewer/` | The HTML/CSS/JS viewer template (Cytoscape.js + marked). |

- **Hooks** (`hooks/`)
  - `post-commit` — an installable git hook that keeps the bundle current with
    each commit (see [Keeping a bundle in sync](#keeping-a-bundle-in-sync)).

## Requirements

- Python 3.9+ with `PyYAML` (`pip install pyyaml`).
- The viewer loads Cytoscape.js and marked from a CDN at view time.
- The git `post-commit` hook's auto-enrichment step needs the `claude` CLI on
  `PATH` (it degrades gracefully — printing a manual catch-up command — if absent).

## Activation

The plugin is registered via a local marketplace. In `settings.json`:

```json
{
  "extraKnownMarketplaces": {
    "okf-local": { "source": { "source": "directory", "path": "/abs/path/to/okf-claude-code-plugin" } }
  },
  "enabledPlugins": { "okf@okf-local": true }
}
```

Plugins load at session start — run `/reload-plugins` or restart to pick up
changes.

## Standalone use (without the slash commands)

```bash
python3 scripts/okf_index.py     path/to/bundle
python3 scripts/okf_validate.py  path/to/bundle [--strict] [--json]
python3 scripts/okf_visualize.py path/to/bundle --name "My Bundle"
python3 scripts/okf_sync.py      path/to/bundle [--no-viz] [--strict]
python3 scripts/okf_drift.py     path/to/repo --bundle path/to/bundle [--source 'glob' ...] [--json]
```

## OKF in one minute

A **bundle** is a directory tree. Each `.md` file is one **concept** (its id is
the path minus `.md`). A concept has YAML **frontmatter** (only `type` is
required; `title`/`description`/`resource`/`tags`/`timestamp` recommended) and a
markdown **body**. Concepts link to each other with normal markdown links,
forming a knowledge graph. `index.md` (generated) and `log.md` are reserved
filenames. See `skills/open-knowledge-format/SPEC.md` for the full spec.

## Keeping a bundle in sync

In an evolving repo (papers, notebooks, code, experiments, ideas), a bundle goes
stale in two distinct ways:

- **Mechanical drift** — indexes / links / viewer are stale relative to the
  bundle's own markdown. Deterministic and cheap → automate freely
  (`okf_sync.py`).
- **Knowledge drift** — the *repo* gained or changed an artifact the bundle
  doesn't yet reflect. Closing this needs authoring (Claude's judgment), so a
  script can only *detect* it and hand it to the agent (`okf_drift.py` +
  `/okf:audit`).

### The `sources:` contract

Drift detection hinges on one optional frontmatter key: a concept declares which
repo artifacts it documents via `sources:` (a path, glob, or list). It's an OKF
extension key (the spec permits arbitrary extra keys).

```yaml
---
type: Experiment
title: Run 042 — LayerNorm sweep
sources: [notebooks/exp_042.ipynb, experiments/run_042/]
timestamp: 2026-06-16T00:00:00Z
---
```

`okf_drift.py` compares these declarations (plus a content-hash manifest in
`<bundle>/.okf/coverage.json`) against what's on disk and classifies each
tracked source as **new** (no concept yet), **changed** (content differs since
last audit), **stale** (source newer than its concept), or **missing** (concept
points at a deleted file); it also flags **orphan** concepts (no cross-links).
Default tracked globs: `papers/`, `notebooks/`, `src/`, `experiments/`, `ideas/`
(override with `--source`). Add `.okf/` to `.gitignore`.

### Recommended triggers

A layered model — cheap layers on every turn, expensive enrichment at a real
progress boundary:

- **Per-turn `Stop` hook (advisory):** run `okf_sync.py --no-viz` +
  `okf_drift.py`. Keeps the bundle mechanically coherent and surfaces knowledge
  drift every turn without ever blocking. Add `--block` to `okf_drift.py` only
  if you want Claude forced to enrich before a turn can end.
- **git `post-commit` hook (enrichment):** install `hooks/post-commit`. On each
  commit it refreshes the bundle, detects drift, and — if the `claude` CLI is
  present — runs `/okf:audit` to author/update the affected concepts, then
  amends the bundle into a follow-up commit (with a recursion guard).

```sh
# install the post-commit hook in a research repo
cp /abs/path/to/okf-claude-code-plugin/okf/hooks/post-commit .git/hooks/
chmod +x .git/hooks/post-commit
# then set OKF_PLUGIN_DIR and OKF_BUNDLE at the top of the hook (or via env)
```

Hooks are configured in `settings.json` (`Stop` hook) and `.git/hooks/`
(`post-commit`); see the comments at the top of `hooks/post-commit` for the
exact install steps.

Net effect: the bundle stays mechanically coherent continuously and drifts at
most one commit behind the repo's knowledge — without manual bookkeeping.
