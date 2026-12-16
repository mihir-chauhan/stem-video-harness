---
name: plan-course
description: Plan the curriculum for a course's explainer videos from its ingested materials (work/corpus.md) and write outline.yaml. Use after `stemvid ingest`, or when asked "what videos should we make for this course".
---

# Plan the curriculum

Spawn the `curriculum-planner` agent with the project path and the student's goal, or do it yourself:

1. Read `work/corpus.md` in full (it is page-marked) and `work/sources.json`. Look at slide PNGs for pages with
   little text. If there are problem sets, past exams or "exam review" slides, weight topics by them.
2. One video per teachable skill the student must be able to *do*. 5-10 minutes each. Prerequisites first.
   Skip topics the material doesn't teach; note gaps instead of filling them from memory.
3. For each video: `id` (l01...), `title`, `goal` (a testable verb), `prerequisites`, `sources` (exact pages),
   `worked_example` (the smallest concrete case that exercises the whole method; reuse the material's own example
   when it is small), `misconceptions`, `exam_checklist` (3-6 items), and for recorded lectures `lecture` (media stem)
   plus the cue range it covers (`stemvid cues <stem>`).
4. Write `outline.yaml` (format in `stemvid/prompts/outline.md`). Validate it loads with PyYAML.

Headless alternative (no interactive review): `stemvid outline --goal "..."` (uses `llm` in course.yaml).
