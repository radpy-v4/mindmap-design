"""
MindMap Design - Markdown & Text Hierarchy Parser
==================================================
Parses Markdown headings, lists, and citations into an IR (Intermediate Representation)
tree suitable for generating interactive, grounded mind maps.

Supported syntax:
- Headings: # (Root), ## (Branch), ### (Sub-branch), #### (Leaf)
- Lists: - or * or 1.
- Grounded Citations / Details: > quote or indented paragraph following a node
- Tags: #tag or [badge]
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class MindMapNode:
    id: str
    label: str
    depth: int
    children: list[MindMapNode] = field(default_factory=list)
    details: str | None = None
    citation: str | None = None
    tags: list[str] = field(default_factory=list)
    relations: list[str] = field(default_factory=list)
    accent: bool = False
    collapsed: bool = False
    file: str | None = None
    line: int | None = None
    end_line: int | None = None
    symbol_id: str | None = None
    module_id: str | None = None


class MarkdownMindMapParser:
    def __init__(self):
        self.node_counter = 0

    def _next_id(self) -> str:
        self.node_counter += 1
        return f"node_{self.node_counter}"

    def parse_markdown(self, text: str) -> MindMapNode:
        lines = text.splitlines()
        root: MindMapNode | None = None

        # Stack entries: (effective_level, node)
        stack: list[tuple[int, MindMapNode]] = []
        current_node: MindMapNode | None = None
        in_fence = False

        for raw_line in lines:
            line = raw_line.rstrip()
            stripped = line.strip()

            if stripped.startswith(("```", "~~~")):
                in_fence = not in_fence
                continue
            if in_fence or not stripped:
                continue

            # Check for relation links such as [Related: X] or [İlişki: X]
            rel_match = re.findall(r'\[(?:İlişki|İlişkili|Bağlantı|Tetikler|Besler|Related|Relates|Uses|Depends):\s*([^\]]+)\]', stripped, re.IGNORECASE)
            if rel_match:
                if current_node:
                    for rel_target in rel_match:
                        current_node.relations.append(rel_target.strip())
                continue

            # Citation quote for current node
            if stripped.startswith(">"):
                if current_node:
                    cite_text = stripped.lstrip("> ").strip()
                    if current_node.citation:
                        current_node.citation += "\n" + cite_text
                    else:
                        current_node.citation = cite_text
                continue

            # Heading match (# Title, ## Subtitle, etc.)
            heading_match = re.match(r'^(#{1,6})\s+(.*)', stripped)
            if heading_match:
                h_level = len(heading_match.group(1))  # 1 to 6
                label = heading_match.group(2).strip()
                node = self._create_node(label, h_level - 1)
                current_node = node

                if root is None:
                    root = node
                    stack = [(h_level, node)]
                elif h_level == 1:
                    node.depth = 1
                    root.children.append(node)
                    stack = [(1, root), (2, node)]
                else:
                    while stack and stack[-1][0] >= h_level:
                        stack.pop()
                    if stack:
                        stack[-1][1].children.append(node)
                    stack.append((h_level, node))
                continue

            # List match (- item, * item, 1. item)
            list_match = re.match(r'^(\s*)([-*+]|\d+\.)\s+(.*)', line)
            if list_match:
                indent = len(list_match.group(1))
                label = list_match.group(3).strip()

                # Determine base heading level from nearest heading in stack
                base_level = 1
                for lvl, n in stack:
                    if lvl < 100:  # headings are 1..6
                        base_level = max(base_level, lvl)

                # Indentation: each 2 spaces is +1 list level
                indent_step = indent // 2
                list_level = 100 + (base_level * 10) + indent_step

                # Calculate visual depth
                node = self._create_node(label, 0)
                current_node = node

                if root is None:
                    root = node
                    stack = [(list_level, node)]
                else:
                    while stack and stack[-1][0] >= list_level:
                        stack.pop()
                    if stack:
                        parent = stack[-1][1]
                        node.depth = parent.depth + 1
                        parent.children.append(node)
                    else:
                        node.depth = 1
                        if root:
                            root.children.append(node)
                    stack.append((list_level, node))
                continue

            # Normal text line (append as detail to current node if exists)
            if current_node:
                if current_node.details:
                    current_node.details += " " + stripped
                else:
                    current_node.details = stripped

        if root is None:
            root = MindMapNode(id="node_0", label="Central Topic", depth=0)

        return root

    def _create_node(self, raw_label: str, depth: int) -> MindMapNode:
        # Extract tags (e.g. #critical, #focal) without eating numeric refs like #42
        tags = re.findall(r"(?:^|\s)#([A-Za-z_]\w*)", raw_label)
        label = re.sub(r"(?:^|\s)#[A-Za-z_]\w*", "", raw_label).strip()

        # Check accent keyword or tag
        accent = False
        if any(t.lower() in ("focal", "accent", "critical", "warning", "key") for t in tags):
            accent = True
        if label.startswith("*") and label.endswith("*") and len(label) > 2:
            accent = True
            label = label.strip("*").strip()

        return MindMapNode(
            id=self._next_id(),
            label=label,
            depth=depth,
            tags=tags,
            accent=accent
        )


def parse_file(file_path: str) -> dict[str, Any]:
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    text = path.read_text(encoding="utf-8")
    parser = MarkdownMindMapParser()
    root_node = parser.parse_markdown(text)
    return asdict(root_node)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python parser.py <markdown_file> [--json]")
        sys.exit(1)

    result = parse_file(sys.argv[1])
    print(json.dumps(result, indent=2, ensure_ascii=False))
