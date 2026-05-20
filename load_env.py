"""Load .env from Kakuly.github.io/ or parent portfolio/ (gitignored)."""

from __future__ import annotations

import os


def load_local_env() -> None:
    base = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(base, ".env"),
        os.path.normpath(os.path.join(base, "..", ".env")),
    ]
    seen: set[str] = set()
    for path in candidates:
        if path in seen or not os.path.isfile(path):
            continue
        seen.add(path)
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
