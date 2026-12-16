---
name: author-lesson
description: Write or fix ONE explainer video as a stem-video-harness lesson (Python DSL or YAML spec), iterating on stills until the layout is clean. Use when asked to write lesson lNN, turn an outline entry into a video, or rebuild a recorded lecture's visuals.
---

# Author one lesson

Read first: `CLAUDE.md` (rules), `docs/authoring.md` (method), `stemvid/prompts/spec_reference.md` (every element
and beat option), and the approved reference lessons `examples/binary-search/lessons/l01.py` (generated narration)
and `examples/ohms-law/lessons/l01.yaml` (original narration).

1. Read the outline entry and every cited source page in `work/sources/<name>/pNNN.txt`; open the PNG of any page
   with a figure. Note the course's notation.
2. Choose the format: Python (`lessons/lNN.py`) when values are computed (import from `solvers.py`), YAML when
   everything is static. Original-narration lessons: run `stemvid cues <lecture>` and anchor each beat with `at=`
   to the cue where the narration starts talking about that picture; never change the audio or captions.
3. Plan scenes (each a chapter) as: why we need it -> the idea -> the mechanism shown on a tiny example, step by
   step -> the edge case students miss -> exam checklist. When the slide has a meaningful figure, show it with
   `SlideImage` and highlight the exact region being discussed, then rebuild it as your own animated diagram.
4. `stemvid stills lNN`. Fix every warning. Then Read every `out/lNN/sheet*.jpg` and at least 4 full stills.
   Check: does each beat's caption describe what is on screen *in that beat*? Is the highlight on the thing being
   talked about? Anything cramped, overlapping, unreadable at phone size? Repeat until clean.
5. Report: file path, beats, estimated minutes, scenes, which values came from which solver call, anything derived by
   hand or uncertain, and any error you found in the source material.

Never edit `stemvid/` or other lessons. A missing kind of drawing: subclass `El` in your lesson file.
