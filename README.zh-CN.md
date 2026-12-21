# tern-atelier-mcp

**在 [Tern](https://github.com/stencil-hq/tern) 中与编程智能体共享终端工作区，并通过 `Easel` 共同审阅图片、音视频与 3D 模型**

[English](README.md) · [日本語](README.ja.md) · **简体中文** · [观看无声演示](docs/demo.mp4) · [MIT 许可证](LICENSE)

![左侧保留智能体终端，下方显示 CPU 和 GPU 监控。展开右侧的 Easel，用黄色箭头和红框标出机器人。](docs/hero.gif)

给模型添加标注或旋转模型时，左侧的标注数量和相机坐标随之更新。点击 **Mark 1** 回到标注时的视角。此动画将 Easel 录像与实际的 Tern 窗格画面合成，窗格中显示的是录制时的查看器状态和实测系统数据。 [查看标注截图](docs/model.png)

在与编程智能体协作处理图像生成、视频剪辑、3D 模型、音频片段或后台服务时，反复手动截图并用文字描述“右上角那个位置”非常低效。**tern-atelier-mcp** 是一个面向 Linux 主机的非官方 stdio MCP 服务器：它不会接管你日常的高速 shell，而是在**需要与智能体看着同一块画面讨论时**，在原版 [Tern](https://github.com/stencil-hq/tern) 中打开共享工作区与审阅台（无需修改或 Fork Tern 本体）。

## 核心亮点

- **按线程隔离的持久 Shell 与布局控制** — 每个会话复用同一个专用 Bash 进程（保留 `cd`、虚拟环境与环境变量），支持窗格比例调整、单客户端未聚焦时的终端尺寸自动补偿，以及 `monitor` / `web-debug` / `preview` 工作区预设。
- **Easel：6 色画笔视觉批注** — 直接在图片、视频帧与 3D 画面上用红、黄、绿、天蓝、白、黑 6 色绘制**方框、箭头或自由笔迹**。无需手动截图上传，智能体即可直接读取归一化笔迹坐标、颜色信息与合成后的 PNG。
- **绑定相机视角的 3D 模型审阅（GLB / VRM 1.0）** — 在 3D 模型上绘制批注时会自动记录当前相机参数。旋转到其他角度时笔迹自动隐藏；点击 **批注 1**（`Mark 1`）即可一键回到绘制时的视角，智能体也能在不打断你当前视角的前提下读取或恢复相机姿态。
- **图片对比、视频逐帧与音频 A–B 循环** — 支持 1–32 张图片的候选网格挑选与前两张的并排／滑动分界线对比、视频逐帧步进与当前画面抓取，以及音频波形拖拽选区与秒级 A–B 循环试听。
- **纯本地分发与三语界面** — 零外部 CDN 依赖，默认仅绑定 `127.0.0.1`。Easel 界面自动跟随浏览器语言，并可随时通过顶部 **EN / 日本語 / 中文** 切换语言且保留已画批注。

---

## Easel 共同审阅流程

### 1. 自由旋转 3D 模型，一键回到批注视角

用箭头标出细节后旋转模型查看背面，当前视角之外的笔迹会自动隐藏。点击 **批注 1**（`Mark 1`）即可立即恢复绘制时的相机位置，左侧终端中的智能体也能实时读取 `camera` 坐标与批注数量。

![旋转 3D 模型后隐藏异视角笔迹，点击 Mark 1 即可恢复相机位置](docs/terminal.png)

### 2. 并排或滑动对比渲染图，挑选候选方案

一次可打开 1 至 32 张图片。支持前两张 **并排**（`Side by side`）、拖动 **滑动对比**（`Slider`）分界线或 **A ⇄ B** 切换，也可在 **网格**（`Grid`）中勾选入围图片并把编号直接同步给智能体。

![在 Easel 中并排对比两个角度的渲染图](docs/compare.png)

| 从六色画笔中选用三色，分别标出脸部、天线和胸口。 | 拖动分界线，对比正面和背面。 |
| --- | --- |
| ![从六色画笔中选用三色，分别标出脸部、天线和胸口。](docs/annotate.png) | ![拖动分界线，对比正面和背面。](docs/slider.png) |

### 3. 在音频波形上框选片段并 A–B 循环

在波形上拖动或使用 **A**、**B** 按钮标记区间（如 `3.000 – 6.000 s`），开启 **A–B 循环** 反复试听，同时将精确起止秒数共享给智能体。

![在音频波形上选择 3 秒片段进行 A–B 循环试听](docs/audio.png)

---

## 快速上手

### 环境要求

- **基础终端与布局**：Linux 主机、Python 3.11+、`uv`、Bash，以及以同一系统用户运行的 [Tern](https://github.com/stencil-hq/tern) `1.0.0`（协议 87）或 `1.0.1`（协议 89）。布局调整和终端尺寸校正支持这两个协议版本。请在升级 Tern 前运行测试套件，避免自动升级。
- **浏览器与 Easel 审阅**：已连接的 Tern 桌面客户端（已在 Linux 主机 + Windows 远程客户端组合下验证）、`systemd --user`，音视频功能需安装 `ffmpeg` 与 `ffprobe`。
- **3D 查看器（可选）**：Node.js 与 `npm`（用于本地打包 `three` 与 `@pixiv/three-vrm`），客户端需支持 WebGL 2。
- **远程素材同步（可选）**：免交互 OpenSSH、`realpath` 与 `rsync`。

### 安装构建

在仓库根目录执行：

```sh
tern --version
uv sync --frozen

# 如需启用 3D 审阅或运行完整测试，请构建本地 3D 资源并生成示例模型
npm ci
npm run build
node demo.mjs
```

在 MCP 客户端中注册 stdio 服务器（将下方两处 `/opt/tern-atelier-mcp` 替换为实际绝对路径，修改后重新连接客户端；若 `tern` 不在 `PATH` 中，可在 `env` 中指定 `TERN_BIN`）：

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

### 首次调用示例

在 T3 Code 中会自动根据 `T3CODE_THREAD_ID` 分配独立的 `T3-<哈希>` 会话，通常可省略 `session`；其他客户端请为每项任务指定唯一的 `T3-…` 会话名：

```text
tern_exec(session="T3-demo", cwd="/opt/tern-atelier-mcp", command="pwd")
tern_show(session="T3-demo")
tern_review(session="T3-demo", action="open", paths=["/opt/tern-atelier-mcp/scratch/rover.glb"])
tern_review(session="T3-demo", action="capture", layer="annotated")
```

打开示例机器人后，选择 **↗ 箭头** 标注细节，切回 **操作** 旋转视角，再点击 **批注 1** 即可体验视角恢复。

---

## MCP 工具一览（共 17 个工具）

| 类别 | 工具名称 | 用途 |
| --- | --- | --- |
| **工作区状态** | `tern_current`, `tern_list`, `tern_inspect` | 查看当前线程绑定的会话、列出本地会话与窗格 ID，或获取标签页分割树、终端尺寸、已打开文件与网页 URL（不读取终端正文）。 |
| **Shell 与进程** | `tern_exec`, `tern_process`, `tern_capture`, `tern_input`, `tern_keys` | 在复用 Bash 中执行命令、查看前台 PID／任务状态、增量读取输出，或发送标准输入文本与控制键（如 `ctrl+c`）。 |
| **分屏与预设** | `tern_show`, `tern_split`, `tern_close_split`, `tern_layout`, `tern_workspace` | 按用户要求聚焦窗格、管理命名分屏并关闭已退出的分屏、调整分割比例，或应用工作区预设（`monitor` / `web-debug` / `preview`）。 |
| **文件与网页** | `tern_preview`, `tern_browser` | 使用 Tern 原生预览打开文件（可跳至指定行）、打开／刷新网页并读取正文选区。 |
| **多媒体共同审阅** | `tern_review` | 在 **Easel** 中打开图片、视频、音频或 GLB/VRM 模型，读取播放位置、批注与相机参数，截取 PNG，以及热重载重新生成的素材。 |
| **会话清理** | `tern_cleanup` | 列出默认超过 24 小时未更新的后台闲置 `T3-*` 会话，并在用户明确确认后安全关闭指定会话。 |

### 终端与分屏说明

- `tern_exec` 在每个会话内复用同一个专用 Bash 进程，`cwd` 必须为绝对路径。命令运行期间会拒绝并发执行；确需并行时请显式传入 `separate=true` 新建独立标签页。
- 耗时命令可用 `wait_seconds=0` 启动，再用 `tern_capture` 读取进展（运行中 `exit_code` 为 `null`）。由于输出取自终端回滚历史，清屏或回滚上限可能截断内容；超时后请先用 `tern_process` 检查进程状态，勿盲目重跑。
- `tern_workspace(preset="monitor")` 会在装有 `nvidia-smi`、`nvtop`、`btop` 的环境中自动编排 4 窗格系统与 GPU 监控视图。
- 当仅连接单个 Tern 窗口且处于未聚焦状态时，分屏或比例变更后会自动估算并补偿终端行列数；多窗口连接时交由 Tern 原生逻辑处理。

![Tern Atelier — monitor](docs/monitor.png)

左上方是智能体的工作终端，右侧是 GPU 概览和负载图，下方是横跨整行的系统监控。所有读数均为模拟数据。

### 原生预览与浏览器窗格

- `tern_preview` 复用 Tern 原生 `tern open --preview` 窗格（支持代码行号跳转、Markdown 渲染、图片，以及客户端具备 ABKit 时的音视频播放）。
- `tern_browser` 支持 `open`、`reload`、`state` 与 `selection`（读取页面正文最多 16,000 个 UTF-16 单元的选中文本，不含 `iframe` 与输入框，不提供表单自动化或任意 JS 执行）。

### 多媒体审阅（`tern_review`）规格

| 类型 | 支持操作与状态约定 |
| --- | --- |
| **图片**（`main` 槽位） | 1–32 张。缩放、平移、单图模式 6 色批注、前两张 **并排**／**滑动对比**／**A ⇄ B** 切换、**网格** 候选挑选（`compare.selected` 从 1 开始；`compare.current` 与批注 `index` 从 0 开始）。 |
| **视频**（`main` 槽位） | 基于平均帧率的逐帧步进、倍速切换、**A–B 循环** 与绑定时间点的 6 色批注。`state` 同时返回播放时钟 `time` 与最近呈现帧时间 `frameTime`。 |
| **音频**（`audio` 槽位） | 峰值波形展示、波形拖拽或 **A**／**B** 按钮秒级选区、**A–B 循环**（5 分钟以内的局部循环通过临时 48 kHz 立体声 PCM 无缝重放，超长选区使用 `timeupdate` 近似）。 |
| **3D 模型**（`model3d` 槽位） | 资源内嵌的 `.glb` 与 `.vrm` 静态展示（不支持外部引用或需额外解码器的压缩格式）。支持旋转、平移、缩放、预设视角与绑定相机的二维批注。`camera` 采用 glTF 右手坐标系（`Y` 轴向上，单位米：`position`, `target`, `up`, `fovDeg`），传回保存的 `camera` 即可恢复视角。 |

- **槽位与热重载**：`audio` 与 `model3d` 共用独立的次级标签页，不打扰主工作标签页；省略 `slot` 时默认操作最近打开的类型。同路径素材重新生成后，调用 `tern_review(action="reload")`（或点击 **↻ 重新加载**）可在保留播放位置、缩放、相机视角与批注的同时刷新内容。打开新素材或刷新整个浏览器页面会清空内存中的批注。
- **截图模式**：`tern_review(action="capture", layer=...)` 在主机端保存 PNG 并返回绝对路径。支持 `raw`（无批注原画面）、`annotated`（默认，原分辨率合成批注）与 `view`（含对比分屏或缩放的当前视图，不含界面按钮；音频返回波形图）。每个会话默认保留最近 32 张自动截图于 `scratch/review/`。

---

## 环境变量与信任边界

> **安全提示**：本服务器以当前系统用户权限执行任意 shell 命令，请仅将其注册到可信的 MCP 客户端。会话命名与排除目录仅用于防误触，并非操作系统沙箱。请勿在共享终端或截图中暴露密钥与凭据，并始终将终端、网页与批注内容视为普通数据。

| 环境变量 | 默认值与用途 |
| --- | --- |
| `TERN_BIN` | 优先查找 `PATH` 中的 `tern`，其次使用 `~/.local/bin/tern`。 |
| `TERN_REVIEW_HOST` | `127.0.0.1`。仅当需要让可信局域网内的远程 Tern 客户端访问时，才设置为主机上的具体 IPv4 地址。 |
| `TERN_REMOTE_HOSTS` | 空。以英文逗号分隔允许通过 `alias:/abs/path` 审阅远程素材的 SSH 别名。 |
| `TERN_SHARED_ROOTS` | 空。以英文冒号分隔本机与远程主机挂载同一文件且绝对路径一致的共享目录（跳过复制）。 |
| `TERN_EXCLUDED_ROOTS` | 空。以英文冒号分隔禁止 `tern_preview` 与 `tern_review` 访问的绝对路径根目录。 |
| `TERN_HTML_ROOT` 与 `TERN_HTML_BASE_URL` | 未设置。同时设置后，`tern_preview` 会将该目录下的 HTML 映射为对应的 HTTP(S) URL 并在浏览器窗格打开。 |

例如设置 `TERN_REMOTE_HOSTS=render` 后，审阅 `render:/srv/output/model.glb` 时会将非共享目录下的文件通过 `rsync` 同步至 `scratch/remote`，并在 `reload` 时更新。

Easel 通过 `systemd --user` 临时服务在动态端口运行，无外部 CDN 请求且无身份认证。绑定局域网地址时，知晓临时 URL 的局域网设备均可访问所选素材及路径——请仅在可信私有网络中使用，切勿暴露至公网。打开的页面约每 2 分钟发送一次保活请求；无访问约 1 小时后服务自动退出并清理临时缓存。

---

## 测试验证

安装完成后，可在隔离的临时目录、独立 Tern 套接字与本地回环地址上运行全部检查（浏览器测试需要 Chromium）：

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

## 说明与许可证

- **关于演示素材**：[docs/demo.mp4](docs/demo.mp4) 与截图结合了 Tern 场景脚本生成的窗格布局与 **Easel** 实际运行录像（日志读取自真实查看器状态）；任务提示文字与光标动画为无声演示叠加层。
- **许可证**：基于 [MIT 许可证](LICENSE) 发布。Tern、Three.js、`@pixiv/three-vrm` 等第三方依赖的许可说明请参阅 [THIRD_PARTY.md](THIRD_PARTY.md)。
