#!/usr/bin/env python3
"""okf_index — (re)generate progressive-disclosure index.md files for a bundle.

Usage:
    python3 okf_index.py <bundle_dir>

Walks the bundle and writes an `index.md` into every directory (SPEC §6),
grouping concepts by `type` and listing each with its frontmatter
`description`. Directory entries get a deterministic one-line summary.
Index generation is deterministic — no LLM required.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from okf_lib import regenerate_indexes  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description="Regenerate OKF index.md files.")
    ap.add_argument("bundle", help="Path to the bundle root directory.")
    args = ap.parse_args(argv)

    bundle_root = Path(args.bundle)
    if not bundle_root.is_dir():
        print(f"error: not a directory: {bundle_root}", file=sys.stderr)
        return 2

    written = regenerate_indexes(bundle_root)
    print(f"Regenerated {len(written)} index.md file(s):")
    for p in written:
        print(f"  {p.relative_to(bundle_root)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
