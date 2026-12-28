# tern-atelier-mcp

**Shared terminal workspace and visual media review (`Easel`) for coding agents in [Tern](https://github.com/stencil-hq/tern).**

**English** · [日本語](README.ja.md) · [简体中文](README.zh-CN.md) · [Watch the silent demo](docs/demo.mp4) · [MIT License](LICENSE)

![Easel expands beside the agent console and CPU and GPU monitors. A yellow arrow and a red box mark the robot.](docs/hero.gif)

Watch the camera coordinates and mark count update on the left as you annotate and orbit the model. Click **Mark 1** to return to the marked view. This composite pairs Easel footage with real Tern panes showing recorded viewer state and sampled system metrics. [View the marked frame](docs/model.png)

When working with a coding agent on visuals, 3D assets, audio, or live services, taking screenshots and describing coordinates in text gets tedious fast. **tern-atelier-mcp** is an unofficial Linux stdio MCP server that lets you keep your fast everyday shell untouched while opening a shared [Tern](https://github.com/stencil-hq/tern) workspace whenever you and your agent need to look at the same thing together—no Tern fork required.

## Highlights

- **Persistent per-thread shell & layout control** — Reuses a dedicated Bash process per session (preserving `cd`, virtual environments, and variables), arranges tiled layouts (`monitor`, `web-debug`, `preview`), and automatically adjusts PTY cell sizes for single-client windows.
- **Easel: 6-color visual annotations** — Draw boxes, arrows, or freehand marks in red, yellow, green, cyan, white, or black directly over images, video frames, and 3D views. The agent reads both normalized stroke metadata and the composited PNG without manual screenshots.
- **3D inspection & surface picking (GLB & VRM 1.0)** — Point an arrow at any part so the agent can read the exact hit mesh, material, 3D coordinates, UV, and surface normal. Check framing distortion and shading with 24–85 mm lenses, rotatable lighting, shadows, wireframe, clip playback, and VRM expressions—clicking **Mark 1** brings every viewer back to the marked camera and pose.
- **Synchronized image, video & audio comparison** — Pick candidates from a 32-image grid, compare two renders or two synchronized video clips via **Side by side**, **Slider**, or pixel **Difference**, and audition up to eight audio takes over a shared A–B loop with per-take colored timestamp pins.
- **Live multi-viewer sync & session recovery** — Viewers opening the same review URL share marks, cameras, lighting, comparisons, and takes in real time; reconnecting to the pane while its worker is running restores the last synced state (a new `open` starts a fresh review, even for the same file).
- **Local-first & trilingual UI** — Bundled locally with zero external CDNs and bound to `127.0.0.1` by default. Easel follows your browser language and lets you switch between **EN / 日本語 / 中文** anytime without losing marks.

---

## Visual Workflow in Easel

### 1. Orbit 3D models and snap back to marked angles

Draw an arrow on a detail, rotate the model to inspect another side, and click **Mark 1** to return to the exact camera pose where the mark was drawn. The agent inspects live camera coordinates and mark counts directly from viewer state.

![Orbiting the 3D model hides view-specific marks until Mark 1 is clicked to restore the camera](docs/terminal.png)

An arrow on the antenna identifies the Beacon mesh. With the sample `scratch/motion.glb`, pause the Pulse clip, switch to 50 mm and drag an arrow to the tip. **Mark 1** restores both the pose and the camera.

![An arrow on the antenna identifies the Beacon mesh](docs/inspect-3d.png)

### 2. Compare renders and pick candidates

Open 1 to 32 images at once. Compare the first two **Side by side**, drag the **Slider** divider, highlight changes with **Difference**, flip **A ⇄ B**, or switch to **Grid** to check candidate shots and hand your selections back to the agent.

![Two rendered camera angles compared side by side in Easel](docs/compare.png)

| Three of six colors highlight the face, antenna, and chest. | Drag the divider to compare front and rear views. |
| --- | --- |
| ![Three of six colors highlight the face, antenna, and chest.](docs/annotate.png) | ![Drag the divider to compare front and rear views.](docs/slider.png) |

### 3. Compare two videos on a shared clock

Pass two video paths in one `tern_review(action="open", paths=[...])` call. Use **A ⇄ B**, **Side by side**, **Slider** or **Difference**. The same modes work with images. Capture the displayed comparison with `layer="view"`.

| Both videos at 1.500 s | Pixel differences around the antenna |
| --- | --- |
| ![Both videos at 1.500 s](docs/video-pair.png) | ![Pixel differences around the antenna](docs/difference.png) |

### 4. Loop exact audio passages on the waveform

Drag a range, enable **A–B loop** and switch between up to eight takes. **Pick** flags a favorite independently of the active take. Choose a color and **Pin**, then click the waveform, or use **＋ Pin now** during playback. Click a timestamp to jump back.

![Take 2 picked, Take 3 paused with three colored pins](docs/audio.png)

---

## Quick Start

### Requirements

- **Core terminal & layout**: Linux host, Python 3.11+, `uv`, Bash, and [Tern](https://github.com/stencil-hq/tern) running under the same OS user. Tested versions (daemon protocol in parentheses) are `1.0.0` (87), `1.0.1` (89), `1.0.4` (98), `1.0.5` (102), and `1.0.6` (103). Layout changes and PTY sizing require one of these protocol levels. Run the tests before upgrading Tern.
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

Register the stdio server in your MCP client. Replace `/opt/tern-atelier-mcp` with your checkout path here and in the examples below. If the client cannot find `tern` on `PATH`, set `TERN_BIN` in `env`. Reconnect the client after saving.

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

For a remote desktop on a trusted LAN, set `TERN_REVIEW_HOST` in `env` to the Linux host’s LAN IPv4 address before starting the server. The default `127.0.0.1` works on the host only.

### First session

These are MCP tool calls. In T3 Code, omit `session` as shown. The server uses `T3CODE_THREAD_ID` to bind the session to your thread. In clients without that variable, choose a unique name per task and pass it to **every call**, for example `session="T3-demo"`.

```text
tern_exec(cwd="/opt/tern-atelier-mcp", command="pwd")
tern_show()
tern_review(action="open", paths=["/opt/tern-atelier-mcp/scratch/motion.glb"])
```

Select **Front** and draw your first **↗ Arrow** with its tip on the orange antenna ball. Switch to **Navigate**, orbit the robot, then click **Mark 1**. Ask the agent to read the mark and capture the restored view.

```text
tern_review(action="state", slot="model3d")
tern_review(action="capture", slot="model3d", layer="annotated")
```

A hit on the ball returns `Beacon` in `annotations[0].hit.mesh`. A miss returns `hit: null`. The `png` field gives the capture path on the Linux host.

---

## MCP Tools Overview (17 Tools)

| Category | Tools | Purpose |
| --- | --- | --- |
| **Workspace status** | `tern_current`, `tern_list`, `tern_inspect` | Check the thread's assigned session, list local sessions/panes, or inspect the daemon protocol, tab trees, pane sizes, open files, and browser URLs without reading terminal scrollback. |
| **Shell & processes** | `tern_exec`, `tern_process`, `tern_capture`, `tern_input`, `tern_keys` | Execute commands in a persistent Bash shell, inspect foreground PIDs/jobs, read the latest command output or pane tail, or send stdin text and control keys (such as `ctrl+c`). |
| **Tiling & presets** | `tern_show`, `tern_split`, `tern_close_split`, `tern_layout`, `tern_workspace` | Focus panes on user request, manage named side splits, adjust split percentages, or apply workspace presets (`monitor`, `web-debug`, `preview`). |
| **Files & web** | `tern_preview`, `tern_browser` | Open host files at a target line in Tern's native preview, open/reload web pages and read selected page text. |
| **Media review** | `tern_review` | Open images, video, audio, or GLB/VRM models in **Easel**, read viewer state/annotations/cameras, capture PNGs, and hot-reload regenerated assets. |
| **Maintenance** | `tern_cleanup` | List idle background `T3-*` worker sessions (24h+ inactive by default) and retire a specific session only after explicit user confirmation. |

### Terminal & Layout Behavior

- `tern_exec` reuses a single dedicated Bash process per session. `cwd` must be an absolute path. Concurrent calls while a command is still running are rejected unless `separate=true` is set to open an isolated tab.
- Start long commands with `wait_seconds=0` and poll or read output via `tern_capture` (`exit_code` is `null` while running). Because output comes from terminal scrollback, screen clears or scrollback limits can truncate history—check `tern_process` before assuming a timed-out command has exited.
- `tern_show` reports Tern’s selected tab (`shown`) and pane (`focused`). Easel reports both on `open` too. If a Windows browser pane switches the tab back, click its address bar once, then select the destination tab. You can inspect the existing review with `state` without opening it again.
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
| **Images** (`main` slot) | Open 1–32 images. Zoom, pan, 6-color annotations (in single view), **Side by side** / **Slider** / **Difference** / **A ⇄ B** for the first two images, and **Grid** candidate picking (`compare.selected` is 1-based; `compare.current` and annotation `index` are 0-based). |
| **Video** (`main` slot) | Open 1–2 videos with playback speed, **A–B loop**, average-FPS frame stepping, and timestamped 6-color annotations. Two-video mode syncs up to the shorter duration with selectable audio (**Audio A** / **Audio B**) and **Side by side**, **Slider**, **Difference**, or **A ⇄ B** views. State reports `time`, `frameTime`, and per-video `compare.frames` in input order (variable frame rates and decoder latency can introduce minor offsets). |
| **Audio** (`audio` slot) | Open 1–8 takes with peak waveform display, drag or **A**/**B** range selection in seconds, and **A–B loop** (ranges up to 5 minutes loop seamlessly via a temporary 48 kHz stereo PCM clip; longer ranges use `timeupdate`, and switching to a shorter replacement clips the range to fit). `activeTake`, `selectedTakes`, and `markers[].take` are 1-based; colored pins record timestamps per take, and **Undo** / **Clear** affect only the active take. |
| **3D Models** (`model3d` slot) | Open one self-contained `.glb` or `.vrm` (VRM 1.0); external textures/buffers and extra compression decoders are unsupported. Inspect with rotatable lighting, shadows, wireframe, and 24/35/50/85 mm lenses (24 mm vertical gate, preserving target framing). Animation playback and VRM preset expressions appear automatically when present on the model. |

- **Slots & reloading**: `audio` and `model3d` share a dedicated secondary tab while keeping your main work tab intact. Omitting `slot` targets the most recently opened media kind. After regenerating a file at the same path, call `tern_review(action="reload")` (or click **↻ Reload**) to refresh the asset while preserving playback position, zoom, camera angle, and marks.
- **Rejoin a review** — Return to the same Tern pane or refresh its page. Viewers of that URL share marks, pen color, camera, lighting, comparisons, takes and timeline. Language and drawing tool stay local. Playback runs on the controlling device. Other viewers follow periodic samples silently and reopen paused.
- **Temporary state** — `tern_review(action="state")` reads the last synchronized snapshot even with all windows closed, while the pane and its worker still exist. Captures, camera commands and reloads need a connected viewer. A new `open` in the slot starts over, even for the same files. Worker shutdown also clears the snapshot. Wait for sync before disconnecting. Unsynced edits can be lost.
- **Captures**: `tern_review(action="capture", layer=...)` writes a PNG on the host and returns its path. Choose `raw` (clean frame/render), `annotated` (default; original resolution with marks), or `view` (current zoom, split comparison, or grid with marks, excluding UI chrome; waveform for audio). Up to 32 automatic captures per session are retained under `scratch/review/`.

#### Reading Review State (`schemaVersion: 2`)

- **Source fingerprints**: `files` lists opened assets in input order with their path, byte size, and `mtimeNs` timestamp string. Compare an annotation or pin's `source` against `files` after regeneration (size and timestamp stamps indicate likely updates rather than cryptographic identity).
- **Concurrent edits & snapshot bounds**: Every mark and pin carries an opaque `id` so concurrent additions merge cleanly, while overlapping control changes follow last-write-wins. Each worker holds a single volatile snapshot in RAM (capped at 2 MiB and at most 2,048 marks or pins).
- **3D surface hits & shared cameras**: `annotations[].hit` raycasts from the arrow tip, box center, or midpoint of a freehand stroke (`null` on background misses) and returns `mesh`, `material`, `nodePath`, `objectId` (UUID), `faceIndex`, `uv` (when present), `worldPosition`, `localPosition`, and the posed world-space triangle `normal`. Because picking tests triangle geometry, rays can hit transparent texels, and object UUIDs or face indices may change across reloads. Coordinates use right-handed glTF meters (`Y-up`) with vertical `camera.fovDeg`, alongside `lighting`, `animation`, and `expression`. Reading `state` or taking a `capture` never moves the view; passing `camera` to `action="state"` moves the shared 3D camera for all viewers, while clicking a numbered mark in Easel restores both camera and model pose.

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

Easel runs as an on-demand `systemd --user` service on a dynamic port with no authentication and no external CDN requests. When bound to a LAN IP, anyone on that network who knows the temporary URL can view the asset and its path and change the shared review. Use only trusted private networks and never expose review ports to the internet. Open pages poll for changes. Workers shut down after about an hour without requests and clean up temporary clips and remote caches on normal exit.

---

## Verification

For v0.8.0 we checked annotation sync between a Windows Tern client and a separate Chromium viewer on Linux. The isolated tests below cover closing all viewers, reading the last snapshot and reconnecting. They use temporary directories, dedicated Tern daemon sockets and loopback HTTP.

```sh
uv run --with playwright playwright install chromium
.venv/bin/python smoke.py
.venv/bin/python test_threads.py
.venv/bin/python test_sizing.py
.venv/bin/python test_views.py
uv run --with playwright python test_review.py
uv run --with playwright --with av python test_comparison.py
uv run --with playwright --with av python test_sync.py
.venv/bin/python test_boundaries.py
uvx ruff check .
```

---

## Notes & License

- **About the demo media**: [docs/demo.mp4](docs/demo.mp4) and the screenshots combine scripted Tern terminal layouts with live recordings of **Easel** reading real viewer state; the task prompts and animated pointer are presentation overlays for the silent demo.
- **License**: Distributed under the [MIT License](LICENSE). See [THIRD_PARTY.md](THIRD_PARTY.md) for license notices of Tern, Three.js, `@pixiv/three-vrm`, and other dependencies.
