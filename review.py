"""One transient, same-origin media server per T3 session."""

import array
import asyncio
import base64
import contextlib
import fcntl
import hashlib
import json
import math
import re
import secrets
import shlex
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from fractions import Fraction
from pathlib import Path

import uvicorn
from starlette.applications import Starlette
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Route

import review_sync
import settings

BASE = Path(__file__).resolve().parent

FORMATS = {
    "video": "mp4 webm m4v mov",
    "image": "jpg jpeg png webp avif bmp",
    "audio": "mp3 wav m4a ogg flac opus aac",
    "model3d": "glb vrm",
}
LIMIT = 32
SCHEMA_VERSION = review_sync.SCHEMA_VERSION


def kind_for(p):
    for kind, extensions in FORMATS.items():
        if p.suffix.lower()[1:] in extensions.split():
            return kind
    raise ValueError("Unsupported media extension")


def sync_remote(name, folder):
    alias, path = settings.remote(name)
    kind_for(path)
    # SSH invokes a remote shell even when subprocess receives an argv list.
    quoted = shlex.quote(str(path))
    raw = subprocess.check_output(
        [
            "ssh",
            "-o",
            "BatchMode=yes",
            "--",
            alias,
            f"test -f {quoted} && realpath -e -- {quoted}",
        ],
        text=True,
        timeout=15,
    )
    source = settings.allowed(settings.absolute(raw.removesuffix("\n")))
    if any(c in str(source) for c in "*?[]\\"):
        raise ValueError("Remote glob characters are unsupported")
    for shared in settings.roots("TERN_SHARED_ROOTS"):
        if source.is_relative_to(shared) and source.is_file():
            local = settings.file_path(str(source))
            if not local.is_relative_to(shared.resolve()):
                raise ValueError("Shared path escapes its root")
            return str(local)
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / (hashlib.sha256(name.encode()).hexdigest() + path.suffix.lower())
    if dest.is_symlink():
        raise ValueError("Invalid cache entry")
    subprocess.run(
        [
            "rsync",
            "-st",
            "--checksum",
            "-e",
            "ssh -o BatchMode=yes",
            "--",
            alias + ":" + str(source),
            str(dest),
        ],
        check=True,
        timeout=600,
    )
    return str(settings.file_path(str(dest)))


def cache(root):
    return BASE / "scratch" / "remote" / root.name


def manifest(paths, root=None):
    if not 1 <= len(paths) <= 32:
        raise ValueError("Choose 1–32 files")
    kinds = {kind_for(Path(name)) for name in paths}
    if len(kinds) != 1:
        raise ValueError("Choose files of the same media kind")
    kind = next(iter(kinds))
    limit = {"image": 32, "video": 2, "audio": 8, "model3d": 1}[kind]
    if len(paths) > limit:
        raise ValueError(f"Choose at most {limit} {kind} file(s)")
    files = []
    for name in paths:
        if not name.startswith("/"):
            if root is None:
                raise ValueError("Remote source needs a review slot")
            files.append(sync_remote(name, cache(root)))
        else:
            files.append(str(settings.file_path(name)))
    if any(kind_for(Path(p)) not in kinds for p in files):
        raise ValueError("Unexpected file type")
    return {
        "id": secrets.token_hex(10),
        "kind": kind,
        "paths": files,
        "sources": paths,
    }


# Only standalone media demuxers, never a playlist or a manifest following other files.
INPUT = [
    "-protocol_whitelist",
    "file",
    "-format_whitelist",
    "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,mp3,wav,ogg,flac,aac",
]


def metadata(m):
    # Keep the original source names in state, never the local SSH cache path.
    files = []
    for path, source in zip(m["paths"], m.get("sources", m["paths"]), strict=True):
        stat = Path(path).stat()
        item = {"path": source, "size": stat.st_size, "mtimeNs": str(stat.st_mtime_ns)}
        if m["kind"] in ("video", "audio"):
            item.update(probe(path, m["kind"]))
        files.append(item)
    info = {**m, "files": files, "schemaVersion": SCHEMA_VERSION}
    for key in ("duration", "fps"):
        if key in files[0]:
            info[key] = files[0][key]
    return info


