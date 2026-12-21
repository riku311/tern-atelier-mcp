// Subscribe before loading: a decoder may present the first (or restored)
// frame while paused, before the viewer has attached its controls.
const timestamps = new WeakMap();
function observeFrames(el) {
  if (!el.requestVideoFrameCallback) return;
  timestamps.set(el, null);
  el.requestVideoFrameCallback(function frame(_, info) {
    if (!timestamps.has(el)) return;
    timestamps.set(el, info.mediaTime);
    el.requestVideoFrameCallback(frame);
  });
}

// Load replacement sources before disposing the current review. This also
// keeps a failed reload from clearing a user's annotations and playhead.
export function discard(el) {
  timestamps.delete(el);
  el.onended =
    el.onpause =
    el.onplay =
    el.onseeked =
    el.ontimeupdate =
    el.onerror =
      null;
  el.pause();
  el.removeAttribute("src");
  el.load();
  el.remove();
}

export async function loadTracks(meta, version, time, current) {
  const tracks = meta.paths.map(() => document.createElement(meta.kind));
  try {
    await Promise.all(
      tracks.map(
        (el, i) =>
          new Promise((resolve, reject) => {
            observeFrames(el);
            el.preload = "auto";
            el.playsInline = true;
            el.onloadeddata = () => {
              el.onloadeddata = null;
              resolve();
            };
            el.onerror = () => reject(Error("再生できない形式です"));
            el.src = i + "?v=" + version;
          }),
      ),
    );
    if (tracks.some((el) => !(el.duration > 0)))
      throw Error("再生できない形式です");
    const t =
      meta.kind === "audio"
        ? Math.min(time, tracks[current].duration)
        : Math.min(time, ...tracks.map((el) => el.duration));
    if (t > 0)
      await Promise.all(
        (meta.kind === "audio" ? [tracks[current]] : tracks).map(
          (el) =>
            new Promise((resolve, reject) => {
              el.onseeked = resolve;
              el.onerror = () => reject(Error("読み込み失敗"));
              if (timestamps.has(el)) timestamps.set(el, null);
              el.currentTime = t;
            }),
        ),
      );
    return tracks;
  } catch (error) {
    tracks.forEach(discard);
    throw error;
  }
}

// A owns the seconds clock even while B is selected. Keep the second decoder
// running instead of continuously seeking it. Correct drift only when needed.
export function videoTransport(tracks, { paint, fail, interval }) {
  const [master, peer] = tracks;
  const presented = (el) => (el.seeking ? null : (timestamps.get(el) ?? null));
  let disposed = false,
    audible = 0;
  const duration = Math.min(...tracks.map((el) => el.duration));
  function align() {
    if (peer && Math.abs(peer.currentTime - master.currentTime) > 0.001)
      peer.currentTime = Math.min(duration, master.currentTime);
  }
  function pause() {
    tracks.forEach((el) => el.pause());
    align();
  }
  function finish() {
    // The shorter file can end while the other clock is still a few ms
    // behind. Park both clocks at the shared end so replay starts at zero.
    tracks.forEach((el) => el.pause());
    for (const el of tracks)
      if (el.currentTime !== duration) el.currentTime = duration;
    paint();
  }
  function sync() {
    if (disposed || master.seeking) return;
    const { a, b, loop } = interval();
    if (loop && b > a && (master.currentTime >= b || master.currentTime < a)) {
      transport.currentTime = a;
      return;
    }
    if (master.currentTime >= duration) {
      finish();
      return;
    }
    if (!peer || peer.seeking || master.paused) return;
    const drift = master.currentTime - peer.currentTime;
    if (Math.abs(drift) > 0.08) align();
    if (peer.paused && !peer.ended) peer.play().catch(report);
  }
  function report(error) {
    if (!disposed && error.name !== "AbortError") {
      pause();
      fail(error);
    }
  }
  const transport = {
    tracks,
    duration,
    pause,
    sync,
    get currentTime() {
      return Math.min(master.currentTime, duration);
    },
    set currentTime(time) {
      const t = Math.max(0, Math.min(time, duration));
      tracks.forEach((el) => {
        timestamps.set(el, null);
        el.currentTime = t;
      });
    },
    get paused() {
      return master.paused;
    },
    get seeking() {
      return tracks.some((el) => el.seeking);
    },
    get playbackRate() {
      return master.playbackRate;
    },
    set playbackRate(rate) {
      tracks.forEach((el) => (el.playbackRate = rate));
    },
    get audible() {
      return audible;
    },
    set audible(i) {
      audible = i;
      tracks.forEach((el) => (el.muted = true));
      tracks[i].muted = false;
    },
    frames() {
      return tracks.map((el) => ({
        time: el.currentTime,
        frameTime: presented(el),
        seeking: el.seeking,
      }));
    },
    frameTime(i) {
      return presented(tracks[i]);
    },
    async play() {
      const { a, b, loop } = interval();
      if (loop && (master.currentTime < a || master.currentTime >= b))
        transport.currentTime = a;
      else if (master.currentTime >= duration) transport.currentTime = 0;
      align();
      try {
        await Promise.all(tracks.map((el) => el.play()));
      } catch (err) {
        report(err);
      }
    },
    remove() {
      disposed = true;
      tracks.forEach(discard);
    },
  };
  tracks.forEach((el) => {
    el.onpause = el.onplay = el.onseeked = paint;
    el.onerror = () => report(Error("再生できない形式です"));
    el.onended = () => {
      if (disposed || !el.ended) return;
      const { a, b, loop } = interval();
      if (loop && b > a) {
        transport.currentTime = a;
        transport.play();
      } else finish();
    };
  });
  master.ontimeupdate = () => {
    if (!master.paused) sync();
  };
  transport.audible = 0;
  return transport;
}

