from __future__ import annotations

import base64
import hashlib
import io
import threading
import xml.sax.saxutils as saxutils
from pathlib import Path
from typing import Any

try:
    from pyboy import PyBoy
    from pyboy.utils import WindowEvent
except Exception:  # Fallback für Tests/Sandboxes ohne PyBoy
    PyBoy = None  # type: ignore[assignment]
    WindowEvent = None  # type: ignore[assignment]


class PyBoyBase:
    """Thread-sichere Basis für Headless-PyBoy-Ticks, Inputs und DOM/JSONPath-Snapshots."""

    BUTTON_MAP: dict[str, tuple[str, str]] = {
        "up": ("PRESS_ARROW_UP", "RELEASE_ARROW_UP"),
        "down": ("PRESS_ARROW_DOWN", "RELEASE_ARROW_DOWN"),
        "left": ("PRESS_ARROW_LEFT", "RELEASE_ARROW_LEFT"),
        "right": ("PRESS_ARROW_RIGHT", "RELEASE_ARROW_RIGHT"),
        "a": ("PRESS_BUTTON_A", "RELEASE_BUTTON_A"),
        "b": ("PRESS_BUTTON_B", "RELEASE_BUTTON_B"),
        "start": ("PRESS_BUTTON_START", "RELEASE_BUTTON_START"),
        "select": ("PRESS_BUTTON_SELECT", "RELEASE_BUTTON_SELECT"),
    }

    def __init__(self, rom_path: str | Path, *, window: str = "null") -> None:
        self.rom_path = str(rom_path)
        self.window = window
        self.frame_count = 0
        self.last_button: str | None = None
        self._lock = threading.RLock()
        self.pyboy: Any = None
        self.rom_sha256: str | None = None

        path = Path(self.rom_path)
        if path.exists() and path.is_file():
            self.rom_sha256 = self._sha256(path)
            if PyBoy is not None:
                self.pyboy = PyBoy(self.rom_path, window=self.window)

    @staticmethod
    def _sha256(path: Path) -> str:
        h = hashlib.sha256()
        with path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()

    @property
    def active(self) -> bool:
        return self.pyboy is not None

    def tick(self, frames: int = 1) -> int:
        steps = max(1, int(frames))
        with self._lock:
            if self.pyboy is not None:
                for _ in range(steps):
                    self.pyboy.tick()
                    self.frame_count += 1
            else:
                self.frame_count += steps
            return self.frame_count

    def press_button(self, button: str) -> dict[str, Any]:
        key = button.strip().lower()
        if key not in self.BUTTON_MAP:
            return {"ok": False, "error": "unknown_button", "button": button}

        with self._lock:
            self.last_button = key
            if self.pyboy is not None and WindowEvent is not None:
                press_name, release_name = self.BUTTON_MAP[key]
                self.pyboy.send_input(getattr(WindowEvent, press_name))
                self.pyboy.tick()
                self.pyboy.send_input(getattr(WindowEvent, release_name))
                self.pyboy.tick()
                self.frame_count += 2
            else:
                self.frame_count += 2
            return {"ok": True, "button": key, "frame_count": self.frame_count}

    def screen_data_uri(self) -> str:
        with self._lock:
            if self.pyboy is None:
                rom_esc = saxutils.escape(self.rom_path)
                svg = (
                    "<svg xmlns='http://www.w3.org/2000/svg' width='320' height='288'>"
                    "<rect width='100%' height='100%' fill='#161321'/>"
                    f"<text x='16' y='136' fill='#ff8fab' font-family='monospace' font-size='14'>"
                    f"Keine ROM gefunden: {rom_esc}</text>"
                    "<text x='16' y='162' fill='#bde0fe' font-family='monospace' font-size='12'>"
                    "Setze PYBOY_ROM_PATH=/pfad/zu/rom.gb</text></svg>"
                )
                encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
                return f"data:image/svg+xml;base64,{encoded}"

            pil_img = self.pyboy.screen.image
            buf = io.BytesIO()
            pil_img.save(buf, format="PNG")
            b64_png = base64.b64encode(buf.getvalue()).decode("ascii")
            return f"data:image/png;base64,{b64_png}"

    def to_jsonpath_doc(self) -> dict[str, Any]:
        return {
            "pyboy": {
                "active": self.active,
                "rom_path": self.rom_path,
                "rom_sha256": self.rom_sha256,
                "frame_count": self.frame_count,
                "last_button": self.last_button,
                "window": self.window,
            }
        }

    def close(self) -> None:
        with self._lock:
            if self.pyboy is not None:
                self.pyboy.stop(save=False)
                self.pyboy = None
