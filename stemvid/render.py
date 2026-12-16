"""Compose frames, lint layouts, write stills / contact sheets, and assemble the final video with FFmpeg."""
from __future__ import annotations

import hashlib
import json
import math
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

from stemvid import narration as nar
from stemvid import theme as th
from stemvid.captions import stamp, write_vtt
from stemvid.theme import BODY_BOTTOM, BODY_BOTTOM_TERM, BODY_TOP, H, W, fit, font
from stemvid.theme import text_width as tw


class Ctx:
    """What an element knows while drawing: time within its beat, the beat length, how to resolve source images."""

    def __init__(self, project, t=0.0, dur=1.0, still_final=False, warnings=None, beat=None):
        self.project, self.t, self.dur, self.still_final, self.beat = project, t, dur, still_final, beat
        self.warnings = warnings if warnings is not None else []

    def warn(self, msg):
        tag = f"beat {self.beat}: {msg}" if self.beat is not None else msg
        if tag not in self.warnings:
            self.warnings.append(tag)

    def resolve(self, ref):
        return self.project.resolve(ref)


def is_animated(beat):
    return any(getattr(e, "animated", False) for e in beat["els"])


def compose(lesson, project, i, t=None, dur=1.0, progress=0.0, warnings=None, lint=False):
    """Frame for beat i at time t seconds into the beat. t=None = the beat's settled (final) state."""
    th.use_theme(project.theme)
    T = th.THEME
    b = lesson.beats[i]
    ctx = Ctx(project, t or 0.0, dur, still_final=t is None, warnings=warnings, beat=i)
    im = Image.new("RGB", (W, H), T.bg)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 8), fill="#e5e7eb")
    d.rectangle((0, 0, int(W * progress), 8), fill=T.accent)
    short = project.cfg["course"].get("short") or project.cfg["course"].get("title", "")
    crumb = f"{short}  ›  {lesson.title}" if short else lesson.title
    fc, lc, _ = fit(d, crumb, W - 96 - (tw(d, b["ref"], font(22)) + 200 if b["ref"] else 0), 30, 22, True)
    d.text((48, 22), lc[0], font=fc, fill=T.muted)
    if b["ref"]:
        r = f"{project.cfg['labels']['source']}: {b['ref']}"
        f = font(22)
        d.text((W - 48 - tw(d, r, f), 22), r, font=f, fill=T.muted)
    f, ls, _ = fit(d, b["scene"], W - 96, 50, 40, True, warn=ctx.warn, who="scene title")
    d.text((48, 56), ls[0], font=f, fill=T.ink)
    if len(ls) > 1:
        ctx.warn(f"scene title too long: {b['scene']!r}")
    d.line((48, 112, W - 48, 112), fill=T.rule, width=2)
    bottom = BODY_BOTTOM_TERM if b["term"] else BODY_BOTTOM
    boxes = []
    for e in b["els"]:
        e.draw(im, d, ctx)
        d = ImageDraw.Draw(im)
        if lint:
            bb = e.bbox()
            if bb:
                if bb[0] < 20 or bb[2] > W - 20 or bb[1] < BODY_TOP - 4 or bb[3] > bottom + 2:
                    ctx.warn(f"{e.id} outside body area {tuple(int(v) for v in bb)} (bottom {bottom})")
                if not e.overlay:
                    boxes.append((e.id, bb))
    for a in range(len(boxes)):
        for c in range(a + 1, len(boxes)):
            (ia, ra), (ic, rc) = boxes[a], boxes[c]
            ox = min(ra[2], rc[2]) - max(ra[0], rc[0])
            oy = min(ra[3], rc[3]) - max(ra[1], rc[1])
            if ox > 6 and oy > 6:
                ctx.warn(f"{ia} overlaps {ic} by {int(ox)}x{int(oy)}")
    if b["term"]:
        name, defin = b["term"]
        r = (40, 784, W - 40, 884)
        d.rounded_rectangle(r, radius=16, fill="#ffffff", outline=T.term_border, width=3)
        nw = min(330, max(160, tw(d, name, font(30, True)) + 10))
        f2, l2, lh2 = fit(d, name, nw - 10, 80, 30, True, warn=ctx.warn, who="term")
        y = r[1] + (100 - len(l2) * lh2) / 2
        for ln in l2:
            d.text((r[0] + 24, y), ln, font=f2, fill=T.term_name)
            y += lh2
        d.line((r[0] + 34 + nw, r[1] + 14, r[0] + 34 + nw, r[3] - 14), fill=T.rule, width=3)
        f3, l3, lh3 = fit(d, defin, r[2] - r[0] - nw - 80, 84, 28, warn=ctx.warn, who="term definition")
        y = r[1] + (100 - len(l3) * lh3) / 2
        for ln in l3:
            d.text((r[0] + 54 + nw, y), ln, font=f3, fill=T.ink)
            y += lh3
    return im


