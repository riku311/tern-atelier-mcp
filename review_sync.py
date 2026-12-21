"""One volatile snapshot per media worker. No paths from a snapshot are opened."""

import http.client
import json
import math
import re
import time

from starlette.responses import JSONResponse, Response

import settings

SCHEMA_VERSION = 2
MAX_BYTES = 2 * 1024 * 1024
FIELDS = frozenset(
    [
        "version",
        "schemaVersion",
        "kind",
        "paths",
        "path",
        "files",
        "time",
        "frameTime",
        "duration",
        "fps",
        "paused",
        "rate",
        "engine",
        "selection",
        "compare",
        "view",
        "penColor",
        "activeTake",
        "selectedTakes",
        "markers",
        "annotations",
        "camera",
        "waveReady",
        "error",
        "id",
        "sources",
        "format",
        "lighting",
        "animation",
        "expression",
        "expressions",
        "clips",
    ]
)
COLLECTIONS = ("annotations", "markers")


def worker_root(root):
    # Do not route new viewers to an older, still-running worker.
    return root.parent / (
        f"http-v{SCHEMA_VERSION}-sync1-" + settings.namespace() + "-" + root.name
    )


def read_snapshot(root, url):
    """Only contact the worker allocated for this slot, without proxies/redirects."""
    folder = worker_root(root)
    try:
        port = json.loads((folder / "port.json").read_text())
        key = json.loads((folder / "media.json").read_text())["id"]
        host = settings.host()
        if (
            type(port) is not int
            or not 0 < port < 65536
            or not re.fullmatch("[a-f0-9]{20}", key)
            or url != f"http://{host}:{port}/{key}/index.html"
        ):
            return None
        conn = http.client.HTTPConnection(host, port, timeout=1)
        try:
            conn.request("GET", f"/{key}/sync")
            result = conn.getresponse()
            if result.status == 200:
                data = json.loads(result.read(MAX_BYTES + 1024))
                if data["state"] is not None:
                    return data
        finally:
            conn.close()
    except (OSError, http.client.HTTPException, KeyError, ValueError, TypeError):
        pass
    return None


def require(ok):
    if not ok:
        raise ValueError("Invalid review state")


def number(n):
    return type(n) in (int, float) and math.isfinite(n)


def vector(v, size=3):
    return isinstance(v, list) and len(v) == size and all(map(number, v))


def camera(c):
    require(
        c["space"] == "gltf"
        and c["up"] == [0, 1, 0]
        and vector(c["position"])
        and vector(c["target"])
        and math.dist(c["position"], c["target"]) >= 1e-7
        and number(c["fovDeg"])
        and 5 <= c["fovDeg"] <= 120
    )


def pose(s):
    anim = s["animation"]
    require(
        anim is None
        or (
            type(anim["index"]) is int
            and number(anim["time"])
            and isinstance(anim["name"], str)
            and type(anim["paused"]) is bool
        )
    )
    require(s["expression"] is None or isinstance(s["expression"], str))