// Use a native looping element for short excerpts so background tabs can
// keep playing their selection even when requestAnimationFrame is suspended.
export function audioTransport(
  tracks,
  index,
  version,
  { paint, fail, interval },
) {
  let full = tracks[index],
    clip = null,
    start = 0,
    end = 0;
  const active = () => clip || full;
  function releaseClip() {
    if (clip) discard(clip);
    clip = null;
  }
  function listen(el) {
    el.onpause = el.onplay = el.onseeked = paint;
    el.onerror = () =>
      fail(
        el === clip ? "区間の読み込みに失敗しました" : "再生できない形式です",
      );
    el.onended = () => {
      if (active() !== el || !el.ended) return;
      const { a, b, loop } = interval();
      if (loop && b > a) {
        transport.currentTime = a;
        transport.play().catch(fail);
      }
    };
  }
  function configure(t) {
    const { a, b, loop } = interval();
    full.loop = loop && a === 0 && b === full.duration;
    if (loop && b > a && !full.loop && b - a <= 300) {
      start = a;
      end = b;
      clip = new Audio();
      clip.loop = true;
      listen(clip);
      clip.src =
        "loop.wav?track=" + index + "&a=" + a + "&b=" + b + "&v=" + version;
      clip.playbackRate = full.playbackRate;
    }
    transport.currentTime = t;
  }
  const transport = {
    tracks,
    get currentTime() {
      return clip ? start + clip.currentTime : full.currentTime;
    },
    set currentTime(t) {
      if (clip) clip.currentTime = t >= start && t < end ? t - start : 0;
      else full.currentTime = Math.min(t, full.duration);
    },
    get paused() {
      return active().paused;
    },
    get duration() {
      return full.duration;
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
      releaseClip();
      tracks.forEach(discard);
    },
    refresh(next = index) {
      const t = transport.currentTime,
        resume = !transport.paused,
        rate = full.playbackRate;
      active().pause();
      releaseClip();
      index = next;
      full = tracks[index];
      full.playbackRate = rate;
      configure(t);
      if (resume) transport.play().catch(fail);
    },
    async play() {
      const el = active();
      try {
        await el.play();
      } catch (err) {
        if (el === active() && err.name !== "AbortError") throw err;
      }
    },
  };
  for (const el of tracks) {
    listen(el);
    el.ontimeupdate = () => {
      const { a, b, loop } = interval();
      if (active() === el && loop && b > a && el.currentTime >= b)
        el.currentTime = a;
    };
  }
  configure(full.currentTime);
  return transport;
}
