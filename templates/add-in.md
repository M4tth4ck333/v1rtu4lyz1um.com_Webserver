# Add-in's.md — Companion Git Repositories & Provisioning Bridge

Companion repositories maintained under [`github.com/M4tth4ck333`](https://github.com/M4tth4ck333) that extend **`v1rtu4lyz1um.com`** (MetaKernel 2.0, `NotebookDom`, `DOM2ORM`, `PyBoyBase`, and WASM/Colab tooling).

## Git Add-ins

| Add-in Repository | Role in `v1rtu4lyz1um.com` | Integration Layer |
| :--- | :--- | :--- |
| [`pyodide-kernel`](https://github.com/M4tth4ck333/pyodide-kernel) | Browser-side Jupyter / MetaKernel bridge for notebook execution | `/files/pyodide/`, `%%qasm`, `NotebookDom` |
| [`kernel_gateway`](https://github.com/M4tth4ck333/kernel_gateway) | Headless Jupyter kernel gateway & HTTP/WebSocket routing | Gateway / `server.py` |
| [`kernel_gateway_demos`](https://github.com/M4tth4ck333/kernel_gateway_demos) | Reference notebooks & client demos for remote kernel sessions | `.ipynb` / Studio import |
| [`emux_orig`](https://github.com/M4tth4ck333/emux_orig) | Retro emulation core reference for multi-console hub integration | `EmulatorBase` / `PyBoyBase` |
| [`android-emulator-container-scripts`](https://github.com/M4tth4ck333/android-emulator-container-scripts) | Containerized Android emulator orchestration scripts | Host / CI provisioning |
| [`android-emulator-hypervisor-driver`](https://github.com/M4tth4ck333/android-emulator-hypervisor-driver) | Hypervisor driver support for VM/emulator acceleration | Kernel / VM layer |
| [`ghdl-yosys-plugin`](https://github.com/M4tth4ck333/ghdl-yosys-plugin) | VHDL/HDL synthesis & co-simulation bridge for FPGA/logic workflows | `dom2cmake` / hardware builds |
| [`Buddy-board-MINI-PCB`](https://github.com/M4tth4ck333/Buddy-board-MINI-PCB) | Hardware PCB reference for printer/controller boards | Hardware / OEM notes |
| [`PyTorrent`](https://github.com/M4tth4ck333/PyTorrent) | Python torrent/artifact distribution helper for large images & `.cbz`/ROM bundles | `/files/` & artifact sync |
| [`systemless-hosts-KernelSU-module`](https://github.com/M4tth4ck333/systemless-hosts-KernelSU-module) | Systemless hosts module for Android/KernelSU test environments | Lab networking |

## Cobbler XML-RPC Provisioning Gateway (`cheroot` + `Flask`)

```python
from __future__ import annotations

import os
import re
import xmlrpc.client
from typing import Any

from cheroot import wsgi
from flask import Flask, jsonify, request

app = Flask(__name__)

# Verbindung zur Cobbler XML-RPC API (Standard-Port 25150)
COBBLER_SERVER = os.environ.get("COBBLER_SERVER", "[http://127.0.0.1:25150/cobbler_api](http://127.0.0.1:25150/cobbler_api)")
COBBLER_USER = os.environ.get("COBBLER_USER", "cobbler")
COBBLER_PASS = os.environ.get("COBBLER_PASS", "cobbler")
MAC_RE = re.compile(r"^[0-9a-fA-F]{2}(:[0-9a-fA-F]{2}){5}$")


def get_cobbler_client() -> xmlrpc.client.ServerProxy:
    return xmlrpc.client.ServerProxy(COBBLER_SERVER, allow_none=True)


def _find_existing_system(client: xmlrpc.client.ServerProxy, token: str, name: str) -> str | None:
    get_handle = getattr(client, "get_system_handle", None)
    if not callable(get_handle):
        return None
    handle = get_handle(name, token)
    return handle if isinstance(handle, str) and handle else None


@app.route("/api/provision/system", methods=["POST"])
def trigger_cobbler_provision():
    data: dict[str, Any] = request.get_json(silent=True) or {}
    system_name = str(data.get("name", "test-vm-node")).strip()
    mac_address = str(data.get("mac", "52:54:00:12:34:56")).strip()
    profile = str(data.get("profile", "ubuntu-default")).strip()

    if not system_name or not MAC_RE.match(mac_address):
        return jsonify({"status": "error", "message": "Ungültiger Systemname oder MAC-Adresse."}), 400

    try:
        client = get_cobbler_client()
        token = client.login(COBBLER_USER, COBBLER_PASS)

        system_id = _find_existing_system(client, token, system_name) or client.new_system(token)
        client.modify_system(system_id, "name", system_name, token)
        client.modify_system(system_id, "image", profile, token)
        client.modify_system(system_id, "netboot_enabled", True, token)
        client.save_system(system_id, token)
        client.sync(token)

        return jsonify({
            "status": "success",
            "message": f"System '{system_name}' mit MAC {mac_address} erfolgreich in Cobbler registriert.",
        })
    except Exception as exc:
        return jsonify({"status": "error", "message": str(exc)}), 502


if __name__ == "__main__":
    host = os.environ.get("PROVISION_HOST", "127.0.0.1")
    port = int(os.environ.get("PROVISION_PORT", "8080"))

    dispatcher = wsgi.PathInfoDispatcher({"/": app})
    server = wsgi.Server((host, port), dispatcher)

    print(f"[PyPy + Cheroot] Provisioning Gateway aktiv auf http://{host}:{port}/api/provision/system")
    try:
        server.start()
    except KeyboardInterrupt:
        server.stop()
```
