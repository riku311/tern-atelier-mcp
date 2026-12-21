import { loadTracks, videoTransport, audioTransport } from "./playback.js";
const $ = (id) => document.getElementById(id),
  scene = $("scene"),
  ink = $("ink"),
  ctx = scene.getContext("2d"),
  pen = ink.getContext("2d");
const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
let meta,
  media,
  images = [],
  peaks = [],
  tool = "move",
  penColor = "#ff354d",
  drag,
  box,
  ready = false,
  version = 0;
let mode = "single",
  current = 0,
  slide = 0.5,
  zoom = 1,
  x = 0,
  y = 0,
  selected = [],
  marks = [],
  markers = [],
  a = 0,
  b = 0,
  loop = false;
const labels = {
  共有上限: ["Sync limit reached · undo a mark", "已达同步上限，请撤销批注"],
  同期できません: ["Sync unavailable · retrying", "暂时无法同步，正在重试"],
  レビュー終了: ["Review expired", "审阅已结束"],
  ヒットなし: ["No hit", "未命中"],
  元のモデル: ["Previous model", "原模型"],
  テイク: ["Take", "录音"],
  候補: ["Pick", "候选"],
  ピン: ["Pin", "标记"],
  "＋ 現在位置": ["＋ Pin now", "＋ 标记当前时间"],
  "ピンを選んで波形をクリック · 操作でドラッグして区間選択": [
    "Choose Pin and click the waveform · In Navigate, drag to select a range",
    "选择标记后点击波形 · 在操作模式下拖动选择区间",
  ],
  差分: ["Difference", "差异"],
  音源: ["Audio source", "音源"],
  "A の音声": ["Audio A", "音频 A"],
  "B の音声": ["Audio B", "音频 B"],
  喜び: ["Happy", "开心"],
  悲しみ: ["Sad", "悲伤"],
  怒り: ["Angry", "生气"],
  リラックス: ["Relaxed", "放松"],
  驚き: ["Surprised", "惊讶"],
  通常: ["Neutral", "中性"],
  まばたき: ["Blink", "眨眼"],
  左目: ["Blink left", "眨左眼"],
  右目: ["Blink right", "眨右眼"],
  上を見る: ["Look up", "向上看"],
  下を見る: ["Look down", "向下看"],
  左を見る: ["Look left", "向左看"],
  右を見る: ["Look right", "向右看"],
  焦点距離: ["Focal length", "焦距"],
  ライト: ["Light", "灯光"],
  ワイヤー: ["Wireframe", "线框"],
  影: ["Shadows", "阴影"],
  クリップ: ["Clip", "动画片段"],
  表情: ["Expression", "表情"],
  表情なし: ["No expression", "无表情"],
  操作: ["Navigate", "操作"],
  "□ 枠": ["□ Box", "□ 方框"],
  "↗ 矢印": ["↗ Arrow", "↗ 箭头"],
  "✎ ペン": ["✎ Pen", "✎ 画笔"],
  元に戻す: ["Undo", "撤销"],
  全消去: ["Clear", "清空"],
  "↻ 再読込": ["↻ Reload", "↻ 重新加载"],
  赤: ["Red", "红色"],
  黄: ["Yellow", "黄色"],
  緑: ["Green", "绿色"],
  水色: ["Cyan", "天蓝色"],
  白: ["White", "白色"],
  黒: ["Black", "黑色"],
  ペンの色: ["Pen color", "画笔颜色"],
  "▶ 再生": ["▶ Play", "▶ 播放"],
  "Ⅱ 一時停止": ["Ⅱ Pause", "Ⅱ 暂停"],
  "◀ 1コマ": ["◀ Prev frame", "◀ 上一帧"],
  "1コマ ▶": ["Next frame ▶", "下一帧 ▶"],
  "A–B ループ": ["A–B loop", "A–B 循环"],
  選択: ["Selected", "已选"],
  全体: ["Fit", "适应窗口"],
  横並び: ["Side by side", "并排"],
  スライダー: ["Slider", "滑动对比"],
  一覧: ["Grid", "网格"],
  注釈: ["Mark", "批注"],
  正面: ["Front", "正面"],
  右: ["Right", "右侧"],
  背面: ["Back", "背面"],
  上: ["Top", "顶部"],
  "波形をドラッグして区間選択 · クリックで移動": [
    "Drag the waveform to select a range · Click to seek",
    "拖动波形选择区间 · 点击跳转",
  ],
  "描画開始時に一時停止 · 注釈はその時刻にだけ表示": [
    "Drawing pauses playback · Marks appear at their timestamps",
    "开始绘制时暂停 · 批注仅在对应时间显示",
  ],
  "ホイールで拡大 · ドラッグで移動 · 一覧をクリックして候補選択 · 注釈は単体表示":
    [
      "Scroll to zoom · Drag to pan · Pick candidates in Grid · Annotate in single view",
      "滚轮缩放 · 拖动平移 · 在网格中选择候选图 · 在单图模式下批注",
    ],
  "操作で回転・移動 · 注釈番号で描いた視点に戻る   /   Y-up": [
    "Navigate to orbit or pan · Click a mark to restore its camera · Y-up",
    "切换到操作模式以旋转或平移 · 点击批注编号恢复视角 · Y 轴向上",
  ],
  読み込み失敗: ["Could not load", "加载失败"],
  区間の読み込みに失敗しました: [
    "Could not load the selected range",
    "无法加载所选区间",
  ],
  再生できない形式です: ["Unsupported media format", "不支持此媒体格式"],
  "外部参照を含まない GLB / VRM を使用してください": [
    "Use a self-contained GLB or VRM",
    "请使用资源内嵌的 GLB 或 VRM",
  ],
  モデルの範囲を取得できません: [
    "Cannot determine model bounds",
    "无法确定模型边界",
  ],
  言語: ["Language", "语言"],
  再生速度: ["Playback speed", "播放速度"],
  再生位置: ["Playback position", "播放位置"],
  画像番号: ["Image number", "图片编号"],
  比較位置: ["Divider position", "分界线位置"],
  動画: ["Video", "视频"],
  音声: ["Audio", "音频"],
  画像: ["Image", "图片"],
};
const selector = $("language");
function browserLanguage() {
  const preferred = navigator.language.toLowerCase().split("-")[0];
  return preferred === "zh" ? "zh-CN" : preferred === "ja" ? "ja" : "en";
}
selector.value = browserLanguage();
let manualLanguage = false,
  syncMessage = "",
  shared = false,
  publishEdit = () => {};
