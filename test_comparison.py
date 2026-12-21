"""uv run --with playwright --with av python test_comparison.py"""

import base64
import itertools
import struct
import time
import wave

import av

import review
from test_review import bridge_capture, run


def movie(path, fps, seconds, color):
    """Small constant-color clips with a moving white stripe at the top."""
    with av.open(str(path), "w") as mux:
        stream = mux.add_stream("libvpx", rate=fps)
        stream.width, stream.height, stream.pix_fmt = 320, 180, "yuv420p"
        for n in range(fps * seconds):
            frame = av.VideoFrame(320, 180, "rgb24")
            row = bytes(color) * 320
            x = int((n / fps % 1) * 300) * 3
            stripe = row[:x] + bytes([255]) * 60 + row[x + 60 :]
            frame.planes[0].update(stripe * 20 + row * 160)
            frame.pts = n
            mux.mux(stream.encode(frame))
        mux.mux(stream.encode())


def exercise(root, page, host):
    def wait(expr):
        deadline = time.monotonic() + 6
        while time.monotonic() < deadline:
            if page.evaluate(
                "()=>{const s=window.__ternReview?.state();return !!s && ("
                + expr
                + ")}"
            ):
                return
            page.wait_for_timeout(40)
        raise AssertionError(
            (
                expr,
                page.locator("#msg").inner_text(),
                page.evaluate("window.__ternReview?.state()"),
            )
        )

    def show(*names):
        m = review.manifest([str(root / p) for p in names])
        review.write(root, "media.json", m)
        page.goto(host + "/" + m["id"] + "/index.html")
        wait("!s.error")
        page.select_option("#language", "en")

    def state():
        return page.evaluate("__ternReview.state()")

    def button(name):
        page.get_by_role("button", name=name, exact=True).click()

    def slide(selector, v):
        page.locator(selector).evaluate(
            "(el,v)=>{el.value=v;el.dispatchEvent(new Event('input'))}", v
        )

    def pixels():
        return page.evaluate("""async()=>{
            const im=new Image();im.src="data:image/png;base64,"+__ternReview.capture("view");await im.decode();
            const c=document.createElement("canvas");c.width=im.width;c.height=im.height;
            const ctx=c.getContext('2d');ctx.drawImage(im,0,0);
            return [.25,.75].map(f=>Array.from(ctx.getImageData(f*c.width,c.height/2,1,1).data));
        }""")

    def languages():
        saved = state()
        for lang in ["ja", "zh-CN", "en"]:
            page.select_option("#language", lang)
            assert state() == saved, (saved, state())

    def settled():
        wait("s.compare.frames.every(f=>!f.seeking && f.frameTime!=null)")
        s = state()
        for f, info in zip(s["compare"]["frames"], s["files"]):
            assert abs(f["time"] - s["time"]) < 0.015, s
            assert abs(f["frameTime"] - s["time"]) < 1 / info["fps"] + 0.02, s
        return s

    def magenta():
        for r, g, b, _ in pixels():
            assert r > 220 and b > 220 and g < 20, (r, g, b)

    for color in ["red", "blue"]:
        data = page.evaluate(
            """color=>{const c=document.createElement('canvas');const d=c.getContext('2d');d.fillStyle=color;d.fillRect(0,0,300,150);return c.toDataURL().split(',')[1]}""",
            color,
        )
        (root / (color + ".png")).write_bytes(base64.b64decode(data))
    show("red.png", "blue.png")
    button("Difference")
    magenta()
    languages()
    page.evaluate("__ternReview.reload()")
    magenta()
    print("PASS image difference")

    movie(root / "A.webm", 24, 3, (255, 0, 0))
    movie(root / "B.webm", 30, 2, (0, 0, 255))
    show("A.webm", "B.webm")
    settled()
    assert state()["duration"] == 2 and state()["compare"]["mode"] == "side"
    assert [f["fps"] for f in state()["files"]] == [24, 30]
    left, right = pixels()
    assert left[0] > 240 and right[2] > 240
    button("Slider")
    slide("#slide", 0.63)
    slide("#seek", 0.5)
    s = settled()
    assert s["time"] == 0.5
    page.select_option("#audible", "1")
    assert page.evaluate(
        "Array.from(document.querySelectorAll('video'),v=>v.muted)"
    ) == [True, False]
    languages()
    page.evaluate("__ternReview.reload()")
    s = settled()
    assert s["compare"]["slide"] == 0.63 and s["compare"]["audible"] == 1
    button("Difference")
    magenta()
    assert bridge_capture(page, root, "main")["compare"]["mode"] == "difference"
    button("A ⇄ B")
    assert state()["path"].endswith("B.webm")
    button("Next frame ▶")
    assert abs(settled()["time"] - 0.5 - 1 / 30) < 0.001
    button("◀ Prev frame")
    assert abs(settled()["time"] - 0.5) < 0.001
    button("A")
    slide("#seek", 1.1)
    settled()
    button("B")
    button("A–B loop")
    button("Side by side")
    button("▶ Play")
    wait("!s.paused")
    times = []
    for _ in range(15):
        page.wait_for_timeout(90)
        s = state()
        times.append(s["time"])
        assert abs(s["compare"]["frames"][1]["time"] - s["time"]) < 0.12, s
    assert any(x > y + 0.25 for x, y in itertools.pairwise(times)), times
    button("Ⅱ Pause")
    settled()
    button("A–B loop")
    slide("#seek", 1.85)
    button("▶ Play")
    wait(
        "s.paused && s.time===2 && s.compare.frames.every(f=>!f.seeking && f.time===2)"
    )
    button("▶ Play")
    wait("!s.paused && s.time<1")
    button("Ⅱ Pause")
    print("PASS video pair seek, step, sync, output, loop, reload and capture")

    for i in range(8):
        with wave.open(str(root / f"t{i}.wav"), "wb") as f:
            f.setparams((1, 2, 8000, 0, "NONE", ""))
            f.writeframes(
                struct.pack("<h", (i + 1) * 500) * 8000 * (2 if i == 7 else 4)
            )
    show(*(f"t{i}.wav" for i in range(8)))
    wait("s.waveReady")
    assert state()["activeTake"] == 1
    for endpoint in ("wave?track=9", "loop.wav?track=-1&a=0&b=1", "wave?track=01"):
        assert page.evaluate("async path=>(await fetch(path)).status", endpoint) == 404
    assert (
        page.evaluate("async()=> (await (await fetch('wave?track=1')).json())[0]")
        == 1000
    )
    slide("#seek", 0.5)
    button("A")
    slide("#seek", 1.75)
    button("B")
    slide("#seek", 1.25)
    button("A–B loop")
    wait("s.engine==='native-clip'")
    saved = state()["selection"]
    for color in ("Red", "Green", "Cyan", "White", "Black", "Yellow"):
        button(color)
        button("＋ Pin now")
    pins = state()["markers"]
    assert len({m["color"] for m in pins}) == 6
    assert all(m["take"] == 1 and abs(m["time"] - 1.25) < 0.01 for m in pins), pins
    button("Pick")
    button("Take 2")
    wait("s.activeTake===2 && s.waveReady")
    assert state()["selection"] == saved and abs(state()["time"] - 1.25) < 0.01
    assert state()["selectedTakes"] == [1] and state()["path"].endswith("t1.wav")
    button("Pin")
    rect = page.locator("#ink").bounding_box()
    page.mouse.click(rect["x"] + 0.75 * rect["width"], rect["y"] + 50)
    assert abs(state()["markers"][-1]["time"] - 3) < 0.01
    assert page.evaluate("__ternReview.capture('raw')!==__ternReview.capture('view')")
    button("Undo")
    assert state()["markers"] == pins
    button("＋ Pin now")
    button("Pick")
    wait("s.waveReady")
    languages()
    before = state()
    page.evaluate("__ternReview.reload()")
    wait("s.waveReady")
    for k in ["activeTake", "selectedTakes", "markers", "selection", "penColor"]:
        assert state()[k] == before[k], k
    assert abs(state()["time"] - 1.25) < 0.01
    button("▶ Play")
    wait("!s.paused")
    page.wait_for_timeout(120)
    button("Take 8")
    wait("!s.paused && s.waveReady && s.activeTake===8")
    page.wait_for_timeout(250)
    button("Ⅱ Pause")
    assert state()["selection"] == saved and 0.49 <= state()["time"] <= 1.76
    assert state()["selectedTakes"] == [1, 2]
    assert bridge_capture(page, root, "audio")["markers"] == before["markers"]
    button("Take 1")
    button("Clear")
    assert len(state()["markers"]) == 1 and state()["markers"][0]["take"] == 2
    print(
        "PASS eight audio takes, live A–B switch, waveform, picks, pins, reload and translation"
    )


if __name__ == "__main__":
    run(exercise)
