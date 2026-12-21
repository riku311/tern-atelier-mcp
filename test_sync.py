"""uv run --with playwright --with av python test_sync.py"""

import base64
import math
import os
import subprocess
import time
import wave
from unittest.mock import patch
from urllib.parse import urlsplit

import review
import review_sync
import server
from test_comparison import movie
from test_review import run


def wait(page, predicate):
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        s = page.evaluate("window.__ternReview?.state()")
        if s and predicate(s):
            return s
        page.wait_for_timeout(50)
    raise AssertionError((page.locator("#msg").text_content(), s))


def wait_published(page, predicate):
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        saved = page.evaluate("async()=> (await (await fetch('sync')).json()).state")
        if saved and predicate(saved):
            return
        page.wait_for_timeout(50)
    raise AssertionError((page.locator("#msg").text_content(), saved))


def button(page, label):
    page.get_by_role("button", name=label, exact=True).click(timeout=5000)


def slide(page, selector, v):
    page.locator(selector).evaluate(
        "(el,v)=>{el.value=v;el.dispatchEvent(new Event('input'))}", v
    )


def arrow(page):
    box = page.locator("#ink").bounding_box()
    page.mouse.move(box["x"] + 10, box["y"] + 10)
    page.mouse.down()
    page.mouse.move(
        box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.38, steps=5
    )
    page.mouse.up()


def offline_state(root, url, manifest):
    # The worker HTTP connection is real. The daemon still owns the tab, but
    # absolutely no command may be sent to a browser to read this state.
    session = "T3-reconnect"
    runtime = root / "runtime"
    folder = runtime / ("studio-model3d-" + session)
    folder.mkdir(parents=True)
    review.write(folder, "viewer.json", {"url": url, "pane": "9"})
    with (
        patch.dict(os.environ, TERN_REVIEW_HOST="127.0.0.1"),
        patch.object(server, "RUNTIME", runtime),
        patch.object(server, "BOUND", session),
        patch.object(server, "primary", return_value="1"),
        patch.object(server, "check", return_value={"browser": url}),
        patch.object(server, "browser_op", side_effect=AssertionError("no GUI")) as op,
    ):
        worker = review_sync.worker_root(folder)
        worker.mkdir()
        review.write(worker, "media.json", manifest)
        review.write(worker, "port.json", urlsplit(url).port)
        assert review_sync.read_snapshot(folder, url + "?other") is None
        saved = server.tern_review(action="state", slot="model3d")
        op.assert_not_called()
        return saved


