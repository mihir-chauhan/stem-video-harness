# course.yaml

Every key is optional except `course.title`. Unknown keys are an error (typos fail loudly).

```yaml
course:
  title: Thermodynamics               # site title
  short: CS 101                   # shown top-left on every frame
tts:
  backend: kokoro                 # kokoro | say | espeak | tone | package.module:Class
  voice: af_heart                 # backend-specific (kokoro voices: af_heart, am_michael, bf_emma, ...)
  speed: 1.0
  models_dir: null                # kokoro model folder; default ~/.cache/stemvid/kokoro or $STEMVID_KOKORO_DIR
  lang: en-us
asr:
  backend: whisper-cpp
  model: ~/models/ggml-small.en.bin   # or $STEMVID_WHISPER_MODEL
  binary: whisper-cli
llm:                              # only for headless `stemvid outline` / `draft`
  backend: claude-cli             # claude-cli | anthropic | command | none
  model: claude-sonnet-5-5
  command: null                   # for backend: command, e.g. "ollama run qwen3"
render:
  fps: 10                         # diagrams don't need more; animated beats look smooth at 10-12
  crf: 24
  crossfade: true
  hls: false                      # also write HLS segments (big courses, Safari/iOS streaming)
  audio_bitrate: 96k
ingest:
  page_images: true
  image_width: 1600
theme:                            # any Theme field: bg, ink, muted, rule, highlight, highlight_fill, accent,
  highlight: "#d97706"            #   term_border, term_name, palette: {name: [fill, border, text]}
pronounce:                        # regex -> spoken text, applied first
  '\bATP\b': A T P
  'Euler': Oiler
spell_out: [DNA, FFT]             # read letter by letter
labels:
  source: Source                  # prefix of the top-right reference
```

Environment overrides: `STEMVID_TTS_BACKEND` (e.g. `tone` in CI, `say` for a quick draft), `STEMVID_KOKORO_DIR`,
`STEMVID_WHISPER_MODEL`, `STEMVID_CACHE` (TTS cache folder), `TTS_THREADS`.
