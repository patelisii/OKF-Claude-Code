#!/usr/bin/env python3
"""okf_drift — detect when a repo's knowledge has outrun its OKF bundle.

In an evolving research repo, source artifacts (papers, notebooks, code,
experiment outputs, ideas) accumulate faster than the knowledge bundle that
documents them. This tool reports that *knowledge drift* so an agent can close
it — it does NOT author anything itself.

Coverage model
--------------
A concept declares which repo artifacts it documents via a `sources:`
frontmatter key (a string or list of repo-relative paths/globs). This is an
OKF extension key (the spec permits arbitrary extra keys). Example:

    ---
    type: Experiment
    title: Run 042 — LayerNorm sweep
    sources: [experiments/run_042/, notebooks/exp_042.ipynb]
    timestamp: 2026-06-16T00:00:00Z
    ---

okf_drift then compares declared coverage against what is actually on disk and
classifies each tracked source as:

  - new       : on disk, documented by no concept
  - changed   : documented, but content hash differs from last recorded
  - stale     : documented, but the file is newer than its concept's timestamp
  - missing   : a concept points at a source file that no longer exists
  - orphan    : (coherence) a concept with zero inbound and outbound links

State (content hashes) is kept in <bundle>/.okf/coverage.json so "changed" is
detected across runs.

Usage:
    python3 okf_drift.py <repo_root> --bundle <bundle_dir> \
        [--source 'papers/**'] [--source 'notebooks/**/*.ipynb'] ... \
        [--block] [--json] [--no-write]

Exit codes: 0 = no actionable drift; 2 = drift found AND --block was passed
(so a Stop hook can block-with-reason and let the agent enrich).
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from okf_lib import OKFDocument, iter_concept_files, path_to_concept_id  # noqa: E402

_LINK_RE = re.compile(r"\]\(([^)\s]+\.md)(?:#[A-Za-z0-9_\-]*)?\)")

# Sensible defaults for an ML/DS research repo.
_DEFAULT_SOURCES = [
    "papers/**/*",
    "notebooks/**/*.ipynb",
    "src/**/*.py",
    "experiments/**/*",
    "ideas/**/*.md",
]
_ALWAYS_EXCLUDE = {".git", ".okf", "node_modules", ".venv", "__pycache__", ".ipynb_checkpoints"}


def _parse_iso(ts):
    if not ts:
        return None
    try:
        from datetime import datetime
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except Exception:
        return None


def _file_hash(path: Path) -> str:
    h = hashlib.sha256()
    try:
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
    except OSError:
        return ""
    return h.hexdigest()[:16]


def _expand_sources(repo_root: Path, patterns) -> set:
    """All files matching the source globs, repo-relative, minus excludes/bundle."""
    out = set()
    for pat in patterns:
        # pathlib's bare `**` matches directories only; normalize a trailing
        # `/**` to `/**/*` so files at any depth (incl. depth 0) are matched.
        if pat.endswith("/**"):
            pat = pat + "/*"
        for p in repo_root.glob(pat):
            if not p.is_file():
                continue
            rel = p.relative_to(repo_root)
            if any(part in _ALWAYS_EXCLUDE for part in rel.parts):
                continue
            out.add(rel.as_posix())
    return out


def _declared_coverage(bundle_root: Path):
    """Map repo-relative source path/glob -> (concept_id, parsed_timestamp)."""
    coverage = {}
    for path in iter_concept_files(bundle_root):
        doc = OKFDocument.parse(path.read_text(encoding="utf-8"))
        srcs = doc.frontmatter.get("sources") or doc.frontmatter.get("source")
        if not srcs:
            continue
        if isinstance(srcs, str):
            srcs = [srcs]
        cid = path_to_concept_id(bundle_root, path)
        ts = _parse_iso(doc.frontmatter.get("timestamp"))
        for s in srcs:
            coverage[str(s).rstrip("/")] = (cid, ts)
    return coverage


def _covers(declared_key: str, actual_rel: str) -> bool:
    """A declared source key covers an actual file if equal, a parent dir, or a glob match."""
    if declared_key == actual_rel:
        return True
    if actual_rel.startswith(declared_key + "/"):
        return True
    if any(ch in declared_key for ch in "*?[") and fnmatch.fnmatch(actual_rel, declared_key):
        return True
    return False


def _orphan_concepts(bundle_root: Path):
    """Concepts with no inbound and no outbound cross-links (coherence smell)."""
    ids, out_links = set(), {}
    for path in iter_concept_files(bundle_root):
        cid = path_to_concept_id(bundle_root, path)
        ids.add(cid)
        doc = OKFDocument.parse(path.read_text(encoding="utf-8"))
        targets = set()
        for m in _LINK_RE.finditer(doc.body or ""):
            t = m.group(1)
            if "://" in t:
                continue
            if t.startswith("/"):
                tid = t.lstrip("/")
            else:
                tid = (path.parent / t).resolve().relative_to(bundle_root.resolve()).as_posix()
            if tid.endswith(".md"):
                tid = tid[:-3]
            targets.add(tid)
        out_links[cid] = targets
    inbound = set()
    for _, tgts in out_links.items():
        inbound |= (tgts & ids)
    return sorted(cid for cid in ids if not out_links[cid] and cid not in inbound)


def detect(repo_root: Path, bundle_root: Path, patterns, write_state=True):
    state_path = bundle_root / ".okf" / "coverage.json"
    prev = {}
    if state_path.exists():
        try:
            prev = json.loads(state_path.read_text()).get("hashes", {})
        except Exception:
            prev = {}

    actual = _expand_sources(repo_root, patterns)
    coverage = _declared_coverage(bundle_root)

    new, changed, stale, missing = [], [], [], []
    cur_hashes = {}

    for rel in sorted(actual):
        abs_path = repo_root / rel
        h = _file_hash(abs_path)
        cur_hashes[rel] = h
        match = next(((k, v) for k, v in coverage.items() if _covers(k, rel)), None)
        if match is None:
            new.append(rel)
            continue
        _, (cid, ts) = match
        if rel in prev and prev[rel] != h:
            changed.append((rel, cid))
        else:
            mtime = _parse_iso(None)
            try:
                from datetime import datetime, timezone
                mtime = datetime.fromtimestamp(abs_path.stat().st_mtime, tz=timezone.utc)
            except Exception:
                pass
            if ts is not None and mtime is not None and mtime > ts:
                stale.append((rel, cid))

    for key, (cid, _) in coverage.items():
        if any(ch in key for ch in "*?["):
            continue  # globs aren't "missing"
        if not any(_covers(key, rel) for rel in actual):
            missing.append((key, cid))

    orphans = _orphan_concepts(bundle_root)

    if write_state:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps({"hashes": cur_hashes}, indent=2), encoding="utf-8")

    return {
        "new": new, "changed": changed, "stale": stale,
        "missing": missing, "orphans": orphans,
    }


def _build_reason(d) -> str:
    lines = ["OKF knowledge drift detected — the bundle is behind the repo:"]
    if d["new"]:
        lines.append(f"\nNEW sources with no concept ({len(d['new'])}):")
        lines += [f"  - {p}" for p in d["new"][:20]]
    if d["changed"]:
        lines.append(f"\nCHANGED sources (re-enrich the documenting concept):")
        lines += [f"  - {p}  ->  {cid}" for p, cid in d["changed"][:20]]
    if d["stale"]:
        lines.append(f"\nSTALE (source newer than its concept):")
        lines += [f"  - {p}  ->  {cid}" for p, cid in d["stale"][:20]]
    if d["missing"]:
        lines.append(f"\nMISSING (concept points at a deleted file):")
        lines += [f"  - {cid} -> {p}" for p, cid in d["missing"][:20]]
    if d["orphans"]:
        lines.append(f"\nORPHAN concepts (no cross-links — connect or remove):")
        lines += [f"  - {cid}" for cid in d["orphans"][:20]]
    lines.append(
        "\nAuthor/update the corresponding OKF concepts (use the "
        "open-knowledge-format skill), set each concept's `sources:` "
        "frontmatter, then run okf_sync.py."
    )
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Detect knowledge drift between a repo and its OKF bundle.")
    ap.add_argument("repo_root", help="Path to the research repo root.")
    ap.add_argument("--bundle", required=True, help="Path to the OKF bundle root.")
    ap.add_argument("--source", action="append", default=None,
                    help="Glob (repo-relative) of tracked sources. Repeatable. "
                         "Defaults to common ML/DS dirs.")
    ap.add_argument("--block", action="store_true",
                    help="Exit 2 (block) when actionable drift is found.")
    ap.add_argument("--json", action="store_true", help="Emit a JSON report.")
    ap.add_argument("--no-write", action="store_true",
                    help="Do not update the coverage state file.")
    args = ap.parse_args(argv)

    repo_root = Path(args.repo_root)
    bundle_root = Path(args.bundle)
    if not repo_root.is_dir() or not bundle_root.is_dir():
        print("error: repo_root and --bundle must be directories", file=sys.stderr)
        return 2

    patterns = args.source or _DEFAULT_SOURCES
    d = detect(repo_root, bundle_root, patterns, write_state=not args.no_write)
    actionable = bool(d["new"] or d["changed"] or d["stale"] or d["missing"])

    if args.json:
        print(json.dumps(d, indent=2))
    else:
        if not actionable and not d["orphans"]:
            print("OKF bundle is up to date with the repo — no knowledge drift.")
        else:
            print(_build_reason(d))

    if args.block and actionable:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