def contact_sheets(paths, out_dir, prefix="sheet", per=24, cols=4, scale=0.25):
    out = []
    w, h = int(W * scale), int(H * scale)
    for k in range(0, len(paths), per):
        group = paths[k:k + per]
        rows = math.ceil(len(group) / cols)
        S = Image.new("RGB", (cols * w, rows * (h + 26)), "white")
        dd = ImageDraw.Draw(S)
        for j, p in enumerate(group):
            x, y = (j % cols) * w, (j // cols) * (h + 26)
            S.paste(Image.open(p).resize((w, h), Image.LANCZOS), (x, y + 26))
            dd.text((x + 4, y + 2), Path(p).stem, font=font(18, True), fill="black")
        o = Path(out_dir) / f"{prefix}{k // per:02d}.jpg"
        S.save(o, quality=85)
        out.append(o)
    return out


def _canon(x):
    """Order-independent, process-independent representation (sets of strings hash differently per process)."""
    if isinstance(x, dict):
        return sorted((repr(_canon(k)), _canon(v)) for k, v in x.items())
    if isinstance(x, (set, frozenset)):
        return sorted(repr(_canon(v)) for v in x)
    if isinstance(x, (list, tuple)):
        return [_canon(v) for v in x]
    if hasattr(x, "__dict__") and not isinstance(x, type):
        return [type(x).__name__, _canon({k: v for k, v in vars(x).items() if not k.startswith("_")})]
    return repr(x)


def fingerprint(lesson, project):
    """Hash of everything that decides the video: every beat (text, timing anchors, element state) and the settings
    that change pixels or voice. verify compares it with the render's, so a lesson edited after rendering fails."""
    beats = [{k: v for k, v in b.items()} for b in lesson.beats]
    cfg = {k: project.cfg[k] for k in ("course", "theme", "labels", "tts", "pronounce", "spell_out", "render")}
    cfg["tts"] = {k: v for k, v in cfg["tts"].items() if k != "models_dir"}
    extra = [getattr(lesson, "narration", None), lesson.checklist_items, lesson.title]
    return hashlib.sha256(repr(_canon([beats, cfg, extra])).encode()).hexdigest()[:16]


def transcript_text(lesson, starts=None):
    lines = []
    for i, b in enumerate(lesson.beats):
        head = f"[{stamp(starts[i])}]" if starts else f"[{i:03d}]"
        lines.append(f"{head} ({b['scene']}) {b['text']}")
    return "\n".join(lines) + "\n"


def stills(lesson, project, log=print):
    """One PNG per beat (settled state) + contact sheets + layout lint. No audio, fast: the authoring loop."""
    out = project.out(lesson.id)
    st = out / "stills"
    st.mkdir(parents=True, exist_ok=True)
    for f in st.glob("*.png"):
        f.unlink()
    tl = nar.original(lesson, project) if nar.mode_of(lesson) == "original" else nar.estimate(lesson, project)
    warnings, paths = [], []
    for i in range(len(lesson.beats)):
        im = compose(lesson, project, i, None, tl.ends[i] - tl.starts[i], tl.ends[i] / tl.duration, warnings, lint=True)
        p = st / f"b{i:03d}.png"
        im.save(p)
        paths.append(p)
    sheets = contact_sheets(paths, out)
    (out / "transcript.txt").write_text(transcript_text(lesson))
    rep = dict(id=lesson.id, beats=len(lesson.beats), scenes=len(lesson.chapters), est_minutes=round(tl.duration / 60, 1),
               mode=nar.mode_of(lesson), warnings=warnings, sheets=[str(s.relative_to(project.root)) for s in sheets])
    (out / "lint.json").write_text(json.dumps(rep, indent=1))
    return rep


def _ffmpeg(args, timeout=3600):
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y"] + [str(a) for a in args], capture_output=True, text=True, timeout=timeout)
    if r.returncode:
        raise RuntimeError(f"ffmpeg failed: {r.stderr[-1500:]}")


def frame_plan(tl, fps):
    """Per beat [first_frame, end_frame) in output frame units, so every beat change lands on a frame boundary."""
    return [(round(s * fps), max(round(s * fps) + 1, round(e * fps))) for s, e in zip(tl.starts, tl.ends)]


def frame_at(lesson, project, tl, fps, k, plan=None, cache=None):
    """The exact picture the renderer puts at output frame k (used by render and by verify)."""
    plan = plan or frame_plan(tl, fps)
    i = next(j for j, (a, b) in enumerate(plan) if a <= k < b) if k < plan[-1][1] else len(plan) - 1
    b = lesson.beats[i]
    dur = (plan[i][1] - plan[i][0]) / fps
    progress = min(1.0, (k + 1) / fps / tl.duration)
    if is_animated(b):
        return compose(lesson, project, i, (k - plan[i][0]) / fps, dur, progress), i
    key = (i, "still")
    if cache is not None and key in cache:
        return cache[key], i
    im = compose(lesson, project, i, None, dur, plan[i][1] / fps / tl.duration)
    if cache is not None:
        cache[key] = im
    return im, i


def render(lesson, project, log=print):
    out = project.out(lesson.id)
    out.mkdir(parents=True, exist_ok=True)
    fr = out / "frames"
    shutil.rmtree(fr, ignore_errors=True)
    fr.mkdir()
    rc = project.cfg["render"]
    fps = int(rc["fps"])
    log(f"{lesson.id}: timing ({nar.mode_of(lesson)} narration)")
    tl = nar.timeline(lesson, project, out, log)
    plan = frame_plan(tl, fps)
    total_frames = plan[-1][1]
    # frame list for the concat demuxer: (image, n_frames); identical consecutive frames are merged
    seq, warnings, prev_still, prev_hash = [], [], None, None
    st = out / "stills"
    st.mkdir(exist_ok=True)
    for f in st.glob("*.png"):
        f.unlink()

    def emit(im, n, name):
        nonlocal prev_hash
        h = hashlib.md5(im.tobytes()).hexdigest()
        if seq and h == prev_hash:
            seq[-1][1] += n
            return
        p = fr / f"{name}.png"
        im.save(p, compress_level=1)
        seq.append([p, n])
        prev_hash = h

    log(f"{lesson.id}: drawing {len(lesson.beats)} beats, {total_frames} frames at {fps} fps")
    for i, b in enumerate(lesson.beats):
        a, z = plan[i]
        n = z - a
        dur = n / fps
        final = compose(lesson, project, i, None, dur, z / fps / tl.duration, warnings, lint=True)
        final.save(st / f"b{i:03d}.png")
        if is_animated(b):
            for k in range(a, z):
                im = compose(lesson, project, i, (k - a) / fps, dur, (k + 1) / fps / tl.duration)
                emit(im, 1, f"b{i:03d}_{k:06d}")
            prev_still = None
            continue
        if rc.get("crossfade", True) and prev_still is not None and n > 4 and not b["chapter"]:
            for j in (1, 2, 3):
                emit(Image.blend(prev_still, final, j / 4), 1, f"b{i:03d}x{j}")
            n -= 3
        emit(final, n, f"b{i:03d}")
        prev_still = final
    lst = out / "frames.txt"
    with open(lst, "w") as f:
        for p, n in seq:
            f.write(f"file 'frames/{p.name}'\nduration {n / fps:.6f}\n")
        f.write(f"file 'frames/{seq[-1][0].name}'\n")
    vonly = out / "video_only.mp4"
    _ffmpeg(["-f", "concat", "-safe", "0", "-i", lst, "-vf", f"fps={fps},format=yuv420p", "-c:v", "libx264", "-preset", "medium",
             "-crf", str(rc["crf"]), "-g", str(fps * 6), "-an", "-frames:v", str(total_frames), vonly])
    mp4 = out / f"{lesson.id}.mp4"
    if tl.mode == "original" and tl.audio_codec == "aac":
        audio = ["-map", "1:a:0", "-c:a", "copy"]
    else:
        audio = ["-map", "1:a:0", "-c:a", "aac", "-b:a", rc["audio_bitrate"], "-ar", "48000"]
    _ffmpeg(["-i", vonly, "-i", tl.audio, "-map", "0:v"] + audio + ["-c:v", "copy", "-t", f"{tl.duration:.3f}", "-movflags", "+faststart", mp4])
    vonly.unlink()
    shutil.rmtree(fr)
    lst.unlink()
    # captions, chapters, transcript, checklist, meta
    write_vtt(out / f"{lesson.id}.vtt", tl.captions)
    chapters = tl.chapters(lesson)
    write_vtt(out / f"{lesson.id}-chapters.vtt",
              [dict(start=s, end=chapters[k + 1][0] if k + 1 < len(chapters) else tl.duration, text=title) for k, (s, title) in enumerate(chapters)])
    if tl.mode == "original":  # the lecture's own words, not the author's beat notes
        (out / "transcript.txt").write_text("".join(f"[{stamp(c['start'])}] {c['text']}\n" for c in tl.captions))
    else:
        (out / "transcript.txt").write_text(transcript_text(lesson, tl.starts))
    if lesson.checklist_items:
        (out / "checklist.md").write_text(f"# {lesson.title}: exam checklist\n\n" + "".join(f"- [ ] {x}\n" for x in lesson.checklist_items))
    if rc.get("hls"):
        hls = out / "hls"
        shutil.rmtree(hls, ignore_errors=True)
        hls.mkdir()
        _ffmpeg(["-i", mp4, "-c", "copy", "-f", "hls", "-hls_time", "6", "-hls_playlist_type", "vod", "-hls_segment_filename", hls / "s%04d.ts", hls / "index.m3u8"])
    meta = dict(id=lesson.id, title=lesson.title, source=lesson.source, blurb=lesson.blurb, mode=tl.mode, fps=fps,
                duration=round(tl.duration, 3), beats=len(lesson.beats),
                beat_times=[[round(s, 3), round(e, 3)] for s, e in zip(tl.starts, tl.ends)],
                chapters=[[round(s, 3), t] for s, t in chapters], checklist=lesson.checklist_items,
                audio_source=str(Path(tl.audio).relative_to(project.root)) if tl.mode == "original" else "narration.wav",
                audio_copied=tl.mode == "original" and tl.audio_codec == "aac", fingerprint=fingerprint(lesson, project), warnings=warnings)
    (out / "meta.json").write_text(json.dumps(meta, indent=1))
    log(f"{lesson.id}: {mp4.relative_to(project.root)} {tl.duration / 60:.1f} min, {mp4.stat().st_size / 1e6:.1f} MB, {len(warnings)} layout warnings")
    return meta
