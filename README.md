<div align="center">

<img src="docs/img/banner.png" alt="stem-video-harness: course materials in, narrated explainer videos out" width="100%">

<br>

<p>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-3b82f6?style=flat-square"></a>
  <a href="#tests"><img alt="Tests: 69 passing" src="https://img.shields.io/badge/tests-69%20passing-30d158?style=flat-square"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-3776ab?style=flat-square&logo=python&logoColor=white">
  <img alt="Output: 1600x900 H.264" src="https://img.shields.io/badge/output-1600%C3%97900%20H.264-555555?style=flat-square">
  <img alt="Voice: local Kokoro or the lecture's own" src="https://img.shields.io/badge/voice-local%20Kokoro%20%7C%20original%20lecture-f59e0b?style=flat-square">
  <img alt="A Claude Code harness" src="https://img.shields.io/badge/harness-Claude%20Code-d97757?style=flat-square">
</p>

<h3>Turn a STEM course into videos that show the mechanism, not slides of bullet points.</h3>

<p>
Drop in slide PDFs, lecture recordings, notes and problem sets.<br>
Get narrated, first-principles explainer videos with animated diagrams,<br>
captions, chapters, an exam checklist and a study site.
</p>

<p>
  <a href="#quick-start"><b>Quick start</b></a> ·
  <a href="#demo">Demo</a> ·
  <a href="#what-it-does">Features</a> ·
  <a href="#how-it-works">Architecture</a> ·
  <a href="#commands">Commands</a> ·
  <a href="docs/">Docs</a>
</p>

</div>

---

## Demo

<div align="center">

<a href="https://github.com/mihir-chauhan/stem-video-harness/releases/download/v0.1.0/binary-search-l01.mp4">
  <img src="docs/img/demo.gif" width="800" alt="A binary search trace: lo, mid and hi pointers move over a sorted array while a trace table fills row by row">
</a>

<sub>40 seconds of <a href="examples/binary-search"><code>examples/binary-search</code></a> at 3× speed: the pointers move and the trace table fills in step with the narration.<br>
Click for the full 3:11 video with sound.</sub>

</div>

<br>

