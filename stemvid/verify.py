"""Check a rendered lesson against its own script.

1. Sync: for every beat long enough, decode the video frame 0.8 s after the beat starts and 0.3 s before it ends and
   check it matches the frame the engine draws for that moment, and is closer to it than to the neighbouring beats.
2. Streams: video and audio durations agree with the planned timeline (within 0.15 s).
3. Audio: generate mode = no beat's narration is silent; original mode = the audio bitstream is bit-identical to
   the source lecture (when it was AAC and copied) and the duration is unchanged.
4. Captions + chapters: parse, are in order, stay inside the video, one chapter per scene.
Writes out/<id>/verify.json; returns the result dict (ok = no failures).
"""
from __future__ import annotations

import hashlib
import json
import subprocess

import numpy as np
from PIL import Image

from stemvid import render as R
from stemvid.captions import read_vtt
from stemvid.narration import Timeline, probe

SIZE = (400, 225)


def decode_frame(mp4, t):
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{t:.3f}", "-i", str(mp4), "-frames:v", "1", "-vf",
                          f"scale={SIZE[0]}:{SIZE[1]}", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    if len(raw) < SIZE[0] * SIZE[1]:
        return None
    return np.frombuffer(raw[: SIZE[0] * SIZE[1]], np.uint8).reshape(SIZE[1], SIZE[0]).astype(np.float32)


def small(im):
    return np.asarray(im.convert("L").resize(SIZE, Image.BILINEAR), np.float32)


def tile_err(a, b, tile=6):
    """Largest mean abs difference over 6x6 blocks (of the 400x225 thumbnail): catches a small local change (one wrong digit) that a
    whole-frame mean would average away, while staying above video compression noise."""
    h, w = (a.shape[0] // tile) * tile, (a.shape[1] // tile) * tile
    d = np.abs(a[:h, :w] - b[:h, :w]).reshape(h // tile, tile, w // tile, tile).mean(axis=(1, 3))
    return float(d.max())


def audio_sha(path):
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-map", "0:a:0", "-c", "copy", "-f", "adts", "-"],
                         capture_output=True, check=True).stdout
    return hashlib.sha256(raw).hexdigest()


def verify(lesson, project, tol=8.0, tile_tol=32.0):
    out = project.out(lesson.id)
    meta = json.loads((out / "meta.json").read_text())
    mp4 = out / f"{lesson.id}.mp4"
    fps = meta["fps"]
    starts = [s for s, _ in meta["beat_times"]]
    ends = [e for _, e in meta["beat_times"]]
    tl = Timeline(meta["mode"], starts, ends, meta["duration"])
    plan = R.frame_plan(tl, fps)
    fails, checked = [], 0
    if len(lesson.beats) != meta["beats"] or meta.get("fingerprint") != R.fingerprint(lesson, project):
        fails.append("the lesson (or course.yaml) changed since this video was rendered: run `stemvid render` again")
        return _finish(out, lesson, dict(fails=fails, checked=0))
    info = probe(mp4)
    durs = {s["codec_type"]: float(s["duration"]) for s in info["streams"] if "duration" in s}
    if abs(durs.get("video", 0) - durs.get("audio", -9)) > 0.15:
        fails.append(f"stream durations differ: {durs}")
    if abs(durs.get("audio", 0) - meta["duration"]) > 0.15:
        fails.append(f"audio {durs.get('audio')} s vs planned {meta['duration']} s")
    cache = {}
    reps = {}

    def rep(i):  # a representative expected frame for beat i (its middle)
        if i not in reps:
            k = (plan[i][0] + plan[i][1]) // 2
            reps[i] = small(R.frame_at(lesson, project, tl, fps, k, plan, cache)[0])
        return reps[i]

    for i in range(len(lesson.beats)):
        if ends[i] - starts[i] < 1.4:
            continue
        for t in (starts[i] + 0.8, ends[i] - 0.3):
            k = int(t * fps + 1e-6)
            got = decode_frame(mp4, (k + 0.5) / fps)
            if got is None:
                fails.append(f"beat {i}: no frame decoded at {t:.2f}s")
                continue
            # animated beats move every frame: allow one frame (1/fps s) of decode/mux jitter, far below visible sync error
            ks = [k] + ([j for j in (k - 1, k + 1) if plan[i][0] <= j < plan[i][1]] if R.is_animated(lesson.beats[i]) else [])
            cands = []
            for j in ks:
                want = small(R.frame_at(lesson, project, tl, fps, j, plan, cache)[0])
                cands.append((float(np.abs(got - want).mean()), tile_err(got, want)))
            err, terr = min(cands, key=lambda c: (c[1], c[0]))
            checked += 1
            if err > tol or terr > tile_tol:
                fails.append(f"beat {i} at {t:.1f}s differs from the engine frame (mean abs {err:.1f}, worst tile {terr:.1f})")
            for j in (i - 1, i + 1):
                if 0 <= j < len(lesson.beats):
                    other = float(np.abs(got - rep(j)).mean())
                    if other + 0.01 < err:
                        fails.append(f"beat {i} at {t:.1f}s looks like beat {j} ({other:.1f} < {err:.1f})")
    if meta["mode"] == "generate":
        import soundfile as sf

        a, sr = sf.read(out / "narration.wav")
        quiet = [i for i in range(len(starts)) if len(seg := a[int((starts[i] + 0.15) * sr):int((ends[i] - 0.4) * sr)])
                 and float(np.sqrt((seg ** 2).mean())) < 0.005]
        if quiet:
            fails.append(f"silent narration in beats {quiet}")
    else:
        src = project.root / meta["audio_source"]
        if meta.get("audio_copied"):
            if audio_sha(src) != audio_sha(mp4):
                fails.append("audio bitstream differs from the source lecture")
        sd = float(probe(src)["format"]["duration"])
        if abs(sd - durs.get("audio", 0)) > 0.15:
            fails.append(f"audio duration {durs.get('audio')} s vs source {sd} s")
    for name in (f"{lesson.id}.vtt", f"{lesson.id}-chapters.vtt"):
        cues = read_vtt(out / name)
        if not cues:
            fails.append(f"{name}: no cues")
            continue
        if any(c["end"] < c["start"] for c in cues) or cues[-1]["end"] > meta["duration"] + 0.5:
            fails.append(f"{name}: cue times out of order or past the end")
    if len(read_vtt(out / f"{lesson.id}-chapters.vtt")) != len(lesson.chapters):
        fails.append("chapter count differs from the number of scenes")
    return _finish(out, lesson, dict(fails=fails, checked=checked, durations=durs, planned=meta["duration"]))


def _finish(out, lesson, res):
    res = dict(id=lesson.id, beats=len(lesson.beats), frames_checked=res.pop("checked"), **res)
    if res["frames_checked"] == 0 and not res["fails"]:
        res["fails"].append("no beat is long enough (1.4 s) to check sync: nothing was verified")
    res["ok"] = not res["fails"]
    (out / "verify.json").write_text(json.dumps(res, indent=1))
    return res
