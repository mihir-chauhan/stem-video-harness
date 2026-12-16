# Authoring a lesson

The full option list is in [`stemvid/prompts/spec_reference.md`](../stemvid/prompts/spec_reference.md) (it doubles
as the reference the LLM gets). This page is the method.

## Shape of a good explainer

1. **Why** we need this (a problem the student can feel).
2. **The idea** in one sentence, with a term bar for each new word.
3. **The mechanism, shown** on the smallest example that exercises it, one step per beat: a cell fills, a pointer
   moves, an edge lights up. The caption of each beat talks about exactly what changed in that beat.
4. **The edge case** students get wrong (the empty range, the zero denominator, the off-by-one).
5. **Exam checklist**: `L.checklist([...])` adds a closing scene and `checklist.md`.

6-10 scenes (each scene is a chapter), 45-75 beats, 1-3 spoken sentences per beat: 6-10 minutes.

## Python DSL

```python
from solvers import binary_search_trace          # tested; never type a computed value by hand
from stemvid import Cells, Lesson, SlideImage, Table

L = Lesson("l01", "Binary search, from zero", source="slides p.2-3")
S = L.scene("The algorithm on the slide", ref="slides p.2")
S.add("slide", SlideImage(160, 140, 1280, 610, "slides#2"))      # page 2 of materials/slides.pdf
S.say("Here is the algorithm from the slide.", show="slide")
S["slide"].zoom = [0.0, 0.17, 0.56, 0.78]                        # ease into the code
S["slide"].highlights = [[0.06, 0.22, 0.36, 0.28]]               # fractions of the page
S.say("lo and hi mark the range that can still hold the target.", term=("lo, hi", "The two ends of that range."))
```

Change state between beats with normal Python (`cells.point("mid", 3)`, `table.set(r, c, v)`, `graph.color(n, "green")`);
each `say()` snapshots it. Highlights (`hl=`) last one beat; marks/colours persist.

## YAML spec

Same model, no code: see `examples/binary-search/lessons/l02.yaml` and `examples/ohms-law/lessons/l01.yaml`.
State changes are `do: [{element.method: [args]}]`. Quote any text containing a comma inside `[...]`.

## Original-narration lessons

```yaml
narration: {media: materials/lecture7.m4a, captions: materials/lecture7.vtt}
```

`stemvid cues lecture7` prints numbered cues. Each beat gets `at: <cue>` (or `t: <seconds>`); it lasts until the
next beat. `say` is only a note to yourself (the captions are the lecture's own). Aim for a new picture every 1-3
cues (6-15 s); never hold one picture longer than ~25 s unless it animates.

## The loop

```
stemvid stills l03            # seconds; zero warnings, then READ out/l03/sheet*.jpg
stemvid render l03            # minutes; narration + video
stemvid verify l03            # must print "ok": true
stemvid asr-check l03         # generate mode; >= 0.97 match, explain each diff
```

## Layout

Canvas 1600x900. Body y 128-880 (y 128-768 while a term bar shows). Left column x 60-900, right x 960-1540. Body
text 26-30 px, nothing under 22 px. The lint reports overlaps (except overlays like arrows and frames), elements
outside the body, and text that doesn't fit its box even at 22 px.

## Custom drawings

Subclass `El` in the lesson file (or a module on the path). Keep its public attributes plain data (numbers,
strings, lists, dicts); prefix anything else (images, functions, handles) with `_`. The render fingerprint that
`verify` uses to detect stale videos is built from public attributes.

```python
from stemvid import El
from stemvid.theme import font

class Pendulum(El):
    animated = True                      # drawn every frame; ctx.t = seconds into the beat
    def __init__(self, x, y, length, angle0):
        super().__init__(); self.x, self.y, self.L, self.a0 = x, y, length, angle0
    def bbox(self):
        return (self.x - self.L, self.y, self.x + self.L, self.y + self.L + 30)
    def draw(self, im, d, ctx):
        import math
        a = self.a0 * math.cos(2.2 * ctx.t)
        bx, by = self.x + self.L * math.sin(a), self.y + self.L * math.cos(a)
        d.line((self.x, self.y, bx, by), fill="#1f2937", width=4)
        d.ellipse((bx - 22, by - 22, bx + 22, by + 22), fill="#3b82f6")
```
