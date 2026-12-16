You are planning a series of short explainer videos for the course "<<course>>".
Student goal: <<goal>>
Number of videos: <<count>>

You have the course's own material below (slides, notes, lecture captions), with a marker before every page/cue.
Trust it over your memory. Use the course's notation and terminology.

Plan the curriculum:
- One video per teachable idea a student must be able to *do* (compute, trace, prove, derive, design), 5-10 minutes each.
- Order them so each video only depends on earlier ones. Put prerequisites first.
- Weight by what the material stresses: repeated topics, worked examples, "important"/"exam" markers, problem sets.
- Skip topics the material does not teach. Never invent course policy or exam content.
- For each video, list the exact source pages it teaches from and the concrete worked example it should build.

Reply with ONLY a YAML block:

```yaml
videos:
  - id: l01                      # l01, l02, ... in teaching order
    title: Short, specific title
    goal: After this video the student can ... (one sentence, a verb they can be tested on)
    prerequisites: []            # ids of earlier videos
    sources: [slides p.3-9, notes p.2]
    worked_example: The smallest concrete example that shows the whole method
    misconceptions: [what students typically get wrong here]
    exam_checklist: [3-6 things the student should be able to do by hand afterwards]
```

COURSE MATERIAL
<<corpus>>