Every example video is rendered from this repo and attached to the [v0.1.0 release](https://github.com/mihir-chauhan/stem-video-harness/releases/tag/v0.1.0):

| Video | Mode | Length | Checks |
|---|---|:-:|---|
| [Binary search, from zero](https://github.com/mihir-chauhan/stem-video-harness/releases/download/v0.1.0/binary-search-l01.mp4) | generate (local voice) | 3:11 | `verify` ok · 62 frames checked · ASR match 0.998 |
| [Binary search, the YAML lesson](https://github.com/mihir-chauhan/stem-video-harness/releases/download/v0.1.0/binary-search-l02.mp4) | generate (local voice) | 1:07 | `verify` ok · 24 frames checked · ASR match 1.000 |
| [Ohm's law](https://github.com/mihir-chauhan/stem-video-harness/releases/download/v0.1.0/ohms-law-l01.mp4) | original (lecture audio kept bit-for-bit) | 1:16 | `verify` ok · 26 frames checked · audio bitstream identical |

The matching study sites are on the release too (`binary-search-site.zip`, `ohms-law-site.zip`).

## What it does

<table>
<tr>
<td width="50%" valign="top">

**🧩 Animated diagrams, in sync by construction**<br>
A lesson is a list of *beats*: one sentence of narration plus the diagram state while it is spoken. Arrays,
pointers, tables, flows and graphs are shown, highlighted and changed beat by beat, so the picture is on
screen exactly as long as its sentence. 15 element kinds, and new ones are a small Python subclass.

</td>
<td width="50%" valign="top">

**📄 The original slide, highlighted**<br>
Ingest pulls page text and images out of the course PDFs. A scene can zoom into a slide and light up the
exact line or region the narration is talking about, and every scene cites its source page.

</td>
</tr>
<tr>
<td valign="top">

**🎙️ Two narration modes**<br>
**generate**: a free local voice (Kokoro) reads each beat; macOS `say` or `espeak` for quick drafts.<br>
**original**: the professor's recorded audio and captions are kept bit-for-bit, and you design what is on
screen, anchored to caption cues. A static lecture becomes one that shows what is being described.

</td>
<td valign="top">

**🧮 Numbers come from code**<br>
Each course has a `solvers.py`, tested against the course's own worked examples. Every on-screen table,
set and result is computed from it, so a typo can't turn into a wrong answer on screen.

</td>
</tr>
<tr>
<td valign="top">

**🔍 Checked before it ships**<br>
`stills` lints every beat for overlaps, off-canvas text and fonts too small for a phone. `verify` proves
frame-exact sync, stream lengths and (in original mode) that the audio is unchanged. `asr-check`
transcribes the result and diffs it against the script. An independent fact-checker signs off last.

</td>
<td valign="top">

**📚 A study site, not just files**<br>
`package` builds a static site with every video, captions, chapter markers, a transcript and an exam
checklist per lesson. Optional HLS for smooth playback on phones.

</td>
</tr>
</table>

<table>
<tr>
<td width="50%"><img src="docs/img/trace.jpg" alt="A trace table built step by step"></td>
<td width="50%"><img src="docs/img/slide-highlight.jpg" alt="The original slide, zoomed with one line highlighted"></td>
</tr>
<tr>
<td align="center"><sub>A worked example built step by step</sub></td>
<td align="center"><sub>The original slide, highlighted and zoomed</sub></td>
</tr>
<tr>
<td><img src="docs/img/term-bar.jpg" alt="A definition bar under the diagram"></td>
<td><img src="docs/img/ohms-table.jpg" alt="Ohm's law lecture with a rebuilt table on its cues"></td>
</tr>
<tr>
<td align="center"><sub>A definition bar for every new term</sub></td>
<td align="center"><sub>Recorded lecture kept, visuals rebuilt on its cues</sub></td>
</tr>
</table>

## How it works

It is a **Claude Code harness around a deterministic renderer**, with a hard line between the two halves:

- **Judgment** (`CLAUDE.md`, `.claude/skills`, `.claude/agents`): what to teach, in what order, which example,
  what goes on screen when, and whether it is right.
- **Mechanics** (the `stemvid` package): frames, narration, timing, captions, sync checks and packaging.
  Deterministic, tested, no network, never needs a language model.

```mermaid
flowchart LR
  M["materials<br/>slides · lectures<br/>notes · URLs"] -->|ingest| W["work/<br/>pages · captions<br/>corpus.md"]
  W --> O["plan-course<br/>outline.yaml"]
  O --> L["lesson-author<br/>(× N)<br/>lessons/"]
  S["solvers.py<br/>+ tests"] --> L
  L --> ST["stills<br/>layout lint"]
  ST -->|fix| L
  ST --> R["render<br/>mp4 · captions<br/>chapters"]
  V["voice:<br/>local Kokoro<br/>or lecture audio"] --> R
  R --> VF["verify<br/>asr-check"]
  VF --> RV{"fact-checker<br/>frame-reviewer"}
  RV -->|fix| L
  RV -->|pass| P["package<br/>study site"]

  classDef judge fill:#fdf2e9,stroke:#d97757,color:#3b2316
  classDef mech fill:#eaf2ff,stroke:#3b82f6,color:#0f2350
  classDef io fill:#f4f5f7,stroke:#8a94a6,color:#1f2937
  class O,L,RV judge
  class ST,R,VF,P mech
  class M,W,S,V io
```

<sub>Orange: Claude Code skills and agents (judgment). Blue: the <code>stemvid</code> CLI (mechanics). Grey: inputs.</sub>

A lesson in the Python DSL (the same thing can be written as [YAML](examples/binary-search/lessons/l02.yaml),
which is what the agents and `stemvid draft` produce):

```python
from solvers import binary_search_trace          # tested solver: no hand-typed results
from stemvid import Cells, Lesson

L = Lesson("l01", "Binary search, from zero")
S = L.scene("Trace: searching for 42", ref="slides p.3")
arr = S.add("arr", Cells(160, 230, [3, 8, 15, 21, 34, 42, 57, 66], cw=150, labels=list(range(8))))
for st in binary_search_trace(arr.values, 42):
    arr.point("lo", st["lo"]).point("hi", st["hi"]).point("mid", st["mid"])
    S.say(f"The middle is position {st['mid']}, holding {st['value']}.", show="arr", hl=f"arr:{st['mid']}",
          term=("mid", "The middle of the range: (lo + hi) // 2."))
L.checklist(["Fill in a trace table for any target, including a missing one"])
```

The full tour (beat model, timing in both modes, what each module does) is in
[docs/architecture.md](docs/architecture.md).

## Quick start

**You need:** Python 3.10+, `ffmpeg`, and for your own courses [Claude Code](https://docs.anthropic.com/en/docs/claude-code).

```bash
git clone https://github.com/mihir-chauhan/stem-video-harness.git && cd stem-video-harness
python3 -m venv .venv && .venv/bin/pip install -e '.[all,dev]'
brew install ffmpeg                      # or: apt install ffmpeg
.venv/bin/stemvid setup kokoro           # local voice, ~340 MB once, checksummed

cd examples/binary-search                # synthetic slides -> two videos -> a site
../../.venv/bin/python make_materials.py
../../.venv/bin/stemvid ingest
../../.venv/bin/stemvid run              # stills + lint -> render -> verify -> package
open site/index.html
```

No voice download? `STEMVID_TTS_BACKEND=say` (macOS) or `espeak` (Linux) gives a robotic draft voice.

### Your own course

```bash
.venv/bin/stemvid init courses/thermo --title "Thermodynamics" --short "ME 200"
cp ~/Downloads/lecture*.pdf ~/Downloads/hw*.pdf courses/thermo/materials/     # never committed
claude                                   # in this repo, then:
> /make-videos for courses/thermo. Exam in 9 days; the student struggles with entropy problems.
```

The `make-videos` skill runs ingest, plans the outline (`plan-course`), writes one lesson per video with
parallel `lesson-author` agents, renders, verifies, gets an independent `fact-checker` + `frame-reviewer`
sign-off, and packages the site.

## Commands

Every step can also be run by hand:

```
stemvid init DIR               start a course project
stemvid ingest                 materials/ -> work/ (page text + images, captions, corpus.md)
stemvid outline / draft ID     headless curriculum / lesson drafts (claude -p, an API, or any command)
stemvid cues LECTURE           numbered caption cues (anchors for original-narration lessons)
stemvid stills ID              one PNG per beat, contact sheets, layout lint (seconds)
stemvid render ID              narration + frames -> MP4, captions, chapters, transcript, checklist
stemvid verify ID              A/V sync, stream lengths, audio integrity, captions
stemvid asr-check ID           transcribe the narration and diff it against the script
stemvid package [--hls]        static site with every video
stemvid run [--strict]         stills -> render -> verify -> package for the whole project
stemvid doctor                 what is installed and working
```

<details>
<summary><b>Examples in this repo</b></summary>

<br>

Both are synthetic (their materials are made by `make_materials.py`), so they are safe to share.

| Example | Mode | Shows |
|---|---|---|
| [examples/binary-search](examples/binary-search) | generate | Python DSL with a tested solver, slide zoom + highlights, trace tables, pointers, Flow, a YAML lesson, checklist |
| [examples/ohms-law](examples/ohms-law) | original | a recorded lecture kept bit-for-bit, cue-anchored YAML lesson, slide highlights, animated flow, a table checked against a solver in CI |

</details>

## Project structure

```text
.
├── stemvid/            the renderer and CLI
│   ├── elements.py     drawing kinds (Cells, Table, Flow, Graph, SlideImage, ...)
│   ├── lesson.py       beat DSL          spec.py      YAML loader
│   ├── narration.py    timing            render.py    frames + ffmpeg
│   ├── verify.py       sync + audio checks   asr.py   transcribe-and-diff
│   ├── ingest.py       PDFs, lectures, notes, URLs   package.py   study site
│   └── tts/            Kokoro, say, espeak, tone, plugins
├── .claude/            skills (make-videos, plan-course, author-lesson, review-lesson) and agents
├── examples/           binary-search (generate), ohms-law (original)
├── docs/               architecture, authoring, configuration, plugins, QA
├── tests/              pytest suite, including both examples end to end
└── ci/                 GitHub Actions workflow (ready to enable)
```

## Tests

```bash
make test        # 69 tests
make lint        # ruff
make examples    # render both examples end to end with --strict
```

`ci/github-actions.yml` runs lint, the tests and both examples on Python 3.10 and 3.12. To turn it on, move it to
`.github/workflows/ci.yml` and push with a token that has the `workflow` scope (`gh auth refresh -s workflow`).

## Docs

| Page | What |
|---|---|
| [docs/authoring.md](docs/authoring.md) | how to write a lesson that teaches, the edit loop, custom drawings |
| [stemvid/prompts/spec_reference.md](stemvid/prompts/spec_reference.md) | every element, beat option and colour |
| [docs/configuration.md](docs/configuration.md) | `course.yaml` |
| [docs/plugins.md](docs/plugins.md) | other voices, ASR, language-model backends and renderers (Manim, matplotlib, a browser) |
| [docs/qa.md](docs/qa.md) | what each check proves and how `verify` decides |
| [CLAUDE.md](CLAUDE.md) | the rules the harness agents follow |

## Security and copyright

A project folder is code: Python lessons, `solvers.py`, a custom `tts.backend` and `llm.command` all run on your
machine, so only render projects you trust. YAML lessons can only call elements' public methods, lesson images and
lecture media must live inside the project folder, and `urls.txt` fetches http(s) only.

Course slides, recordings and textbooks are usually not yours to redistribute. `materials/`, `work/`, `out/` and
`site/` are git-ignored in every project. Host rendered videos privately (behind sign-in) unless the material's
license allows sharing.

## License

MIT, see [LICENSE](LICENSE). Bundled DejaVu fonts: see `stemvid/fonts/LICENSE`. Optional dependencies keep their own
licenses: PyMuPDF (PDF ingest) is AGPL-3.0, so check its terms if you redistribute a product built on it; Kokoro's
model weights are Apache-2.0 and are downloaded, not bundled.
