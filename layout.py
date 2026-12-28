"""Tern 1.0 local CLI client for revision-checked layout updates only."""

import json
import os
import socket
import struct
import time
from contextlib import contextmanager
from pathlib import Path

from google.protobuf.message import DecodeError

import layout_wire_pb2 as pb

# Advertise only the original layout subset. Welcome reports the daemon's
# own level. Later fields (including Hello.native) are not required here.
CLIENT_VERSION = 87
SUPPORTED_DAEMONS = (87, 89, 98, 102, 103)
LAYOUT_ERRORS = (OSError, ValueError, RuntimeError, KeyError, DecodeError, struct.error)


def frame(request):
    data = request.SerializeToString()
    return struct.pack("<I", len(data)) + data


def receive(reader):
    header = reader.read(4)
    if len(header) != 4:
        raise ConnectionError("Tern closed the connection")
    (size,) = struct.unpack("<I", header)
    if size > 64 * 1024 * 1024:
        raise ValueError("Oversize Tern frame")
    data = reader.read(size)
    if len(data) != size:
        raise ConnectionError("Incomplete Tern frame")
    return pb.Reply.FromString(data)


def exchange(sock, reader, request, field):
    sock.sendall(frame(request))
    deadline = time.monotonic() + 4
    while time.monotonic() < deadline:
        reply = receive(reader)
        if reply.HasField(field):
            return getattr(reply, field)
    raise TimeoutError(field)


class UnsupportedProtocol(ValueError):
    pass


def handshake(sock, reader, *, kind=2):
    request = pb.Request(hello=pb.Hello(version=CLIENT_VERSION, kind=kind))
    version = exchange(sock, reader, request, "welcome").version
    if version not in SUPPORTED_DAEMONS:
        raise UnsupportedProtocol(
            f"Unsupported Tern layout version {version}; expected one of {SUPPORTED_DAEMONS}"
        )
    return version


