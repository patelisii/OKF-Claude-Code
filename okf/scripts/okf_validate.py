#!/usr/bin/env python3
"""okf_validate — check an OKF bundle for conformance with OKF v0.1.

Usage:
    python3 okf_validate.py <bundle_dir> [--strict] [--json]

Conformance (SPEC §9) is intentionally permissive:
  HARD errors (non-conformant):
    - a non-reserved .md file with an unparseable frontmatter block
    - a frontmatter block missing a non-empty `type`
  SOFT warnings (still conformant):
    - missing recommended keys (title / description / timestamp)
    - broken cross-links (SPEC §5.3 — may be not-yet-written knowledge)
    - directories with no index.md

Exit code is non-zero if any HARD error is found, or if --strict and any
warning is found.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from okf_lib import (  # noqa: E402
    OKFDocument,
    OKFDocumentError,
    iter_concept_files,
    path_to_concept_id,
)

# markdown links ending in .md, optional #anchor
_LINK_RE = re.compile(r"\]\(([^)\s]+\.md)(?:#[A-Za-z0-9_\-]*)?\)")


def _resolve_link(target: str, doc_path: Path, bundle_root: Path):
    """Return the concept id a link points to, or None if external."""
    if "://" in target:
        return None
    if target.startswith("/"):
        rel = target.lstrip("/")
        candidate = (bundle_root / rel)
    else:
        candidate = (doc_path.parent / target)
    try:
        resolved = candidate.resolve().relative_to(bundle_root.resolve())
    except ValueError:
        return None
    cid = resolved.as_posix()
    return cid[:-3] if cid.endswith(".md") else cid


def validate(bundle_root: Path, strict: bool):
    errors = []
    warnings = []

    concept_files = iter_concept_files(bundle_root)
    if not concept_files:
        warnings.append("bundle contains no concept documents")

    valid_ids = set()
    parsed = {}
    for path in concept_files:
        cid = path_to_concept_id(bundle_root, path)
        text = path.read_text(encoding="utf-8")
        try:
            doc = OKFDocument.parse(text)
        except OKFDocumentError as e:
            errors.append(f"{cid}: unparseable frontmatter — {e}")
            continue
        if not doc.frontmatter:
            errors.append(f"{cid}: no YAML frontmatter block")
            continue
        try:
            doc.validate()
        except OKFDocumentError as e:
            errors.append(f"{cid}: {e}")
            continue
        valid_ids.add(cid)
        parsed[cid] = (path, doc)
        for w in doc.warnings():
            warnings.append(f"{cid}: {w}")

    # Cross-link check (soft).
    for cid, (path, doc) in parsed.items():
        for m in _LINK_RE.finditer(doc.body or ""):
            tgt = _resolve_link(m.group(1), path, bundle_root)
            if tgt is None:
                continue
            if tgt not in valid_ids:
                warnings.append(f"{cid}: broken cross-link -> {m.group(1)}")

    # Directory index coverage (soft).
    dirs_with_concepts = {p.parent for p in concept_files}
    for d in sorted(dirs_with_concepts):
        if not (d / "index.md").exists():
            rel = d.relative_to(bundle_root).as_posix() or "."
            warnings.append(f"{rel}/: no index.md (run okf_index.py to generate)")

    return errors, warnings, len(concept_files)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Validate an OKF bundle (OKF v0.1).")
    ap.add_argument("bundle", help="Path to the bundle root directory.")
    ap.add_argument("--strict", action="store_true",
                    help="Treat warnings as failures (non-zero exit).")
    ap.add_argument("--json", action="store_true", help="Emit a JSON report.")
    args = ap.parse_args(argv)

    bundle_root = Path(args.bundle)
    if not bundle_root.is_dir():
        print(f"error: not a directory: {bundle_root}", file=sys.stderr)
        return 2

    errors, warnings, n = validate(bundle_root, args.strict)
    conformant = not errors

    if args.json:
        print(json.dumps({
            "bundle": str(bundle_root),
            "concepts": n,
            "conformant": conformant,
            "errors": errors,
            "warnings": warnings,
        }, indent=2))
    else:
        print(f"OKF bundle: {bundle_root}")
        print(f"  concepts: {n}")
        print(f"  conformant (OKF v0.1): {'YES' if conformant else 'NO'}")
        if errors:
            print(f"\n  ERRORS ({len(errors)}):")
            for e in errors:
                print(f"    ✗ {e}")
        if warnings:
            print(f"\n  warnings ({len(warnings)}):")
            for w in warnings:
                print(f"    ! {w}")
        if not errors and not warnings:
            print("\n  ✓ clean — no errors or warnings.")

    if errors:
        return 1
    if args.strict and warnings:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
