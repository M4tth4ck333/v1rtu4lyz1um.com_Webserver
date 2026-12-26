from __future__ import annotations
import os
import platform
import shutil
import sys
from pathlib import Path
from typing import Any
from functools import lru_cache
import hashlib
from importlib.util import find_spec
from flask import Flask, jsonify, make_response, request

app = Flask(__name__)

EMU_LIB_PATH = Path(
    os.environ.get("EMU_CORE_SO", "/content/emu_lcc_cffi/libemu_core.so")
)
ALLOWED_ORIGINS = {
    origin.strip()
    for origin in os.environ.get(
        "ALLOWED_ORIGINS",
        "https://v1rtu4lyz1um.com,https://m4tth4ck333.github.io",
    ).split(",")
    if origin.strip()
}

@lru_cache(maxsize=1)
def _file_sha256(path_str: str, mtime_ns: int, size: int) -> str:
    h = hashlib.sha256()
    with open(path_str, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def inspect_shared_lib(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"exists": False, "path": str(path), "sha256": None, "size_bytes": 0}
    stat = path.stat()
    return {
        "exists": True,
        "path": str(path),
        "size_bytes": stat.st_size,
        "mtime_ns": stat.st_mtime_ns,
        "sha256": _file_sha256(str(path), stat.st_mtime_ns, stat.st_size),
    }


def inspect_pyboy() -> dict[str, Any]:
    spec = find_spec("pyboy")
    if spec is None:
        return {"installed": False, "version": None}
    version = "available"
    try:
        import pyboy  # type: ignore

        version = getattr(pyboy, "__version__", "available")
    except Exception as exc:
        return {"installed": True, "version": None, "import_error": str(exc)}
    return {"installed": True, "version": version}
    
def detect_runtime_info() -> dict[str, Any]:
    impl = platform.python_implementation()  # "CPython" oder "PyPy"
    is_pypy = impl.lower().startswith("pypy") or hasattr(sys, "pypy_version_info")

    lcc_path = shutil.which("lcc")
    fallback_cc = shutil.which("cc") or shutil.which("gcc")

    try:
        import cffi  # type: ignore

        cffi_version = getattr(cffi, "__version__", "available")
        cffi_available = True
    except Exception:
        cffi_version = None
        cffi_available = False

    try:
        import pyboy  # type: ignore

        pyboy_version = getattr(pyboy, "__version__", "available")
        pyboy_installed = True
    except Exception:
        pyboy_version = None
        pyboy_installed = False

    return {
        "python": {
            "implementation": "PyPy3" if is_pypy else impl,
            "version": platform.python_version(),
            "executable": sys.executable,
        },
        "emulator_base": {
            "cffi_available": cffi_available,
            "cffi_version": cffi_version,
            "lcc_path": lcc_path,
            "fallback_compiler": fallback_cc,
            "active_compiler": lcc_path or fallback_cc,
            "shared_lib_path": str(EMU_LIB_PATH),
            "shared_lib_exists": EMU_LIB_PATH.exists(),
        },
        "pyboy": {
            "installed": pyboy_installed,
            "version": pyboy_version,
            "rom_path": os.environ.get("PYBOY_ROM_PATH", "game.gb"),
            "window_mode": "null",
        },
    }


@app.after_request
def add_cors_headers(response):
    origin = request.headers.get("Origin", "")
    if origin in ALLOWED_ORIGINS:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PATCH, PUT, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        response.headers["Vary"] = "Origin"
    return response


@app.route("/api/status", methods=["GET", "OPTIONS"])
def api_status():
    if request.method == "OPTIONS":
        return make_response("", 204)
    return jsonify(detect_runtime_info())
