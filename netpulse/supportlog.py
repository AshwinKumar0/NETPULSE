"""Bounded application log for support, separate from diagnostic evidence.

Operational events only: run lifecycle, storage failures, monitor and
notification failures, startup failures. Hostnames, addresses, tokens and
other secrets are never written by callers; `redact` is defence in depth
for anything that does slip into a message. Raw measurements stay in the
SQLite history and are unaffected by log level or rotation.
"""

import gzip
import json
import logging
import logging.handlers
import os
import re
import shutil
import threading
from pathlib import Path

LOGGER = logging.getLogger("netpulse")
_LOCK = threading.Lock()
_FOLDER = None
_LEVEL = "INFO"

_PATTERNS = (
    (re.compile(r"(?i)\b(authorization\s*:\s*bearer|bearer)\s+\S+"), r"\1 [redacted]"),
    (
        re.compile(
            r"(?i)\b(password|passwd|secret|token|x-netpulse|api[-_]?key)\b\s*[:=]\s*\S+"
        ),
        r"\1=[redacted]",
    ),
    (re.compile(r"([a-z][a-z0-9+.-]*://)[^/@\s]+@"), r"\1[redacted]@"),
)


def redact(text):
    value = str(text)
    for pattern, replacement in _PATTERNS:
        value = pattern.sub(replacement, value)
    return value


def _rotate(source, dest):
    if str(source).endswith(".gz"):
        os.replace(source, dest)
        return
    with open(source, "rb") as incoming, gzip.open(dest, "wb") as outgoing:
        shutil.copyfileobj(incoming, outgoing)
    os.remove(source)


def _namer(name):
    return name if name.endswith(".gz") else name + ".gz"


def configure(folder, level=None, max_bytes=1_000_000, backup_count=3):
    """Point the application logger at <folder>/logs/app.log (idempotent)."""
    global _FOLDER, _LEVEL
    with _LOCK:
        chosen = (level or os.environ.get("NETPULSE_LOG_LEVEL") or "INFO").upper()
        numeric = logging.getLevelNamesMapping().get(chosen, logging.INFO)
        if chosen not in logging.getLevelNamesMapping():
            chosen = "INFO"
            numeric = logging.INFO
        log_dir = Path(folder) / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        for handler in list(LOGGER.handlers):
            LOGGER.removeHandler(handler)
            handler.close()
        handler = logging.handlers.RotatingFileHandler(
            log_dir / "app.log",
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf8",
        )
        handler.rotator = _rotate
        handler.namer = _namer
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        LOGGER.addHandler(handler)
        LOGGER.setLevel(numeric)
        LOGGER.propagate = False
        _FOLDER = Path(folder)
        _LEVEL = chosen
        return log_dir / "app.log"


def level_name():
    return _LEVEL


def event(level, name, **fields):
    """Write one structured, redacted operational event (no-op before configure)."""
    if not LOGGER.handlers:
        return
    payload = {"event": name}
    for key, value in fields.items():
        if value is not None:
            payload[key] = redact(value)[:200]
    getattr(LOGGER, level.lower(), LOGGER.info)(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    )


def tail(lines=100):
    """Return the most recent redacted lines from the active log file."""
    if _FOLDER is None:
        return []
    path = _FOLDER / "logs" / "app.log"
    try:
        text = path.read_text(encoding="utf8", errors="replace")
    except OSError:
        return []
    return [redact(line) for line in text.splitlines()[-max(1, lines):]]
