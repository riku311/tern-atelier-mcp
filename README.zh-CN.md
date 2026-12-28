# tern-atelier-mcp

**在 [Tern](https://github.com/stencil-hq/tern) 中与编程智能体共享终端工作区，并通过 `Easel` 共同审阅图片、音视频与 3D 模型**

[English](README.md) · [日本語](README.ja.md) · **简体中文** · [观看无声演示](docs/demo.mp4) · [MIT 许可证](LICENSE)

![左侧保留智能体终端，下方显示 CPU 和 GPU 监控。展开右侧的 Easel，用黄色箭头和红框标出机器人。](docs/hero.gif)

给模型添加标注或旋转模型时，左侧的标注数量和相机坐标随之更新。点击 **Mark 1**（中文界面为 **批注 1**）即可回到标注时的视角。此动画将 Easel 录像与实际的 Tern 窗格画面合成，窗格中显示的是录制时的查看器状态和实测系统数据。 [查看标注截图](docs/model.png)

在与编程智能体协作处理图像生成、视频剪辑、3D 模型、音频片段或后台服务时，反复手动截图并用文字描述“右上角那个位置”非常低效。**tern-atelier-mcp** 是一个面向 Linux 主机的非官方 stdio MCP 服务器：它不会接管你日常的高速 shell，而是在**需要与智能体看着同一块画面讨论时**，在原版 [Tern](https://github.com/stencil-hq/tern) 中打开共享工作区与审阅台（无需修改或 Fork Tern 本体）。

## 核心亮点

- **按线程隔离的持久 Shell 与布局控制** — 每个会话复用同一个专用 Bash 进程（保留 `cd`、虚拟环境与环境变量），支持窗格比例调整、单客户端未聚焦时的终端尺寸自动补偿，以及 `monitor` / `web-debug` / `preview` 工作区预设。
- **Easel：6 色画笔视觉批注** — 直接在图片、视频帧与 3D 画面上用红、黄、绿、天蓝、白、黑 6 色绘制**方框、箭头或自由笔迹**。无需手动截图上传，智能体即可直接读取归一化笔迹坐标、颜色信息与合成后的 PNG。
- **3D 模型深度检视与部件拾取（GLB / VRM 1.0）** — 用箭头或方框指向模型部件，智能体即可直接读取命中的网格名、材质、三维坐标、UV 与表面法线。支持 24–85 mm 等效焦距切换、灯光角度、阴影、线框、动画播放与 VRM 预设表情检查；点击 **批注 1**（`Mark 1`），所有画面都会回到绘制时的视角与姿态。
- **图片、同步视频与多条音频对比** — 支持从最多 32 张图片中网格挑选候选图，用 **并排**、**滑动对比** 或像素 **差异** 视图比较两张图片或两段同步视频；音频支持最多 8 条录音在保持 A–B 循环区间的同时切换试听，并用彩色时间标记指出细节。
- **多端实时同步与状态恢复** — 打开同一审阅 URL 的视图会实时共享批注、相机、灯光、对比模式与录音选择；只要临时服务仍在运行，回到同一窗格即可恢复上次同步的状态（再次调用 `open` 会开启全新的审阅，即使文件相同）。
- **纯本地分发与三语界面** — 零外部 CDN 依赖，默认仅绑定 `127.0.0.1`。Easel 界面自动跟随浏览器语言，并可随时通过顶部 **EN / 日本語 / 中文** 切换语言且保留已画批注。

---

## Easel 共同审阅流程

### 1. 自由旋转 3D 模型，一键回到批注视角

用箭头标出细节后旋转模型查看背面，当前视角之外的笔迹会自动隐藏。点击 **批注 1**（`Mark 1`）即可立即恢复绘制时的相机位置，左侧终端中的智能体也能实时读取 `camera` 坐标与批注数量。

![旋转 3D 模型后隐藏异视角笔迹，点击 Mark 1 即可恢复相机位置](docs/terminal.png)

用箭头指向天线即可看到命中的网格名 Beacon。打开示例 `scratch/motion.glb`，暂停 Pulse 动画并切换到 50 mm。点击**批注 1** 即可恢复姿态和视角。

![用箭头指向天线即可看到命中的网格名 Beacon](docs/inspect-3d.png)

### 2. 并排或滑动对比渲染图，挑选候选方案

一次可打开 1 至 32 张图片。支持前两张 **并排**（`Side by side`）、拖动 **滑动对比**（`Slider`）分界线、高亮改动的 **差异**（`Difference`）视图或 **A ⇄ B** 切换，也可在 **网格**（`Grid`）中勾选入围图片并把编号直接同步给智能体。

![在 Easel 中并排对比两个角度的渲染图](docs/compare.png)

| 从六色画笔中选用三色，分别标出脸部、天线和胸口。 | 拖动分界线，对比正面和背面。 |
| --- | --- |
| ![从六色画笔中选用三色，分别标出脸部、天线和胸口。](docs/annotate.png) | ![拖动分界线，对比正面和背面。](docs/slider.png) |

### 3. 在同一时间轴上对比两段视频

一次调用 `tern_review(action="open", paths=[...])` 传入两段视频。与图片一样，可选择 **A ⇄ B**、**并排**、**滑动对比** 或 **差异**。使用 `layer="view"` 截取当前对比画面。

| 两段视频均停在 1.500 秒 | 天线的变化在差异图中清晰可见 |
| --- | --- |
| ![两段视频均停在 1.500 秒](docs/video-pair.png) | ![天线的变化在差异图中清晰可见](docs/difference.png) |

### 4. 在音频波形上框选片段并 A–B 循环

在波形上拖动选择片段，开启 **A–B 循环**，即可切换试听最多 8 条录音。点击 **候选** 可独立选出喜欢的录音。选择颜色和 **标记** 后点击波形，或在播放时点击 **＋ 标记当前时间**。点击时间按钮即可跳回标记处。

![选中第 2 条录音作为候选，并在第 3 条上添加三色标记](docs/audio.png)

---

## 快速上手

### 环境要求

- **基础终端与布局**：Linux 主机、Python 3.11+、`uv`、Bash，以及以同一系统用户运行的 [Tern](https://github.com/stencil-hq/tern)。已测试的版本为 `1.0.0`（87）、`1.0.1`（89）、`1.0.4`（98）、`1.0.5`（102）和 `1.0.6`（103）。布局调整和终端尺寸校正需要使用括号中列出的守护进程协议版本之一。请在升级 Tern 前运行测试套件，避免自动升级。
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

在 MCP 客户端中注册 stdio 服务器。将配置和调用示例中的 `/opt/tern-atelier-mcp` 替换为实际项目的绝对路径。若 `tern` 不在 `PATH` 中，可在 `env` 中指定 `TERN_BIN`。保存后重新连接客户端。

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

如需从可信局域网内的另一台设备访问，请在启动前将 `env` 中的 `TERN_REVIEW_HOST` 设为 Linux 主机的局域网 IPv4 地址。默认地址 `127.0.0.1` 仅允许本机访问。

### 首次调用示例

以下是 MCP 工具调用示例。在 T3 Code 中，服务器会根据 `T3CODE_THREAD_ID` 绑定当前讨论的专属会话，请像示例一样省略 `session`。如果客户端没有设置此环境变量，请为每项任务选用唯一的会话名，并在**每次调用**中传入相同的参数，例如 `session="T3-demo"`。

```text
tern_exec(cwd="/opt/tern-atelier-mcp", command="pwd")
tern_show()
tern_review(action="open", paths=["/opt/tern-atelier-mcp/scratch/motion.glb"])
```

选择 **正面**，用第一个 **↗ 箭头** 指向天线顶端的橙色球体。切换到 **操作** 并旋转模型，再点击 **批注 1** 恢复视角。此时可以让智能体读取批注并截图。

```text
tern_review(action="state", slot="model3d")
tern_review(action="capture", slot="model3d", layer="annotated")
```

命中球体时，`annotations[0].hit.mesh` 的值为 `Beacon`。指向背景时返回 `hit: null`。截图结果中的 `png` 是 Linux 主机上的文件路径。

---

## MCP 工具一览（共 17 个工具）

| 类别 | 工具名称 | 用途 |
| --- | --- | --- |
| **工作区状态** | `tern_current`, `tern_list`, `tern_inspect` | 查看当前线程绑定的会话、列出本地会话与窗格 ID，或获取守护进程协议版本、标签页分割树、终端尺寸、已打开文件与网页 URL（不读取终端正文）。 |
| **Shell 与进程** | `tern_exec`, `tern_process`, `tern_capture`, `tern_input`, `tern_keys` | 在复用 Bash 中执行命令、查看前台 PID／任务状态、读取最近一条命令的输出或窗格末尾的内容，或发送标准输入文本与控制键（如 `ctrl+c`）。 |
| **分屏与预设** | `tern_show`, `tern_split`, `tern_close_split`, `tern_layout`, `tern_workspace` | 按用户要求聚焦窗格、管理命名分屏并关闭已退出的分屏、调整分割比例，或应用工作区预设（`monitor` / `web-debug` / `preview`）。 |
| **文件与网页** | `tern_preview`, `tern_browser` | 使用 Tern 原生预览打开文件（可跳至指定行）、打开／刷新网页并读取正文选区。 |
| **多媒体共同审阅** | `tern_review` | 在 **Easel** 中打开图片、视频、音频或 GLB/VRM 模型，读取播放位置、批注与相机参数，截取 PNG，以及热重载重新生成的素材。 |
| **会话清理** | `tern_cleanup` | 列出默认超过 24 小时未更新的后台闲置 `T3-*` 会话，并在用户明确确认后安全关闭指定会话。 |

### 终端与分屏说明

- `tern_exec` 在每个会话内复用同一个专用 Bash 进程，`cwd` 必须为绝对路径。命令运行期间会拒绝并发执行；确需并行时请显式传入 `separate=true` 新建独立标签页。
- 耗时命令可用 `wait_seconds=0` 启动，再用 `tern_capture` 读取进展（运行中 `exit_code` 为 `null`）。由于输出取自终端回滚历史，清屏或回滚上限可能截断内容；超时后请先用 `tern_process` 检查进程状态，勿盲目重跑。
- `tern_show` 和 Easel 的 `open` 通过 `shown` 返回目标标签页是否已选中，通过 `focused` 返回目标窗格是否获得焦点。在 Windows 上，如果标签页自动切回，请先单击浏览器地址栏，再选择目标标签页。用 `state` 即可查看已有的审阅。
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
| **图片**（`main` 槽位） | 1–32 张。缩放、平移、单图模式 6 色批注、前两张 **并排**／**滑动对比**／**差异**／**A ⇄ B** 切换、**网格** 候选挑选（`compare.selected` 从 1 开始；`compare.current` 与批注 `index` 从 0 开始）。 |
| **视频**（`main` 槽位） | 支持 1–2 段视频，提供基于当前视频平均帧率的逐帧步进、倍速切换、**A–B 循环** 与绑定时间点的 6 色批注。双视频模式按较短视频时长同步，可切换音轨（**音频 A** / **音频 B**）及 **并排**／**滑动对比**／**差异**／**A ⇄ B** 视图。`state` 返回 `time`、`frameTime` 以及按输入顺序排列的 `compare.frames`（可变帧率与解码延迟可能带来细微偏差）。 |
| **音频**（`audio` 槽位） | 支持 1–8 条录音，提供峰值波形展示、波形拖拽或 **A**／**B** 按钮秒级选区与 **A–B 循环**（5 分钟以内的局部循环通过临时 48 kHz 立体声 PCM 无缝重放，超长选区使用 `timeupdate` 近似，切换到较短录音时自动裁剪越界区间）。`activeTake`、`selectedTakes` 与 `markers[].take` 均从 1 开始；彩色标记按录音保存秒数与颜色，**撤销** 与 **清空** 仅作用于当前录音。 |
| **3D 模型**（`model3d` 槽位） | 支持单个资源内嵌的 `.glb` 或 `.vrm`（VRM 1.0），不支持外部引用或需额外解码器的压缩格式。可切换灯光角度、阴影、线框与 24/35/50/85 mm 等效焦距（24 mm 垂直画幅基准，自动保持目标处的取景比例）；仅在模型包含动画或 VRM 预设表情时显示对应控件。 |

- **槽位与热重载**：`audio` 与 `model3d` 共用独立的次级标签页，不打扰主工作标签页；省略 `slot` 时默认操作最近打开的类型。同路径素材重新生成后，调用 `tern_review(action="reload")`（或点击 **↻ 重新加载**）可在保留播放位置、缩放、相机视角与批注的同时刷新内容。
- **重新加入审阅** — 重新连接同一个 Tern 窗格或刷新页面即可恢复。打开同一 URL 的设备共享批注、笔色、相机、灯光、对比模式、录音选择和播放位置。语言与绘图工具各自独立。操作端负责播放，其他设备静音跟随定期同步的位置，重新连接时保持暂停。
- **临时状态** — 即使所有窗口都已关闭，只要窗格和服务仍在，`tern_review(action="state")` 就能读取上次同步的状态。截图、调整相机和重新加载需要已连接的查看器。在同一槽位再次调用 `open` 会开始新的审阅，即使文件相同。服务退出后状态也会清空。断开连接前尚未同步的操作可能丢失。
- **截图模式**：`tern_review(action="capture", layer=...)` 在主机端保存 PNG 并返回绝对路径。支持 `raw`（无批注原画面）、`annotated`（默认，原分辨率合成批注）与 `view`（含对比分屏或缩放的当前视图，不含界面按钮；音频返回波形图）。每个会话默认保留最近 32 张自动截图于 `scratch/review/`。

#### 读取审阅状态（`schemaVersion: 2`）

- **文件指纹**：`files` 按输入顺序记录各素材的路径、字节大小与修改时间字符串 `mtimeNs`。重新生成素材后可与批注或标记中的 `source` 对照（大小与时间戳仅作变更提示，不提供密码学一致性保证）。
- **并发合并与缓存上限**：每条批注与时间标记都带有独立 `id`，多端同时新增的内容会完整合并保留；针对同一控件的修改以服务端最后收到的操作为准。服务仅在内存中保留最新的一份状态快照（上限 2 MiB，批注或标记最多各 2,048 条）。
- **3D 表面命中与共享相机**：`annotations[].hit` 对箭头尖端、方框中心或画笔轨迹中点进行射线检测（未命中背景返回 `null`），命中时返回网格名、材质名、节点路径、对象 UUID（`objectId`）、面索引、UV（如有）、世界／局部坐标，以及变形后的世界空间三角形法线。由于按三角形几何体检测，射线也可能命中透明像素，且重新加载后 UUID 与面索引可能变化。坐标采用 glTF 右手系（`Y` 轴向上，单位米，`camera.fovDeg` 为垂直视场角），检查条件记录在 `lighting`、`animation` 与 `expression` 中。读取 `state` 或调用 `capture` 不会移动视角；向 `action="state"` 传入 `camera` 会同步改变所有在线视图的 3D 相机，而在界面上点击批注编号则会一并恢复模型姿态。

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

Easel 通过 `systemd --user` 临时服务在动态端口运行，无外部 CDN 请求且无身份认证。绑定局域网地址时，知晓临时 URL 的局域网设备均可访问所选素材及路径并修改共享审阅状态——请仅在可信私有网络中使用，切勿暴露至公网。打开的页面会定期查询变更；无访问约 1 小时后服务自动退出并清理临时缓存。

---

## 测试验证

v0.8.0 已验证 Windows 版 Tern 与 Linux 上独立的 Chromium 查看器之间可以同步批注。关闭所有查看器后读取状态及重新连接的场景由以下隔离测试验证。测试使用临时目录、独立的 Tern 套接字和本地回环 HTTP。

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

## 说明与许可证

- **关于演示素材**：[docs/demo.mp4](docs/demo.mp4) 与截图结合了 Tern 场景脚本生成的窗格布局与 **Easel** 实际运行录像（日志读取自真实查看器状态）；任务提示文字与光标动画为无声演示叠加层。
- **许可证**：基于 [MIT 许可证](LICENSE) 发布。Tern、Three.js、`@pixiv/three-vrm` 等第三方依赖的许可说明请参阅 [THIRD_PARTY.md](THIRD_PARTY.md)。