function notice(message, error) {
  if (message === syncMessage) return;
  syncMessage = message;
  if (error) console.warn("Easel sync", error);
  translateChrome();
}
function itemId() {
  return Array.from(crypto.getRandomValues(new Uint8Array(12)), (v) =>
    v.toString(16).padStart(2, "0"),
  ).join("");
}
let modelViews,
  errorMessage = "";
function tr(key) {
  const lang = selector.value;
  return lang === "ja" ? key : (labels[key]?.[lang === "en" ? 0 : 1] ?? key);
}
function translateChrome() {
  document.documentElement.lang = selector.value;
  selector.setAttribute("aria-label", tr("言語"));
  if (meta && !modelView)
    $("kind").textContent = tr(
      { audio: "音声", video: "動画", image: "画像" }[meta.kind],
    );
  $("msg").textContent =
    tr(syncMessage) ||
    errorMessage.replace(
      /読み込み失敗|区間の読み込みに失敗しました|再生できない形式です|外部参照を含まない GLB \/ VRM を使用してください|モデルの範囲を取得できません/g,
      (key) => tr(key),
    );
}
function refreshLanguage() {
  translateChrome();
  if (!ready) return;
  controls();
  if (modelView) {
    modelViews(tr);
    bookmarks();
  }
  paint();
}
selector.onchange = () => {
  manualLanguage = true;
  refreshLanguage();
};
window.addEventListener("languagechange", () => {
  if (!manualLanguage) {
    selector.value = browserLanguage();
    refreshLanguage();
  }
});
translateChrome();

