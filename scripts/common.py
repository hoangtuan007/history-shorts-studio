"""Shared helpers: .env loading, episode paths, JSON IO and fail-closed exits.

Exit codes used by every script:
    0  gate passed
    1  gate failed (the content has a problem; loop back to a stage)
    2  could not run (missing key/file, API error, unparseable output) — never a pass
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
EXIT_PASS, EXIT_FAIL, EXIT_ERROR = 0, 1, 2


def load_env(path: Path = REPO / ".env") -> None:
    """Minimal .env loader (KEY=VALUE lines). Real environment variables win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def die(msg: str, code: int = EXIT_ERROR) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(code)


def episode_dir(arg: str) -> Path:
    p = Path(arg)
    if not p.is_absolute():
        p = (Path.cwd() / p).resolve()
    if not p.is_dir():
        die(f"episode folder not found: {p}")
    return p


def read_json(path: Path):
    if not path.exists():
        die(f"missing file: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        die(f"invalid JSON in {path}: {exc}")


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha256(path: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.S)


def extract_json(text: str):
    """Pull the first JSON object/array out of a model reply (fenced or bare).

    Raises ValueError when nothing parseable is found — callers must treat that as EXIT_ERROR.
    """
    if not text or not text.strip():
        raise ValueError("empty model reply")
    candidates = [m.group(1) for m in _FENCE.finditer(text)] + [text]
    for cand in candidates:
        cand = cand.strip()
        try:
            return json.loads(cand)
        except json.JSONDecodeError:
            pass
        # try the bracket that opens first, so an array of objects is not cut down to its first object
        pairs = sorted((("{", "}"), ("[", "]")), key=lambda p: (cand.find(p[0]) == -1, cand.find(p[0])))
        for open_ch, close_ch in pairs:
            start, end = cand.find(open_ch), cand.rfind(close_ch)
            if start != -1 and end > start:
                try:
                    return json.loads(cand[start:end + 1])
                except json.JSONDecodeError:
                    continue
    raise ValueError("no JSON found in model reply")