def validate(s, manifest):
    paths = manifest.get("sources", manifest["paths"])
    kind = manifest["kind"]
    require(
        s.keys() <= FIELDS
        and s["kind"] == kind
        and s["paths"] == paths
        and s["schemaVersion"] == SCHEMA_VERSION
        and s["version"] == 1
        and [f["path"] for f in s["files"]] == paths
    )
    count = len(paths)
    require(isinstance(s["annotations"], list))
    if kind == "audio":
        require(isinstance(s["markers"], list))
    if kind == "model3d":
        camera(s["camera"])
        pose(s)
        light = s["lighting"]
        require(
            number(light["angleDeg"])
            and -180 <= light["angleDeg"] <= 180
            and type(light["wireframe"]) is bool
            and type(light["shadows"]) is bool
        )
        index = 0
    else:
        require(s.get("animation") is None and s.get("camera") is None)
        comp = s["compare"]
        index = comp["current"]
        modes = {"single"}
        if count > 1 and kind != "audio":
            modes.update(("side", "slider", "difference"))
        if kind == "image":
            modes.add("grid")
        require(
            type(index) is int
            and 0 <= index < count
            and comp["mode"] in modes
            and number(comp["slide"])
            and 0 <= comp["slide"] <= 1
            and isinstance(comp["selected"], list)
            and all(type(i) is int and 1 <= i <= count for i in comp["selected"])
        )
        v = s["view"]
        require(all(number(v[k]) for k in ("zoom", "x", "y")) and v["zoom"] > 0)
        if kind == "video":
            require(type(comp["audible"]) is int and 0 <= comp["audible"] < count)
        if kind in ("audio", "video"):
            r = s["selection"]
            require(
                number(s["time"])
                and number(s["rate"])
                and 0.25 <= s["rate"] <= 2
                and type(s["paused"]) is bool
                and number(r["a"])
                and number(r["b"])
                and 0 <= r["a"] <= r["b"]
                and type(r["loop"]) is bool
            )
    if kind == "audio":
        require(
            s["activeTake"] == index + 1
            and s["selectedTakes"] == s["compare"]["selected"]
        )
    require(s["path"] == paths[index])
    require(re.fullmatch("#[0-9a-f]{6}", s["penColor"]))
    for key in COLLECTIONS:
        items = s.get(key, [])
        require(isinstance(items, list))
        for m in items:
            require(
                re.fullmatch("[a-f0-9]{24}", m["id"])
                and re.fullmatch("#[a-f0-9]{6}", m["color"])
            )
            if key == "markers":
                require(
                    kind == "audio"
                    and type(m["take"]) is int
                    and 1 <= m["take"] <= count
                    and number(m["time"])
                )
                continue
            require(
                kind != "audio"
                and m["type"] in ("arrow", "rect", "free")
                and type(m["index"]) is int
                and 0 <= m["index"] < count
                and m["points"]
                and all(
                    vector(p, 2) and all(0 <= n <= 1 for n in p) for p in m["points"]
                )
            )
            if kind == "model3d":
                camera(m["camera"])
                pose(m["pose"])
                require(
                    number(m["aspect"])
                    and m["aspect"] > 0
                    and isinstance(m["source"], dict)
                    and (m["hit"] is None or vector(m["hit"]["worldPosition"]))
                )
            else:
                require(not m.get("camera"))


def merge(previous, patch):
    # A stale page can undo only the marks it saw. Concurrent new strokes survive.
    result = previous | patch
    for key in COLLECTIONS:
        if key not in patch:
            continue
        by_id = {item["id"]: item for item in previous.get(key, [])}
        for item_id in patch[key]["remove"]:
            by_id.pop(item_id, None)
        for item in patch[key]["add"]:
            by_id.setdefault(item["id"], item)
        result[key] = list(by_id.values())
    return result


def endpoint(root):
    key, revision, last_edit, state, updated = None, 0, 0, None, 0

    async def sync(request):
        nonlocal key, revision, last_edit, state, updated
        body = bytearray()
        if request.method == "POST":
            if (
                request.headers.get("content-type", "").split(";")[0]
                != "application/json"
            ):
                return Response(status_code=415)
            async for chunk in request.stream():
                if len(body) + len(chunk) > MAX_BYTES:
                    return Response(status_code=413)
                body.extend(chunk)

        # One Uvicorn event loop. No await between checking the current ID and
        # publishing the complete validated value, including across a new open.
        manifest = json.loads((root / "media.json").read_text())
        if manifest["id"] != key:
            key, revision, last_edit, state = manifest["id"], 0, 0, None
        if request.path_params["key"] != key:
            return Response(status_code=410)
        if request.method != "POST":
            if request.query_params.get("since") == str(revision):
                return Response(status_code=204)
            view = state
            # A crashed playback client cannot send a final pause.
            if state and time.monotonic() - updated > 4:
                if state.get("paused") is False:
                    view = {**state, "paused": True}
                elif state.get("animation") and not state["animation"]["paused"]:
                    view = {
                        **state,
                        "animation": {**state["animation"], "paused": True},
                    }
            return JSONResponse(
                {"revision": revision, "lastEdit": last_edit, "state": view}
            )
        try:
            data = json.loads(body)
            base = data["base"]
            require(type(base) is int and 0 <= base <= revision)
            if base != revision and (base == 0 or data.get("tick")):
                return Response(status_code=409)
            patch = data["patch"]
            require(isinstance(patch, dict) and patch)
            candidate = merge(state, patch) if state else patch
            validate(candidate, manifest)
            if (
                any(len(candidate.get(k, [])) > 2048 for k in COLLECTIONS)
                or len(JSONResponse(candidate).body) > MAX_BYTES
            ):
                return Response(status_code=413)
        except (
            ValueError,
            KeyError,
            IndexError,
            TypeError,
            OverflowError,
            RecursionError,
        ):
            return Response(status_code=422)
        state = candidate
        revision += 1
        if not data.get("tick") or revision == 1:
            last_edit = revision
        updated = time.monotonic()
        return JSONResponse({"revision": revision})

    return sync
