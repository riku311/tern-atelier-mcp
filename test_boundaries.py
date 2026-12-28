"""Regression checks using only generated files, mocks and loopback."""

import asyncio
import io
import os
import shlex
import socket
import struct
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

import layout
import review
import review_sync
import server
import settings
import sizing


class Boundaries(unittest.TestCase):
    def setUp(self):
        self.enterContext(
            patch.dict(
                os.environ,
                {
                    k: ""
                    for k in (*settings.KEYS, "TERN_HTML_ROOT", "TERN_HTML_BASE_URL")
                },
            )
        )
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(review, "BASE", self.root))

    def test_defaults(self):
        self.assertEqual(settings.host(), "127.0.0.1")
        token = settings.namespace()
        self.assertIsNone(settings.report_url(self.root / "index.html"))
        with self.assertRaises(ValueError):
            settings.remote("render:/asset.png")
        os.environ["TERN_REVIEW_HOST"] = "192.0.2.1"
        self.assertNotEqual(token, settings.namespace())
        for value in ["0.0.0.0", "::", "bad"]:
            os.environ["TERN_REVIEW_HOST"] = value
            with self.assertRaises(ValueError):
                settings.host()

    def test_paths(self):
        for path in ["../outside", "/one/../two", "//server/name", "/a\nb"]:
            with self.assertRaises(ValueError):
                settings.absolute(path)
        with self.assertRaises(ValueError), server.locked("../other"):
            pass
        os.environ["TERN_EXCLUDED_ROOTS"] = str(self.root / "private")
        denied = self.root / "private"
        denied.mkdir()
        target = denied / "asset.png"
        target.touch()
        link = self.root / "shortcut.png"
        link.symlink_to(target)
        with self.assertRaises(ValueError):
            review.manifest([str(link)])
        with self.assertRaises(OSError):
            review.manifest([str(self.root / "missing.png")])

    def test_remote(self):
        os.environ["TERN_REMOTE_HOSTS"] = "render, other"
        for bad in [
            "-flag:/a.png",
            "someone:/a.png",
            "user@render:/a.png",
            "render:relative",
            "render:/a/../b",
        ]:
            with self.assertRaises(ValueError):
                settings.remote(bad)
        file = self.root / "A 'test' $file.png"
        file.write_bytes(b"fixture")
        name = "render:" + str(file)
        with (
            patch(
                "review.subprocess.check_output", return_value=str(file) + "\n"
            ) as ssh,
            patch("review.subprocess.run") as rsync,
        ):
            os.environ["TERN_SHARED_ROOTS"] = str(self.root)
            self.assertEqual(review.sync_remote(name, self.root), str(file))
            rsync.assert_not_called()
            self.assertEqual(shlex.split(ssh.call_args.args[0][-1])[-1], str(file))
            os.environ["TERN_SHARED_ROOTS"] = ""
            rsync.side_effect = lambda argv, **kw: Path(argv[-1]).touch()
            review.sync_remote(name, self.root)
            argv = rsync.call_args.args[0]
            self.assertEqual(argv[-2], name)
            self.assertIn("-st", argv)

    def test_html(self):
        os.environ.update(
            TERN_HTML_ROOT=str(self.root),
            TERN_HTML_BASE_URL="https://example.test/files",
        )
        self.assertEqual(
            settings.report_url(self.root / "x #%.html"),
            "https://example.test/files/x%20%23%25.html",
        )
        self.assertIsNone(settings.report_url(self.root.parent / "outside.html"))
        os.environ["TERN_HTML_BASE_URL"] = "file:///tmp"
        with self.assertRaises(ValueError):
            settings.report_url(self.root / "x.html")

    def test_review_limits(self):
        for names in [["a.mp4"] * 3, ["a.wav"] * 9, ["a.vrm"] * 2, ["a.wav", "b.png"]]:
            with self.subTest(names=names), patch("review.sync_remote") as sync:
                with self.assertRaises(ValueError):
                    review.manifest(["alias:/" + n for n in names], self.root)
                sync.assert_not_called()

    def test_protocol(self):
        for data in [b"", struct.pack("<I", 4) + b"x", struct.pack("<I", 100000000)]:
            with self.assertRaises((ConnectionError, ValueError)):
                layout.receive(io.BytesIO(data))

    def test_supported_protocols(self):
        for level in (87, 89, 98, 102, 103):
            with (
                self.subTest(level=level),
                patch("layout.socket.socket"),
                patch(
                    "layout.exchange",
                    side_effect=[
                        layout.pb.Welcome(version=level),
                        layout.pb.Snapshot(id=1, revision=5, layout="{}"),
                        layout.pb.Result(id=2, swapped=True, revision=6),
                    ],
                ) as exchange,
                layout.layout() as (_, commit),
            ):
                self.assertEqual(commit.protocol, level)
                self.assertEqual(commit(), 6)
                hello, inspect, swap = [
                    call.args[2] for call in exchange.call_args_list
                ]
                self.assertEqual((hello.hello.version, hello.hello.kind), (87, 2))
                self.assertEqual(inspect.inspect.id, 1)
                self.assertEqual(swap.swap.base, 5)

    def test_unsupported_protocol_stops_before_inspect(self):
        for level in (0, 86, 88, 90, 97, 99, 100, 101, 104):
            with (
                self.subTest(level=level),
                patch("layout.socket.socket"),
                patch(
                    "layout.exchange", return_value=layout.pb.Welcome(version=level)
                ) as exchange,
            ):
                with self.assertRaises(layout.UnsupportedProtocol), layout.layout():
                    self.fail("unsupported daemon opened for editing")
                self.assertEqual(exchange.call_count, 1)

    def test_tab_title_only_unlinks_its_own_session_tab(self):
        space = {"id": 1, "name": "T3-one", "shared_tab": 2}
        first = {"id": 2, "space": 1, "root": {"Leaf": 3}}
        second = {"id": 4, "space": 1, "root": {"Leaf": 5}}
        doc = {"spaces": [space], "tabs": [first, second]}
        with patch("layout.layout") as connection:
            commit = connection.return_value.commit
            connection.return_value.__enter__.return_value = (doc, commit)
            with self.assertRaises(ValueError):
                layout.rename_tab("T3-other", "3", "Wrong")
            commit.assert_not_called()
            layout.rename_tab("T3-one", "5", "Preview")
            self.assertEqual(space["shared_tab"], 2)
            layout.rename_tab("T3-one", "3", "Tests")
            self.assertEqual(space, {"id": 1, "name": "T3-one"})
            self.assertEqual([first["name"], second["name"]], ["Tests", "Preview"])
            layout.rename_tab("T3-one", "3", "Tests")
            self.assertEqual(commit.call_count, 2)

    def test_disconnect(self):
        a, b = socket.socketpair()
        reader = a.makefile("rb")
        with patch.object(sizing, "_holder", a):
            thread = threading.Thread(
                target=sizing.watch, args=(a, reader), daemon=True
            )
            thread.start()
            b.close()
            thread.join(2)
            self.assertFalse(thread.is_alive())
            self.assertIsNone(sizing._holder)
            self.assertTrue(reader.closed)
            self.assertEqual(a.fileno(), -1)

    def test_http(self):
        async def exercise():
            path = self.root / "audio.wav"
            path.write_bytes(b"invalid")
            m = review.manifest([str(path)])
            review.write(self.root, "media.json", m)
            app = review.app(self.root)
            app.state.last = 0
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://test/" + m["id"] + "/",
            ) as c:
                self.assertEqual((await c.get("meta")).status_code, 422)
                self.assertEqual((await c.get("loop.wav?a=nan&b=4")).status_code, 400)
                self.assertEqual((await c.get("other.txt")).status_code, 404)
                self.assertEqual(app.state.last, 0)
                self.assertEqual(
                    (await c.get("0", headers={"Range": "bytes=1-3"})).content, b"nva"
                )
                path.rename(self.root / "old")
                path.symlink_to(self.root / "old")
                self.assertEqual((await c.get("0")).status_code, 410)

        asyncio.run(exercise())

    def test_shared_review(self):
        async def exercise():
            path = self.root / "frame.png"
            path.touch()
            m = review.manifest([str(path)])
            review.write(self.root, "media.json", m)
            source = review.metadata(m)["files"][0]
            state = {
                "version": 1,
                "schemaVersion": 2,
                "files": [source],
                "kind": "image",
                "path": str(path),
                "paths": [str(path)],
                "view": {"zoom": 1, "x": 0, "y": 0},
                "compare": {
                    "current": 0,
                    "mode": "single",
                    "slide": 0.5,
                    "selected": [],
                },
                "annotations": [],
                "penColor": "#ff354d",
            }
            url = "http://test/" + m["id"] + "/sync"
            app = review.app(self.root)
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app)) as c:
                self.assertIsNone((await c.get(url)).json()["state"])
                self.assertEqual((await c.post(url, content="{}")).status_code, 415)
                self.assertEqual(
                    (
                        await c.post(
                            url,
                            content=b"x" * (review_sync.MAX_BYTES + 1),
                            headers={"Content-Type": "application/json"},
                        )
                    ).status_code,
                    413,
                )
                opening = {"base": 0, "patch": state}
                self.assertEqual(
                    (await c.post(url, json=opening)).json()["revision"], 1
                )
                self.assertEqual((await c.post(url, json=opening)).status_code, 409)
                self.assertEqual((await c.get(url + "?since=1")).status_code, 204)
                mark = {
                    "id": "a" * 24,
                    "type": "arrow",
                    "color": "#36e67a",
                    "index": 0,
                    "points": [[0.1, 0.2], [0.5, 0.6]],
                    "source": source,
                }

                async def send(patch, **kwargs):
                    return (
                        await c.post(url, json={"base": 1, "patch": patch, **kwargs})
                    ).status_code

                for invalid in [
                    {"url": "x"},
                    {"png": "x"},
                    {"paths": []},
                    {"compare": {"current": 17}},
                    {
                        "annotations": {
                            "add": [dict(mark, points=[[2, 0]])],
                            "remove": [],
                        }
                    },
                ]:
                    self.assertEqual(await send(invalid), 422)

                def strokes(*add, remove=()):
                    return {"annotations": {"add": add, "remove": remove}}

                self.assertEqual(await send(strokes(mark)), 200)
                self.assertEqual(await send({"penColor": "#ffffff"}, tick=True), 409)
                other = dict(mark, id="b" * 24)
                self.assertEqual(await send(strokes(mark, other)), 200)
                self.assertEqual(await send(strokes(remove=[mark["id"]])), 200)
                self.assertEqual(
                    (await c.get(url)).json()["state"]["annotations"], [other]
                )
                # Same manifest, fresh worker: no edits were persisted.
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=review.app(self.root))
                ) as new:
                    self.assertIsNone((await new.get(url)).json()["state"])
                m2 = review.manifest([str(path)])
                review.write(self.root, "media.json", m2)
                self.assertEqual((await c.get(url)).status_code, 410)
                self.assertEqual(await send(strokes(mark)), 410)
                self.assertIsNone(
                    (await c.get(url.replace(m["id"], m2["id"]))).json()["state"]
                )
                self.assertEqual(
                    {p.name for p in self.root.iterdir()}, {"frame.png", "media.json"}
                )

        asyncio.run(exercise())

    def test_idle(self):
        cache = review.cache(self.root)
        cache.mkdir(parents=True)
        stale = cache / ("a" * 64 + ".png")
        stale.touch()
        user = cache / "keep.png"
        user.touch()
        asyncio.run(asyncio.wait_for(review.serve(self.root, idle_seconds=0.2), 4))
        self.assertFalse(stale.exists())
        self.assertTrue(user.exists())
        self.assertFalse((self.root / "port.json").exists())


if __name__ == "__main__":
    unittest.main()