def exercise(root, page, host):
    browser = page.context.browser
    problems = []

    def peer():
        window = browser.new_page(
            locale="en-US", viewport={"width": 1030, "height": 720}
        )
        window.on("pageerror", lambda error: problems.append(str(error)))
        return window

    def visit(window, url):
        window.goto(url)
        return wait(window, lambda s: not s["error"])

    def show(*paths):
        m = review.manifest([str(path) for path in paths])
        review.write(root, "media.json", m)
        url = host + "/" + m["id"] + "/index.html"
        visit(page, url)
        return url, m

    subprocess.run(["node", review.BASE / "demo.mjs"], cwd=root, check=True)
    url, manifest = show(root / "scratch/motion.glb")
    other = peer()
    visit(other, url)
    if page.evaluate('CSS.supports("appearance", "base-select")'):
        # Use real pointer hits here. select_option bypasses the picker, so
        # it cannot detect native popups missing from an embedded desktop.
        for selector, label, value in [
            ("#language", "EN", "en"),
            ("#language", "日本語", "ja"),
            ("#motion select", "Sweep", "1"),
            ("#lens", "85 mm", "85"),
        ]:
            field = page.locator(selector)
            field.click()
            choice = field.get_by_role("option", name=label, exact=True)
            choice.click()
            assert field.input_value() == value and not choice.is_visible()
        print("PASS in-pane pickers via pointer, language, clip and focal length")
    else:
        page.get_by_label("クリップ").select_option("1")
        page.select_option("#lens", "85")
    slide(page, "#motion input", 0.731)
    slide(page, "#controls input[type=range]", 70)
    button(page, "ワイヤー")
    button(page, "影")
    button(page, "緑")
    button(page, "↗ 矢印")
    arrow(page)
    before = wait(page, lambda s: len(s["annotations"]) == 1)
    assert before["annotations"][0]["color"] == "#36e67a"
    assert before["annotations"][0]["hit"]

    def same(s):
        for key in ("penColor", "annotations", "animation", "lighting"):
            assert s[key] == before[key], key
        for key in ("target", "position"):
            assert math.dist(s["camera"][key], before["camera"][key]) < 1e-6
        assert s["camera"]["fovDeg"] == before["camera"]["fovDeg"]
        assert s["time"] == 0.731

    same(wait(other, lambda s: len(s["annotations"]) == 1))
    assert other.locator("html").get_attribute("lang") == "en"
    assert other.evaluate(
        "__ternReview.capture('raw') !== __ternReview.capture('annotated')"
    )
    button(other, "Right")
    wait(
        page,
        lambda s: (
            math.dist(s["camera"]["position"], before["camera"]["position"]) > 0.01
        ),
    )
    button(other, "Mark 1")
    same(
        wait(
            page,
            lambda s: (
                math.dist(s["camera"]["position"], before["camera"]["position"]) < 1e-6
            ),
        )
    )
    page.close()
    other.close()
    assert not browser.contexts
    same(offline_state(root, url, manifest))
    page = peer()
    same(visit(page, url))
    page.reload()
    same(wait(page, lambda s: bool(s)))
    print(
        "PASS two viewers, green arrow, camera, 0.731s, lights, no-GUI MCP and reconnect"
    )

    # Force an edit conflict: both viewers start with Mark 1, one adds a
    # second arrow while the other is disconnected and undoes Mark 1.
    other = peer()
    visit(other, url)
    other.context.set_offline(True)
    button(other, "Undo")
    button(page, "↗ Arrow")
    arrow(page)
    second = wait(page, lambda s: len(s["annotations"]) == 2)["annotations"][1]
    wait_published(page, lambda s: len(s["annotations"]) == 2)
    other.context.set_offline(False)
    for window in (other, page):
        wait(window, lambda s: s["annotations"] == [second])
    button(other, "Clear")
    wait(page, lambda s: not s["annotations"])
    other.close()
    print("PASS offline undo preserves the other viewer's newer stroke")

    show(root / "scratch/rover.vrm")
    page.get_by_label("Expression", exact=True).select_option("blink")
    wait_published(page, lambda s: s["expression"] == "blink")
    page.reload()
    wait(page, lambda s: s["expression"] == "blink" and not s["annotations"])
    print("PASS VRM expression and fresh review isolation")

    def image(color):
        data = page.evaluate(
            """color=>{const c=document.createElement('canvas');const d=c.getContext('2d');d.fillStyle=color;d.fillRect(0,0,300,150);return c.toDataURL().split(',')[1]}""",
            color,
        )
        path = root / (color + ".png")
        path.write_bytes(base64.b64decode(data))
        return path

    red, blue = image("red"), image("blue")
    url, _ = show(red, blue)
    other = peer()
    visit(other, url)
    button(page, "Grid")
    page.locator("#ink").click(position={"x": 20, "y": 20})
    wait(other, lambda s: s["compare"]["selected"] == [1])
    button(page, "＋")
    button(page, "Slider")
    slide(page, "#slide", 0.32)
    wait(other, lambda s: s["view"]["zoom"] == 1.25 and s["compare"]["slide"] == 0.32)
    before_reload = other.evaluate("__ternReview.state().files")
    red.write_bytes(blue.read_bytes())
    page.evaluate("__ternReview.reload()")
    wait(
        other,
        lambda s: s["files"] != before_reload and s["compare"]["mode"] == "slider",
    )
    other.close()
    print("PASS grid selection, zoom, slider and peer asset replacement")

    files = [root / "a.webm", root / "b.webm"]
    for file, color in zip(files, [(255, 0, 0), (0, 0, 255)], strict=True):
        movie(file, 24, 3, color)
    url, _ = show(*files)
    other = peer()
    visit(other, url)
    button(page, "Difference")
    slide(page, "#seek", 0.8)
    button(page, "A")
    slide(page, "#seek", 1.8)
    button(page, "B")
    slide(page, "#seek", 1.1)
    button(page, "A–B loop")
    button(page, "▶ Play")
    wait(other, lambda s: s["time"] > 1.2 and s["paused"] and s["selection"]["loop"])
    button(page, "Ⅱ Pause")
    before = wait(page, lambda s: s["paused"])
    wait(
        other,
        lambda s: (
            abs(s["time"] - before["time"]) < 0.001
            and s["compare"]["mode"] == "difference"
        ),
    )
    other.close()
    print("PASS video pair, loop, playing clock with silent follower and final pause")

    takes = [root / "a.wav", root / "b.wav"]
    for path in takes:
        with wave.open(str(path), "wb") as f:
            f.setparams((1, 2, 8000, 0, "NONE", ""))
            f.writeframes(bytes(4 * 8000 * 2))
    url, _ = show(*takes)
    button(page, "Take 2")
    button(page, "Pick")
    slide(page, "#seek", 0.5)
    button(page, "A")
    slide(page, "#seek", 1.75)
    button(page, "B")
    slide(page, "#seek", 1.25)
    button(page, "A–B loop")
    button(page, "Green")
    button(page, "＋ Pin now")
    wait_published(page, lambda s: len(s["markers"]) == 1)
    other = peer()
    visit(other, url)
    restored = wait(
        other, lambda s: s["waveReady"] and s["markers"] and s["selection"]["loop"]
    )
    assert restored["activeTake"] == 2 and restored["selectedTakes"] == [2]
    assert (
        restored["markers"][0]["color"] == "#36e67a"
        and abs(restored["time"] - 1.25) < 0.01
    )
    assert restored["engine"] == "native-clip" and restored["paused"]
    assert not problems, problems
    print("PASS audio take, selection, pin, silent loop restoration")


if __name__ == "__main__":
    run(exercise)
