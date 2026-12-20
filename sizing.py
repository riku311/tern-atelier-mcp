"""One-shot PTY sizing for an unfocused Tern client (wire level 87)."""

import json
import socket
import threading
import time

import layout_wire_pb2 as pb
from layout import (
    LAYOUT_ERRORS,
    VERSION,
    daemon_path,
    exchange,
    frame,
    layout,
    leaves,
    receive,
)

# Separator and terminal padding in cells, measured on Tern 1.0 desktop.
GAP = (4, 2)
_lock = threading.Lock()
_holder = None


def windows(snap):
    # A phone can mirror several keys. Count GUI clients across all keys.
    return [c.conn for c in snap.clients if c.kind in (1, 3)]


def visible(doc, pane):
    for tab in doc["tabs"]:
        if (
            tab["id"] == doc.get("active")
            and tab["space"] == doc.get("space")
            and not tab.get("zoomed")
            and pane in leaves(tab["root"])
        ):
            return tab["root"]
    return None


def dimensions(snap, ids):
    return {
        p.pane: (p.cols, p.rows)
        for p in snap.panes
        if p.pane in ids and p.program and not p.HasField("exited") and not p.hibernated
    }


def extent(node, sizes):
    if "Leaf" in node:
        return sizes.get(node["Leaf"])
    s = node["Split"]
    axis = 0 if s["axis"] == "Row" else 1
    a, b = extent(s["a"], sizes), extent(s["b"], sizes)
    if not (a or b):
        return None
    if not (a and b):
        # File and browser siblings have no PTY. Recover their span from the old ratio.
        share = s["ratio"] if a else 1 - s["ratio"]
        if share < 0.1:
            raise ValueError("insufficient measured area")
        out = list(a or b)
        out[axis] = round(out[axis] / share) + GAP[axis]
        return tuple(out)
    if abs(a[1 - axis] - b[1 - axis]) > 2:
        raise ValueError("inconsistent pane sizes")
    result = list(map(max, a, b))
    result[axis] = a[axis] + b[axis] + GAP[axis]
    return tuple(result)


def project(node, total):
    if "Leaf" in node:
        if total[0] < 16 or total[1] < 5:
            raise ValueError("too small to estimate")
        return {node["Leaf"]: total}
    s = node["Split"]
    axis = 0 if s["axis"] == "Row" else 1
    a, b = list(total), list(total)
    span = total[axis] - GAP[axis]
    a[axis] = round(span * s["ratio"])
    b[axis] = span - a[axis]
    return {**project(s["a"], tuple(a)), **project(s["b"], tuple(b))}


def release_event(event):
    return (
        event.joined.client.kind in (1, 3)
        or event.left.client.kind in (1, 3)
        or event.HasField("resized")
    )


def watch(sock, reader):
    # No polling, no repeated focus requests. A real Tern focus takes priority.
    global _holder
    try:
        while True:
            reply = receive(reader)
            if reply.HasField("event") and release_event(reply.event):
                break
    except LAYOUT_ERRORS:
        pass
    finally:
        reader.close()
        sock.close()
        with _lock:
            if _holder is sock:
                _holder = None


def synced(before, revision, target, tree, *, anchor=None):
    """Return dimensions and correction status, never retry a committed edit."""
    global _holder
    count = len(windows(before))
    result = {"clients": count}

    def done(status):
        return {**result, "status": status}

    if count != 1:
        return done("native")
    previous = visible(json.loads(before.layout), anchor or target)
    if not previous:
        return done("hidden")
    if previous == tree:
        return done("unchanged")
    ids = set(leaves(tree))
    doc = json.loads(before.layout)
    if anchor:
        with layout() as (doc, check):
            if check.snapshot.revision != revision:
                return done("layout_changed")
    views = {p["id"] for p in doc["panes"] if p.get("file") or p.get("browser")}
    mixed = bool(ids & views)
    ids -= views
    old = dimensions(before, ids)
    if (
        not old
        or set(old) != ids - ({target} if anchor else set())
        or set(leaves(previous)) - views != set(old)
    ):
        return done("unmeasured")
    cells = {
        (round(p.width / p.cols), round(p.height / p.rows))
        for p in before.panes
        if p.pane in ids and p.cols and p.rows and p.width and p.height
    }
    if len(cells) != 1 or any(
        not p.width or not p.height for p in before.panes if p.pane in old
    ):
        return done("unmeasured")
    cw, ch = cells.pop()
    if not cw or not ch:
        return done("unmeasured")
    if anchor and not mixed:
        # Only subdivide the source pane. Its neighbours must keep their exact size.
        pair = tree
        while "Split" in pair:
            branch = pair["Split"]
            child = branch["a"] if target in leaves(branch["a"]) else branch["b"]
            if "Leaf" in child:
                break
            pair = child
        if set(leaves(pair)) != {anchor, target}:
            return done("layout_changed")
        expected = {**old, **project(pair, old[anchor])}
    else:
        total = extent(previous, old)
        expected = {k: v for k, v in project(tree, total).items() if k in ids}
        # Keep rounding residuals on unchanged axes when moving one divider.
        baseline = project(previous, total)
        for pid in old:
            expected[pid] = tuple(
                old[pid][i]
                if baseline[pid][i] == expected[pid][i]
                else expected[pid][i]
                for i in (0, 1)
            )
    result.update(before=old, estimated=expected)
    if expected == old:
        return done("unchanged")
    sock = socket.socket(socket.AF_UNIX)
    reader = None
    handed = False
    try:
        sock.settimeout(3)
        sock.connect(daemon_path())
        reader = sock.makefile("rb")
        hello = exchange(
            sock, reader, pb.Request(hello=pb.Hello(version=VERSION, kind=2)), "welcome"
        )
        if hello.version != VERSION:
            return done("version_changed")

        def inspect():
            return exchange(
                sock, reader, pb.Request(inspect=pb.Inspect(id=3)), "inspect"
            )

        # Allow the real window to resize first. Never fight even a partial change.
        time.sleep(0.65)
        with _lock:
            sock.sendall(frame(pb.Request(subscribe=pb.Subscribe(events=3))))
            now = inspect()
            actual = dimensions(now, ids)
            result.update(actual=actual, clients=len(windows(now)))
            if windows(now) != windows(before):
                return done("clients_changed")
            if now.revision != revision:
                return done("layout_changed")
            if set(actual) != ids:
                return done("unmeasured")
            if any(actual[k] != size for k, size in old.items()):
                return done("client_updated")
            # Focus is Tern's internal sizing lease only, not a desktop focus event.
            batch = frame(pb.Request(focus=pb.Focus()))
            for pane, (w, h) in expected.items():
                if actual[pane] != (w, h):
                    batch += frame(
                        pb.Request(
                            resize=pb.Resize(
                                pane=pane, cols=w, rows=h, width=w * cw, height=h * ch
                            )
                        )
                    )
            sock.sendall(batch)
            sock.sendall(frame(pb.Request(subscribe=pb.Subscribe(events=11))))
            after = inspect()
            result.update(actual=dimensions(after, ids), clients=len(windows(after)))
            if (
                windows(after) != windows(before)
                or after.revision != revision
                or result["actual"] != expected
            ):
                return done("superseded")
            sock.settimeout(None)
            previous_holder = _holder
            threading.Thread(target=watch, args=(sock, reader), daemon=True).start()
            _holder = sock
            handed = True
            if previous_holder:
                try:
                    previous_holder.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            return done("adjusted")
    finally:
        if not handed:
            if reader:
                reader.close()
            sock.close()
