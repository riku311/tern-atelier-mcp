"""Isolated daemon checks plus a simulated attached browser. No desktop input."""

import os
import time
from unittest.mock import patch

import layout
import server as s
from test_sizing import window
from test_support import isolated


def rejected(call):
    try:
        call()
    except ValueError:
        return
    raise AssertionError("expected refusal")


def exercise(root):
    s.RUNTIME = root / "tern-mcp"
    s.BOUND = "T3-view"
    file = root / "sample 日本語.md"
    file.write_text("# Preview")
    left = s.tern_exec(str(root), "true")["pane"]
    shown = s.tern_show()
    assert shown["shown"] and shown["focused"] and "focus_hint" not in shown, shown
    with window() as size:
        size(left, 160, True)
        first = s.tern_preview(str(file), percent=55)
        print("mixed", first)
        assert first["layout"]["sizing"]["status"] == "adjusted"
        assert first["file"]["mode"] == "rendered"
        code = root / "sample.py"
        code.write_text("a=1\nb=2\n")
        second = s.tern_workspace("preview", path=str(code), line=2)
        assert second["panes"]["view"] == first["pane"]
        info = s.tern_inspect()["tabs"][0]
        assert len(info["panes"]) == 2 and any(
            p.get("file", {}).get("path") == str(code) for p in info["panes"]
        )
        assert s.report_url(root / "a.html") is None
        with patch.dict(
            os.environ,
            TERN_HTML_ROOT=str(root),
            TERN_HTML_BASE_URL="https://example.test/files",
        ):
            assert (
                s.report_url(root / "a b/#.html")
                == "https://example.test/files/a%20b/%23.html"
            )
        rejected(lambda: s.tern_preview("relative"))
        rejected(lambda: s.tern_browser("file:///etc/hosts"))
        rejected(lambda: s.tern_inspect("T3-other"))
        print("PASS native reuse, mixed resize, inspect, URL and session boundaries")
    other = "T3-old"
    s.BOUND = other
    s.tern_exec(str(root), "true")
    s.BOUND = "T3-view"
    s.tern_show()
    path = s.RUNTIME / other / "worker.json"
    old = time.time() - 48 * 3600
    for p in (path, *path.parent.glob("*/status")):
        os.utime(p, (old, old))

    def candidate():
        return next(i for i in s.tern_cleanup()["sessions"] if i["session"] == other)

    token = candidate()["confirm"]
    rejected(lambda: s.tern_cleanup(target=other, confirm="wrong"))
    os.utime(path, None)
    rejected(lambda: s.tern_cleanup(target=other, confirm=token))
    os.utime(path, (old, old))
    assert not s.tern_cleanup(target=other, confirm=candidate()["confirm"])["remaining"]
    print(
        "PASS cleanup rejects wrong and stale confirmation, closes only isolated idle worker"
    )


def focus_change():
    # The CLI succeeded but the desktop switched back to its browser tab.
    block = {"id": 3, "focused": True}
    tab = {"id": 7, "shown": False, "blocks": [block]}
    session = {"shown": True, "tabs": [tab]}
    with (
        patch.object(s, "lookup", return_value=session),
        patch.object(s, "cli") as cli,
    ):
        result = s.tern_show(pane="3")
        assert not result["shown"] and not result["focused"] and result["focus_hint"]
        cli.assert_called_once_with("focus", "3")
        tab["shown"] = True
        block["focused"] = False
        assert s.pane_visibility(s.BOUND, "3") == {"shown": True, "focused": False}
        session["shown"] = False
        assert not s.pane_visibility(s.BOUND, "3")["shown"]
    print("PASS report lost tab focus without stealing it back")


def browser():
    calls = []

    def op(action, **kw):
        calls.append(action)
        if action == "eval":
            return {
                "value": {"text": "指す", "url": "http://test.test/", "title": "test"}
            }
        return {"title": "test"}

    tab = {"id": 2, "blocks": [{"id": 3, "browser": "http://test.test/"}]}
    with (
        patch.object(s, "browser_op", op),
        patch.object(s, "tab_for", return_value=tab),
    ):
        assert s.tern_browser(action="selection", pane="3")["selection"] == "指す"
        assert calls == ["state", "eval", "release"]
        s.tern_browser(action="reload", pane="3")
        assert calls[-3:] == ["nav", "state", "release"]
        s.tern_browser(url="http://other.test/", pane="3")
        assert calls[-3:] == ["goto", "state", "release"]
    print("PASS browser selection, reload and reuse")


def presets():
    tree = {"Leaf": 1}
    for i in range(2, 7):
        tree = {
            "Split": {
                "id": 10 + i,
                "axis": "Row",
                "ratio": 0.5,
                "a": tree,
                "b": {"Leaf": i},
            }
        }
    doc = {
        "spaces": [{"name": "T3-view", "id": 1}],
        "tabs": [{"space": 1, "root": tree}],
    }
    slots = {
        k: {"pane": str(i)} for i, k in enumerate(("gpu", "nvtop", "btop", "view"), 2)
    }
    for mode in ("preview", "dashboard", "web-debug"):

        def apply_mode(mode=mode):
            return layout.arrange(doc, "T3-view", "1", mode, 55, "nearest", slots)

        result = apply_mode()
        assert sorted(layout.leaves(result)) == list(range(1, 7))
        assert apply_mode() == result
    print("PASS presets preserve every pane and repeat without drift")


if __name__ == "__main__":
    presets()
    with isolated() as root:
        exercise(root)
        focus_change()
        browser()