def probe(path, kind):
    data = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                *INPUT,
                "-select_streams",
                "v:0" if kind == "video" else "a:0",
                "-show_entries",
                "stream=avg_frame_rate,duration:format=duration",
                "-of",
                "json",
                path,
            ],
            timeout=12,
        )
    )
    if not data.get("streams"):
        raise ValueError("Missing media stream")
    stream = data["streams"][0]
    if kind == "video":
        rate = stream.get("avg_frame_rate")
        fps = float(Fraction(rate)) if rate and rate != "0/0" else 30
        return {"fps": fps if math.isfinite(fps) and fps > 0 else 30}
    duration = float(stream.get("duration") or data["format"]["duration"])
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Invalid duration")
    return {"duration": duration}


def waveform(source, duration):
    # Stream a mono envelope at bounded memory cost, independent of track length.
    width = 1800
    chunk = max(1, round(8000 * duration / width))
    peaks = [0] * width
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        *INPUT,
        "-i",
        source,
        "-map",
        "0:a:0",
        "-ac",
        "1",
        "-ar",
        "8000",
        "-f",
        "s16le",
        "pipe:1",
    ]
    with (
        subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc,
        contextlib.ExitStack() as stack,
    ):
        watchdog = threading.Timer(600, proc.kill)
        watchdog.daemon = True
        watchdog.start()
        stack.callback(watchdog.cancel)
        i = 0
        while data := proc.stdout.read(2 * min(chunk, 65536)):
            samples = array.array("h", data)
            pos = min(width - 1, i // chunk)
            peaks[pos] = max(peaks[pos], max(samples), -min(samples))
            i += len(samples)
        if proc.wait():
            raise ValueError("Audio decode failed")
    return peaks


def app(root, *, lifespan=None):
    clip_lock = threading.Lock()
    cached = {}

    def handle(request):
        m = json.loads((root / "media.json").read_text())
        if request.path_params["key"] != m["id"]:
            return Response(status_code=410)
        part = request.path_params["part"]
        assets = (
            "index.html",
            "review.js",
            "playback.js",
            "sync.js",
            "model.bundle.js",
        )
        if part not in (*assets, "meta", "wave", "loop.wav") and not re.fullmatch(
            "[0-9]{1,2}", part
        ):
            return Response(status_code=404)
        for name in m["paths"]:
            if str(settings.file_path(name)) != name:
                return Response(status_code=410)
        if part in assets:
            return FileResponse(BASE / part)
        if part == "meta":
            if "refresh" in request.query_params:
                for source in m.get("sources", []):
                    if not source.startswith("/"):
                        sync_remote(source, cache(root))
            info = metadata(m)
            info["paths"] = m.get("sources", m["paths"])
            return JSONResponse({**info, "sharedReview": True})
        if part in ("wave", "loop.wav"):
            track = request.query_params.get("track", "0")
            if (
                m["kind"] != "audio"
                or not re.fullmatch("[0-7]", track)
                or int(track) >= len(m["paths"])
            ):
                return Response(status_code=404)
            source = Path(m["paths"][int(track)])
            if part == "wave":
                duration = probe(source, "audio")["duration"]
                return JSONResponse(waveform(source, duration))
            start = float(request.query_params["a"])
            end = float(request.query_params["b"])
            if not (0 <= start < end and math.isfinite(end) and end - start <= 300):
                return Response(status_code=400)
            key = (m["id"], source.stat().st_mtime_ns, start, end)
            folder = BASE / "scratch" / "loops" / root.name
            folder.mkdir(parents=True, exist_ok=True)
            dest = folder / f"selection-{track}.wav"
            with clip_lock:
                if cached.get(track) != key or not dest.is_file():
                    with tempfile.NamedTemporaryFile(
                        dir=folder, suffix=".wav", delete=False
                    ) as f:
                        tmp = Path(f.name)
                    with contextlib.ExitStack() as cleanup:
                        cleanup.callback(tmp.unlink, missing_ok=True)
                        subprocess.run(
                            [
                                "ffmpeg",
                                "-v",
                                "error",
                                "-nostdin",
                                "-y",
                                *INPUT,
                                "-ss",
                                str(start),
                                "-i",
                                str(source),
                                "-t",
                                str(end - start),
                                "-map",
                                "0:a:0",
                                "-ar",
                                "48000",
                                "-ac",
                                "2",
                                "-c:a",
                                "pcm_s16le",
                                str(tmp),
                            ],
                            check=True,
                            timeout=90,
                        )
                        tmp.replace(dest)
                    cached[track] = key
            return FileResponse(dest)
        if part.isdecimal() and len(part) <= 2 and int(part) < len(m["paths"]):
            return FileResponse(m["paths"][int(part)])
        return Response(status_code=404)

    # Blocking probes and waveform decoding run in Starlette's worker pool.
    instance = Starlette(
        routes=[
            Route("/{key}/sync", review_sync.endpoint(root), methods=["GET", "POST"]),
            Route("/{key}/{part}", handle),
        ],
        lifespan=lifespan,
    )

    async def fresh(request, call_next):
        try:
            response = await call_next(request)
        except (
            ValueError,
            KeyError,
            IndexError,
            OverflowError,
            RuntimeError,
            OSError,
            subprocess.SubprocessError,
            ZeroDivisionError,
        ):
            return JSONResponse(
                {"error": "Media unavailable or invalid"}, status_code=422
            )
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; object-src 'none'; base-uri 'none'"
        )
        if response.status_code in (200, 204, 206, 304):
            request.app.state.last = time.monotonic()
        return response

    from starlette.middleware.base import BaseHTTPMiddleware

    instance.add_middleware(BaseHTTPMiddleware, dispatch=fresh)
    return instance


