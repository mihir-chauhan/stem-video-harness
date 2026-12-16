# Quality checks

| check | command | passes when | catches |
|---|---|---|---|
| layout lint | `stemvid stills ID` | `warnings: []` | overlaps, off-canvas, text that won't fit at 22 px, too-wide code lines, off-screen tags |
| contact sheets | Read `out/ID/sheet*.jpg` | a person/agent sees nothing wrong | narration ahead of the picture, wrong highlight, clutter |
| A/V sync + integrity | `stemvid verify ID` | `"ok": true` | a render older than its lesson, picture not matching its beat, stream length mismatch, silent narration, changed lecture audio, broken captions/chapters |
| pronunciation | `stemvid asr-check ID` | match >= 0.97, each diff explained | jargon the voice mangles, dropped words |
| fact-check | agent `fact-checker` | `VERDICT: PASS` | wrong results, wrong claims, undefined jargon, missing steps |
| frame review | agent `frame-reviewer` | `VERDICT: PASS` | phone legibility, static stretches, explanation quality |
| solver tests | `pytest` in the project | green | the numbers behind every computed table |

## How `verify` decides

First it checks the render is not stale: `meta.json` stores a fingerprint of every beat (text, anchors, element
state) and the settings that change pixels or voice (`course.yaml` theme, labels, TTS, pronunciations, render). If the
lesson or config changed since rendering, verify fails and tells you to re-render (`stemvid package` skips such
videos too). The TTS backend is part of the fingerprint, so a render made with `STEMVID_TTS_BACKEND=tone` reads as
stale when verified without it: the voice really is different. This is what catches a single
edited digit: the pixel comparison below works on a 400x225 thumbnail and is not sensitive enough for small text.

Then, for each beat at least 1.4 s long, it decodes the frame 0.8 s after the beat starts and 0.3 s before it ends,
and re-draws what the engine should show at that exact frame. It fails if the mean difference is over 8 (of 255),
if any 6x6 tile of the thumbnail differs by over 32, or if the frame looks more like a neighbouring beat. Animated
beats get one frame of tolerance. On the shipped examples correct frames peak at about 22 on the tile metric, and a
2.5 s timeline shift fails on most beats. `tests/test_pipeline.py` keeps three tamper cases honest: a shifted
picture, an engine-side state change, and an edit to the lesson file after rendering. If no beat is long enough to
check, verify fails rather than passing on nothing.

Original-narration lessons also check that the AAC bitstream in the output hashes identically to the source
lecture's and that durations agree within 0.15 s.

## ASR check notes

The narration is transcribed with whisper.cpp in ~40 s chunks and diffed against the spoken script (case,
punctuation, digits vs number words and spacing are normalised). Chunks with differences are re-transcribed beat
by beat, because Whisper drops words in long chunks; only differences that persist are reported. Real
mispronunciations get a `pronounce:` rule in course.yaml and a re-render.
