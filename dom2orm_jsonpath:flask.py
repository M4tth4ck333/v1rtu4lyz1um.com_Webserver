from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from flask import Blueprint, jsonify, request

notebook_bp = Blueprint("notebook_dom", __name__, url_prefix="/api/notebooks")


def notebook_sha256(nb_dom: Any) -> str:
    raw = nb_dom.exporters["json"](nb_dom.nb).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def update_cell(
    nb_dom: Any,
    idx: int,
    *,
    source: str | None = None,
    cell_type: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cells = nb_dom.nb.cells
    if idx < 0 or idx >= len(cells):
        return {"ok": False, "error": "cell_index_out_of_range", "index": idx}

    cell = cells[idx]
    if source is not None:
        cell.source = source
    if cell_type is not None and hasattr(cell, "cell_type"):
        cell.cell_type = cell_type
    if metadata is not None:
        merged = dict(getattr(cell, "metadata", {}) or {})
        merged.update(metadata)
        cell.metadata = merged

    return {
        "ok": True,
        "dom_id": nb_dom.dom_id,
        "index": idx,
        "sha256": notebook_sha256(nb_dom),
    }


def create_notebook_blueprint(registry: Any, on_sync: Any = None) -> Blueprint:
    @notebook_bp.route("", methods=["GET", "POST"])
    def notebooks_collection():
        if request.method == "GET":
            return jsonify({"notebooks": registry.list_ids()})

        payload = request.get_json(silent=True) or {}
        dom_id = str(payload.get("dom_id", "")).strip()
        if not dom_id:
            return jsonify({"ok": False, "error": "missing_dom_id"}), 400

        nb_path = Path(payload["nb_path"]) if payload.get("nb_path") else None
        nb_dom = registry.get_or_create(dom_id, nb_path=nb_path)

        cell_type = payload.get("cell_type", "code")
        source = payload.get("source")
        metadata = payload.get("metadata") or {}
        idx = None
        if source is not None:
            if cell_type == "markdown":
                idx = nb_dom.add_markdown_cell(source, metadata=metadata)
            else:
                idx = nb_dom.add_code_cell(source, metadata=metadata)

        digest = notebook_sha256(nb_dom)
        if callable(on_sync):
            on_sync(nb_dom, digest)
        return jsonify({"ok": True, "dom_id": dom_id, "cell_index": idx, "sha256": digest}), 201

    @notebook_bp.route("/<dom_id>/cells/<int:idx>", methods=["PATCH", "PUT"])
    def notebook_cell_update(dom_id: str, idx: int):
        if dom_id not in registry.list_ids():
            return jsonify({"ok": False, "error": "unknown_notebook", "dom_id": dom_id}), 404

        payload = request.get_json(silent=True) or {}
        nb_dom = registry.get_or_create(dom_id)
        res = update_cell(
            nb_dom,
            idx,
            source=payload.get("source"),
            cell_type=payload.get("cell_type"),
            metadata=payload.get("metadata"),
        )
        if not res.get("ok"):
            return jsonify(res), 400

        if callable(on_sync):
            on_sync(nb_dom, res["sha256"])
        return jsonify(res)

    @notebook_bp.route("/<dom_id>/tree", methods=["GET"])
    def notebook_tree(dom_id: str):
        if dom_id not in registry.list_ids():
            return jsonify({"ok": False, "error": "unknown_notebook", "dom_id": dom_id}), 404
        nb_dom = registry.get_or_create(dom_id)
        return jsonify({"ok": True, "tree": nb_dom.to_tree(), "sha256": notebook_sha256(nb_dom)})

    @notebook_bp.route("/<dom_id>/export/<fmt>", methods=["GET"])
    def notebook_export(dom_id: str, fmt: str):
        if dom_id not in registry.list_ids():
            return jsonify({"ok": False, "error": "unknown_notebook", "dom_id": dom_id}), 404
        nb_dom = registry.get_or_create(dom_id)
        exporter = nb_dom.exporters.get(fmt)
        if exporter is None:
            return jsonify({"ok": False, "error": "unsupported_format", "formats": sorted(nb_dom.exporters)}), 400
        return exporter(nb_dom.nb), 200, {"Content-Type": "text/plain; charset=utf-8"}

    return notebook_bp
