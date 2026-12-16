"""WebVTT captions and chapters."""
from __future__ import annotations

import re
from pathlib import Path


def stamp(s: float) -> str:
    ms = max(0, round(s * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}.{ms % 1000:03d}"


def parse_ts(s: str) -> float:
    parts = s.strip().replace(",", ".").split(":")
    if len(parts) == 2:
        parts = ["0"] + parts
    h, m, v = parts
    return int(h) * 3600 + int(m) * 60 + float(v)


def read_vtt(path) -> list[dict]:
    """Cues as [{start, end, text}], sorted. Accepts WebVTT and SRT."""
    raw = Path(path).read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    out = []
    for block in re.split(r"\n\s*\n", raw):
        lines = [ln for ln in block.strip().splitlines() if ln.strip()]
        k = next((i for i, ln in enumerate(lines) if "-->" in ln), None)
        if k is None:
            continue
        a, b = lines[k].split("-->")
        b = b.strip().split(" ")[0]
        text = " ".join(re.sub(r"<[^>]+>", "", ln) for ln in lines[k + 1:]).strip()
        if text:
            out.append(dict(start=parse_ts(a), end=parse_ts(b), text=text))
    out.sort(key=lambda c: c["start"])
    return out


def write_vtt(path, cues) -> None:
    body = ["WEBVTT", ""]
    for c in cues:
        body += [f"{stamp(c['start'])} --> {stamp(c['end'])}", c["text"].replace("-->", "->"), ""]
    Path(path).write_text("\n".join(body), encoding="utf-8")


def sentence_cues(text, start, span):
    """Split one beat's caption text into sentence cues spread over [start, start+span] by character count."""
    from stemvid.speech import sentences

    ss = sentences(text) or [text]
    total = sum(len(s) for s in ss) or 1
    out, t = [], start
    for s in ss:
        e = t + span * len(s) / total
        out.append(dict(start=t, end=e, text=s))
        t = e
    return out