def daemon_path():
    return os.getenv("TERN_DAEMON_SOCKET") or str(
        Path(os.getenv("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
        / "tern/daemon.sock"
    )


@contextmanager
def layout():
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(4)
        client.connect(daemon_path())
        with client.makefile("rb") as reader:

            def send(request, field):
                return exchange(client, reader, request, field)

            level = handshake(client, reader)
            snap = send(pb.Request(inspect=pb.Inspect(id=1)), "inspect")
            if snap.id != 1 or not snap.revision:
                raise ValueError("No revisioned layout")
            doc = json.loads(snap.layout)

            def commit():
                swap = pb.Swap(
                    id=2,
                    base=snap.revision,
                    json=json.dumps(doc, ensure_ascii=False, allow_nan=False),
                )
                result = send(pb.Request(swap=swap), "result")
                if result.id != 2 or not result.swapped:
                    raise RuntimeError("Layout changed concurrently; retry")
                return result.revision

            commit.protocol = level
            commit.snapshot = snap
            yield doc, commit


def leaves(node):
    if "Leaf" in node:
        return [node["Leaf"]]
    s = node["Split"]
    return leaves(s["a"]) + leaves(s["b"])


def share(node, target, fraction, axis=None):
    """Set the share of the branch containing target at its nearest matching split."""
    if "Leaf" in node:
        return False
    s = node["Split"]
    side = "a" if target in leaves(s["a"]) else "b"
    if share(s[side], target, fraction, axis):
        return True
    if axis and s["axis"] != axis:
        return False
    s["ratio"] = round(fraction if side == "a" else 1 - fraction, 4)
    return True


def tiled_tab(doc, session, pane):
    spaces = [s for s in doc["spaces"] if s["name"] == session]
    if len(spaces) != 1:
        raise ValueError("Missing or ambiguous session")
    space = spaces[0]
    tabs = [
        t
        for t in doc["tabs"]
        if t["space"] == space["id"] and int(pane) in leaves(t["root"])
    ]
    if len(tabs) != 1:
        raise ValueError("Pane is not in one tiled tab")
    return space, tabs[0]


def rename_tab(session, pane, title):
    """Change only the tab label, preserving the session used for routing."""
    try:
        with layout() as (doc, commit):
            space, tab = tiled_tab(doc, session, pane)
            # Tern 1.0.6 links a new session's name to its first tab. Unlink
            # just that tab and set its name in the same revision-checked edit.
            if space.get("shared_tab") == tab["id"]:
                del space["shared_tab"]
            elif tab.get("name") == title:
                return
            tab["name"] = title
            commit()
    except UnsupportedProtocol:
        # A title is optional. Never fall back to a potentially linked CLI rename.
        return


def arrange(doc, session, pane, mode, percent, axis, monitors):
    _, tab = tiled_tab(doc, session, pane)
    root = tab["root"]
    if mode == "ratio":
        if not 10 <= percent <= 90:
            raise ValueError("Choose 10..90 percent")
        if not share(
            root,
            int(pane),
            percent / 100,
            {"width": "Row", "height": "Column", "nearest": None}[axis],
        ):
            raise ValueError("No matching divider")
    elif mode in ("preview", "web-debug", "dashboard"):
        # Detach only the preset leaves. Keep every unrelated subtree and split ID.
        slots = ("gpu", "nvtop", "btop") if mode == "dashboard" else ("view",)
        selected = [int(monitors[k]["pane"]) for k in slots]
        band = []
        if mode != "dashboard" and all(
            k in monitors and int(monitors[k]["pane"]) in leaves(root)
            for k in ("gpu", "nvtop", "btop")
        ):
            band = [int(monitors[k]["pane"]) for k in ("gpu", "nvtop", "btop")]
        if (
            len(set(selected)) != len(slots)
            or int(pane) in selected
            or not set(selected) <= set(leaves(root))
        ):
            raise ValueError("Preset panes must be distinct tiles in the primary tab")
        free = []

        def keep(node):
            if "Leaf" in node:
                return None if node["Leaf"] in selected + band else node
            s = node["Split"]
            a, b = keep(s["a"]), keep(s["b"])
            if not a or not b:
                free.append(s["id"])
                return a or b
            return {"Split": {**s, "a": a, "b": b}}

        main = keep(root)
        free.sort()

        def join(axis, ratio, a, b):
            return {
                "Split": {
                    "id": free.pop(),
                    "axis": axis,
                    "ratio": ratio,
                    "a": a,
                    "b": b,
                }
            }

        if mode == "dashboard":
            gpu, nv, bt = ({"Leaf": i} for i in selected)
            right = join("Column", 0.36, gpu, nv)
            tab["root"] = join("Column", 0.65, join("Row", 0.64, main, right), bt)
        else:
            if not 10 <= percent <= 90:
                raise ValueError("Choose 10..90 percent")
            tab["root"] = join(
                "Row", round(1 - percent / 100, 4), main, {"Leaf": selected[0]}
            )
            if band:
                gpu, nv, bt = ({"Leaf": i} for i in band)
                strip = join("Row", 0.48, bt, join("Row", 0.4, gpu, nv))
                tab["root"] = join("Column", 0.64, tab["root"], strip)
    else:
        ids = []

        def collect(node):
            if "Split" in node:
                s = node["Split"]
                ids.append(s["id"])
                collect(s["a"])
                collect(s["b"])

        collect(root)
        parts = [int(pane)] + [
            int(monitors[k]["pane"]) for k in ("gpu", "nvtop", "btop") if k in monitors
        ]
        if len(parts) != 4 or len(ids) != 3 or sorted(parts) != sorted(leaves(root)):
            raise ValueError(
                "Expected exactly the primary shell, gpu, nvtop and btop in one tab"
            )
        main, gpu, nv, bt = ({"Leaf": i} for i in parts)

        def split(i, axis, ratio, a, b):
            return {
                "Split": {"id": ids[i], "axis": axis, "ratio": ratio, "a": a, "b": b}
            }

        if mode == "monitor":
            right = split(2, "Column", 0.36, gpu, nv)
            tab["root"] = split(
                0, "Column", 0.65, split(1, "Row", 0.64, main, right), bt
            )
        elif mode == "grid":
            tab["root"] = split(
                0,
                "Row",
                0.5,
                split(1, "Column", 0.5, main, bt),
                split(2, "Column", 0.5, gpu, nv),
            )
        else:
            raise ValueError("Unknown layout")
    return tab["root"]


def apply(
    session,
    pane,
    mode="ratio",
    percent=50,
    axis="nearest",
    monitors=None,
    before_split=None,
    anchor=None,
):
    from sizing import synced

    with layout() as (doc, commit):
        if percent is None and before_split is not None:
            tree = next(
                (t["root"] for t in doc["tabs"] if int(pane) in leaves(t["root"])), None
            )
            if tree is None:
                raise ValueError("Split no longer visible")
            revision = commit.snapshot.revision
        else:
            tree = arrange(doc, session, pane, mode, percent, axis, monitors or {})
            revision = commit()
    try:
        sizing = synced(
            before_split or commit.snapshot, revision, int(pane), tree, anchor=anchor
        )
    except LAYOUT_ERRORS as exc:
        sizing = {"status": "skipped", "reason": str(exc)}
    return {"revision": revision, "tree": tree, "sizing": sizing}
