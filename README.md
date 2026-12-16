# stem-video-harness

Turn a STEM course's materials (slide PDFs, lecture recordings, notes, problem sets, URLs) into narrated,
first-principles explainer videos: custom animated diagrams, highlighted regions on the original slides, worked
examples built step by step in sync with the voice, captions, chapters and an exam checklist, plus a study site.

It is a **Claude Code harness around a deterministic renderer**. Claude plans the curriculum, writes each lesson
and fact-checks it (`.claude/skills`, `.claude/agents`, `CLAUDE.md`). The `stemvid` CLI does everything that must be
exact: frames, narration, timing, captions, A/V sync checks and packaging, and it never needs an LLM.

| A worked example built step by step | The original slide, highlighted and zoomed |
|---|---|
| ![trace](docs/img/trace.jpg) | ![slide](docs/img/slide-highlight.jpg) |
| **A definition bar for every new term** | **Recorded lecture kept, visuals rebuilt on its cues** |
| ![term](docs/img/term-bar.jpg) | ![ohms](docs/img/ohms-table.jpg) |

Two narration modes:
- **generate**: a local voice (Kokoro, free) reads each beat; every picture lasts exactly as long as its sentence.
- **original**: the lecture's own audio and captions are kept bit-for-bit; you design what is on screen, anchored to
  caption cues. Good for turning a static recorded lecture into one that shows what the professor is describing.

## Quickstart

```bash
git clone <this repo> && cd stem-video-harness
python3 -m venv .venv && .venv/bin/pip install -e '.[all,dev]'
brew install ffmpeg                      # or: apt install ffmpeg
.venv/bin/stemvid setup kokoro           # local voice, ~340 MB once, checksummed

# the example course: synthetic slides -> two videos -> a site
cd examples/binary-search
../../.venv/bin/python make_materials.py
../../.venv/bin/stemvid ingest
../../.venv/bin/stemvid run              # stills + lint -> render -> verify -> package
open site/index.html
```

No voice download? `STEMVID_TTS_BACKEND=say` (macOS) or `espeak` (Linux) gives a robotic draft voice.

### Your own course, with Claude Code

```bash
.venv/bin/stemvid init courses/thermo --title "Thermodynamics" --short "ME 200"
cp ~/Downloads/lecture*.pdf ~/Downloads/hw*.pdf courses/thermo/materials/     # never committed
claude                                   # in this repo, then:
> /make-videos for courses/thermo. Exam in 9 days; the student struggles with entropy problems.
```

The `make-videos` skill runs ingest, plans the outline (`plan-course`), writes one lesson per video with parallel
`lesson-author` agents, renders, verifies, gets an independent `fact-checker` + `frame-reviewer` sign-off, and
packages the site. You can run any step by hand:

```
stemvid ingest                 materials/ -> work/ (page text + images, captions, corpus.md)
stemvid outline / draft ID     headless curriculum / lesson drafts via claude -p, the API, or any command
stemvid cues lecture3          numbered caption cues (anchors for original-narration lessons)
stemvid stills ID              one PNG per beat, contact sheets, layout lint (seconds)
stemvid render ID              narration + frames -> MP4, captions, chapters, transcript, checklist
stemvid verify ID              A/V sync, stream lengths, audio integrity, captions
stemvid asr-check ID           transcribe the narration and diff it against the script
stemvid package [--hls]        static site with every video
stemvid doctor                 what is installed and working
```

## Architecture

```mermaid
flowchart LR
  M[materials] -->|ingest| W[work: pages, captions, corpus]
  W -->|plan-course| O[outline.yaml]
  O -->|lesson-author x N| L[lessons]
  S[solvers.py + tests] --> L
  L -->|stills + lint| L
  L -->|render| R[mp4 + vtt + chapters]
  R -->|verify, asr-check, fact-checker, frame-reviewer| Q{pass?}
  Q -->|fix| L
  Q -->|yes| P[package: site]
```

A lesson is a list of **beats**: one narration chunk plus the diagram state while it is spoken. Elements are
added hidden and then shown, highlighted and changed beat by beat, so picture and voice are in sync by
construction. Details: [docs/architecture.md](docs/architecture.md).

```python
from solvers import binary_search_trace          # tested solver: no hand-typed results
from stemvid import Cells, Lesson, Table

L = Lesson("l01", "Binary search, from zero")
S = L.scene("Trace: searching for 42", ref="slides p.3")
arr = S.add("arr", Cells(160, 230, [3, 8, 15, 21, 34, 42, 57, 66], cw=150, labels=list(range(8))))
for st in binary_search_trace(arr.values, 42):
    arr.point("lo", st["lo"]).point("hi", st["hi"]).point("mid", st["mid"])
    S.say(f"The middle is position {st['mid']}, holding {st['value']}.", show="arr", hl=f"arr:{st['mid']}",
          term=("mid", "The middle of the range: (lo + hi) // 2."))
L.checklist(["Fill in a trace table for any target, including a missing one"])
```

Or the same thing as YAML (what the agents and `stemvid draft` write): see
[examples/binary-search/lessons/l02.yaml](examples/binary-search/lessons/l02.yaml).

## Examples (synthetic, safe to share)

| example | mode | shows |
|---|---|---|
| [examples/binary-search](examples/binary-search) | generate | Python DSL with a tested solver, slide zoom + highlights, trace tables, pointers, Flow, YAML lesson, checklist |
| [examples/ohms-law](examples/ohms-law) | original | a recorded lecture (made by `make_materials.py`) kept bit-for-bit, cue-anchored YAML lesson, slide highlights, animated flow, table checked against a solver in CI |

Rendered: binary search 3:11 + 1:07, Ohm's law 1:16; `verify` ok on all three, ASR match 0.998 and 1.000.
The MP4s are attached to the GitHub release (videos are never committed).

## CI

`ci/github-actions.yml` runs lint, the tests and both examples end to end (with the `tone` test voice) on Python
3.10 and 3.12. To turn it on: `mkdir -p .github/workflows && git mv ci/github-actions.yml .github/workflows/ci.yml`
and push with a token that has the `workflow` scope (`gh auth refresh -s workflow`). Locally: `make lint test examples`.

## Docs

- [docs/authoring.md](docs/authoring.md): how to write a lesson that teaches, the loop, custom drawings
- [stemvid/prompts/spec_reference.md](stemvid/prompts/spec_reference.md): every element, beat option and colour
- [docs/configuration.md](docs/configuration.md): `course.yaml`
- [docs/plugins.md](docs/plugins.md): other TTS voices, ASR, LLMs (Claude, API, local) and renderers (Manim, matplotlib, a browser)
- [docs/qa.md](docs/qa.md): what each check proves and how `verify` decides
- [CLAUDE.md](CLAUDE.md): the rules the agents follow

## Security

A project folder is code: Python lessons, `solvers.py`, a custom `tts.backend` and `llm.command` all run on your
machine. Only render projects you trust. YAML lessons can only call elements' public methods, lesson images and
lecture media must live inside the project folder, and `urls.txt` fetches http(s) only.

## Copyright

Course slides, recordings and textbooks are usually not yours to redistribute. `materials/`, `work/`, `out/` and
`site/` are git-ignored in every project. Host generated videos privately (behind authentication) unless the
material's license allows sharing.

MIT license. Bundled DejaVu fonts: see `stemvid/fonts/LICENSE`. Optional dependencies keep their own licenses:
PyMuPDF (PDF ingest) is AGPL-3.0, so if you redistribute a product built on it, check its terms; Kokoro's model
weights are Apache-2.0 and are downloaded, not bundled.
