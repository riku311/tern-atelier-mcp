// A peer may be at a different viewport size, language or decoder position.
// Only publish local gestures, plus clock samples from the playing viewer.
const playing = (s) => s.paused === false || s.animation?.paused === false;
const collections = ["annotations", "markers"];
const equal = (a, b) => JSON.stringify(a) === JSON.stringify(b);

function changes(before, now) {
  const patch = {};
  for (const key of Object.keys(now)) {
    if (collections.includes(key)) {
      const old = new Set(before[key].map((item) => item.id));
      const next = new Set(now[key].map((item) => item.id));
      const add = now[key].filter((item) => !old.has(item.id));
      const remove = [...old].filter((id) => !next.has(id));
      if (add.length || remove.length) patch[key] = { add, remove };
    } else if (!equal(before[key], now[key])) patch[key] = now[key];
  }
  // These values must describe the same source even across overlapping edits.
  if (patch.compare || patch.selection) {
    for (const k of [
      "compare",
      "path",
      "activeTake",
      "selectedTakes",
      "duration",
      "selection",
      "time",
      "paused",
      "fps",
      "engine",
      "frameTime",
      "waveReady",
    ])
      patch[k] = now[k];
  }
  return patch;
}

export async function connect(api, { restore, busy, notice }) {
  let baseline,
    timer,
    pending = false,
    changed = false,
    expired = false;
  let sample = false;
  const pointers = new Set();
  api.revision = 0;
  function snapshot() {
    const s = api.state();
    // Strokes are immutable after pointerup. Never store the mutable array.
    for (const k of collections) if (s[k]) s[k] = s[k].slice();
    return s;
  }
  const blocked = () => pointers.size || busy();
  const schedule = (ms) => {
    clearTimeout(timer);
    if (!expired) timer = setTimeout(pump, ms);
  };
  function edit() {
    changed = true;
    schedule(0);
  }
  async function request(body) {
    const r = await fetch(body ? "sync" : "sync?since=" + api.revision, {
      signal: AbortSignal.timeout(4500),
      ...(body && {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body,
        keepalive: body.length < 15000,
      }),
    });
    if (r.status === 410) expired = true;
    if (!r.ok && r.status !== 409)
      throw Object.assign(Error("HTTP " + r.status), { status: r.status });
    return r;
  }
  async function pull() {
    const r = await request();
    if (r.status === 204) return;
    const { state, revision, lastEdit } = await r.json();
    // A gesture can begin while the request is in flight. Never destroy it.
    if (!state || (baseline && (changed || blocked()))) return;
    await restore(state, !!baseline, !!baseline && lastEdit <= api.revision);
    baseline = snapshot();
    api.revision = revision;
    sample = false;
  }
  async function publish(now, patch, tick) {
    const base = api.revision;
    const r = await request(JSON.stringify({ base, patch, tick }));
    if (r.status === 409) return pull();
    const { revision } = await r.json();
    baseline = now;
    if (revision === base + 1) api.revision = revision;
    else await pull(); // The worker merged someone else's concurrent edit.
  }
  async function pump() {
    if (pending || expired) return;
    if (blocked()) return schedule(150);
    pending = true;
    const gesture = changed;
    changed = false;
    let retry = false;
    try {
      if (gesture || sample || playing(baseline)) {
        const now = snapshot();
        const patch = changes(baseline, now);
        // Let the decoder settle after pausing or seeking. A following peer
        // stays silent and never claims ownership by echoing a pause.
        sample =
          gesture ||
          playing(now) ||
          !api.canCapture() ||
          now.compare?.frames?.some((f) => f.frameTime == null);
        if (Object.keys(patch).length) {
          if (gesture && now.paused !== undefined) patch.paused = now.paused;
          if (gesture && now.animation) patch.animation = now.animation;
          await publish(now, patch, !gesture);
        } else await pull();
      } else await pull();
      notice("");
    } catch (error) {
      changed ||= gesture;
      retry = true;
      notice(
        expired
          ? "レビュー終了"
          : error.status === 413
            ? "共有上限"
            : "同期できません",
        error,
      );
    } finally {
      pending = false;
      schedule(retry ? 2000 : changed ? 0 : document.hidden ? 1500 : 320);
    }
  }

  // A conditional initial write lets simultaneous first opens agree on one
  // camera. A returning client must never replace the snapshot with defaults.
  document.body.inert = true;
  try {
    while (!baseline) {
      try {
        await pull();
        if (!baseline) {
          const initial = snapshot();
          await publish(initial, initial, false);
          sample = baseline === initial;
        }
        notice("");
      } catch (error) {
        if (expired || (error.status && error.status < 500)) throw error;
        notice("同期できません", error);
        await new Promise((resolve) => setTimeout(resolve, 1500));
      }
    }
  } finally {
    document.body.inert = false;
  }
  window.addEventListener(
    "pointerdown",
    (e) => pointers.add(e.pointerId),
    true,
  );
  for (const type of ["pointerup", "pointercancel"])
    window.addEventListener(
      type,
      (e) => {
        pointers.delete(e.pointerId);
        if (e.target.tagName === "CANVAS") edit();
      },
      true,
    );
  for (const type of ["click", "change", "input", "wheel"])
    window.addEventListener(
      type,
      (e) => {
        if (e.target.id !== "language") edit();
      },
      true,
    );
  window.addEventListener("blur", () => {
    pointers.clear();
  });
  document.addEventListener("visibilitychange", () => schedule(0));
  window.addEventListener("pagehide", () => {
    if (expired || blocked()) return;
    const now = snapshot();
    if (!changed && !playing(now) && !playing(baseline)) return;
    if (now.animation) now.animation.paused = true;
    if (now.paused !== undefined) now.paused = true;
    const patch = changes(baseline, now);
    if (Object.keys(patch).length)
      request(
        JSON.stringify({ base: api.revision, patch, tick: !changed }),
      ).catch(() => {});
  });
  schedule(100);
  return edit;
}
