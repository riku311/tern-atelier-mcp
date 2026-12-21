import { AnimationMixer } from "three";

// The playhead belongs to the viewer. Seeking and returning to marks must use
// the same pose even if the last rendered frame was a long time ago.
export function createPose(root, animations, manager, draw) {
  const clips = animations.filter(
    (c) => Number.isFinite(c.duration) && c.duration > 0,
  );
  const expressions = Object.keys(manager?.presetExpressionMap ?? {});
  const mixer = clips.length ? new AnimationMixer(root) : null;
  let action,
    index = -1,
    expression = null,
    playing = false,
    clock,
    raf;
  let range, output, playButton, clipPicker, expressionPicker, translate;
  const clip = () => clips[index];
  function sync() {
    if (range) {
      range.max = clip().duration;
      range.value = action.time;
      output.textContent =
        action.time.toFixed(3) + " / " + clip().duration.toFixed(3) + " s";
      playButton.textContent = translate(playing ? "Ⅱ 一時停止" : "▶ 再生");
      clipPicker.value = index;
    }
    if (expressionPicker) expressionPicker.value = expression ?? "";
  }
  function update(t) {
    if (action) {
      action.time = Math.min(clip().duration, Math.max(0, t));
      mixer.update(0);
    }
    manager?.update();
    sync();
    draw();
  }
  function pause() {
    playing = false;
    cancelAnimationFrame(raf);
    sync();
  }
  function play() {
    if (playing || !action) return;
    playing = true;
    clock = performance.now();
    sync();
    const step = (now) => {
      if (!playing) return;
      update((action.time + Math.max(0, now - clock) / 1000) % clip().duration);
      clock = now;
      raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
  }
  function restore(saved = {}) {
    pause();
    if (mixer) {
      const next = saved.animation;
      const same =
        clips[next?.index]?.name === next?.name && clips[next?.index];
      index = same
        ? next.index
        : Math.max(
            0,
            clips.findIndex((c) => c.name === next?.name),
          );
      action?.stop();
      action = mixer.clipAction(clip()).reset().play();
    }
    expression = expressions.includes(saved.expression)
      ? saved.expression
      : null;
    manager?.resetValues();
    if (expression) manager.setValue(expression, 1);
    update(saved.animation?.time ?? 0);
    if (saved.animation?.paused === false) play();
  }
  function snapshot() {
    return {
      animation: action
        ? {
            index,
            name: clip().name,
            time: action.time,
            duration: clip().duration,
            paused: !playing,
          }
        : null,
      expression,
    };
  }
  function controls(parent, tr) {
    translate = tr;
    function add(tag, label) {
      const item = document.createElement(tag);
      if (label) item.setAttribute("aria-label", tr(label));
      parent.append(item);
      return item;
    }
    if (action) {
      clipPicker = add("select", "クリップ");
      clips.forEach((c, i) =>
        clipPicker.add(new Option(c.name || tr("クリップ") + " " + (i + 1), i)),
      );
      clipPicker.onchange = () => {
        const i = +clipPicker.value;
        restore({
          animation: { index: i, name: clips[i].name, paused: !playing },
          expression,
        });
      };
      playButton = add("button");
      playButton.onclick = () => (playing ? pause() : play());
      range = add("input", "再生位置");
      range.type = "range";
      range.step = "any";
      range.oninput = () => {
        const t = +range.value;
        pause();
        update(t);
      };
      output = add("output");
    }
    if (expressions.length) {
      expressionPicker = add("select", "表情");
      expressionPicker.add(new Option(tr("表情なし"), ""));
      for (const name of expressions)
        expressionPicker.add(
          new Option(
            tr(
              {
                happy: "喜び",
                sad: "悲しみ",
                angry: "怒り",
                relaxed: "リラックス",
                surprised: "驚き",
                neutral: "通常",
                blink: "まばたき",
                blinkLeft: "左目",
                blinkRight: "右目",
                lookUp: "上を見る",
                lookDown: "下を見る",
                lookLeft: "左を見る",
                lookRight: "右を見る",
              }[name] ?? name,
            ),
            name,
          ),
        );
      expressionPicker.onchange = () =>
        restore({ ...snapshot(), expression: expressionPicker.value });
    }
    sync();
  }
  return {
    restore,
    snapshot,
    controls,
    pause,
    state: () => ({
      ...snapshot(),
      expressions,
      clips: clips.map((c) => c.name),
    }),
    dispose() {
      pause();
      mixer?.stopAllAction();
      mixer?.uncacheRoot(root);
    },
  };
}
