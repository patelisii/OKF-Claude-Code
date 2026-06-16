#!/usr/bin/env python3
"""okf_visualize — render an OKF bundle as a self-contained interactive HTML file.

Usage:
    python3 okf_visualize.py <bundle_dir> [--out path.html] [--name "Title"]

Ports the OKF reference viewer: walks the bundle, builds a directed graph from
markdown cross-links, and embeds it as JSON into a single HTML file that uses
Cytoscape.js (graph) and marked (markdown) from a CDN. No backend, no install
on the viewing side. This is a proof-of-concept *consumer* of OKF.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from okf_lib import OKFDocument, OKFDocumentError, RESERVED_FILENAMES  # noqa: E402

_INDEX_NAME = "index.md"
_LINK_RE = re.compile(r"\]\(([^)\s]+\.md)(?:#[A-Za-z0-9_\-]*)?\)")

# A qualitative palette; types are assigned colors deterministically (by sorted
# order) so the same bundle always renders with the same colors.
_PALETTE = [
    "#8b5cf6", "#3b82f6", "#10b981", "#f59e0b", "#ef4444",
    "#ec4899", "#14b8a6", "#6366f1", "#84cc16", "#f97316",
    "#06b6d4", "#a855f7", "#eab308", "#22c55e", "#0ea5e9",
]
_DEFAULT_NODE_COLOR = "#94a3b8"


@dataclass
class Concept:
    id: str
    type: str
    title: str
    description: str
    resource: str
    tags: List[str]
    body: str
    color: str = _DEFAULT_NODE_COLOR
    links_to: List[str] = field(default_factory=list)

    def to_node(self) -> Dict[str, Any]:
        return {
            "data": {
                "id": self.id,
                "label": self.title or self.id,
                "type": self.type,
                "description": self.description,
                "resource": self.resource,
                "tags": self.tags,
                "color": self.color,
                "size": 30 + min(60, len(self.body) // 200),
            }
        }


def _extract_links(body: str, doc_dir: Path, bundle_root: Path) -> List[str]:
    out: List[str] = []
    seen = set()
    root_resolved = bundle_root.resolve()
    for m in _LINK_RE.finditer(body):
        target = m.group(1)
        if "://" in target:
            continue
        if target.startswith("/"):
            candidate = bundle_root / target.lstrip("/")
        else:
            candidate = doc_dir / target
        try:
            resolved = candidate.resolve().relative_to(root_resolved)
        except ValueError:
            continue
        rel = resolved.as_posix()
        if rel.endswith(".md"):
            rel = rel[:-3]
        if rel and rel not in seen:
            seen.add(rel)
            out.append(rel)
    return out


def _walk_concepts(bundle_root: Path) -> List[Concept]:
    concepts: List[Concept] = []
    for md_path in sorted(bundle_root.rglob("*.md")):
        if md_path.name in RESERVED_FILENAMES:
            continue
        rel = md_path.relative_to(bundle_root).with_suffix("")
        concept_id = "/".join(rel.parts)
        try:
            doc = OKFDocument.parse(md_path.read_text(encoding="utf-8"))
        except OKFDocumentError:
            continue
        fm = doc.frontmatter or {}
        tags = fm.get("tags") or []
        if not isinstance(tags, list):
            tags = [str(tags)]
        concepts.append(Concept(
            id=concept_id,
            type=str(fm.get("type") or "Unknown"),
            title=str(fm.get("title") or concept_id),
            description=str(fm.get("description") or ""),
            resource=str(fm.get("resource") or ""),
            tags=[str(t) for t in tags],
            body=doc.body or "",
            links_to=_extract_links(doc.body or "", md_path.parent, bundle_root),
        ))
    return concepts


def _assign_colors(concepts: List[Concept]) -> Dict[str, str]:
    types = sorted({c.type for c in concepts})
    palette: Dict[str, str] = {}
    for i, t in enumerate(types):
        palette[t] = _PALETTE[i % len(_PALETTE)]
    for c in concepts:
        c.color = palette.get(c.type, _DEFAULT_NODE_COLOR)
    return palette


def _build_graph(concepts: List[Concept], palette: Dict[str, str]) -> Dict[str, Any]:
    ids = {c.id for c in concepts}
    nodes = [c.to_node() for c in concepts]
    edges: List[Dict[str, Any]] = []
    seen_edges = set()
    for c in concepts:
        for target in c.links_to:
            if target == c.id or target not in ids:
                continue
            key = (c.id, target)
            if key in seen_edges:
                continue
            seen_edges.add(key)
            edges.append({"data": {
                "id": f"{c.id}__{target}",
                "source": c.id,
                "target": target,
            }})
    return {
        "nodes": nodes,
        "edges": edges,
        "bodies": {c.id: c.body for c in concepts},
        "types": sorted({c.type for c in concepts}),
        "palette": palette,
    }


def _viewer_dir() -> Path:
    return Path(__file__).resolve().parent / "viewer"


def generate_visualization(bundle_root: Path, out_path: Path, bundle_name=None):
    bundle_root = Path(bundle_root)
    if not bundle_root.is_dir():
        raise FileNotFoundError(f"Bundle directory not found: {bundle_root}")

    concepts = _walk_concepts(bundle_root)
    palette = _assign_colors(concepts)
    graph = _build_graph(concepts, palette)

    vd = _viewer_dir()
    template = (vd / "viz.html").read_text(encoding="utf-8")
    css = (vd / "viz.css").read_text(encoding="utf-8")
    js = (vd / "viz.js").read_text(encoding="utf-8")
    name = bundle_name or bundle_root.resolve().name

    html = (
        template
        .replace("/*__VIZ_CSS__*/", css)
        .replace("/*__VIZ_JS__*/", js)
        .replace("__BUNDLE_NAME__", json.dumps(name))
        .replace("__BUNDLE_DATA__", json.dumps(graph))
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    return {
        "concepts": len(concepts),
        "edges": len(graph["edges"]),
        "bytes": len(html.encode("utf-8")),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render an OKF bundle as a self-contained HTML viewer.")
    ap.add_argument("bundle", help="Path to the bundle root directory.")
    ap.add_argument("--out", default=None, help="Output HTML path (default: <bundle>/viz.html).")
    ap.add_argument("--name", default=None, help="Display name shown in the viewer header.")
    args = ap.parse_args(argv)

    bundle_root = Path(args.bundle)
    if not bundle_root.is_dir():
        print(f"error: not a directory: {bundle_root}", file=sys.stderr)
        return 2

    out_path = Path(args.out) if args.out else bundle_root / "viz.html"
    stats = generate_visualization(bundle_root, out_path, args.name)
    print(f"Wrote {out_path}")
    print(f"  concepts: {stats['concepts']}  edges: {stats['edges']}  "
          f"size: {stats['bytes'] // 1024} KiB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
