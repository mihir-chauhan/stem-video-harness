# stem-video-harness: instructions for Claude Code

This repo turns a STEM course's materials into narrated explainer videos. You (Claude) do the parts that need
judgment: plan the curriculum, write each lesson, fact-check it, and look at the frames. The `stemvid` CLI does
everything that must be exact: rendering, timing, narration, captions, A/V sync checks and packaging.

Setup once: `python -m venv .venv && .venv/bin/pip install -e '.[all,dev]'`, `brew install ffmpeg` (or apt),
`.venv/bin/stemvid setup kokoro` for the local voice. Check with `.venv/bin/stemvid -p <project> doctor`.

## The pipeline (one course = one project folder, see `stemvid init`)

| stage | who | command / skill | output |
|---|---|---|---|
| ingest | CLI | `stemvid ingest` | work/sources/*, work/captions/*.vtt, work/corpus.md |
| curriculum | Claude | skill `plan-course` (agent `curriculum-planner`) | outline.yaml |
| per-video script + visual plan | Claude | skill `author-lesson` (agent `lesson-author`) | lessons/lNN.py or .yaml |
| layout loop | CLI + Claude | `stemvid stills lNN`, then Read every contact sheet | out/lNN/sheet*.jpg, lint.json |
| render | CLI | `stemvid render lNN` | mp4, vtt, chapters, transcript, checklist |
| QA | CLI + Claude | `stemvid verify`, `stemvid asr-check`, skill `review-lesson` (agents `fact-checker`, `frame-reviewer`) | verify.json, asr.json, review.md |
| package | CLI | `stemvid package` | site/ |

The orchestrating skill is `make-videos`: it runs all of the above for a whole course.

## Rules that made the original videos good (keep them)

1. **Teach from zero.** Define every term the first time (`term=`), say why it is needed, then show it working on
   one tiny concrete example built step by step in sync with the voice.
2. **Show the mechanism, don't describe it.** State changing, a pointer moving, a table filling cell by cell, a
   message crossing, a region of the original slide lighting up. Boxes of bullet text are the failure mode.
3. **Computed values come from code.** Put a `solvers.py` in the project, test it against the course's own worked
   examples, and compute every on-screen table/set/number from it. Never type a result a solver can compute.
4. **Ground truth is the course material** in `work/` (cite pages in `ref=`). Use the course's notation. If the
   material has an error, teach the correct version and say so. Never invent exam content or course policy.
5. **Legible on a phone:** fonts >= 22 px (body 26-30) on the 1600x900 canvas, no overlaps, nothing off-canvas.
   `stemvid stills` lints this; zero warnings before rendering. Start a new scene rather than shrink.
6. **Look at every contact sheet** yourself (Read the jpg). The lint can't see narration that talks about something
   not on screen yet, arrows crossing boxes, or a highlight on the wrong cell.
7. **An independent reviewer signs off** (agent `fact-checker`, fresh context, did not write the lesson) before a
   video is published. VERDICT: PASS required.
8. **Narration is speech.** Spell symbols as spoken; add course-specific pronunciations to `course.yaml`
   (`pronounce`, `spell_out`) and confirm with `stemvid asr-check` (target match >= 0.97, every diff explained).
   Never mention AI, voices or generation in a video.
9. **Original narration mode:** when the course has recorded lectures, keep the professor's audio bit-for-bit
   (`narration: {media, captions}`); you only design what is on screen, anchoring beats to caption cues
   (`stemvid cues <lecture>`). `verify` proves the audio is unchanged.

## Don'ts

- Never commit course material (slides, recordings, textbook pages) or anything under materials/, work/, out/, site/.
  They are git-ignored; keep it that way. Only synthetic examples live in `examples/`.
- Don't edit `stemvid/` while authoring lessons. A new kind of drawing = subclass `El` in the lesson file or a
  plugin module (docs/plugins.md). Engine changes come with tests (`pytest -q`, `ruff check .`).
- Don't publish a video whose `verify.json` is not ok or whose fact-check is not PASS.
- Commits and PRs carry no co-author trailers, "Generated with" footers or tool attribution of any kind; the
  author is the repo owner's git identity. `make hooks` installs `.githooks/commit-msg`, which strips them.

## Repo map

- `stemvid/`: the package (elements.py = drawing kinds, lesson.py = beat DSL, spec.py = YAML loader,
  narration.py = timing, render.py, verify.py, ingest.py, asr.py, tts/, package.py, llm.py, cli.py, prompts/).
- `.claude/skills/`, `.claude/agents/`: the harness. `docs/`: architecture, authoring, config, plugins, QA.
- `examples/binary-search` (generated narration, Python DSL + YAML) and `examples/ohms-law` (original narration).
