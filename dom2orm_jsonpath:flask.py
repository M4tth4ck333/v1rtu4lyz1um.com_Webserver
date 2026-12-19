from __future__ import annotations

import json
from pathlib import Path
from typing import Any

try:
    import nbformat
    from nbconvert import HTMLExporter, MarkdownExporter, PythonExporter
except ImportError:
    nbformat = None  # type: ignore[assignment]
    HTMLExporter = None  # type: ignore[assignment]
    MarkdownExporter = None  # type: ignore[assignment]
    PythonExporter = None  # type: ignore[assignment]


class _FallbackCell:
    def __init__(self, cell_type: str, source: str, metadata: dict[str, Any] | None = None) -> None:
        self.cell_type = cell_type
        self.source = source
        self.metadata = metadata or {}


class _FallbackNotebook:
    def __init__(self, title: str = "notebook") -> None:
        self.title = title
        self.cells: list[_FallbackCell] = []
        self.metadata: dict[str, Any] = {}


class NotebookDom:
    def __init__(self, dom_id: str, nb: Any = None, nb_path: Path | None = None) -> None:
        self.dom_id = dom_id
        self.nb_path = nb_path
        if nb is not None:
            self.nb = nb
        elif nbformat is not None and nb_path is not None and nb_path.exists():
            self.nb = nbformat.read(str(nb_path), as_version=4)
        elif nbformat is not None:
            self.nb = nbformat.v4.new_notebook()
        else:
            self.nb = _FallbackNotebook(title=dom_id)

        self.exporters: dict[str, Any] = {
            "json": lambda n: json.dumps(
                {
                    "dom_id": self.dom_id,
                    "cells": [
                        {
                            "index": i,
                            "cell_type": getattr(c, "cell_type", "code"),
                            "source": getattr(c, "source", ""),
                            "metadata": dict(getattr(c, "metadata", {}) or {}),
                        }
                        for i, c in enumerate(n.cells)
                    ],
                },
                indent=2,
                ensure_ascii=False,
            ),
            "md": lambda n: "\n\n".join(
                f"```python\n{getattr(c, 'source', '')}\n```"
                if getattr(c, "cell_type", "code") == "code"
                else str(getattr(c, "source", ""))
                for c in n.cells
            ),
            "html": lambda n: "<pre>"
            + "\n---\n".join(str(getattr(c, "source", "")) for c in n.cells)
            + "</pre>",
        }
        if nbformat is not None and HTMLExporter is not None:
            self.exporters["nbconvert_html"] = lambda n: HTMLExporter().from_notebook_node(n)[0]
        if nbformat is not None and MarkdownExporter is not None:
            self.exporters["nbconvert_md"] = lambda n: MarkdownExporter().from_notebook_node(n)[0]
        if nbformat is not None and PythonExporter is not None:
            self.exporters["nbconvert_py"] = lambda n: PythonExporter().from_notebook_node(n)[0]

    def add_code_cell(self, source: str, metadata: dict[str, Any] | None = None) -> int:
        cell = (
            nbformat.v4.new_code_cell(source=source, metadata=metadata or {})
            if nbformat is not None
            else _FallbackCell("code", source, metadata=metadata)
        )
        self.nb.cells.append(cell)
        return len(self.nb.cells) - 1

    def add_markdown_cell(self, source: str, metadata: dict[str, Any] | None = None) -> int:
        cell = (
            nbformat.v4.new_markdown_cell(source=source, metadata=metadata or {})
            if nbformat is not None
            else _FallbackCell("markdown", source, metadata=metadata)
        )
        self.nb.cells.append(cell)
        return len(self.nb.cells) - 1

    def to_tree(self) -> dict[str, Any]:
        return {
            "id": self.dom_id,
            "tag": "notebook",
            "text": self.nb_path.name if self.nb_path else self.dom_id,
            "attrs": {"cells_count": len(self.nb.cells)},
            "children": [
                {
                    "id": f"{self.dom_id}_cell_{i}",
                    "tag": getattr(c, "cell_type", "code"),
                    "text": getattr(c, "source", ""),
                    "attrs": {"index": i, "metadata": dict(getattr(c, "metadata", {}) or {})},
                }
                for i, c in enumerate(self.nb.cells)
            ],
        }

    def query_jsonpath(self, path_expr: str = "$", default: Any = None) -> Any:
        payload = {
            "dom_id": self.dom_id,
            "cells": [
                {
                    "index": i,
                    "cell_type": getattr(c, "cell_type", "code"),
                    "source": getattr(c, "source", ""),
                    "metadata": dict(getattr(c, "metadata", {}) or {}),
                }
                for i, c in enumerate(self.nb.cells)
            ],
        }
        expr = (path_expr or "$").strip()
        if expr == "$":
            return payload

        clean = expr[2:] if expr.startswith("$.") else expr.lstrip("$")
        curr: Any = payload
        for part in clean.split("."):
            if not part:
                continue
            if part == "*":
                if isinstance(curr, dict):
                    curr = list(curr.values())
                elif isinstance(curr, list):
                    curr = list(curr)
                else:
                    return default
            elif isinstance(curr, dict) and part in curr:
                curr = curr[part]
            elif isinstance(curr, list) and part.isdigit():
                idx = int(part)
                if 0 <= idx < len(curr):
                    curr = curr[idx]
                else:
                    return default
            else:
                return default
        return curr


class NotebookRegistry:
    def __init__(self) -> None:
        self._items: dict[str, NotebookDom] = {}

    def get_or_create(self, dom_id: str, nb_path: Path | None = None) -> NotebookDom:
        if dom_id not in self._items:
            self._items[dom_id] = NotebookDom(dom_id=dom_id, nb_path=nb_path)
        return self._items[dom_id]

    def list_ids(self) -> list[str]:
        return sorted(self._items.keys())
