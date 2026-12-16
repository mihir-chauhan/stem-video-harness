# Plugging in other renderers, voices and models

## TTS

Any class with `synth(text) -> numpy float32 array at 24 kHz` works. Point `tts.backend` at it:

```yaml
tts: {backend: "mytts:OpenAITTS", voice: alloy}
```

```python
# mytts.py (on PYTHONPATH or in the project folder)
import io, os, numpy as np, soundfile as sf
from stemvid.tts import SR, TTSBackend

class OpenAITTS(TTSBackend):
    name = "openai"
    def available(self):
        return bool(os.environ.get("OPENAI_API_KEY")), "set OPENAI_API_KEY"
    def synth(self, text):
        from openai import OpenAI
        r = OpenAI().audio.speech.create(model="gpt-4o-mini-tts", voice=self.cfg.get("voice", "alloy"), input=text, response_format="wav")
        a, sr = sf.read(io.BytesIO(r.read()), dtype="float32")
        return a if sr == SR else np.interp(np.arange(0, len(a), sr / SR), np.arange(len(a)), a).astype(np.float32)
```

Results are cached by (backend name, voice, speed, text), so re-renders after a layout fix cost nothing.
Built in: `kokoro` (local, free, the default), `say` (macOS), `espeak` (Linux), `tone` (tests only).

## ASR

`asr.py` shells out to whisper.cpp. Any tool that writes WebVTT can replace it: transcribe yourself and put
`lecture.vtt` next to `lecture.mp4` in `materials/`; ingest uses provided captions before transcribing.

## LLMs

The interactive path is Claude Code (this repo's `.claude/`). For headless runs, `llm.backend`:
`claude-cli` (`claude -p`), `anthropic` (SDK, `ANTHROPIC_API_KEY`), or `command` (any program that reads the prompt
on stdin and prints the answer: `ollama run <model>`, Simon Willison's `llm`, a script). Prompts live in
`stemvid/prompts/` and use `<<name>>` markers.

## Renderers

Elements draw with Pillow. To use another renderer for a scene (Manim, matplotlib, a browser via Playwright, a
Blender still), render it to PNG frames or an image and wrap it in an element:

```python
from PIL import Image
from stemvid import El

class PlotFrames(El):
    """Frames pre-rendered by any tool: frames/plot_0000.png ... at the lesson's fps."""
    animated = True
    def __init__(self, x, y, w, h, pattern, fps=10):
        super().__init__(); self.x, self.y, self.w, self.h, self.pattern, self.fps = x, y, w, h, pattern, fps
    def bbox(self): return (self.x, self.y, self.x + self.w, self.y + self.h)
    def draw(self, im, d, ctx):
        k = 10_000 if ctx.still_final else int(ctx.t * self.fps)
        from pathlib import Path
        frames = sorted(Path(".").glob(self.pattern))
        im.paste(Image.open(frames[min(k, len(frames) - 1)]).convert("RGB").resize((self.w, self.h)), (self.x, self.y))
```

`verify` compares against whatever `draw` produces, so a deterministic external renderer is checked like any other
element. Keep external renders deterministic (fixed seeds, no wall-clock).

## Publishing

`stemvid package` writes plain static files. Host them anywhere (GitHub Pages, Cloudflare Pages, Netlify, a
course server). If the videos contain course material, put authentication in front (e.g. a Cloudflare Worker or
Access policy) and check the course's redistribution rules.
