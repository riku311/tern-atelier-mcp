"""Integration checks against Tern. Only create and retire this run's own panes."""

import asyncio
import secrets
import subprocess
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import layout
from settings import TERN
from test_support import child_env, isolated

ROOT = Path(__file__).resolve().parent


@asynccontextmanager
async def connect(thread):
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(ROOT / "server.py")],
        env={**child_env(), "T3CODE_THREAD_ID": thread},
    )
    async with stdio_client(params) as streams, ClientSession(*streams) as client:
        await client.initialize()

        async def call(name, fail=False, **args):
            result = await client.call_tool("tern_" + name, args)
            assert bool(result.isError) == fail, (name, result.content[0].text)
            return result.structuredContent

        yield call


async def main():
    thread = secrets.token_hex(16)
    owned = []
    try:
        async with connect(thread) as a, connect(thread + "b") as b:
            initial = await a("current")
            other = await b("current")
            assert not initial["exists"] and initial["session"] != other["session"]
            shell = await a("exec", cwd=str(ROOT), command="export DEMO=kept; echo $$")
            owned.append(shell["pane"])
            assert shell["session"] == initial["session"]
            assert (await a("current"))["pane"] == shell["pane"]
            assert (await a("process"))["state"] == "idle"
            title = "T3 · 日本語テスト"
            result = await a(
                "exec",
                cwd=str(ROOT),
                command="echo first; echo second; false",
                title=title,
            )
            assert (
                result["exit_code"] == 1 and result["output"].strip() == "first\nsecond"
            ), result

            async def cli(*args):
                p = await asyncio.create_subprocess_exec(
                    TERN, *args, stdout=asyncio.subprocess.PIPE
                )
                out, _ = await p.communicate()
                assert p.returncode == 0
                return out.decode()

            screen = await cli("capture", shell["pane"], "--scrollback")
            assert "[t3:" not in screen and "[end:" not in screen, screen
            assert "✓ 完了" in screen and "✗ 終了コード 1" in screen, screen
            import json

            tab = next(
                s
                for s in json.loads(await cli("ls", "--json"))["sessions"]
                if s["name"] == shell["session"]
            )["tabs"][0]
            assert tab["name"] == title and tab["blocks"][0]["title"] == title, tab
            print("PASS readable command output + title")
            # Same title in a second thread, starting with a standalone tab.
            # In Tern 1.0.6 a plain CLI rename changes the session name too.
            standalone = await b(
                "exec",
                cwd=str(ROOT),
                command="echo standalone",
                title=title,
                separate=True,
                wait_seconds=3,
            )
            owned.append(standalone["pane"])
            assert standalone["exit_code"] == 0
            for client, session, pane in (
                (a, initial["session"], shell["pane"]),
                (b, other["session"], standalone["pane"]),
            ):
                info = await client("inspect")
                assert info["protocol"] in layout.SUPPORTED_DAEMONS
                assert info["session"] == session and len(info["tabs"]) == 1
                assert info["tabs"][0]["name"] == title
                assert info["tabs"][0]["panes"][0]["pane"] == pane
            print("PASS shared and standalone tab titles preserve thread identities")
            await b(
                "exec",
                session=shell["session"],
                cwd=str(ROOT),
                command="echo wrong",
                fail=True,
            )
            await b("capture", session=shell["session"], pane=shell["pane"], fail=True)
            await b(
                "keys",
                session=shell["session"],
                pane=shell["pane"],
                key="ctrl+c",
                fail=True,
            )
            print("PASS automatic assignment + cross-thread rejection")
        async with connect(thread) as a:
            resumed = await a("exec", cwd=str(ROOT), command='echo "$$ $DEMO"')
            assert resumed["output"].strip() == shell["output"].strip() + " kept"
            job = await a("exec", cwd=str(ROOT), command="sleep 25", wait_seconds=0)
            await asyncio.sleep(0.3)
            p = await a("process")
            print("busy", p)
            assert p["state"] == "busy"
            assert any(c["name"] == "sleep" for c in p["children"])
            await a("keys", pane=job["pane"], job="stale", key="ctrl+c", fail=True)
            await a("keys", pane=job["pane"], job=job["job"], key="ctrl+c")
            ended = await a("capture", wait_seconds=3)
            print("interrupted", ended)
            assert ended["exit_code"] == 130
            again = await a("exec", cwd=str(ROOT), command="echo $$")
            assert again["output"] == shell["output"]
            print("PASS reconnect + ctrl+c + preserved Bash")
            opts = {
                "slot": "monitor",
                "command": "echo side-ready; sleep 40",
                "cwd": str(ROOT),
            }
            split = await a("split", **opts, percent=35)
            owned.append(split["pane"])
            print("split", split)
            assert split["layout"]["tree"]["Split"]["ratio"] == 0.65
            await a("layout", mode="monitor", fail=True)
            await a("layout", percent=99, fail=True)
            await a("layout", axis="height", fail=True)
            tree = await a("layout", axis="width", percent=70)
            assert tree["tree"]["Split"]["ratio"] == 0.7
            print("PASS layout")
            assert (await a("current"))["splits"]["monitor"]["pane"] == split["pane"]
            await a("close_split", slot="monitor", pane=split["pane"], fail=True)
            await a("close_split", slot="monitor", pane=shell["pane"], fail=True)
            same = await a("split", **opts)
            assert same["reused"] and same["pane"] == split["pane"], same
            await a("split", **dict(opts, command="echo wrong"), fail=True)
            assert "side-ready" in (await a("capture", pane=split["pane"]))["output"]
            await a("keys", pane=split["pane"], key="ctrl+c")
            result = await a("capture", pane=split["pane"], wait_seconds=3)
            print("split after interruption", result)
            assert result["exit_code"] is not None
            await a("close_split", slot="monitor", pane=split["pane"])
            owned.pop()
            assert not (await a("current"))["splits"]
            assert (await a("process"))["state"] == "idle"
            print("PASS split + duplicate prevention + interrupt")
    finally:
        for pane in reversed(owned):
            await asyncio.to_thread(subprocess.run, [TERN, "close", pane], check=False)


if __name__ == "__main__":
    with isolated():
        asyncio.run(main())
