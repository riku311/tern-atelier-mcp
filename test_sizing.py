"""Real isolated Tern daemon, simulated desktop clients. No Windows input."""

import os
import socket
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

import layout
import layout_wire_pb2 as pb
import sizing
from settings import TERN
from test_support import isolated


def cli(*args):
    return subprocess.check_output([TERN, *args], text=True).strip()


@contextmanager
def window():
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(3)
        sock.connect(str(Path(os.environ["XDG_RUNTIME_DIR"]) / "tern/daemon.sock"))
        with sock.makefile("rb") as reader:
            layout.exchange(
                sock, reader, pb.Request(hello=pb.Hello(version=87, kind=1)), "welcome"
            )

            def size(pane, cols, focus=False):
                if focus:
                    sock.sendall(layout.frame(pb.Request(focus=pb.Focus())))
                sock.sendall(
                    layout.frame(
                        pb.Request(
                            resize=pb.Resize(
                                pane=int(pane),
                                cols=cols,
                                rows=40,
                                width=cols * 8,
                                height=640,
                            )
                        )
                    )
                )
                layout.exchange(
                    sock, reader, pb.Request(inspect=pb.Inspect(id=9)), "inspect"
                )

            yield size


def read():
    with layout.layout() as (_, c):
        return {p.pane: p.cols for p in c.snapshot.panes}


def exercise():
    name = "T3-test"
    left = cli("new", "session", name, "--", "/bin/bash", "-c", "sleep 90")
    right = cli("split", left, "right", "--", "/bin/bash", "-c", "sleep 90")
    time.sleep(0.2)
    with window() as first:
        first(left, 80, True)
        first(right, 80)
        r = layout.apply(name, left, percent=60)
        print("one", r["sizing"])
        assert r["sizing"]["status"] == "adjusted"
        assert read()[int(left)] == 96
        with window() as second:
            time.sleep(0.25)
            assert sizing._holder is None
            assert read()[int(left)] == 80
            second(left, 57, True)
            second(right, 57)
            assert layout.apply(name, left, percent=55)["sizing"]["status"] == "native"
            assert read()[int(left)] == 57
            first(left, 86, True)
            assert read()[int(left)] == 86
            print("PASS second client releases temporary sizes; last focus wins")
        with layout.layout() as (_, c):
            before = c.snapshot
        down = cli("split", left, "down", "--", "/bin/bash", "-c", "sleep 90")
        r = layout.apply(name, down, percent=40, before_split=before, anchor=int(left))
        print("split", r["sizing"])
        assert r["sizing"]["status"] == "adjusted"
        assert read()[int(down)] == read()[int(left)] == 86
        first(left, 83, True)
        time.sleep(0.2)
        assert read()[int(left)] == 83 and sizing._holder is None
        print("PASS native focus restores desktop sizes")
        cli("close", down)
        with layout.layout() as (doc, c):
            tree = layout.arrange(doc, name, left, "ratio", 65, "width", {})
            rev = c()
        first(left, 94)
        assert (
            sizing.synced(c.snapshot, rev, int(left), tree)["status"]
            == "client_updated"
        )
        assert read()[int(left)] == 94
        print("PASS no override after client resize")


def main():
    with isolated():
        exercise()


if __name__ == "__main__":
    main()
