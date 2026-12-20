"""Configuration shared by the stdio adapter and transient HTTP workers."""

import hashlib
import ipaddress
import json
import os
import re
import shutil
from pathlib import Path
from urllib.parse import quote, urlsplit

TERN = (
    os.environ.get("TERN_BIN")
    or shutil.which("tern")
    or str(Path.home() / ".local/bin/tern")
)
KEYS = (
    "TERN_REVIEW_HOST",
    "TERN_REMOTE_HOSTS",
    "TERN_SHARED_ROOTS",
    "TERN_EXCLUDED_ROOTS",
)


def host():
    addr = ipaddress.IPv4Address(os.environ.get("TERN_REVIEW_HOST") or "127.0.0.1")
    if addr.is_unspecified or addr.is_multicast or addr.is_reserved:
        raise ValueError("Specify a single local IPv4 interface")
    return str(addr)


def roots(key):
    values = []
    for value in os.environ.get(key, "").split(os.pathsep):
        if not value:
            continue
        root = absolute(value)
        if root == Path("/"):
            raise ValueError("A configured root must be narrower than /")
        values.append(root)
    return values


def absolute(value):
    path = Path(value)
    if (
        not path.is_absolute()
        or ".." in path.parts
        or value.startswith("//")
        or not value.isprintable()
    ):
        raise ValueError("Expected a printable absolute path without traversal")
    return path


def allowed(path):
    if any(path.is_relative_to(r) for r in roots("TERN_EXCLUDED_ROOTS")):
        raise ValueError("Excluded review path")
    return path


def file_path(value):
    p = allowed(absolute(value))
    resolved = allowed(p.resolve(strict=True))
    if not resolved.is_file() or not str(resolved).isprintable():
        raise ValueError("Expected a regular file")
    return resolved


def remote(value):
    name, sep, path = value.partition(":")
    if (
        not sep
        or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", name)
        or name
        not in [n.strip() for n in os.environ.get("TERN_REMOTE_HOSTS", "").split(",")]
    ):
        raise ValueError("Remote SSH alias is not enabled")
    return name, allowed(absolute(path))


def report_url(path):
    root = os.environ.get("TERN_HTML_ROOT")
    base = os.environ.get("TERN_HTML_BASE_URL")
    if not (root and base) or path.suffix.lower() not in (".htm", ".html"):
        return None
    root = absolute(root).resolve()
    path = path.resolve()
    if not path.is_relative_to(root):
        return None
    u = urlsplit(base)
    if (
        u.scheme not in ("http", "https")
        or not u.hostname
        or u.username is not None
        or u.query
        or u.fragment
        or not base.isprintable()
    ):
        raise ValueError("Invalid HTML base URL")
    return base.rstrip("/") + "/" + quote(path.relative_to(root).as_posix())


def worker_env():
    return {k: os.environ.get(k, "") for k in KEYS} | {"TERN_REVIEW_HOST": host()}


def namespace():
    return hashlib.sha256(
        json.dumps(worker_env(), sort_keys=True).encode()
    ).hexdigest()[:16]
