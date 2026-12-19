"""Guarda a sessão de login: no chaveiro do sistema (libsecret) ou, sem ele, num arquivo 0600."""

from __future__ import annotations

import os
from pathlib import Path

from planeja.auth import Session

try:
    import gi

    gi.require_version("Secret", "1")
    from gi.repository import Secret

    SCHEMA = Secret.Schema.new(
        "io.github.brendo_garagem.Planeja.Session", Secret.SchemaFlags.NONE,
        {"app": Secret.SchemaAttributeType.STRING},
    )
except (ImportError, ValueError):
    Secret = None

ATTRS = {"app": "planeja"}


def _file() -> Path:
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return Path(base) / "planeja" / "session.json"


def save(session: Session) -> None:
    if Secret is not None:
        try:
            Secret.password_store_sync(SCHEMA, ATTRS, Secret.COLLECTION_DEFAULT,
                                       "Planejá", session.to_json(), None)
            _file().unlink(missing_ok=True)
            return
        except Exception:  # sem serviço de chaveiro (ex.: Snap sem a permissão): usa o arquivo
            pass
    path = _file()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(session.to_json())


def load() -> Session | None:
    if Secret is not None:
        try:
            text = Secret.password_lookup_sync(SCHEMA, ATTRS, None)
            if text:
                return Session.from_json(text)
        except Exception:
            pass
    path = _file()
    if path.exists():
        try:
            return Session.from_json(path.read_text())
        except (ValueError, TypeError):
            return None
    return None


def clear() -> None:
    if Secret is not None:
        try:
            Secret.password_clear_sync(SCHEMA, ATTRS, None)
        except Exception:
            pass
    _file().unlink(missing_ok=True)
