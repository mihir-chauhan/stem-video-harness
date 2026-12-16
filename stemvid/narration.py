"""Timing: when each beat starts and ends, plus the audio track and captions.

generate mode: every beat's text is spoken by the TTS backend; a beat lasts lead + audio + pause, so pictures switch
               exactly when the narration does.
original mode: the lecture's own audio is kept bit-for-bit; beats are anchored to caption cues (`at=`) or times (`t=`);
               a beat lasts until the next beat starts. Captions are the original ones.
"""
from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from stemvid.captions import read_vtt, sentence_cues
from stemvid.speech import speakable
from stemvid.tts import SR, CachedTTS, get_backend

LEAD = 0.12  # silence before each beat's speech (s)


@dataclass
class Timeline:
    mode: str
    starts: list
    ends: list
    duration: float
    captions: list = field(default_factory=list)
    audio: Path | None = None  # wav (generate) or the original media file (original)
    audio_codec: str | None = None

    def chapters(self, lesson):
        return [(self.starts[i], title) for i, title in lesson.chapters]


def mode_of(lesson):
    return "original" if getattr(lesson, "narration", None) else "generate"


def estimate(lesson, project):
    """Quick timing without TTS (2.6 words/s) for stills and planning."""
    starts, ends, t = [], [], 0.0
    for b in lesson.beats:
        words = len(speakable(b["spoken"] or b["text"], project.cfg["pronounce"], project.cfg["spell_out"]).split())
        d = LEAD + words / 2.6 + b["pause"]
        starts.append(t)
        ends.append(t + d)
        t += d
    return Timeline("estimate", starts, ends, t)


def generate(lesson, project, out: Path, log=print) -> Timeline:
    import soundfile as sf

    tts = CachedTTS(get_backend(project.cfg["tts"]), project.cache / "tts")
    chunks, starts, ends, caps, t = [], [], [], [], 0.0
    for i, b in enumerate(lesson.beats):
        spoken = speakable(b["spoken"] or b["text"], project.cfg["pronounce"], project.cfg["spell_out"])
        a = tts(spoken)
        if i and i % 20 == 0:
            log(f"  narration {i}/{len(lesson.beats)}")
        piece = np.concatenate([np.zeros(int(LEAD * SR), np.float32), a, np.zeros(int(b["pause"] * SR), np.float32)])
        d = len(piece) / SR
        chunks.append(piece)
        starts.append(t)
        ends.append(t + d)
        caps += sentence_cues(b["text"], t + LEAD, len(a) / SR)
        t += d
    wav = out / "narration.wav"
    sf.write(wav, np.concatenate(chunks), SR)
    return Timeline("generate", starts, ends, t, caps, wav, "pcm")


def probe(path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"ffprobe failed on {path}: {r.stderr[-400:]}")
    return json.loads(r.stdout)


def original(lesson, project) -> Timeline:
    nar = lesson.narration
    media = project.root / nar["media"]
    if not media.resolve().is_relative_to(project.root):
        raise ValueError(f"narration media must be inside the project folder: {nar['media']}")
    if not media.exists():
        raise FileNotFoundError(f"narration media not found: {media}")
    capfile = nar.get("captions") or str(Path(nar["media"]).with_suffix(".vtt"))
    cpath = project.root / capfile
    if not cpath.exists():
        alt = project.work / "captions" / (Path(nar["media"]).stem + ".vtt")
        if alt.exists():
            cpath = alt
        else:
            raise FileNotFoundError(f"captions not found: {cpath} (put a .vtt next to the media or run `stemvid ingest` to transcribe)")
    if not cpath.resolve().is_relative_to(project.root):
        raise ValueError(f"captions must be inside the project folder: {capfile}")
    cues = read_vtt(cpath)
    info = probe(media)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    if a is None:
        raise ValueError(f"{media} has no audio stream")
    dur = float(a.get("duration") or info["format"]["duration"])
    starts = []
    for i, b in enumerate(lesson.beats):
        if b["t"] is not None:
            s = float(b["t"])
        elif b["at"] is not None:
            if not 0 <= int(b["at"]) < len(cues):
                raise ValueError(f"beat {i}: cue index {b['at']} out of range (0..{len(cues) - 1})")
            s = cues[int(b["at"])]["start"]
        elif i == 0:
            s = 0.0
        else:
            raise ValueError(f"beat {i} ({b['text'][:40]!r}): original-narration beats need at= (cue index) or t= (seconds)")
        if i == 0 and s > 0.05:
            raise ValueError(f"beat 0 is anchored at {s:.2f}s but the first beat must start at 0 (drop its at/t, or add an opening beat)")
        starts.append(0.0 if i == 0 else s)
    for i in range(1, len(starts)):
        if starts[i] <= starts[i - 1]:
            raise ValueError(f"beat {i} starts at {starts[i]:.2f}s, not after beat {i - 1} ({starts[i - 1]:.2f}s): anchors must increase")
    if starts[-1] >= dur:
        raise ValueError(f"last beat starts at {starts[-1]:.2f}s, after the audio ends ({dur:.2f}s)")
    ends = starts[1:] + [dur]
    return Timeline("original", starts, ends, dur, cues, media, a.get("codec_name"))


def timeline(lesson, project, out, log=print) -> Timeline:
    return original(lesson, project) if mode_of(lesson) == "original" else generate(lesson, project, out, log)
