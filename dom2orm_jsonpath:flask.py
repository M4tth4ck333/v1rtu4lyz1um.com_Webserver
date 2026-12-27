from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Callable

from flask import Blueprint, jsonify, request


def notebook_sha256(nb_dom: Any) -> str:
    raw = nb_dom.exporters["json"](nb_dom.nb).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _resolve_contained_path(base_dir: Path | None, raw_path: str | None) -> Path | None:
    if not raw_path:
        return None
    candidate = Path(raw_path)
    if base_dir is None:
        return candidate
    root = base_dir.resolve()
    resolved = (root / candidate).resolve() if not candidate.is_absolute() else candidate.resolve()
    if resolved != root and root not in resolved.parents:
        raise ValueError("path_traversal_blocked")
    return resolved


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


def create_notebook_blueprint(
    registry: Any,
    on_sync: Callable[[Any, str], None] | None = None,
    *,
    orm_store: dict[str, dict[str, Any]] | None = None,
    files_root: Path | None = None,
    blueprint_name: str | None = None,
) -> Blueprint:
    store: dict[str, dict[str, Any]] = orm_store if orm_store is not None else {}
    bp_name = blueprint_name or f"notebook_dom_{id(registry)}"
    bp = Blueprint(bp_name, __name__, url_prefix="/api/notebooks")

    def _sync_orm(nb_dom: Any, digest: str, *, cmake_sha256: str | None = None) -> dict[str, Any]:
        entry = {
            "doc_id": nb_dom.dom_id,
            "sha256": digest,
            "cmake_sha256": cmake_sha256,
            "drift": bool(
                cmake_sha256
                and store.get(nb_dom.dom_id, {}).get("cmake_sha256")
                and store[nb_dom.dom_id]["cmake_sha256"] != cmake_sha256
            ),
            "tree": nb_dom.to_tree(),
        }
        store[nb_dom.dom_id] = entry
        if callable(on_sync):
            on_sync(nb_dom, digest)
        return entry

    @bp.route("", methods=["GET", "POST"])
    def notebooks_collection():
        if request.method == "GET":
            return jsonify({"notebooks": registry.list_ids()})

        payload = request.get_json(silent=True) or {}
        dom_id = str(payload.get("dom_id", "")).strip()
        if not dom_id:
            return jsonify({"ok": False, "error": "missing_dom_id"}), 400

        try:
            nb_path = _resolve_contained_path(files_root, payload.get("nb_path"))
        except ValueError:
            return jsonify({"ok": False, "error": "path_traversal_blocked"}), 403

        nb_dom = registry.get_or_create(dom_id, nb_path=nb_path)

        source = payload.get("source")
        cell_type = payload.get("cell_type", "code")
        metadata = payload.get("metadata") or {}
        idx = None
        if source is not None:
            idx = (
                nb_dom.add_markdown_cell(source, metadata=metadata)
                if cell_type == "markdown"
                else nb_dom.add_code_cell(source, metadata=metadata)
            )

        digest = notebook_sha256(nb_dom)
        entry = _sync_orm(nb_dom, digest, cmake_sha256=payload.get("cmake_sha256"))
        return jsonify({"ok": True, "dom_id": dom_id, "cell_index": idx, "sha256": digest, "orm": entry}), 201

    @bp.route("/<dom_id>/cells/<int:idx>", methods=["PATCH", "PUT"])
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

        entry = _sync_orm(nb_dom, res["sha256"], cmake_sha256=payload.get("cmake_sha256"))
        res["drift"] = entry["drift"]
        return jsonify(res)

    @bp.route("/<dom_id>/dom2orm", methods=["GET", "POST"])
    def notebook_dom2orm(dom_id: str):
        if dom_id not in registry.list_ids():
            return jsonify({"ok": False, "error": "unknown_notebook", "dom_id": dom_id}), 404
        nb_dom = registry.get_or_create(dom_id)
        digest = notebook_sha256(nb_dom)

        if request.method == "POST":
            payload = request.get_json(silent=True) or {}
            entry = _sync_orm(nb_dom, digest, cmake_sha256=payload.get("cmake_sha256"))
            return jsonify({"ok": True, "orm": entry})

        entry = store.get(dom_id) or _sync_orm(nb_dom, digest)
        return jsonify({"ok": True, "orm": entry})

    @bp.route("/<dom_id>/jsonpath", methods=["GET", "POST"])
    def notebook_jsonpath(dom_id: str):
        if dom_id not in registry.list_ids():
            return jsonify({"ok": False, "error": "unknown_notebook", "dom_id": dom_id}), 404
        nb_dom = registry.get_or_create(dom_id)
        if request.method == "POST":
            payload = request.get_json(silent=True) or {}
            expr = str(payload.get("path", "$"))
        else:
            expr = request.args.get("path", "$")
        value = nb_dom.query_jsonpath(expr)
        return jsonify({"ok": True, "dom_id": dom_id, "path": expr, "value": value, "sha256": notebook_sha256(nb_dom)})

    @bp.route("/<dom_id>/tree", methods=["GET"])
    def notebook_tree(dom_id: str):
        if dom_id not in registry.list_ids():
            return jsonify({"ok": False, "error": "unknown_notebook", "dom_id": dom_id}), 404
        nb_dom = registry.get_or_create(dom_id)
        return jsonify({"ok": True, "tree": nb_dom.to_tree(), "sha256": notebook_sha256(nb_dom)})

    @bp.route("/<dom_id>/export/<fmt>", methods=["GET"])
    def notebook_export(dom_id: str, fmt: str):
        if dom_id not in registry.list_ids():
            return jsonify({"ok": False, "error": "unknown_notebook", "dom_id": dom_id}), 404
        nb_dom = registry.get_or_create(dom_id)
        exporter = nb_dom.exporters.get(fmt)
        if exporter is None:
            return jsonify({"ok": False, "error": "unsupported_format", "formats": sorted(nb_dom.exporters)}), 400
        content = exporter(nb_dom.nb)
        if not isinstance(content, str):
            content = json.dumps(content, indent=2, ensure_ascii=False)
        return content, 200, {"Content-Type": "text/plain; charset=utf-8"}

    return bp
