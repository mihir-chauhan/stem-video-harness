---
name: review-lesson
description: Independently review a rendered lesson before it is published: fact-check every on-screen claim and number against the course material, check narration/picture sync and phone legibility, and run the mechanical checks. Use after `stemvid render`, or when asked "is this video right / ready".
---

# Review a lesson (independent sign-off)

1. Mechanical, must pass: `stemvid verify <id>` (ok: true) and, in generate mode, `stemvid asr-check <id>`
   (match >= 0.97; each remaining diff explained as an ASR mishearing, not a mispronunciation).
2. Spawn, in parallel and with fresh context (they must not be the author):
   - `fact-checker` agent: correctness against the material, first-principles completeness, exam fit.
   - `frame-reviewer` agent: what is on screen in each beat vs what is being said, legibility, visual clarity.
   Give each the project path and lesson id only; they find everything else.
3. Merge their findings into `out/<id>/review.md`. Fix WRONG / MISLEADING / SYNC / MISSING-STEP findings in the
   lesson, re-render, re-verify, and re-run the reviewers on the changed beats. Publish only on VERDICT: PASS from both.
