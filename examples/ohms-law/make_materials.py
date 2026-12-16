"""Write a synthetic recorded lecture into materials/: lecture.m4a (AAC narration), lecture.vtt (its captions) and
circuits.pdf (two slides). Stands in for a real lecture recording. The lecture voice is made with a TTS backend
(default kokoro; `--tts tone` in CI), but to the pipeline it is just "a recording with captions" to keep bit-for-bit.

Run: python make_materials.py [--tts kokoro|say|espeak|tone]"""
import argparse
import os
import subprocess
from pathlib import Path

import numpy as np
import pymupdf
import soundfile as sf

from stemvid.captions import write_vtt
from stemvid.tts import SR, get_backend

HERE = Path(__file__).resolve().parent
LECTURE = [
    "Today we look at the simplest law in circuits: Ohm's law.",
    "It says the voltage across a resistor equals the current through it times its resistance.",
    "V equals I times R. Voltage is in volts, current in amperes, and resistance in ohms.",
    "Think of voltage as the push, current as the flow, and resistance as how hard the path fights the flow.",
    "Now put two resistors in series, one after the other on the same wire.",
    "The same current has to pass through both of them.",
    "So their resistances simply add. R total equals R one plus R two.",
    "Here is an example. A nine volt battery drives a one kilo-ohm resistor and a two kilo-ohm resistor in series.",
    "The total resistance is three kilo-ohms.",
    "So the current is nine volts divided by three kilo-ohms, which is three milliamps.",
    "The voltage across each resistor is that current times its own resistance: three volts and six volts.",
    "Notice that three plus six is nine. The two drops add back up to the battery voltage.",
    "That is Kirchhoff's voltage law, and it is a quick way to check your answer.",
]
INK, MUTED, BLUE = (0.11, 0.14, 0.19), (0.4, 0.42, 0.46), (0.23, 0.51, 0.96)


def zigzag(page, x0, y, length=120):
    pts = [(x0, y)] + [(x0 + 10 + i * 16.6, y + (-14 if i % 2 == 0 else 14)) for i in range(6)] + [(x0 + length, y)]
    page.draw_polyline(pts, color=INK, width=2)


def slides(path):
    doc = pymupdf.open()
    p = doc.new_page(width=960, height=540)
    p.insert_text((48, 70), "Ohm's law", fontsize=30, fontname="helv", color=INK)
    p.draw_line((48, 86), (912, 86), color=MUTED, width=1)
    p.insert_text((330, 250), "V = I R", fontsize=64, fontname="helv", color=BLUE)
    p.insert_text((200, 340), "V: volts (V)    I: amperes (A)    R: ohms", fontsize=22, fontname="helv", color=INK)
    p.insert_text((200, 380), "Example course material for stem-video-harness (synthetic).", fontsize=14, fontname="helv", color=MUTED)
    p = doc.new_page(width=960, height=540)
    p.insert_text((48, 70), "Resistors in series", fontsize=30, fontname="helv", color=INK)
    p.draw_line((48, 86), (912, 86), color=MUTED, width=1)
    # loop: battery on the left, R1 on top, R2 on the right
    p.draw_line((150, 180), (150, 250), color=INK, width=2)
    p.draw_line((130, 250), (170, 250), color=INK, width=3)  # battery long plate
    p.draw_line((140, 265), (160, 265), color=INK, width=3)  # short plate
    p.draw_line((150, 265), (150, 420), color=INK, width=2)
    p.insert_text((70, 265), "9 V", fontsize=22, fontname="helv", color=INK)
    p.draw_line((150, 180), (300, 180), color=INK, width=2)
    zigzag(p, 300, 180)
    p.insert_text((320, 150), "R1 = 1 kOhm", fontsize=20, fontname="helv", color=INK)
    p.draw_line((420, 180), (600, 180), color=INK, width=2)
    p.draw_line((600, 180), (600, 240), color=INK, width=2)
    zigzag(p, 600, 240)  # drawn horizontally for simplicity, then down
    p.insert_text((610, 290), "R2 = 2 kOhm", fontsize=20, fontname="helv", color=INK)
    p.draw_line((720, 240), (760, 240), color=INK, width=2)
    p.draw_line((760, 240), (760, 420), color=INK, width=2)
    p.draw_line((150, 420), (760, 420), color=INK, width=2)
    p.insert_text((200, 480), "Same current I through both:  R_total = R1 + R2", fontsize=20, fontname="helv", color=INK)
    doc.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tts", default=os.environ.get("STEMVID_TTS_BACKEND", "kokoro"))
    a = ap.parse_args()
    out = HERE / "materials"
    out.mkdir(exist_ok=True)
    tts = get_backend({"backend": a.tts, "voice": "am_michael" if a.tts == "kokoro" else None, "speed": 1.0})
    pieces, cues, t = [], [], 0.0
    for s in LECTURE:
        audio = tts.synth(s)
        gap = np.zeros(int(0.45 * SR), np.float32)
        cues.append(dict(start=t, end=t + len(audio) / SR, text=s))
        pieces += [audio, gap]
        t += (len(audio) + len(gap)) / SR
    wav = out / "lecture.wav"
    sf.write(wav, np.concatenate(pieces), SR)
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(wav), "-c:a", "aac", "-b:a", "96k", "-ar", "48000", str(out / "lecture.m4a")], check=True)
    wav.unlink()
    write_vtt(out / "lecture.vtt", cues)
    slides(out / "circuits.pdf")
    print(f"wrote {out}: lecture.m4a ({t:.1f} s, {len(cues)} cues), lecture.vtt, circuits.pdf")


if __name__ == "__main__":
    main()
