"""uv run --with playwright python test_review.py (local Chromium, no Tern input)."""

import base64
import http.client
import itertools
import math
import socket
import subprocess
import tempfile
import threading
import time
import wave
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright

import review


def bridge_capture(page, root, slot):
    """Exercise the server's actual JS and chunked PNG bridge in Chromium.
    Only the transport from Tern into the page is replaced.
    """
    from unittest.mock import patch

    import server

    runtime = root / "runtime"
    session = "T3-review-test"
    directory = runtime / (
        ("review-" if slot == "main" else f"studio-{slot}-") + session
    )
    directory.mkdir(parents=True, exist_ok=True)
    review.write(directory, "viewer.json", {"url": page.url, "pane": "7"})

    def op(action, *, block, function=None):
        assert block == 7
        if action == "release":
            return {}
        assert action == "eval"
        return {"value": page.evaluate(function)}

    with (
        patch.object(server, "BOUND", session),
        patch.object(server, "RUNTIME", runtime),
        patch.object(server, "primary", return_value="1"),
        patch.object(server, "check"),
        patch.object(server, "browser_op", side_effect=op),
        patch.object(review, "BASE", root),
    ):
        before = server.tern_review(action="state", slot=slot)
        capture = server.tern_review(action="capture", slot=slot, layer="view")
        assert capture["slot"] == slot and capture["schemaVersion"] == 2
        assert {k: capture[k] for k in before} == before
        assert Path(capture["png"]).read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
        assert page.evaluate("!('png' in __ternReview)")
        return capture


