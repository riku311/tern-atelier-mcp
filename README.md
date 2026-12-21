# tern-atelier-mcp

**Shared terminal workspace and visual media review (`Easel`) for coding agents in [Tern](https://github.com/stencil-hq/tern).**

**English** · [日本語](README.ja.md) · [简体中文](README.zh-CN.md) · [Watch the silent demo](docs/demo.mp4) · [MIT License](LICENSE)

![Easel expands beside the agent console and CPU and GPU monitors. A yellow arrow and a red box mark the robot.](docs/hero.gif)

Watch the camera coordinates and mark count update on the left as you annotate and orbit the model. Click **Mark 1** to return to the marked view. This composite pairs Easel footage with real Tern panes showing recorded viewer state and sampled system metrics. [View the marked frame](docs/model.png)

When working with a coding agent on visuals, 3D assets, audio, or live services, taking screenshots and describing coordinates in text gets tedious fast. **tern-atelier-mcp** is an unofficial Linux stdio MCP server that lets you keep your fast everyday shell untouched while opening a shared [Tern](https://github.com/stencil-hq/tern) workspace whenever you and your agent need to look at the same thing together—no Tern fork required.

## Highlights

- **Persistent per-thread shell & layout control** — Reuses a dedicated Bash process per session (preserving `cd`, virtual environments, and variables), arranges tiled layouts (`monitor`, `web-debug`, `preview`), and automatically adjusts PTY cell sizes for single-client windows.
- **Easel: 6-color visual annotations** — Draw boxes, arrows, or freehand marks in red, yellow, green, cyan, white, or black directly over images, video frames, and 3D views. The agent reads both normalized stroke metadata and the composited PNG without manual screenshots.
- **Camera-linked 3D model review (GLB & VRM 1.0)** — Every 3D mark records its exact camera pose. Orbit away and the strokes hide cleanly; click **Mark 1** to snap right back to the marked angle, or let the agent restore and capture any saved camera pose without moving yours.
- **Image comparison, frame stepping & audio A–B loops** — Compare renders side by side or with an interactive split slider, pick favorites from a 32-image candidate grid, step through video frames, or drag across an audio waveform to loop an exact passage.
- **Local-first & trilingual UI** — Bundled locally with zero external CDNs and bound to `127.0.0.1` by default. Easel follows your browser language and lets you switch between **EN / 日本語 / 中文** anytime without losing marks.

---

## Visual Workflow in Easel

### 1. Orbit 3D models and snap back to marked angles

Draw an arrow on a detail, rotate the model to inspect another side, and click **Mark 1** to return to the exact camera pose where the mark was drawn. The agent inspects live camera coordinates and mark counts directly from viewer state.

![Orbiting the 3D model hides view-specific marks until Mark 1 is clicked to restore the camera](docs/terminal.png)

### 2. Compare renders and pick candidates

Open 1 to 32 images at once. Compare the first two **Side by side**, drag the **Slider** divider, flip **A ⇄ B**, or switch to **Grid** to check candidate shots and hand your selections back to the agent.

![Two rendered camera angles compared side by side in Easel](docs/compare.png)

| Three of six colors highlight the face, antenna, and chest. | Drag the divider to compare front and rear views. |
| --- | --- |
| ![Three of six colors highlight the face, antenna, and chest.](docs/annotate.png) | ![Drag the divider to compare front and rear views.](docs/slider.png) |

### 3. Loop exact audio passages on the waveform

Drag across the waveform or set **A** and **B** points to loop a specific passage (such as `3.000 – 6.000 s`) and share exact timestamps with the agent.

![Selecting and looping a three-second passage on the audio waveform](docs/audio.png)

---

## Quick Start

### Requirements

- **Core terminal & layout**: Linux host, Python 3.11+, `uv`, Bash, and [Tern](https://github.com/stencil-hq/tern) `1.0.0` (protocol 87) or `1.0.1` (protocol 89) running under the same OS user. Layout changes and PTY sizing require one of these two protocol levels. Run the tests before upgrading Tern.
- **Browser & Easel review**: An attached Tern desktop client (tested with Linux hosts and Windows remote clients), `systemd --user`, and `ffmpeg` / `ffprobe` for video and audio.
- **3D viewer (optional)**: Node.js, `npm` (to bundle `three` and `@pixiv/three-vrm` locally), and WebGL 2 in the client.
- **Remote asset sync (optional)**: Non-interactive OpenSSH, `realpath`, and `rsync`.

### Setup

Run from the repository root:

```sh
tern --version
uv sync --frozen

# Build the local 3D bundle and generate sample assets (required for 3D review and full tests)
npm ci
npm run build
node demo.mjs
```

Register the stdio server in your MCP client (replace `/opt/tern-atelier-mcp` with your actual checkout path, then reconnect or restart the client):

```json
{
  "mcpServers": {
    "tern": {
      "command": "/opt/tern-atelier-mcp/.venv/bin/python",
      "args": ["-B", "-u", "/opt/tern-atelier-mcp/server.py"],
      "env": {
        "PYTHONUTF8": "1"
      }
    }
  }
}
```

### First session

In T3 Code, `T3CODE_THREAD_ID` automatically isolates each thread into its own `T3-<hash>` session, so `session` can be omitted. In other MCP clients, pass a unique `T3-…` session name per task:

```text
tern_exec(session="T3-demo", cwd="/opt/tern-atelier-mcp", command="pwd")
tern_show(session="T3-demo")
tern_review(session="T3-demo", action="open", paths=["/opt/tern-atelier-mcp/scratch/rover.glb"])
tern_review(session="T3-demo", action="capture", layer="annotated")
```

In Easel, pick **↗ Arrow** to highlight a detail on the generated static robot, switch to **Navigate** to orbit, and click **Mark 1** to jump back to your marked camera angle.

---

## MCP Tools Overview (17 Tools)

| Category | Tools | Purpose |
| --- | --- | --- |
| **Workspace status** | `tern_current`, `tern_list`, `tern_inspect` | Check the thread's assigned session, list local sessions/panes, or inspect tab trees, pane sizes, open files, and browser URLs without reading terminal scrollback. |
| **Shell & processes** | `tern_exec`, `tern_process`, `tern_capture`, `tern_input`, `tern_keys` | Execute commands in a persistent Bash shell, inspect foreground PIDs/jobs, read incremental output, or send stdin text and control keys (such as `ctrl+c`). |
| **Tiling & presets** | `tern_show`, `tern_split`, `tern_close_split`, `tern_layout`, `tern_workspace` | Focus panes on user request, manage named side splits, adjust split percentages, or apply workspace presets (`monitor`, `web-debug`, `preview`). |
| **Files & web** | `tern_preview`, `tern_browser` | Open host files at a target line in Tern's native preview, open/reload web pages and read selected page text. |
| **Media review** | `tern_review` | Open images, video, audio, or GLB/VRM models in **Easel**, read viewer state/annotations/cameras, capture PNGs, and hot-reload regenerated assets. |
| **Maintenance** | `tern_cleanup` | List idle background `T3-*` worker sessions (24h+ inactive by default) and retire a specific session only after explicit user confirmation. |

### Terminal & Layout Behavior

- `tern_exec` reuses a single dedicated Bash process per session. `cwd` must be an absolute path. Concurrent calls while a command is still running are rejected unless `separate=true` is set to open an isolated tab.
- Start long commands with `wait_seconds=0` and poll or read output via `tern_capture` (`exit_code` is `null` while running). Because output comes from terminal scrollback, screen clears or scrollback limits can truncate history—check `tern_process` before assuming a timed-out command has exited.
- `tern_workspace(preset="monitor")` arranges a 4-pane system/GPU layout using `nvidia-smi`, `nvtop`, and `btop` where available.
- When exactly one Tern GUI window is attached and remains unfocused during a split or ratio change, the server briefly estimates and reconciles PTY cell dimensions; multi-window sessions defer to Tern's native sizing.

![Tern Atelier — monitor](docs/monitor.png)

The agent’s shell sits on the left, with GPU stats and load on the right and a full-width system monitor below. All readings are simulated.

### Native Previews & Browser Panes

- `tern_preview` reuses Tern's native `tern open --preview` pane (supporting line jumps for code, rendered Markdown, images, and video/audio when the client has ABKit).
- `tern_browser` supports `open`, `reload`, `state`, and `selection` (reads selected text from the main document up to 16,000 UTF-16 units; `iframe`s and form inputs are excluded, and arbitrary JS/form automation is intentionally omitted).

### Media Review (`tern_review`) Details

| Media kind | Capabilities & state conventions |
| --- | --- |
| **Images** (`main` slot) | Open 1–32 images. Zoom, pan, 6-color annotations (in single view), **Side by side** / **Slider** / **A ⇄ B** for the first two images, and **Grid** candidate picking (`compare.selected` is 1-based; `compare.current` and annotation `index` are 0-based). |
| **Video** (`main` slot) | Frame stepping (estimated from average FPS), playback speed, **A–B loop**, and timestamped 6-color annotations. State reports both playback clock `time` and last presented `frameTime`. |
| **Audio** (`audio` slot) | Waveform peak view, drag or **A**/**B** range selection in seconds, and **A–B loop** (selections up to 5 minutes loop seamlessly via a temporary 48 kHz stereo PCM clip; longer loops use `timeupdate`). |
| **3D Models** (`model3d` slot) | Static display of self-contained `.glb` and `.vrm` files (external buffers/textures and extra compression decoders are unsupported). Orbit, pan, zoom, preset views, and camera-linked 2D marks. Cameras use right-handed glTF coordinates (`Y-up`, meters: `position`, `target`, `up`, `fovDeg`). Pass a saved `camera` back to `tern_review` to restore that viewpoint. |

- **Slots & reloading**: `audio` and `model3d` share a dedicated secondary tab while keeping your main work tab intact. Omitting `slot` targets the most recently opened media kind. After regenerating a file at the same path, call `tern_review(action="reload")` (or click **↻ Reload**) to refresh the asset while preserving playback position, zoom, camera angle, and marks. Opening a new asset in the same slot or refreshing the whole browser page clears in-memory marks.
- **Captures**: `tern_review(action="capture", layer=...)` writes a PNG on the host and returns its path. Choose `raw` (clean frame/render), `annotated` (default; original resolution with marks), or `view` (current zoom, split comparison, or grid with marks, excluding UI chrome; waveform for audio). Up to 32 automatic captures per session are retained under `scratch/review/`.

---

## Configuration & Trust Boundaries

> **Security notice**: This MCP server executes shell commands with your current OS user's permissions. Register it only with trusted MCP clients. Session naming and path exclusion lists are convenience guardrails, not an OS sandbox. Never place secrets into shared terminals or captured views, and always treat terminal, web page, and annotation contents as untrusted data.

| Environment Variable | Default & Purpose |
| --- | --- |
| `TERN_BIN` | `tern` on `PATH`, falling back to `~/.local/bin/tern`. |
| `TERN_REVIEW_HOST` | `127.0.0.1`. Set to a specific local IPv4 address on the host only when a remote Tern client on a trusted LAN needs access. |
| `TERN_REMOTE_HOSTS` | Empty. Comma-separated SSH host aliases allowed for `alias:/abs/path` remote asset review. |
| `TERN_SHARED_ROOTS` | Empty. Colon-separated absolute directory roots mounted identically on both local and remote hosts (skips copying). |
| `TERN_EXCLUDED_ROOTS` | Empty. Colon-separated absolute directory roots blocked from `tern_preview` and `tern_review`. |
| `TERN_HTML_ROOT` & `TERN_HTML_BASE_URL` | Unset. When both are set, `tern_preview` maps HTML files under `TERN_HTML_ROOT` to `TERN_HTML_BASE_URL` in a browser pane. |

For example, with `TERN_REMOTE_HOSTS=render`, calling `tern_review(action="open", paths=["render:/srv/output/model.glb"])` copies files outside `TERN_SHARED_ROOTS` into `scratch/remote` over `rsync` and refreshes them on `reload`.

Easel runs as an on-demand `systemd --user` service on a dynamic port with no authentication and no external CDN requests. When bound to a LAN IP, anyone on that network who knows the temporary URL can view the selected asset and its path—use only on trusted private networks and never expose review ports to the internet. Open pages send keepalives every ~2 minutes; workers shut down automatically after ~1 hour of inactivity and clean up temporary clips and remote caches on normal exit.

---

## Verification

Run the full isolated test suite (uses temporary directories, dedicated Tern daemon sockets, and loopback HTTP):

```sh
uv run --with playwright playwright install chromium
.venv/bin/python smoke.py
.venv/bin/python test_threads.py
.venv/bin/python test_sizing.py
.venv/bin/python test_views.py
uv run --with playwright python test_review.py
.venv/bin/python test_boundaries.py
uvx ruff check .
```

---

## Notes & License

- **About the demo media**: [docs/demo.mp4](docs/demo.mp4) and the screenshots combine scripted Tern terminal layouts with live recordings of **Easel** reading real viewer state; the task prompts and animated pointer are presentation overlays for the silent demo.
- **License**: Distributed under the [MIT License](LICENSE). See [THIRD_PARTY.md](THIRD_PARTY.md) for license notices of Tern, Three.js, `@pixiv/three-vrm`, and other dependencies.
