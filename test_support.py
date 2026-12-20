"""Only launch or stop the test user's temporary Tern socket."""

import os
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from settings import TERN


@contextmanager
def isolated():
    with tempfile.TemporaryDirectory(prefix="tern-test-") as directory:
        env = {
            "PATH": "/usr/bin:/bin",
            "HOME": directory,
            "XDG_RUNTIME_DIR": directory,
            "TERN_BIN": TERN,
            "TERN_CRASH_REPORTS": "0",
            "LANG": "C.UTF-8",
        }
        sock = Path(directory) / "tern/daemon.sock"
        with patch.dict(os.environ, env, clear=True):
            subprocess.run([TERN, "daemon", "--login"], check=True, timeout=10)
            try:
                for _ in range(80):
                    if sock.is_socket():
                        break
                    time.sleep(0.05)
                if not sock.is_socket():
                    raise RuntimeError("Test socket not ready")
                yield Path(directory)
            finally:
                if sock.is_socket():
                    subprocess.run(
                        [TERN, "daemon", "stop", "--socket", str(sock)],
                        check=True,
                        timeout=10,
                    )


def child_env():
    return {
        k: os.environ[k]
        for k in (
            "XDG_RUNTIME_DIR",
            "TERN_BIN",
            "TERN_CRASH_REPORTS",
            "HOME",
            "PATH",
            "LANG",
        )
    }
