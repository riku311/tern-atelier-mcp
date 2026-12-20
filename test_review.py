"""uv run --with playwright python test_review.py (local Chromium, no Tern input)."""

import base64
import http.client
import itertools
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

    def drag():
        box = page.locator("#ink").bounding_box()
        page.mouse.move(box["x"] + box["width"] * 0.3, box["y"] + box["height"] * 0.4)
        page.mouse.down()
        page.mouse.move(
            box["x"] + box["width"] * 0.6, box["y"] + box["height"] * 0.6, steps=6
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
        assert page.evaluate("__ternReview.capture().length") > 5000
        print("PASS", fmt, "camera reload and capture")


if __name__ == "__main__":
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
        page.on("pageerror", lambda error: print("JS", error))
        try:
            exercise(root, page, "http://127.0.0.1:" + str(sock.getsockname()[1]))
        finally:
            browser.close()
            server.should_exit = True
            thread.join(3)
            review.prune_cache(root, set())