def write(root, name, data):
    tmp = root / (name + ".tmp")
    tmp.write_text(json.dumps(data))
    tmp.replace(root / name)


async def serve(root, idle_seconds=3600):
    # Uvicorn can re-raise SIGTERM after ASGI shutdown. Release files before that.
    @contextlib.asynccontextmanager
    async def lifetime(_):
        try:
            yield
        finally:
            with contextlib.suppress(FileNotFoundError):
                (root / "port.json").unlink()
            prune_cache(root, set())

    instance = app(root, lifespan=lifetime)
    instance.state.last = time.monotonic()
    with (root / "server.lock").open("a") as lock, socket.socket() as sock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        sock.bind((settings.host(), 0))
        server = uvicorn.Server(
            uvicorn.Config(instance, access_log=False, log_level="warning")
        )

        async def idle():
            while not server.started:
                await asyncio.sleep(0.05)
            write(root, "port.json", sock.getsockname()[1])
            while time.monotonic() - instance.state.last < idle_seconds:
                await asyncio.sleep(min(60, idle_seconds))
            server.should_exit = True

        task = asyncio.create_task(idle())
        try:
            await server.serve(sockets=[sock])
        finally:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task


def prune_cache(root, keep):
    folder = cache(root)
    if folder.is_symlink():
        return
    for path in folder.glob("*"):
        if (
            re.fullmatch(r"[0-9a-f]{64}\.[a-z0-9]+", path.name)
            and str(path) not in keep
        ):
            path.unlink(missing_ok=True)
    loops = BASE / "scratch" / "loops" / root.name
    if not loops.is_symlink():
        for name in (
            "selection.wav",
            "selection.tmp.wav",
            *(f"selection-{i}.wav" for i in range(8)),
        ):
            (loops / name).unlink(missing_ok=True)


def publish(root, paths):
    env = settings.worker_env()
    root = review_sync.worker_root(root)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    m = manifest(paths, root)
    metadata(m)
    write(root, "media.json", m)
    prune_cache(root, set(m["paths"]))

    def ready():
        try:
            port = json.loads((root / "port.json").read_text())
        except (OSError, ValueError):
            return None
        if type(port) is not int or not 1 <= port <= 65535:
            return None
        url = f"http://{settings.host()}:{port}/{m['id']}/"
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
                url + "index.html", timeout=0.5
            ) as r:
                if r.status == 200:
                    return url + "index.html"
        except OSError:
            pass

    url = ready()
    if not url:
        subprocess.run(
            [
                "systemd-run",
                "--user",
                "--quiet",
                "--collect",
                "--property=TimeoutStopSec=30",
                "--unit=tern-review-" + m["id"],
                *[f"--setenv={k}={v}" for k, v in env.items()],
                sys.executable,
                "-B",
                str(BASE / "review.py"),
                str(root),
            ],
            check=True,
            timeout=15,
        )
        for _ in range(60):
            time.sleep(0.1)
            url = ready()
            if url:
                break
    if not url:
        raise RuntimeError("Review server unavailable")
    return url


def capture_file(folder, data):
    folder.mkdir(parents=True, exist_ok=True)
    png = base64.b64decode(data, validate=True)
    if not png.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Expected PNG")
    path = folder / f"auto-{time.time_ns()}.png"
    path.write_bytes(png)
    for old in sorted(p for p in folder.glob("auto-*.png") if p.stem[5:].isdecimal())[
        :-LIMIT
    ]:
        old.unlink(missing_ok=True)
    return str(path)


if __name__ == "__main__":
    asyncio.run(serve(Path(sys.argv[1])))
