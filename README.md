Hier ist die bereinigte und an euren aktuellen Stand angepasste **`README.md`** (ohne die kaputten harten Zeilenumbrüche, ergänzt um **Pyodide-WASM / `%%qasm`**, **`PyBoyBase`**, **`f2c`/`xbuildenv`/`pywasmcross`**, **Lizenz-Trennung MIT vs. MPL-2.0** und die neuen **API-Endpunkte**):

```markdown
# v1rtu4lyz1um.com — Open Emulator & MetaKernel 2.0 Studio

**v1rtu4lyz1um.com** is an open emulator, build-bridge, and experimental runtime workspace built around **Google Colab** (`CPython` and `PyPy3` / `ipypy3`) and a browser-based **ReactPy HTML5 Studio** (`MetaKernel 2.0`). It pairs a C-backed `EmulatorBase` (`cffi` with `lcc` and `cc`/`gcc` fallback) with thread-safe `PyBoyBase` emulation, **Pyodide WASM** (`%%qasm`, `micropip`), `DOM2ORM` / `JSONPath` state inspection, `NotebookDom` synchronization, and web/gateway bridges (`Flask`, `Socketify`, `Cheroot`).

## Core Architecture

- **Colab Emulator Core (`EmulatorBase`, `cffi`, `lcc` / `cc`):** Compiles C emulation kernels (`lcc` when present in `PATH`, falling back to `cc`/`gcc`) into shared libraries (`.so`) loaded via `cffi.FFI().dlopen(...)` so execution works across both **CPython** and **PyPy3**.
- **Game Boy / Emulator Frontends (`PyBoyBase` & ReactPy):** Provides a thread-safe headless `PyBoyBase` (`RLock`, `window="null"`, `to_jsonpath_doc()`, escaped SVG fallback) for frame stepping, button inputs, and screen streaming to ReactPy or web endpoints.
- **Browser Runtime (`MetaKernel 2.0` HTML5 Studio & Pyodide WASM):** Single-file studio with `localStorage` persistence, `%%qasm` / `%%jsonpath` / `%%c` / `%pyboy` / `%ipv8` magics, `.ipynb` import/export, a Studio Shell (`status`, `dom2cmake`, `pyodide`, `bridges`), and lazy-loaded **Pyodide** (`/files/pyodide/` first, CDN fallback).
- **WASM / Cross-Build Pipeline (`f2c`, `xbuildenv`, `pywasmcross`, `pyodide2cmake`):** Pre-/post-patches Fortran sources (LAPACK/BLAS/PROPACK/ODEPACK) via `fix_f2c_input` / `fix_f2c_output`, wraps Emscripten/WASM cross-compilation via `pywasmcross`, builds `xbuildenv` manifests with SHA-256 checks, and emits CMake `SIDE_MODULE` fragments from build DOMs.
- **DOM2ORM & JSONPath State Layer:** Maps structured DOM/node trees into SQLite via SQLAlchemy (`Dom2OrmMapper`) and exposes JSONPath-style queries (`$`, `$.nodes.*`, `$.nodes.<id>`) plus `sha256` / `cmake_sha256` drift checks.
- **NotebookDom & Gateway Sync (`dom2orm_jsonpath_flask.py`):** Registers `NotebookDom` instances via `NotebookRegistry`, supports adding and updating code/markdown cells with `on_sync` hooks into `DOM2ORM`, exports to JSON/Markdown/HTML (`nbconvert` optional), and serves workspace files under `/files/`.
- **Hostinger, TLS & Base64 Helpers:** Configures `hostinger_api` from `HOSTINGER_API_TOKEN` with `verify_ssl=True`, redacts sensitive headers (`sanitize_headers`), and encodes/decodes standard or URL-safe Base64 (`encode_b64`, `decode_b64`).

## Quick Start in Colab & Local Python

```bash
pip install cffi flask sqlalchemy reactpy pyboy pillow nbformat nbconvert
python dom2orm_jsonpath_flask.py

```

For the standalone Colab `EmulatorBase` (`lcc` + `cffi` + `CPython`/`PyPy3`) cells, run the `EmulatorBase` setup cell first and then execute the `CPython` and `pypy3`/`ipypy3` check cell against `/content/emu_lcc_cffi/libemu_core.so`.

To run the HTML5 Studio locally, serve the landing page alongside `server.py` (optional: mount a pinned Pyodide release under `/files/pyodide/` with `pyodide-lock.json` for offline WASM/QASM execution).

## Key Endpoints & Modules

| Target | Role |
| --- | --- |
| `v1rtu4lyz1um.com` | Project domain, Colab-based emulator hub, and HTML5 Studio |
| `GET /api/status` | Runtime health check consumed by the Studio header and shell |
| `GET /files/` & `GET /files/<path>` | Directory listing and file serving scoped to the workspace folder |
| `GET, POST /api/notebooks` | List registered `NotebookDom` instances or append cells |
| `PATCH, PUT /api/notebooks/<dom_id>/cells/<idx>` | Update a cell by index and re-sync into `DOM2ORM` |
| `GET, POST /api/notebooks/<dom_id>/dom2orm` | Inspect or sync `DOM2ORM` state including `sha256` and `cmake_sha256` drift |
| `GET, POST /api/notebooks/<dom_id>/jsonpath` | Evaluate JSONPath expressions against a registered notebook |
| `GET /api/notebooks/<dom_id>/tree` & `/export/<fmt>` | Return DOM tree or export as `json`, `md`, `html`, or `nbconvert_*` |
| `GET /api/dom2orm/<doc_id>` & `GET /api/jsonpath/<doc_id>` | Read persisted top-level `DOM2ORM` documents and evaluate JSONPath |

## Security & Operational Notes

* **Path Containment:** `/files/` and `nb_path` inputs resolve against the workspace root and reject out-of-bounds paths with `403`.
* **Secrets & TLS:** Read `HOSTINGER_API_TOKEN` from environment variables only, keep `verify_ssl=True` by default, and keep `Authorization`, `Cookie`, and token values redacted in logs and error outputs.
* **No Unchecked Remote Writes:** Browser `%%qasm` / `micropip` cells execute inside WASM or the local simulator; hardware/storage writes stay behind server-side gates.

## Licensing

Original code for **v1rtu4lyz1um.com** is licensed under the **MIT License**:

> MIT License
> Copyright (c) 2026 Jan Schroeder (v1rtu4lyz1um.com)
> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:
> The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

Components derived from **Pyodide** (`pyodide`, `pyodide-build`, `pywasmcross`, `xbuildenv`, `pyodide-kernel`, `pyodide-sdl2`) remain under the **Mozilla Public License Version 2.0 (MPL-2.0)** in their respective files/forks.

```

<ElicitationsGroup message="Nächster Schritt für das Repo:">
  <Elicitation label="LICENSE-Split prüfen" query="Erstelle eine kurze THIRD_PARTY_NOTICES.md für die MPL-2.0-Dateien aus pyodide, pyodide-build und pyodide-sdl2."/>
  <Elicitation label="Installations-Befehl für WASM" query="Ergänze die README um den exakten pyodide-build / xbuildenv-Ablauf inklusive SHA-256-Manifest-Check."/>
</ElicitationsGroup>

```
