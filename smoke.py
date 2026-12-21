import asyncio
import secrets
import subprocess
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from settings import TERN
from test_support import child_env, isolated


async def main():
    cwd = str(Path(__file__).parent.resolve())
    params = StdioServerParameters(
        command=sys.executable, args=[cwd + "/server.py"], env=child_env()
    )
    async with stdio_client(params) as streams, ClientSession(*streams) as client:
        await client.initialize()
        tools = {t.name: t for t in (await client.list_tools()).tools}
        names = set(tools)
        for alias in ("Easel", "イーゼル"):
            assert alias in (tools["tern_review"].description or "")
        print(sorted(names))
        assert names == {
            "tern_browser",
            "tern_capture",
            "tern_cleanup",
            "tern_close_split",
            "tern_current",
            "tern_exec",
            "tern_input",
            "tern_inspect",
            "tern_keys",
            "tern_layout",
            "tern_list",
            "tern_preview",
            "tern_process",
            "tern_review",
            "tern_show",
            "tern_split",
            "tern_workspace",
        }

        async def call(tool, **kw):
            r = await client.call_tool(tool, kw)
            if r.isError:
                raise RuntimeError(r.content[0].text)
            return r.structuredContent

        session = "T3-MCP-smoke-" + secrets.token_hex(4)

        async def run(command, wait_seconds=3):
            d = await call(
                "tern_exec",
                session=session,
                cwd=cwd,
                command=command,
                wait_seconds=wait_seconds,
            )
            print(d)
            return d

        first = await run("cd /tmp; export DEMO=日本語; echo $$")
        follow = await run('echo "$$ $PWD $DEMO"; false')
        assert first["pane"] == follow["pane"] and follow["exit_code"] == 1
        assert follow["output"].strip() == first["output"].strip() + " /tmp 日本語"
        a = await run("printf 'Tern MCP 日本語\\n'; exit 7")
        assert a["exit_code"] == 7 and "日本語" in a["output"]
        b = await run('read -r value; echo "OK=$value"; exit 124', 0)
        assert b["exit_code"] is None
        busy = await client.call_tool(
            "tern_exec", {"session": session, "cwd": cwd, "command": "echo wrong"}
        )
        assert busy.isError and "Busy pane" in busy.content[0].text
        all_sessions = (await call("tern_list"))["result"]
        assert (
            len(next(s for s in all_sessions if s["session"] == session)["panes"]) == 1
        )
        for name in ("unmanaged-test", "T3-other"):
            r = await client.call_tool(
                "tern_input", {"session": name, "pane": b["pane"], "text": "test"}
            )
            assert r.isError
        await call(
            "tern_input",
            session=session,
            pane=b["pane"],
            job=b["job"],
            text="demo",
            enter=True,
        )
        result = await call(
            "tern_capture", session=session, pane=b["pane"], wait_seconds=3
        )
        print(result)
        assert result["exit_code"] == 124 and "OK=demo" in result["output"]
        for d in (b,):
            await asyncio.to_thread(
                subprocess.run,
                [TERN, "close", d["pane"]],
                check=True,
            )
        print("PASS")


if __name__ == "__main__":
    with isolated():
        asyncio.run(main())
