---
name: make-videos
description: Turn a course's materials (slide PDFs, lecture recordings, notes, problem sets, URLs) into a full set of narrated first-principles explainer videos plus a study site. Use when asked to "make videos for <course/topic>", "turn these slides into videos", "rebuild the lecture videos with visuals", or to run the whole stem-video-harness pipeline.
---

# Make a course's videos end to end

Inputs: a project folder (create with `.venv/bin/stemvid init courses/<name> --title "..." --short "..."`) whose
`materials/` holds the course files. Ask (once) only if you cannot tell: the student's goal (exam date, what they
struggle with) and whether recorded lectures should keep their own audio (original mode) or get new narration.

Work in this order and do not skip the checks. `P=courses/<name>`; every command is `.venv/bin/stemvid -p $P ...`.

1. `doctor`, then `ingest`. Read `work/sources.json`: page counts, pages with no text (scanned slides: read their
   PNGs), lectures with/without captions. Set pronunciations for the course's jargon in `course.yaml` now.
2. Curriculum: use the `plan-course` skill. Output `outline.yaml`. Show the outline to the person in one short
   message only if they asked to review it; otherwise continue.
3. If the course has computations (algorithms, circuits, derivations, statistics), write `$P/solvers.py` with
   `tests/test_solvers.py` that reproduce the material's own worked examples. Run them. Lessons import it.
4. For each video, spawn a `lesson-author` agent (several in parallel, one video each) with the outline entry.
   It writes `lessons/<id>.py|yaml`, iterates on `stills` to zero warnings and reads every contact sheet.
5. Render: `render <id>`, then `verify <id>` (must be ok) and, in generate mode, `asr-check <id>`
   (match >= 0.97; fix pronunciations in course.yaml for real mispronunciations and re-render).
6. Review: use the `review-lesson` skill (independent `fact-checker` + `frame-reviewer`). Fix every WRONG,
   MISLEADING and SYNC finding, re-render, re-verify. Repeat until VERDICT: PASS.
7. `package` (add `--hls` for large courses). The site is static; publish it only where the person asked, and put
   authentication in front of anything containing course material.
8. Report: videos and minutes, verify/asr/fact-check results per video, anything you could not verify in the
   material, and what to do next.

Budget: 6-10 min per video, 45-75 beats. A course of 15 videos is a multi-hour job: run authors in parallel and
render as each lesson passes, rather than in one batch at the end.
