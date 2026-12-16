"""A course project folder and its config (course.yaml).

    my-course/
      course.yaml      config (this module)
      materials/       your inputs: slide PDFs, lecture audio/video (+ .vtt), notes, urls.txt  (not committed)
      work/            `stemvid ingest` output: page text + images, captions, corpus.md, sources.json
      outline.yaml     the curriculum: one entry per video (written by Claude or `stemvid outline`)
      lessons/         one lesson per video: lNN.py (Python DSL) or lNN.yaml (declarative spec)
      out/<lesson>/    renders: mp4, captions, chapters, transcript, checklist, stills, meta.json
      site/            `stemvid package` output: a static site with every video
"""
from __future__ import annotations

import copy
import os
from pathlib import Path

import yaml

from stemvid.theme import Theme

DEFAULTS = {
    "course": {"title": "Untitled course", "short": ""},
    "tts": {"backend": "kokoro", "voice": "af_heart", "speed": 1.0, "models_dir": None, "lang": "en-us"},
    "asr": {"backend": "whisper-cpp", "model": None, "binary": "whisper-cli"},
    "llm": {"backend": "claude-cli", "model": "claude-sonnet-5-5", "command": None},
    "render": {"fps": 10, "crf": 24, "crossfade": True, "hls": False, "audio_bitrate": "96k"},
    "ingest": {"page_images": True, "image_width": 1600},
    "theme": {},
    "pronounce": {},
    "spell_out": [],
    "labels": {"source": "Source", "example": "Constructed example"},
}

CONFIG_NAME = "course.yaml"


def _merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


class Project:
    def __init__(self, root, cfg=None):
        self.root = Path(root).resolve()
        if cfg is None:
            p = self.root / CONFIG_NAME
            if not p.exists():
                raise FileNotFoundError(f"no {CONFIG_NAME} in {self.root} (run `stemvid init {self.root}`)")
            cfg = yaml.safe_load(p.read_text()) or {}
        unknown = set(cfg) - set(DEFAULTS)
        if unknown:
            raise ValueError(f"unknown keys in {CONFIG_NAME}: {sorted(unknown)}")
        self.cfg = _merge(DEFAULTS, cfg)
        if os.environ.get("STEMVID_TTS_BACKEND"):  # e.g. `tone` in CI, `say` for a quick draft
            self.cfg["tts"]["backend"] = os.environ["STEMVID_TTS_BACKEND"]
        self.theme = Theme.from_config(self.cfg["theme"])

    # ------------------------------------------------------------------ paths
    @property
    def materials(self):
        return self.root / "materials"

    @property
    def work(self):
        return self.root / "work"

    @property
    def lessons_dir(self):
        return self.root / "lessons"

    def out(self, lesson_id=None):
        p = self.root / "out"
        return p / lesson_id if lesson_id else p

    @property
    def cache(self):
        return Path(os.environ.get("STEMVID_CACHE", self.root / ".cache"))

    def resolve(self, ref):
        """'name#page' -> work/sources/name/pNNN.png; otherwise a path relative to the project root."""
        if "#" in str(ref):
            name, page = str(ref).rsplit("#", 1)
            p = self.work / "sources" / name / f"p{int(page):03d}.png"
        else:
            p = Path(ref)
            p = p if p.is_absolute() else self.root / p
        if not p.resolve().is_relative_to(self.root):
            raise ValueError(f"{ref}: files used by a lesson must be inside the project folder ({self.root})")
        if not p.exists():
            raise FileNotFoundError(f"source image not found: {ref} -> {p} (did you run `stemvid ingest`?)")
        return p

    # ------------------------------------------------------------------ lessons
    def lesson_files(self):
        fs = sorted(list(self.lessons_dir.glob("*.py")) + list(self.lessons_dir.glob("*.yaml")) + list(self.lessons_dir.glob("*.yml")))
        return [f for f in fs if not f.name.startswith("_")]

    def lesson_path(self, lesson):
        p = Path(lesson)
        if p.exists():
            return p.resolve()
        for f in self.lesson_files():
            if f.stem == lesson:
                return f
        raise FileNotFoundError(f"no lesson {lesson!r} in {self.lessons_dir}")

    def load_lesson(self, lesson):
        from stemvid.spec import load_lesson

        return load_lesson(self.lesson_path(lesson), self)


def init_project(root, title="My course", short="", mode="generate"):
    root = Path(root)
    if (root / CONFIG_NAME).exists():
        raise FileExistsError(f"{root / CONFIG_NAME} already exists")
    for d in ("materials", "lessons", "work", "out"):
        (root / d).mkdir(parents=True, exist_ok=True)
    cfg = {
        "course": {"title": title, "short": short},
        "tts": {"backend": "kokoro", "voice": "af_heart"},
        "render": {"fps": 10},
        "pronounce": {},
        "spell_out": [],
    }
    (root / CONFIG_NAME).write_text(
        "# stem-video-harness course config. See docs/configuration.md for every key.\n" + yaml.safe_dump(cfg, sort_keys=False)
    )
    (root / ".gitignore").write_text("materials/\nwork/\nout/\nsite/\n.cache/\n")
    (root / "materials" / "README.md").write_text(
        "Put this course's inputs here: slide/notes PDFs, lecture audio or video (with a same-named .vtt if you have\n"
        "captions), .md/.txt notes and problem sets, and urls.txt (one URL per line). Then run `stemvid ingest`.\n"
        "This folder is git-ignored: course material usually cannot be redistributed.\n"
    )
    hint = "original" if mode == "original" else "generate"
    (root / "lessons" / "README.md").write_text(
        f"One file per video: lNN.py (Python DSL) or lNN.yaml (declarative). Default narration mode here: {hint}.\n"
        "See docs/authoring.md and docs/lesson-spec.md.\n"
    )
    return Project(root)
