"use strict";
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
  version = 0,
  frameTime = null;
let mode = "single",
  current = 0,
  slide = 0.5,
  zoom = 1,
  x = 0,
  y = 0,
  selected = [],
  marks = [],
  a = 0,
  b = 0,
  loop = false;
const labels = {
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
let manualLanguage = false;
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
  $("msg").textContent = errorMessage.replace(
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
    const now = modelView.state().camera;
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
    (!media || Math.abs(m.time - media.currentTime) < 0.5 / meta.fps)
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
  if (box) marks.filter(visible).forEach((m) => path(pen, m, box));
}
function bookmarks() {
  if (!modelView) return;
  $("extras").replaceChildren();
  marks.forEach((m, i) => {
    const b = button("extras", tr("注釈") + " " + (i + 1), () => {
      modelView.setCamera(m.camera);
      choose("move");
      overlay();
    });
    b.style.borderBottom = "4px solid " + m.color;
  });
}
function grid() {
  let n = Math.ceil(Math.sqrt((images.length * scene.width) / scene.height));
  n = clamp(n, 1, images.length);
  return [n, scene.width / n, scene.height / Math.ceil(images.length / n)];
}
function paint() {
  if (modelView) return overlay();
  if (!ready) return;
  const w = scene.width,
    h = scene.height;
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
  } else if (mode === "side" || mode === "slider") {
    for (let i of [0, 1]) {
      let split = mode === "side" ? 0.5 : slide;
      ctx.save();
      ctx.beginPath();
      ctx.rect(i ? split * w : 0, 0, (i ? 1 - split : split) * w, h);
      ctx.clip();
      draw(
        images[i],
        fit(
          images[i],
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
    let el = media || images[current];
    if (media && media.readyState < 2) return;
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
  }
  $("file").textContent =
    mode === "single"
      ? meta.paths[current].split("/").pop()
      : mode === "grid"
        ? tr("選択") + " " + selected.join(", ")
        : "A / B";
}
function choose(t) {
  tool = t;
  if (modelView) ink.style.pointerEvents = t === "move" ? "none" : "auto";
  for (let el of $("tools").children)
    el.classList.toggle("on", el.dataset.tool === t);
}
function change(next) {
  mode = next;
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
function controls() {
  for (let k of ["tools", "controls", "extras"]) $(k).replaceChildren();
  if (!is("audio")) {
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
    if (is("video"))
      for (let d of [-1, 1])
        button("extras", d < 0 ? "◀ 1コマ" : "1コマ ▶", () => {
          media.pause();
          const base = media.seeking
            ? media.currentTime
            : (frameTime ?? media.currentTime);
          media.currentTime = clamp(
            (Math.round(base * meta.fps) + d + 0.001) / meta.fps,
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
      if (loop) media.refresh?.();
      paint();
    });
    button("extras", "B", () => {
      b = media.currentTime;
      if (a >= b) a = 0;
      if (loop) media.refresh?.();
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
    $("help").textContent = is("audio")
      ? tr("波形をドラッグして区間選択 · クリックで移動")
      : tr("描画開始時に一時停止 · 注釈はその時刻にだけ表示");
  } else {
    button("controls", "−", () => scale(0.8));
    button("controls", "＋", () => scale(1.25));
    button("controls", "全体", () => {
      zoom = 1;
      x = y = 0;
      paint();
    });
    if (images.length > 1) {
      button("controls", "A ⇄ B", () => {
        current = current === 0 ? 1 : 0;
        change("single");
      });
      button("controls", "横並び", () => change("side"));
      button("controls", "スライダー", () => change("slider"));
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
      const slider = range("extras", "slide", 1, (v) => {
        slide = v;
        paint();
      });
      slider.value = slide;
      slider.hidden = mode !== "slider";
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
  if (!ready) return;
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
  drag = { u, v, x, y };
  if (is("audio")) {
    media.pause();
    loop = false;
    media.refresh();
    media.currentTime = u * media.duration;
  } else if (tool !== "move" && box) {
    media?.pause();
    drag.mark = {
      index: current,
      time: media?.currentTime ?? null,
      frameTime,
      type: tool,
      color: penColor,
      points: [norm(u, v)],
    };
    if (modelView)
      Object.assign(drag.mark, {
        camera: modelView.state().camera,
        aspect: ink.width / ink.height,
      });
    marks.push(drag.mark);
  }
};
ink.onpointermove = (e) => {
  if (!drag) return;
  let [u, v] = coord(e);
  if (is("audio")) {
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
    if (!media.engine && loop && b > a && media.currentTime >= b)
      media.currentTime = a;
    paint();
  }
  requestAnimationFrame(tick);
}
// A real looping media element keeps the cut inside A..B even if rendering sleeps.
function audioTransport(full) {
  let clip = null,
    start = 0,
    end = 0;
  const active = () => clip || full;
  function detach() {
    const time = transport.currentTime;
    active().pause();
    if (clip) {
      clip.removeAttribute("src");
      clip.load();
      clip = null;
    }
    full.currentTime = time;
  }
  const transport = {
    get currentTime() {
      return clip ? start + clip.currentTime : full.currentTime;
    },
    set currentTime(t) {
      if (clip) clip.currentTime = t >= start && t < end ? t - start : 0;
      else full.currentTime = t;
    },
    get paused() {
      return active().paused;
    },
    get duration() {
      return full.duration;
    },
    get volume() {
      return full.volume;
    },
    get playbackRate() {
      return full.playbackRate;
    },
    set playbackRate(rate) {
      full.playbackRate = rate;
      if (clip) clip.playbackRate = rate;
    },
    get engine() {
      return clip ? "native-clip" : full.loop ? "native-full" : "media";
    },
    pause() {
      active().pause();
    },
    remove() {
      detach();
      full.remove();
    },
    refresh() {
      const resume = !transport.paused;
      detach();
      full.loop = loop && a === 0 && b === full.duration;
      if (loop && b > a && !full.loop && b - a <= 300) {
        start = a;
        end = b;
        clip = new Audio();
        clip.loop = true;
        clip.volume = full.volume;
        clip.onpause = clip.onplay = clip.onseeked = paint;
        clip.onerror = () => fail("区間の読み込みに失敗しました");
        clip.src = "loop.wav?a=" + start + "&b=" + end + "&v=" + version;
        clip.playbackRate = full.playbackRate;
        transport.currentTime = full.currentTime;
      }
      if (resume) transport.play().catch(fail);
    },
    play() {
      return active().play();
    },
  };
  full.ontimeupdate = () => {
    if (!clip && loop && b > a && full.currentTime >= b) full.currentTime = a;
  };
  return transport;
}
async function reload() {
  const old = media,
    wasPlaying = old && !old.paused,
    t = old?.currentTime || 0;
  version = Date.now();
  errorMessage = "";
  translateChrome();
  const next = meta ? await get("meta?refresh=1") : await get("meta");
  if (next.kind === "model3d") {
    const module = await import("./model.bundle.js");
    if (!meta) {
      await module.init(next, ink, overlay);
      modelView = window.__ternReview;
      ready = true;
      const base = modelView.state;
      modelView.state = () => ({
        ...base(),
        annotations: marks,
        penColor,
        error: errorMessage,
      });
      meta = next;
      controls();
      modelViews = module.views;
      modelViews(tr);
      overlay();
    } else await module.replace();
    meta = next;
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
    const el = document.createElement(next.kind);
    el.preload = "auto";
    el.playsInline = true;
    await new Promise((resolve, reject) => {
      el.onloadeddata = resolve;
      el.onerror = () => reject(Error("再生できない形式です"));
      el.src = "0?v=" + version;
    });
    old?.pause();
    old?.remove();
    media = el;
    document.body.append(el);
    frameTime = null;
    el.playbackRate = old?.playbackRate || 1;
    el.volume = old?.volume ?? 1;
    if (!old || b === old.duration) b = el.duration;
    b = Math.min(b, el.duration);
    if (a >= b) {
      a = 0;
      loop = false;
    }
    el.onseeked = el.onpause = el.onplay = () => paint();
    el.onended = () => {
      if (loop && b > a) {
        el.currentTime = a;
        el.play().catch(fail);
      }
    };
    if (el.requestVideoFrameCallback)
      el.requestVideoFrameCallback(function frame(_, info) {
        if (media !== el) return;
        frameTime = info.mediaTime;
        paint();
        el.requestVideoFrameCallback(frame);
      });
    if (t) {
      await new Promise((resolve) => {
        el.addEventListener("seeked", resolve, { once: true });
        el.currentTime = Math.min(t, el.duration);
      });
    }
    if (next.kind === "audio") {
      const transport = audioTransport(el);
      media = transport;
      if (loop) transport.refresh();
      peaks = [];
      get("wave")
        .then((data) => {
          if (media === transport) {
            peaks = data;
            paint();
          }
        })
        .catch(fail);
    }
    if (wasPlaying) media.play().catch(fail);
  }
  meta = next;
  ready = true;
  translateChrome();
  controls();
  paint();
}
function state() {
  return {
    version: 1,
    kind: meta.kind,
    paths: meta.paths,
    path: meta.paths[current],
    time: media?.currentTime ?? null,
    frameTime,
    duration: media?.duration,
    fps: meta.fps,
    paused: media?.paused,
    rate: media?.playbackRate,
    engine: media?.engine,
    selection: media ? { a, b, loop } : null,
    compare: { mode, current, slide, selected },
    view: { zoom, x, y },
    penColor: media && is("audio") ? null : penColor,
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
    c.width = scene.width;
    c.height = scene.height;
    d.drawImage(scene, 0, 0);
    d.drawImage(ink, 0, 0);
  } else {
    const source = media || images[current];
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
reload()
  .then(() => {
    if (meta.kind === "model3d") window.__ternReview.reload = reload;
    else {
      window.__ternReview = { state, capture, reload };
      tick();
    }
    window.__ternReview.fail = fail;
    setInterval(() => fetch("index.html", { method: "HEAD" }), 120000);
  })
  .catch(fail);
