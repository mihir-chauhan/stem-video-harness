# Architecture

Two halves with a hard line between them:

- **Judgment** (Claude Code, through `.claude/skills` and `.claude/agents`): what to teach, in what order, which
  example, what goes on screen when, and whether it is right.
- **Mechanics** (the `stemvid` Python package): turning a lesson into pixels, audio, captions and a site, and proving
  the result matches the lesson. Deterministic, tested, no network, no LLM.

```mermaid
flowchart LR
  M[materials/<br/>PDFs, lectures, notes, URLs] -->|stemvid ingest| W[work/<br/>page text + PNGs<br/>captions, corpus.md]
  W -->|plan-course skill<br/>curriculum-planner| O[outline.yaml]
  O -->|author-lesson skill<br/>lesson-author x N| L[lessons/lNN.py / .yaml]
  S[solvers.py + tests] --> L
  L -->|stemvid stills| ST[stills + contact sheets<br/>layout lint]
  ST -->|Claude reads sheets, fixes| L
  L -->|stemvid render| R[out/lNN/<br/>mp4, vtt, chapters,<br/>transcript, checklist]
  T[TTS backend<br/>kokoro / say / espeak / plugin] --> R
  A[original lecture audio<br/>+ captions] --> R
  R -->|stemvid verify / asr-check| Q{checks pass?}
  R -->|review-lesson skill<br/>fact-checker + frame-reviewer| Q
  Q -->|no: fix lesson| L
  Q -->|yes| P[stemvid package<br/>site/]
```

## The beat model (the core idea)

A lesson is a list of **beats**. A beat = one chunk of narration + a snapshot of the diagram state while it is
spoken. Elements are added to a scene hidden, then shown, highlighted and changed beat by beat
(`S.say(text, show=, hide=, hl=, term=)`). Because each beat's picture is on screen for exactly as long as its
narration, picture and voice are in sync by construction, not by after-the-fact alignment.

Two narration modes fill in the timing:

| mode | beat length | audio | captions |
|---|---|---|---|
| generate | lead + measured TTS audio + pause | TTS per beat, concatenated | sentences of each beat, timed by length |
| original | from its caption cue (`at=`) to the next beat's | the lecture's own file, copied bit-for-bit when AAC | the lecture's own |

## Frames

`render.compose(lesson, project, i, t)` draws beat `i` at `t` seconds into the beat on a 1600x900 canvas: a header
(course, lesson, scene title, source reference), the visible elements, an optional definition bar and a progress
bar. Static beats are drawn once (with a 3-frame crossfade from the previous beat); beats containing animated
elements (`SlideImage` zoom/highlight reveal, `Flow`, `Sequence`, `Tree`) are drawn every frame. Identical
consecutive frames are merged, then FFmpeg encodes H.264 (yuv420p, faststart) and muxes the audio. Every beat
boundary lands on a frame boundary (`frame_plan`).

`verify` first checks the render's fingerprint against the current lesson (a stale video fails), then re-draws the
expected frame for sampled times with the same `frame_at` function and compares it with the decoded video, so a
shifted or mis-assembled timeline fails too.

## Modules

| module | job |
|---|---|
| `elements.py` | drawing kinds: Box, Text, Lines, Code, Cells, Table, Graph, Arrow, Chip, Rect, SlideImage, Flow, Sequence, Stack, Tree |
| `lesson.py` | Lesson / Scene / `say()` beat DSL, checklist scene |
| `spec.py` | YAML/JSON lesson specs -> Lesson; loads Python lessons |
| `project.py` | course.yaml config, folder layout, source image resolution (`name#page`) |
| `ingest.py`, `asr.py` | materials -> page text/images, captions (whisper.cpp), corpus.md; narration ASR check |
| `speech.py`, `tts/` | caption text -> spoken text; TTS backends with an on-disk cache |
| `narration.py` | beat timing for both modes |
| `render.py` | compose, lint, stills, contact sheets, video assembly |
| `verify.py` | sync, streams, audio integrity, captions |
| `package.py`, `site/` | static study site |
| `llm.py`, `prompts/` | optional headless outline/draft through claude -p, the Anthropic API or any command |

## Where this came from

Two working pipelines built for real university courses, generalized:
- a "first principles" series: generated narration, solver-computed worked examples, definition bars, a frame-vs-still
  sync check and an ASR pronunciation check;
- a rebuild of recorded lecture videos: the professor's audio kept bit-for-bit, new animated diagrams anchored to
  caption cues, highlighted regions on the original slides, and audio-identity checks.
Course-specific code, paths and material were removed; only synthetic examples ship.
