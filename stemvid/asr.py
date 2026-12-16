"""Speech recognition: transcribe lecture audio to captions, and check generated narration was spoken as written.

Backend: whisper.cpp (`brew install whisper-cpp`, or build it), model e.g. ggml-small.en.bin from
https://huggingface.co/ggerganov/whisper.cpp . Set `asr.model` in course.yaml or STEMVID_WHISPER_MODEL.
"""
from __future__ import annotations

import difflib
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def number_words(n: int) -> list[str]:
    """0..999,999,999 as spoken words (no 'and'), so '42' in a script matches 'forty two' heard, and vice versa."""
    if n < 20:
        return [ONES[n]]
    if n < 100:
        return [TENS[n // 10]] + ([ONES[n % 10]] if n % 10 else [])
    if n < 1000:
        return [ONES[n // 100], "hundred"] + (number_words(n % 100) if n % 100 else [])
    if n < 1_000_000:
        return number_words(n // 1000) + ["thousand"] + (number_words(n % 1000) if n % 1000 else [])
    return number_words(n // 1_000_000) + ["million"] + (number_words(n % 1_000_000) if n % 1_000_000 else [])


def model_path(cfg):
    m = cfg.get("model") or os.environ.get("STEMVID_WHISPER_MODEL")
    if not m:
        raise RuntimeError("no ASR model: set asr.model in course.yaml or STEMVID_WHISPER_MODEL (a whisper.cpp ggml .bin)")
    p = Path(os.path.expanduser(m))
    if not p.exists():
        raise FileNotFoundError(f"ASR model not found: {p}")
    return p


def available(cfg):
    b = cfg.get("binary", "whisper-cli")
    if not shutil.which(b):
        return False, f"{b} not found (brew install whisper-cpp)"
    try:
        model_path(cfg)
    except Exception as e:
        return False, str(e)
    return True, "ok"


def transcribe(media, out_vtt, cfg, threads=4):
    """media -> WebVTT with segment-level cues."""
    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / "a.wav"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(media), "-ar", "16000", "-ac", "1", str(wav)], check=True)
        base = Path(d) / "out"
        subprocess.run([cfg.get("binary", "whisper-cli"), "-m", str(model_path(cfg)), "-t", str(threads), "-np", "-ovtt", "-of", str(base), "-f", str(wav)],
                       check=True, capture_output=True)
        shutil.copyfile(base.with_suffix(".vtt"), out_vtt)
    return out_vtt


def transcribe_text(wav, cfg, threads=3):
    r = subprocess.run([cfg.get("binary", "whisper-cli"), "-m", str(model_path(cfg)), "-t", str(threads), "-np", "-nt", "-f", str(wav)],
                       capture_output=True, text=True, check=True)
    return r.stdout


def norm(s):
    s = re.sub(r"(?<=\d),(?=\d{3})", "", s.lower().replace("-", " "))
    out = []
    for x in re.sub(r"[^a-z0-9' ]", " ", s).split():
        out += number_words(int(x)) if x.isdigit() and len(x) <= 9 else [x.replace("'", "")]
    return out


def word_diff(ref, hyp):
    """(match ratio, [(script words, heard words)]) ignoring case, punctuation, digits-vs-words and spacing."""
    r, h = norm(ref), norm(hyp)
    sm = difflib.SequenceMatcher(None, r, h, autojunk=False)
    matched = sum(b.size for b in sm.get_matching_blocks())
    diffs = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        a, b = " ".join(r[i1:i2]), " ".join(h[j1:j2])
        if a.replace(" ", "") != b.replace(" ", ""):
            diffs.append((a, b))
    return matched / max(1, len(r)), diffs


def check_narration(lesson, project, chunk_s=40):
    """Generate mode: transcribe the narration in ~40 s chunks and diff against the spoken script."""
    import json

    from stemvid.speech import speakable

    out = project.out(lesson.id)
    meta = json.loads((out / "meta.json").read_text())
    bt = [s for s, _ in meta["beat_times"]] + [meta["duration"]]
    n = len(lesson.beats)
    chunks, i = [], 0
    while i < n:
        j = i + 1
        while j < n and bt[j + 1] - bt[i] < chunk_s:
            j += 1
        chunks.append((i, j))
        i = j
    tot_r = tot_m = 0
    found = []

    def spoken(beats):
        return " ".join(speakable(x["spoken"] or x["text"], project.cfg["pronounce"], project.cfg["spell_out"]) for x in beats)

    def heard(d, a, b):
        seg = Path(d) / "seg.wav"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{bt[a]:.3f}", "-t", f"{bt[b] - bt[a]:.3f}", "-i",
                        str(out / "narration.wav"), "-ar", "16000", "-ac", "1", str(seg)], check=True)
        return transcribe_text(seg, project.cfg["asr"])

    with tempfile.TemporaryDirectory() as d:
        for a, b in chunks:
            ref = spoken(lesson.beats[a:b])
            ratio, diffs = word_diff(ref, heard(d, a, b))
            if diffs and b - a > 1:
                # Whisper drops or garbles words in long chunks; re-check each beat alone and keep what persists.
                parts = [(k, spoken(lesson.beats[k:k + 1]), word_diff(spoken(lesson.beats[k:k + 1]), heard(d, k, k + 1))) for k in range(a, b)]
                nw = sum(len(norm(r)) for _, r, _ in parts)
                ratio = sum(len(norm(r)) * res[0] for _, r, res in parts) / max(1, nw)
                diffs = [(k, x, y) for k, _, (_, ds) in parts for x, y in ds]
            else:
                diffs = [(a, x, y) for x, y in diffs]
            nw = len(norm(ref))
            tot_r += nw
            tot_m += ratio * nw
            found += [dict(beats=str(k), script=x, heard=y) for k, x, y in diffs]
    res = dict(id=lesson.id, words=tot_r, match=round(tot_m / max(1, tot_r), 3), diffs=found)
    (out / "asr.json").write_text(json.dumps(res, indent=1))
    return res
