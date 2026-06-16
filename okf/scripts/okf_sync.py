#!/usr/bin/env python3
"""okf_sync — refresh an OKF bundle's generated artifacts in one step.

Runs, in order:
  1. index    — regenerate every directory's index.md
  2. validate — check conformance (advisory by default)
  3. visualize — rebuild viz.html (skip with --no-viz)

Usage:
    python3 okf_sync.py <bundle_dir> [--no-viz] [--strict] [--name "Title"]

Designed to be the single maintenance entrypoint a human, a slash command, or a
hook calls whenever the bundle's markdown changes. By default it is *advisory*:
it exits 0 even if validation finds problems (it still prints them), so it never
blocks an edit. Pass --strict to exit non-zero on validation failure.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from okf_lib import regenerate_indexes  # noqa: E402
import okf_validate  # noqa: E402
import okf_visualize  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description="Refresh an OKF bundle (index + validate + visualize).")
    ap.add_argument("bundle", help="Path to the bundle root directory.")
    ap.add_argument("--no-viz", action="store_true", help="Skip rebuilding viz.html.")
    ap.add_argument("--strict", action="store_true",
                    help="Exit non-zero if validation reports errors (or warnings).")
    ap.add_argument("--name", default=None, help="Display name for the visualization.")
    args = ap.parse_args(argv)

    bundle_root = Path(args.bundle)
    if not bundle_root.is_dir():
        print(f"error: not a directory: {bundle_root}", file=sys.stderr)
        return 2

    # 1. index
    written = regenerate_indexes(bundle_root)
    print(f"[index]     regenerated {len(written)} index.md file(s)")

    # 2. validate
    errors, warnings, n = okf_validate.validate(bundle_root, args.strict)
    status = "conformant" if not errors else "NON-CONFORMANT"
    print(f"[validate]  {n} concepts — {status}; "
          f"{len(errors)} error(s), {len(warnings)} warning(s)")
    for e in errors:
        print(f"            ✗ {e}", file=sys.stderr)
    for w in warnings:
        print(f"            ! {w}")

    # 3. visualize
    if not args.no_viz:
        stats = okf_visualize.generate_visualization(
            bundle_root, bundle_root / "viz.html", args.name
        )
        print(f"[visualize] viz.html — {stats['concepts']} concepts, "
              f"{stats['edges']} edges, {stats['bytes'] // 1024} KiB")

    if args.strict and (errors or warnings):
        return 1
    if errors:
        # Even without --strict, hard errors are worth a non-zero on request;
        # but default behavior stays advisory (exit 0) so hooks don't block.
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