const is = (k) => meta.kind === k;
function fail(e) {
  errorMessage = String(e);
  translateChrome();
}
function button(parent, label, fn) {
  const el = document.createElement("button");
  el.textContent = tr(label);
  el.onclick = fn;
  $(parent).append(el);
  return el;
}
function range(parent, id, max, fn) {
  const el = document.createElement("input");
  el.type = "range";
  el.id = id;
  el.setAttribute("aria-label", tr(id === "seek" ? "再生位置" : "比較位置"));
  el.min = 0;
  el.max = max;
  el.step = "any";
  el.value = 0;
  el.oninput = () => fn(+el.value);
  $(parent).append(el);
  return el;
}
async function get(part) {
  let r = await fetch(part + (part.includes("?") ? "&v=" : "?v=") + version);
  if (!r.ok) throw Error("読み込み失敗 " + part + " " + r.status);
  return r.json();
}
function fit(el, left, top, w, h) {
  const width = el.videoWidth || el.naturalWidth,
    height = el.videoHeight || el.naturalHeight;
  const scale = Math.min(w / width, h / height) * (mode === "grid" ? 1 : zoom);
  return {
    x: left + (w - width * scale) / 2 + (mode === "grid" ? 0 : x * w),
    y: top + (h - height * scale) / 2 + (mode === "grid" ? 0 : y * h),
    w: width * scale,
    h: height * scale,
  };
}
function draw(el, r) {
  ctx.drawImage(el, r.x, r.y, r.w, r.h);
}
function path(c, m, r) {
  const points = m.points.map(([u, v]) => [r.x + u * r.w, r.y + v * r.h]);
  const [p, q] = [points[0], points.at(-1)];
  c.strokeStyle = m.color ?? "#ff354d";
  c.lineWidth = Math.max(2, r.w * 0.004);
  c.lineJoin = c.lineCap = "round";
  c.beginPath();
  c.moveTo(...p);
  if (m.type === "rect") c.rect(...p, q[0] - p[0], q[1] - p[1]);
  else if (m.type === "arrow") {
    c.lineTo(...q);
    const t = Math.atan2(q[1] - p[1], q[0] - p[0]);
    for (let d of [-0.5, 0.5]) {
      c.moveTo(...q);
      c.lineTo(
        q[0] - 5 * c.lineWidth * Math.cos(t + d),
        q[1] - 5 * c.lineWidth * Math.sin(t + d),
      );
    }
  } else points.forEach((pt) => c.lineTo(...pt));
  c.stroke();
}
let modelView;
function visible(m) {
  if (m.camera) {
    const { camera: now, animation, expression } = modelView.state();
    if (
      m.pose.expression !== expression ||
      m.pose.animation?.index !== animation?.index ||
      m.pose.animation?.name !== animation?.name ||
      (animation && Math.abs(animation.time - m.pose.animation.time) > 0.001)
    )
      return false;
    const same = (v, w) => Math.abs(v - w) < 1e-6;
    return (
      same(now.fovDeg, m.camera.fovDeg) &&
      ["position", "target", "up"].every((k) =>
        now[k].every((v, i) => same(v, m.camera[k][i])),
      )
    );
  }
  return (
    m.index === current &&
    (!media ||
      Math.abs(m.time - media.currentTime) < 0.5 / meta.files[current].fps)
  );
}
function overlay() {
  pen.clearRect(0, 0, ink.width, ink.height);
  if (modelView) {
    box = { x: 0, y: 0, w: ink.width, h: ink.height };
    for (const m of marks.filter(visible)) {
      // PerspectiveCamera fixes vertical FOV. Preserve the original horizontal span.
      const w = ink.height * m.aspect;
      path(pen, m, { ...box, w, x: (ink.width - w) / 2 });
    }
    return;
  }
  if (is("audio")) {
    for (const pin of takePins()) {
      if (pin.time > media.duration) continue;
      const px = (pin.time / media.duration) * ink.width;
      pen.strokeStyle = pin.color;
      pen.lineWidth = 3;
      pen.beginPath();
      pen.moveTo(px, 0);
      pen.lineTo(px, ink.height);
      pen.stroke();
      pen.beginPath();
      pen.arc(px, 12, 7, 0, 2 * Math.PI);
      pen.fillStyle = pin.color;
      pen.fill();
      pen.strokeStyle = "#8595a5";
      pen.lineWidth = 1;
      pen.stroke();
    }
    return;
  }
  if (box) marks.filter(visible).forEach((m) => path(pen, m, box));
}
function bookmarks() {
  if (!modelView) return;
  $("extras").replaceChildren();
  const detail = document.createElement("small");
  detail.id = "hit";
  const describe = (m) => {
    const h = m.hit;
    const old =
      m.source.mtimeNs !== meta.files[0].mtimeNs ||
      m.source.size !== meta.files[0].size;
    const label = h
      ? [
          h.mesh || h.nodePath,
          h.material,
          "XYZ " + h.worldPosition.map((n) => n.toFixed(3)).join(", "),
        ]
          .filter(Boolean)
          .join(" · ")
      : tr("ヒットなし");
    detail.textContent = (old ? tr("元のモデル") + " · " : "") + label;
    detail.title = detail.textContent;
  };
  marks.forEach((m, i) => {
    const b = button("extras", tr("注釈") + " " + (i + 1), () => {
      modelView.restore(m);
      describe(m);
      choose("move");
      overlay();
    });
    b.style.borderBottom = "4px solid " + m.color;
  });
  if (marks.length) {
    describe(marks.at(-1));
    $("extras").append(detail);
  }
}
function grid() {
  let n = Math.ceil(Math.sqrt((images.length * scene.width) / scene.height));
  n = clamp(n, 1, images.length);
  return [n, scene.width / n, scene.height / Math.ceil(images.length / n)];
}
function visual(i = current) {
  return is("video") ? media.tracks[i] : images[i];
}
function paint() {
  if (modelView) return overlay();
  if (!ready) return;
  const w = scene.width,
    h = scene.height;
  if (is("video") && media.tracks.some((el) => el.readyState < 2)) return;
  ctx.fillStyle = "#07090e";
  ctx.fillRect(0, 0, w, h);
  box = null;
  if (is("audio")) {
    ctx.fillStyle = "#17433f";
    ctx.fillRect(
      (a / media.duration) * w,
      0,
      ((b - a) / media.duration) * w,
      h,
    );
    let peak = Math.max(1, ...peaks);
    peaks.forEach((p, i) => {
      let l = Math.max(1, (p / peak) * h * 0.86);
      ctx.fillStyle = "#70d5c1";
      ctx.fillRect(
        (w * i) / peaks.length,
        (h - l) / 2,
        Math.max(1, w / peaks.length),
        l,
      );
    });
    ctx.fillStyle = "white";
    ctx.fillRect((media.currentTime / media.duration) * w, 0, 2, h);
  } else if (mode === "grid") {
    let [n, cw, ch] = grid();
    images.forEach((im, i) => {
      let l = (i % n) * cw,
        t = Math.floor(i / n) * ch;
      draw(im, fit(im, l + 4, t + 4, cw - 8, ch - 8));
      let pick = selected.includes(i + 1);
      ctx.fillStyle = pick ? "#6de1ca" : "#202832";
      ctx.fillRect(l + 6, t + 6, 52, 24);
      ctx.fillStyle = pick ? "#101419" : "white";
      ctx.font = "bold 15px monospace";
      ctx.fillText((pick ? "✓ " : "") + String(i + 1), l + 10, t + 23);
    });
  } else if (mode === "difference") {
    ctx.save();
    ctx.fillStyle = "black";
    ctx.fillRect(0, 0, w, h);
    for (const i of [0, 1]) {
      if (i) ctx.globalCompositeOperation = "difference";
      draw(visual(i), fit(visual(i), 0, 0, w, h));
    }
    ctx.restore();
  } else if (mode === "side" || mode === "slider") {
    for (let i of [0, 1]) {
      let split = mode === "side" ? 0.5 : slide;
      ctx.save();
      ctx.beginPath();
      ctx.rect(i ? split * w : 0, 0, (i ? 1 - split : split) * w, h);
      ctx.clip();
      draw(
        visual(i),
        fit(
          visual(i),
          mode === "side" ? (i * w) / 2 : 0,
          0,
          mode === "side" ? w / 2 : w,
          h,
        ),
      );
      ctx.restore();
    }
    ctx.fillStyle = "#fff";
    ctx.fillRect(w * (mode === "side" ? 0.5 : slide), 0, 2, h);
  } else {
    const el = visual();
    box = fit(el, 0, 0, w, h);
    draw(el, box);
  }
  overlay();
  if (media) {
    $("seek").value = media.currentTime;
    $("time").textContent =
      media.currentTime.toFixed(3) + " / " + media.duration.toFixed(3) + " s";
    $("play").textContent = tr(media.paused ? "▶ 再生" : "Ⅱ 一時停止");
    $("interval").textContent = a.toFixed(3) + " – " + b.toFixed(3) + " s";
    $("loop").classList.toggle("on", loop);
    $("loop").setAttribute("aria-pressed", loop);
  }
  $("file").textContent =
    mode === "single"
      ? meta.paths[current].split("/").pop()
      : mode === "grid"
        ? tr("選択") + " " + selected.join(", ")
        : "A · " +
          meta.paths[0].split("/").pop() +
          "　 B · " +
          meta.paths[1].split("/").pop();
}
function choose(t) {
  tool = t;
  if (is("audio"))
    $("help").textContent = tr(
      t === "pin"
        ? "ピンを選んで波形をクリック · 操作でドラッグして区間選択"
        : "波形をドラッグして区間選択 · クリックで移動",
    );
  if (modelView) ink.style.pointerEvents = t === "move" ? "none" : "auto";
  for (let el of $("tools").children)
    el.classList.toggle("on", el.dataset.tool === t);
}
function change(next) {
  if (["side", "slider", "difference"].includes(next) && current > 1)
    current = 0;
  mode = next;
  for (const item of document.querySelectorAll("[data-mode]"))
    item.setAttribute("aria-pressed", item.dataset.mode === mode);
  if ($("pick")) $("pick").value = current;
  choose("move");
  if ($("slide")) $("slide").hidden = mode !== "slider";
  paint();
}
function palette() {
  const colors = {
    赤: "#ff354d",
    黄: "#ffdc38",
    緑: "#36e67a",
    水色: "#36ceff",
    白: "#ffffff",
    黒: "#000000",
  };
  const group = document.createElement("span");
  group.className = "palette";
  group.setAttribute("role", "group");
  group.setAttribute("aria-label", tr("ペンの色"));
  $("tools").append(group);
  for (const [name, color] of Object.entries(colors)) {
    const swatch = document.createElement("button");
    swatch.title = tr(name);
    swatch.setAttribute("aria-label", tr(name));
    swatch.style.backgroundColor = color;
    swatch.setAttribute("aria-pressed", color === penColor);
    swatch.onclick = () => {
      penColor = color;
      for (const item of group.children)
        item.setAttribute("aria-pressed", item === swatch);
    };
    group.append(swatch);
  }
}
function comparisonControls() {
  button("controls", "A ⇄ B", () => {
    current = current === 0 ? 1 : 0;
    if (is("video")) {
      media.audible = current;
      $("audible").value = current;
    }
    change("single");
  });
  for (const [name, label] of [
    ["side", "横並び"],
    ["slider", "スライダー"],
    ["difference", "差分"],
  ]) {
    const item = button("controls", label, () => change(name));
    item.dataset.mode = name;
    item.setAttribute("aria-pressed", mode === name);
  }
  const slider = range("extras", "slide", 1, (v) => {
    slide = v;
    paint();
  });
  slider.value = slide;
  slider.hidden = mode !== "slider";
  if (is("video")) {
    const source = document.createElement("select");
    source.id = "audible";
    source.setAttribute("aria-label", tr("音源"));
    source.add(new Option(tr("A の音声"), 0));
    source.add(new Option(tr("B の音声"), 1));
    source.value = media.audible;
    source.onchange = () => {
      media.audible = +source.value;
    };
    $("extras").append(source);
  }
}
let waveCache = new Map();
function loadWave(index) {
  const owner = media;
  if (!waveCache.has(index)) waveCache.set(index, get("wave?track=" + index));
  peaks = [];
  waveCache
    .get(index)
    .then((data) => {
      if (media === owner && current === index) {
        peaks = data;
        paint();
      }
    })
    .catch((err) => {
      if (media === owner) {
        waveCache.delete(index);
        if (current === index) fail(err);
      }
    });
}
function fitInterval(previous, end) {
  if (previous == null || (a === 0 && b === previous)) b = end;
  b = Math.min(b, end);
  if (a >= b) {
    a = 0;
    loop = false;
  }
}
function switchTake(index) {
  if (current === index || reloading) return;
  fitInterval(media.duration, media.tracks[index].duration);
  current = index;
  errorMessage = "";
  translateChrome();
  media.refresh(index);
  loadWave(index);
  controls();
  paint();
}
function takePins() {
  return markers.filter((p) => p.take === current + 1);
}
function pinAt(time) {
  markers.push({
    id: itemId(),
    take: current + 1,
    time,
    color: penColor,
    source: meta.files[current],
  });
  pinButtons();
  paint();
}
function pinButtons() {
  $("motion").replaceChildren();
  for (const pin of takePins().sort((l, r) => l.time - r.time)) {
    const btn = button("motion", pin.time.toFixed(3) + " s", () => {
      if (loop && (pin.time < a || pin.time >= b)) {
        loop = false;
        media.refresh();
      }
      media.currentTime = pin.time;
      paint();
    });
    btn.style.borderBottom = "4px solid " + pin.color;
    btn.disabled = pin.time > media.duration;
  }
}
function audioControls() {
  for (const [t, label] of [
    ["move", "操作"],
    ["pin", "ピン"],
  ])
    button("tools", label, () => choose(t)).dataset.tool = t;
  choose(tool);
  palette();
  button("tools", "＋ 現在位置", () => pinAt(media.currentTime));
  button("tools", "元に戻す", () => {
    const last = takePins().at(-1);
    if (last) markers.splice(markers.indexOf(last), 1);
    pinButtons();
    paint();
  });
  button("tools", "全消去", () => {
    markers = markers.filter((p) => p.take !== current + 1);
    pinButtons();
    paint();
  });
  if (meta.paths.length > 1) {
    meta.paths.forEach((path, i) => {
      const t = button("takes", tr("テイク") + " " + (i + 1), () =>
        switchTake(i),
      );
      t.setAttribute("aria-label", t.textContent);
      t.title = path.split("/").pop();
      t.setAttribute("aria-pressed", current === i);
    });
    const pick = button("takes", "候補", () => {
      const take = current + 1;
      selected = selected.includes(take)
        ? selected.filter((k) => k !== take)
        : [...selected, take];
      controls();
      paint();
    });
    pick.setAttribute("aria-pressed", selected.includes(current + 1));
    $("takes")
      .querySelectorAll("button")
      .forEach((t, i) => {
        if (i < meta.paths.length && selected.includes(i + 1))
          t.classList.add("picked");
      });
  }
  pinButtons();
}
function controls() {
  for (let k of ["tools", "controls", "extras", "takes"])
    $(k).replaceChildren();
  if (is("audio")) audioControls();
  else {
    for (let [t, label] of Object.entries({
      move: "操作",
      rect: "□ 枠",
      arrow: "↗ 矢印",
      free: "✎ ペン",
    }))
      button("tools", label, () => {
        if (mode !== "single") change("single");
        choose(t);
      }).dataset.tool = t;
    choose(tool);
    palette();
    button("tools", "元に戻す", () => {
      marks.pop();
      bookmarks();
      overlay();
    });
    button("tools", "全消去", () => {
      marks = [];
      bookmarks();
      overlay();
    });
  }
  button("tools", "↻ 再読込", () => reload().catch(fail));
  if (modelView) return;
  if (media) {
    button("controls", "▶ 再生", () =>
      media.paused ? media.play().catch(fail) : media.pause(),
    ).id = "play";
    range("controls", "seek", media.duration, (v) => (media.currentTime = v));
    let out = document.createElement("output");
    out.id = "time";
    $("controls").append(out);
    if (is("video") && media.tracks.length === 2) comparisonControls();
    if (is("video"))
      for (let d of [-1, 1])
        button("extras", d < 0 ? "◀ 1コマ" : "1コマ ▶", () => {
          media.pause();
          const base = media.seeking
            ? media.currentTime
            : (media.frameTime(current) ?? media.currentTime);
          const fps = meta.files[current].fps;
          media.currentTime = clamp(
            (Math.round(base * fps) + d + 0.001) / fps,
            0,
            media.duration,
          );
        });
    const speed = document.createElement("select");
    for (let rate of [0.25, 0.5, 0.75, 1, 1.25, 1.5, 2])
      speed.add(new Option(rate + "×", rate));
    speed.setAttribute("aria-label", tr("再生速度"));
    speed.value = media.playbackRate;
    speed.onchange = () => (media.playbackRate = +speed.value);
    $("extras").append(speed);
    button("extras", "A", () => {
      a = media.currentTime;
      if (b <= a) b = media.duration;
      if (b <= a) loop = false;
      media.refresh?.();
      paint();
    });
    button("extras", "B", () => {
      b = media.currentTime;
      if (a >= b) a = 0;
      if (b <= a) loop = false;
      media.refresh?.();
      paint();
    });
    button("extras", "A–B ループ", () => {
      loop = !loop && b > a;
      media.refresh?.();
      if (loop && (media.currentTime < a || media.currentTime >= b))
        media.currentTime = a;
      paint();
    }).id = "loop";
    const interval = document.createElement("output");
    interval.id = "interval";
    $("extras").append(interval);
    if (is("video"))
      $("help").textContent = tr(
        "描画開始時に一時停止 · 注釈はその時刻にだけ表示",
      );
  } else {
    button("controls", "−", () => scale(0.8));
    button("controls", "＋", () => scale(1.25));
    button("controls", "全体", () => {
      zoom = 1;
      x = y = 0;
      paint();
    });
    if (images.length > 1) {
      comparisonControls();
      button("controls", "一覧", () => change("grid"));
      const pick = document.createElement("select");
      images.forEach((im, i) => pick.add(new Option("#" + (i + 1), i)));
      pick.value = current;
      pick.onchange = () => {
        current = +pick.value;
        change("single");
      };
      pick.id = "pick";
      pick.setAttribute("aria-label", tr("画像番号"));
      $("controls").append(pick);
    }
    $("help").textContent = tr(
      "ホイールで拡大 · ドラッグで移動 · 一覧をクリックして候補選択 · 注釈は単体表示",
    );
  }
}
function scale(r) {
  zoom = clamp(zoom * r, 1, 12);
  if (zoom === 1) x = y = 0;
  paint();
}
ink.onwheel = (e) => {
  if (is("image")) {
    e.preventDefault();
    scale(e.deltaY > 0 ? 0.85 : 1.18);
  }
};
function coord(e) {
  const r = ink.getBoundingClientRect();
  return [
    clamp((e.clientX - r.left) / r.width),
    clamp((e.clientY - r.top) / r.height),
  ];
}
function norm(u, v) {
  return [
    clamp((u * ink.width - box.x) / box.w),
    clamp((v * ink.height - box.y) / box.h),
  ];
}
ink.onpointerdown = (e) => {
  if (!ready || reloading || media?.seeking) return;
  const [u, v] = coord(e);
  ink.setPointerCapture(e.pointerId);
  if (mode === "grid") {
    const [n, cw, ch] = grid(),
      i =
        Math.floor((u * ink.width) / cw) +
        n * Math.floor((v * ink.height) / ch) +
        1;
    if (i <= images.length)
      selected = selected.includes(i)
        ? selected.filter((j) => j !== i)
        : [...selected, i];
    paint();
    return;
  }
  if (is("audio") && tool === "pin") {
    pinAt(u * media.duration);
    return;
  }
  drag = { u, v, x, y };
  if (is("audio")) {
    media.pause();
    loop = false;
    media.refresh();
    media.currentTime = u * media.duration;
  } else if (tool !== "move" && box) {
    media?.pause();
    drag.mark = {
      id: itemId(),
      index: current,
      source: meta.files[current],
      time: media?.currentTime ?? null,
      frameTime: media?.frameTime?.(current) ?? null,
      type: tool,
      color: penColor,
      points: [norm(u, v)],
    };
    if (modelView) {
      const pose = modelView.freeze();
      Object.assign(drag.mark, {
        pose,
        time: pose.animation?.time ?? null,
        lighting: modelView.state().lighting,
        camera: modelView.state().camera,
        aspect: ink.width / ink.height,
      });
    }
    marks.push(drag.mark);
  }
};
ink.onpointermove = (e) => {
  if (!drag) return;
  let [u, v] = coord(e);
  if (is("audio")) {
    if (Math.abs(u - drag.u) < 0.002) return;
    a = Math.min(u, drag.u) * media.duration;
    b = Math.max(u, drag.u) * media.duration;
  } else if (drag.mark) {
    let m = drag.mark;
    if (m.type !== "free") m.points.length = 1;
    m.points.push(norm(u, v));
  } else if (mode === "slider") {
    $("slide").value = slide = u;
  } else if (is("image")) {
    x = drag.x + u - drag.u;
    y = drag.y + v - drag.v;
  }
  paint();
};
ink.onpointerup = ink.onpointercancel = () => {
  if (modelView && drag?.mark) {
    if (drag.mark.points.length < 2) marks.pop();
    else drag.mark.hit = modelView.pick(drag.mark);
    bookmarks();
  }
  drag = null;
};
new ResizeObserver(() => {
  for (let el of [scene, ink]) {
    el.width = el.clientWidth;
    el.height = el.clientHeight;
  }
  paint();
}).observe(scene.parentElement);
function tick() {
  if (media && ready && !media.paused) {
    media.sync?.();
    paint();
  }
  requestAnimationFrame(tick);
}
let reloading;
function reload() {
  if (!reloading)
    reloading = replaceMedia()
      .then(() => publishEdit())
      .finally(() => {
        reloading = null;
      });
  return reloading;
}
async function replaceMedia(refresh = true) {
  const old = media,
    wasPlaying = old && !old.paused,
    t = old?.currentTime || 0;
  version = Date.now();
  errorMessage = "";
  translateChrome();
  const { sharedReview, ...next } = await get(
    meta && refresh ? "meta?refresh=1" : "meta",
  );
  shared = !!sharedReview;
  if (next.schemaVersion !== 2) throw Error("読み込み失敗 (schema)");
  if (next.kind === "model3d") {
    const module = await import("./model.bundle.js");
    if (!meta) {
      modelView = await module.init(next, ink, overlay);
      ready = true;
      const base = modelView.state;
      modelView.state = () => ({
        ...base(),
        ...identity(),
        annotations: marks,
        penColor,
        error: errorMessage,
      });
      meta = next;
      controls();
      modelViews = module.views;
      modelViews(tr);
      overlay();
    } else {
      await module.replace(next);
      meta = next;
      refreshLanguage();
    }
    return;
  }
  if (next.kind === "image") {
    const list = await Promise.all(
      next.paths.map(async (_, i) => {
        let im = new Image();
        im.src = i + "?v=" + version;
        await im.decode();
        return im;
      }),
    );
    if (!meta && list.length > 2) mode = "grid";
    images = list;
  } else {
    const tracks = await loadTracks(next, version, t, current);
    const speed = old?.playbackRate || 1,
      audible = old?.audible ?? 0;
    const end =
      next.kind === "audio"
        ? tracks[current].duration
        : Math.min(...tracks.map((el) => el.duration));
    fitInterval(old?.duration, end);
    old?.remove();
    document.body.append(...tracks);
    const hooks = { paint, fail, interval: () => ({ a, b, loop }) };
    if (next.kind === "video") {
      media = videoTransport(tracks, hooks);
      media.audible = audible;
      if (!old && tracks.length === 2) mode = "side";
    } else {
      media = audioTransport(tracks, current, version, hooks);
      waveCache = new Map();
      loadWave(current);
    }
    media.playbackRate = speed;
    if (wasPlaying) media.play().catch(fail);
  }
  meta = next;
  ready = true;
  translateChrome();
  controls();
  paint();
}
function identity() {
  return { schemaVersion: meta.schemaVersion, files: meta.files };
}
function state() {
  return {
    version: 1,
    ...identity(),
    kind: meta.kind,
    paths: meta.paths,
    path: meta.paths[current],
    time: media?.currentTime ?? null,
    frameTime: media?.frameTime?.(current) ?? null,
    duration: media?.duration,
    fps: meta.files[current].fps,
    paused: media?.paused,
    rate: media?.playbackRate,
    engine: media?.engine,
    selection: media ? { a, b, loop } : null,
    compare: {
      mode,
      current,
      slide,
      selected,
      frames: media?.frames?.(),
      audible: media?.audible,
    },
    view: { zoom, x, y },
    penColor,
    ...(is("audio")
      ? { activeTake: current + 1, selectedTakes: selected, markers }
      : {}),
    annotations: marks,
    camera: null,
    waveReady: !!peaks.length,
    error: errorMessage,
  };
}
function capture(layer) {
  const c = document.createElement("canvas"),
    d = c.getContext("2d");
  if (layer === "view" || is("audio")) {
    paint();
    c.width = scene.width;
    c.height = scene.height;
    d.drawImage(scene, 0, 0);
    if (layer !== "raw") d.drawImage(ink, 0, 0);
  } else {
    const source = visual();
    c.width = source.videoWidth || source.naturalWidth;
    c.height = source.videoHeight || source.naturalHeight;
    d.drawImage(source, 0, 0);
    if (layer === "annotated")
      marks
        .filter(visible)
        .forEach((m) => path(d, m, { x: 0, y: 0, w: c.width, h: c.height }));
  }
  return c.toDataURL("image/png").split(",")[1];
}
// Hydrate from the worker, retaining local UI language, viewport and tool.
// Only the controlling page plays sound. Peers follow with paused samples.
async function restore(saved, connected, clockOnly) {
  // Keep focused inputs and menus in place while following playback.
  if (clockOnly) {
    if (modelView) modelView.seekPose(saved);
    else if (media) {
      media.pause();
      if (Math.abs(media.currentTime - saved.time) > 1e-6)
        media.currentTime = saved.time;
      paint();
    }
    return;
  }
  if (connected && JSON.stringify(saved.files) !== JSON.stringify(meta.files)) {
    reloading = replaceMedia(false).finally(() => {
      reloading = null;
    });
    await reloading;
  }
  marks = saved.annotations;
  penColor = saved.penColor;
  if (modelView) modelView.inspect(saved);
  else {
    const before = current;
    ({ zoom, x, y } = saved.view);
    ({ current, selected, mode, slide } = saved.compare);
    if (media) {
      media.pause();
      const intervalChanged =
        a !== saved.selection.a ||
        b !== saved.selection.b ||
        loop !== saved.selection.loop;
      ({ a, b, loop } = saved.selection);
      const duration = is("audio")
        ? media.tracks[current].duration
        : media.duration;
      fitInterval(saved.duration, duration);
      if (is("audio")) {
        markers = saved.markers;
        if (before !== current || intervalChanged) media.refresh(current);
        if (before !== current) loadWave(current);
      } else media.audible = saved.compare.audible;
      media.playbackRate = saved.rate;
      if (Math.abs(media.currentTime - saved.time) > 1e-6)
        media.currentTime = saved.time;
    }
  }
  refreshLanguage();
}
reload()
  .then(async () => {
    const api = modelView ?? { state, capture };
    if (!modelView) tick();
    api.reload = reload;
    api.fail = fail;
    api.canCapture = () =>
      !reloading &&
      !media?.seeking &&
      (!is("video") || media.tracks.every((el) => el.readyState >= 2)) &&
      (!is("audio") || peaks.length > 0);
    if (shared) {
      const { connect } = await import("./sync.js");
      publishEdit = await connect(api, {
        restore,
        busy: () => !!(drag || reloading),
        notice,
      });
      if (modelView) {
        const set = api.setCamera;
        api.setCamera = (camera) => {
          const ok = set(camera);
          publishEdit();
          return ok;
        };
      }
    } else setInterval(() => fetch("index.html", { method: "HEAD" }), 120000);
    window.__ternReview = api;
  })
  .catch(fail);