def exercise(root, page, host):
    def wait_until(predicate):
        # Playwright wait_for_function internally uses eval blocked by the viewer CSP.
        deadline = time.monotonic() + 6
        while time.monotonic() < deadline:
            if page.evaluate(predicate):
                return
            page.wait_for_timeout(50)
        raise AssertionError((predicate, page.locator("#msg").text_content()))

    def show(files):
        m = review.manifest([str(p) for p in files])
        review.write(root, "media.json", m)
        client = http.client.HTTPConnection(host.split("//")[1], timeout=5)
        prefix = "/" + m["id"] + "/"
        client.request("GET", prefix + "0", headers={"Range": "bytes=2-8"})
        r = client.getresponse()
        assert r.status == 206 and r.read() == files[0].read_bytes()[2:9]
        client.request("GET", prefix + "99")
        assert client.getresponse().status == 404
        client.close()
        page.goto(host + prefix + "index.html")
        wait_until("!!window.__ternReview")

    def state():
        return page.evaluate("__ternReview.state()")

    def button(text):
        page.get_by_role("button", name=text, exact=True).click()

    def check_languages(en, zh, ja):
        before = state()
        for lang, text in [("en", en), ("zh-CN", zh), ("ja", ja)]:
            page.select_option("#language", lang)
            assert page.locator("html").get_attribute("lang") == lang
            assert page.get_by_role("button", name=text, exact=True).count() == 1, text
            assert state() == before, (lang, before, state())
        print("PASS UI translations preserve", before["kind"], "state")

    def drag(x0=0.3, y0=0.4, x1=0.6, y1=0.6):
        box = page.locator("#ink").bounding_box()
        page.mouse.move(box["x"] + box["width"] * x0, box["y"] + box["height"] * y0)
        page.mouse.down()
        page.mouse.move(
            box["x"] + box["width"] * x1, box["y"] + box["height"] * y1, steps=6
        )
        page.mouse.up()

    images = []
    for color in ("red", "blue", "green"):
        data = page.evaluate(
            """color=>{const c=document.createElement('canvas');let d=c.getContext('2d');d.fillStyle=color;d.fillRect(0,0,300,150);return c.toDataURL().split(',')[1]}""",
            color,
        )
        p = root / (color + ".png")
        p.write_bytes(base64.b64decode(data))
        images.append(p)
    for i in range(35):
        review.capture_file(root, data)
    assert len(list(root.glob("auto-*.png"))) == review.LIMIT and images[0].exists()
    show(images)
    assert state()["schemaVersion"] == 2
    assert [f["path"] for f in state()["files"]] == list(map(str, images))
    assert page.locator("html").get_attribute("lang") == "ja"
    for locale, lang in [("fr-FR", "en"), ("zh-Hans", "zh-CN"), ("en-US", "en")]:
        alt = page.context.browser.new_page(locale=locale)
        try:
            alt.goto(page.url)
            assert alt.locator("html").get_attribute("lang") == lang
        finally:
            alt.close()
    page.locator("#ink").click(position={"x": 25, "y": 25})
    assert state()["compare"]["selected"] == [1]
    for label, mode in [
        ("横並び", "side"),
        ("スライダー", "slider"),
        ("A ⇄ B", "single"),
    ]:
        button(label)
        assert state()["compare"]["mode"] == mode
    button("＋")
    drag()
    before = state()["view"]
    for label in ("□ 枠", "↗ 矢印", "✎ ペン"):
        button(label)
        button(["赤", "黄", "水色"][len(state()["annotations"])])
        drag()
    assert [m["color"] for m in state()["annotations"]] == [
        "#ff354d",
        "#ffdc38",
        "#36ceff",
    ]
    assert page.evaluate(
        "__ternReview.capture('raw')!==__ternReview.capture('annotated')"
    )
    check_languages("Side by side", "并排", "横並び")
    original = page.evaluate("__ternReview.capture('raw')")
    Path(state()["path"]).write_bytes(images[2].read_bytes())
    page.evaluate("__ternReview.reload()")
    assert (
        state()["view"] == before
        and page.evaluate("__ternReview.capture('raw')") != original
    )
    assert (
        state()["annotations"][0]["source"]
        != state()["files"][state()["compare"]["current"]]
    )
    assert state()["penColor"] == "#36ceff"
    button("元に戻す")
    assert len(state()["annotations"]) == 2
    button("全消去")
    assert not state()["annotations"]
    print("PASS Range, retention, image compare/grid, drawing, replacement")
    audio = root / "tone.wav"
    with wave.open(str(audio), "wb") as f:
        f.setparams((1, 2, 8000, 0, "NONE", ""))
        f.writeframes(b"\x00\x10\x00\xf0" * 12000)
    show([audio])
    wait_until("__ternReview.state().waveReady")
    drag()
    button("A–B ループ")
    selection = state()["selection"]
    assert (
        selection["loop"]
        and abs(selection["a"] - 0.9) < 0.01
        and abs(selection["b"] - 1.8) < 0.01
    )
    page.evaluate("__ternReview.reload()")
    assert state()["selection"] == selection
    assert state()["engine"] == "native-clip"
    check_languages("A–B loop", "A–B 循环", "A–B ループ")
    page.locator("#play").click()
    page.evaluate("window.requestAnimationFrame=()=>0")
    times = []
    for _ in range(14):
        page.wait_for_timeout(165)
        times.append(state()["time"])
    assert all(0.88 <= v <= 1.82 for v in times) and any(
        v < w - 0.3 for w, v in itertools.pairwise(times)
    ), times
    page.evaluate("document.querySelector('#play').click()")
    print("PASS A-B loop with animation frames disabled", times)
    print("PASS waveform and drag selection")
    video = root / "capture.webm"
    video.write_bytes(
        base64.b64decode(
            page.evaluate(
                """async()=>{const c=document.createElement('canvas'),d=c.getContext('2d'),stream=c.captureStream(25),rec=new MediaRecorder(stream,{mimeType:'video/webm'});let data=new Promise(resolve=>rec.ondataavailable=e=>resolve(e.data));rec.start();for(let i=0;i<25;i++){d.fillStyle=i%2?'red':'blue';d.fillRect(0,0,300,150);await new Promise(resolve=>setTimeout(resolve,40))}rec.stop();return btoa(String.fromCharCode(...new Uint8Array(await (await data).arrayBuffer())))}"""
            )
        )
    )
    show([video])
    button("1コマ ▶")
    wait_until(
        "document.querySelector('video').currentTime>0 && !document.querySelector('video').seeking"
    )
    button("黒")
    button("↗ 矢印")
    drag()
    t = state()["time"]
    assert state()["annotations"][0]["time"] == t
    assert state()["annotations"][0]["color"] == "#000000"
    assert page.evaluate(
        "__ternReview.capture('raw')!==__ternReview.capture('annotated')"
    )
    check_languages("Next frame ▶", "下一帧 ▶", "1コマ ▶")
    assert state()["paused"] and state()["time"] == t
    page.evaluate("__ternReview.reload()")
    assert abs(state()["time"] - t) < 0.01
    print("PASS video step, timestamped red pen, stationary capture and reload")
    subprocess.run(["node", review.BASE / "demo.mjs"], cwd=root, check=True)
    for ext, fmt in [("glb", "GLB"), ("vrm", "VRM 1")]:
        show([root / "scratch" / f"rover.{ext}"])
        assert state()["format"] == fmt
        camera = state()["camera"]
        assert camera["up"] == [0, 1, 0]
        button("水色")
        button("□ 枠")
        drag()
        assert state()["annotations"][0]["camera"] == camera
        assert page.evaluate(
            "__ternReview.capture('raw')!==__ternReview.capture('annotated')"
        )
        # A background arrow must not be attributed to the nearest mesh.
        button("↗ 矢印")
        rect = page.locator("#ink").bounding_box()
        page.mouse.move(rect["x"] + 4, rect["y"] + 4)
        page.mouse.down()
        page.mouse.move(rect["x"] + 12, rect["y"] + 16)
        page.mouse.up()
        assert state()["annotations"][-1]["hit"] is None
        button("元に戻す")
        check_languages("Mark 1", "批注 1", "注釈 1")
        button("右")
        assert page.evaluate(
            "__ternReview.capture('raw')===__ternReview.capture('annotated')"
        )
        right = state()["camera"]
        assert right != camera
        page.evaluate("__ternReview.reload()")
        assert state()["camera"] == right
        button("注釈 1")
        assert page.evaluate(
            "__ternReview.capture('raw')!==__ternReview.capture('annotated')"
        )
        button("元に戻す")
        assert not state()["annotations"]
        page.evaluate("c=>__ternReview.setCamera(c)", camera)
        button("正面")
        button("↗ 矢印")
        rect = page.locator("#ink").bounding_box()
        page.mouse.move(rect["x"] + 10, rect["y"] + 10)
        page.mouse.down()
        page.mouse.move(
            rect["x"] + rect["width"] * 0.50, rect["y"] + rect["height"] * 0.38
        )
        page.mouse.up()
        m = state()["annotations"][-1]
        hit = m["hit"]
        assert hit and hit["sample"] == m["points"][-1], m
        assert hit["mesh"].startswith("RoverPart_") and hit["material"].startswith(
            "Paint_"
        )
        assert len(hit["uv"]) == 2 and hit["faceIndex"] >= 0
        assert hit["worldPosition"] != hit["localPosition"] and hit["normal"][2] > 0.8
        assert bridge_capture(page, root, "model3d")["annotations"][-1]["hit"] == hit
        assert hit["mesh"] in page.locator("#hit").inner_text()
        button("✎ ペン")
        drag(0.47, 0.36, 0.53, 0.40)
        free = state()["annotations"][-1]
        assert (
            free["hit"]
            and free["hit"]["sample"] == free["points"][len(free["points"]) // 2]
        )
        assert page.evaluate("__ternReview.capture().length") > 5000
        print("PASS", fmt, "camera reload and capture")
        if ext == "glb":
            assert page.locator("#motion").inner_text() == ""
        else:
            assert "blink" in state()["expressions"]
            before = page.evaluate("__ternReview.capture('raw')")
            page.get_by_label("表情", exact=True).select_option("blink")
            assert state()["expression"] == "blink"
            assert page.evaluate("__ternReview.capture('raw')") != before
            page.evaluate("__ternReview.reload()")
            assert state()["expression"] == "blink"
    show([root / "scratch/motion.glb"])
    assert state()["clips"] == ["Pulse", "Sweep"]
    page.get_by_label("クリップ").select_option("1")
    button("▶ 再生")
    wait_until("__ternReview.state().time > 0.05")
    button("Ⅱ 一時停止")

    def move_range(selector, value):
        page.locator(selector).evaluate(
            "(e,v)=>{e.value=v;e.dispatchEvent(new Event('input'))}", value
        )

    move_range("#motion input", 0.75)
    assert state()["time"] == 0.75

    def framing():
        cam = state()["camera"]
        return math.dist(cam["position"], cam["target"]) * math.tan(
            math.radians(cam["fovDeg"] / 2)
        )

    span = framing()
    for mm in ["24", "35", "50", "85"]:
        page.select_option("#lens", mm)
        assert math.isclose(framing(), span)
        assert math.isclose(
            state()["camera"]["fovDeg"], math.degrees(2 * math.atan(12 / int(mm)))
        )
    move_range("#controls input[type=range]", 70)
    button("影")
    button("ワイヤー")
    assert state()["lighting"] == {"angleDeg": 70, "shadows": True, "wireframe": True}
    button("□ 枠")
    drag(0.43, 0.30, 0.57, 0.45)
    snap = state()
    rectmark = snap["annotations"][0]
    assert rectmark["time"] == 0.75
    assert rectmark["hit"] and all(
        abs(sample - (a + b) / 2) < 1e-6
        for sample, a, b in zip(rectmark["hit"]["sample"], *rectmark["points"])
    )

    check_languages("Wireframe", "线框", "ワイヤー")
    page.evaluate("__ternReview.reload()")
    for key in ["camera", "lighting", "animation", "annotations"]:
        assert state()[key] == snap[key], key
    move_range("#motion input", 1.2)
    button("注釈 1")
    assert state()["time"] == 0.75
    print("PASS 3D marks, framing, lighting, animation and expressions")


def run(exercise):
    with (
        tempfile.TemporaryDirectory() as directory,
        socket.socket() as sock,
        sync_playwright() as pw,
    ):
        root = Path(directory)
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(review.app(root), log_level="warning"))
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        thread.start()
        browser = pw.chromium.launch(
            executable_path=next(
                (Path.home() / ".cache/ms-playwright").glob(
                    "chromium-*/chrome-linux*/chrome"
                ),
                None,
            )
        )
        page = browser.new_page(locale="ja-JP")
        page.set_default_timeout(5500)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        try:
            exercise(root, page, "http://127.0.0.1:" + str(sock.getsockname()[1]))
            assert not errors, errors
        finally:
            browser.close()
            server.should_exit = True
            thread.join(3)
            review.prune_cache(root, set())


if __name__ == "__main__":
    run(exercise)
