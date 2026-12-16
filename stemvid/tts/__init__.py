"""Text-to-speech backends. All return mono float32 audio at 24 kHz and are cached on disk by (backend, voice, speed, text).

Built in:
  kokoro   local, free, good quality (kokoro-onnx; `stemvid setup kokoro` downloads the 340 MB model once)
  say      macOS `say` (no download; robotic but fine for drafts)
  espeak   espeak-ng (Linux; robotic)
  tone     a quiet hum whose length follows the word count: for tests and CI only, never for real videos
Custom: set `tts.backend: "mypkg.module:MyBackend"`; the class takes the `tts` config dict and implements
`synth(text) -> np.ndarray` (24 kHz mono float32). See docs/plugins.md.
"""
from __future__ import annotations

import hashlib
import importlib
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

SR = 24000


class TTSBackend:
    name = "base"

    def __init__(self, cfg: dict):
        self.cfg = dict(cfg)

    def cache_key(self, text):
        return f"{self.name}:{self.cfg.get('voice')}:{self.cfg.get('speed', 1.0)}:v1:{text}"

    def synth(self, text: str) -> np.ndarray:  # pragma: no cover - interface
        raise NotImplementedError

    def available(self) -> tuple[bool, str]:
        return True, "ok"


def _ffmpeg_to_array(path):
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


class ToneBackend(TTSBackend):
    """Deterministic stand-in: ~2.6 words/s of a soft 220 Hz hum, one swell per word. Test/CI only."""

    name = "tone"

    def synth(self, text):
        words = max(1, len(text.split()))
        n = int(SR * words / 2.6 / float(self.cfg.get("speed", 1.0)))
        t = np.arange(n) / SR
        env = 0.5 - 0.5 * np.cos(2 * np.pi * t * 2.6)
        return (0.08 * env * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


class SayBackend(TTSBackend):
    name = "say"

    def available(self):
        ok = shutil.which("say") is not None
        return ok, "ok" if ok else "macOS `say` not found"

    def synth(self, text):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "s.aiff"
            cmd = ["say", "-o", str(out)]
            if self.cfg.get("voice") and self.cfg.get("voice") != "af_heart":
                cmd += ["-v", self.cfg["voice"]]
            rate = int(175 * float(self.cfg.get("speed", 1.0)))
            subprocess.run(cmd + ["-r", str(rate), text], check=True)
            return _ffmpeg_to_array(out)


class EspeakBackend(TTSBackend):
    name = "espeak"

    def available(self):
        ok = shutil.which("espeak-ng") is not None
        return ok, "ok" if ok else "espeak-ng not installed (apt install espeak-ng)"

    def synth(self, text):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "s.wav"
            voice = self.cfg.get("voice") if self.cfg.get("voice") not in (None, "af_heart") else "en-us"
            subprocess.run(["espeak-ng", "-v", voice, "-s", str(int(165 * float(self.cfg.get("speed", 1.0)))), "-w", str(out), text], check=True)
            return _ffmpeg_to_array(out)


KOKORO_FILES = {
    "kokoro-v1.0.onnx": ("https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx",
                         "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5"),
    "voices-v1.0.bin": ("https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin",
                        "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"),
}


def kokoro_dir(cfg=None):
    d = (cfg or {}).get("models_dir") or os.environ.get("STEMVID_KOKORO_DIR") or Path.home() / ".cache" / "stemvid" / "kokoro"
    return Path(os.path.expanduser(str(d)))


class KokoroBackend(TTSBackend):
    name = "kokoro"
    _model = None

    def available(self):
        try:
            import kokoro_onnx  # noqa: F401
        except ImportError:
            return False, "pip install 'stem-video-harness[kokoro]'"
        d = kokoro_dir(self.cfg)
        missing = [f for f in KOKORO_FILES if not (d / f).exists()]
        return (not missing, f"model files missing in {d}: run `stemvid setup kokoro`" if missing else "ok")

    def _load(self):
        if KokoroBackend._model is None:
            import onnxruntime as ort
            from kokoro_onnx import Kokoro

            d = kokoro_dir(self.cfg)
            so = ort.SessionOptions()
            so.intra_op_num_threads = int(os.environ.get("TTS_THREADS", "3"))
            so.inter_op_num_threads = 1
            sess = ort.InferenceSession(str(d / "kokoro-v1.0.onnx"), so, providers=["CPUExecutionProvider"])
            KokoroBackend._model = Kokoro.from_session(sess, str(d / "voices-v1.0.bin"))
        return KokoroBackend._model

    def synth(self, text):
        a, sr = self._load().create(text, voice=self.cfg.get("voice", "af_heart"), speed=float(self.cfg.get("speed", 1.0)),
                                    lang=self.cfg.get("lang", "en-us"))
        if sr != SR:
            raise RuntimeError(f"kokoro returned {sr} Hz, expected {SR}")
        return np.asarray(a, np.float32)


BUILTIN = {"tone": ToneBackend, "say": SayBackend, "espeak": EspeakBackend, "kokoro": KokoroBackend}


def get_backend(cfg: dict) -> TTSBackend:
    name = cfg.get("backend", "kokoro")
    if name in BUILTIN:
        return BUILTIN[name](cfg)
    if ":" in name:
        mod, cls = name.split(":", 1)
        return getattr(importlib.import_module(mod), cls)(cfg)
    raise ValueError(f"unknown TTS backend {name!r} (built in: {sorted(BUILTIN)}, or 'package.module:Class')")


class CachedTTS:
    def __init__(self, backend: TTSBackend, cache_dir: Path):
        self.backend, self.dir = backend, Path(cache_dir)

    def __call__(self, text: str) -> np.ndarray:
        import soundfile as sf

        key = hashlib.sha256(self.backend.cache_key(text).encode()).hexdigest()[:24]
        p = self.dir / f"{key}.wav"
        if p.exists():
            return sf.read(p, dtype="float32")[0]
        a = self.backend.synth(text)
        if a.ndim != 1 or len(a) == 0:
            raise RuntimeError(f"TTS backend {self.backend.name} returned no audio for {text[:60]!r}")
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(f"{p.stem}.{os.getpid()}.tmp.wav")  # parallel renders share the cache
        sf.write(tmp, a, SR)
        tmp.replace(p)
        return a


def download_kokoro(dest=None, log=print):
    import urllib.request

    d = Path(dest) if dest else kokoro_dir()
    d.mkdir(parents=True, exist_ok=True)
    for name, (url, sha) in KOKORO_FILES.items():
        p = d / name
        if p.exists() and hashlib.sha256(p.read_bytes()).hexdigest() == sha:
            log(f"{name}: present")
            continue
        log(f"downloading {name} ...")
        tmp = p.with_suffix(".part")
        urllib.request.urlretrieve(url, tmp)
        got = hashlib.sha256(tmp.read_bytes()).hexdigest()
        if got != sha:
            tmp.unlink()
            raise RuntimeError(f"{name}: checksum mismatch ({got})")
        tmp.replace(p)
        log(f"{name}: ok")
    return d
