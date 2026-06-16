# OKF — Open Knowledge Format plugin for Claude Code

A Claude-Code-native replication of Google Cloud's **Open Knowledge Format**
reference tooling (from the `knowledge-catalog` repo). OKF represents knowledge
as a directory of plain markdown files with YAML frontmatter — human-readable,
agent-parseable, diffable in git, portable across tools.

Where the upstream reference ships a Gemini/ADK *enrichment agent* as the
producer, this plugin makes **Claude** the producer: a skill teaches the OKF
spec and the authoring workflow, and a set of dependency-light Python scripts
provide deterministic validation, indexing, and visualization.

## What's inside

- **Skill** `open-knowledge-format` — teaches Claude the OKF v0.1 spec and the
  produce/consume workflow. Bundles the full normative `SPEC.md`.
- **Commands**
  - `/okf:create <source>` — author or enrich a bundle for a dataset, codebase,
    paper, API, or domain.
  - `/okf:index <bundle>` — (re)generate progressive-disclosure `index.md`.
  - `/okf:validate <bundle>` — check conformance with OKF v0.1.
  - `/okf:visualize <bundle>` — render a self-contained interactive HTML graph.
- **Scripts** (`scripts/`, pure Python, only dependency is PyYAML)
  - `okf_lib.py` — parse/serialize/validate documents, concept-id↔path mapping,
    deterministic index regeneration.
  - `okf_validate.py`, `okf_index.py`, `okf_visualize.py` — CLIs.
  - `viewer/` — the HTML/CSS/JS viewer template (Cytoscape.js + marked).

## Requirements

- Python 3.9+ with `PyYAML` (`pip install pyyaml`).
- The viewer loads Cytoscape.js and marked from a CDN at view time.

## Standalone use (without the slash commands)

```bash
python3 scripts/okf_index.py    path/to/bundle
python3 scripts/okf_validate.py path/to/bundle
python3 scripts/okf_visualize.py path/to/bundle --name "My Bundle"
```

## OKF in one minute

A **bundle** is a directory tree. Each `.md` file is one **concept** (its id is
the path minus `.md`). A concept has YAML **frontmatter** (only `type` is
required; `title`/`description`/`resource`/`tags`/`timestamp` recommended) and a
markdown **body**. Concepts link to each other with normal markdown links,
forming a knowledge graph. `index.md` (generated) and `log.md` are reserved
filenames. See `skills/open-knowledge-format/SPEC.md` for the full spec.
