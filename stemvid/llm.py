"""Optional LLM adapter for headless runs (`stemvid outline`, `stemvid draft`).

The intended way to author is interactive: open the project in Claude Code and use the skills in .claude/ (they read
the corpus, look at slide images, iterate on stills). These commands exist for batch/CI use and for other models.

Backends (course.yaml `llm.backend`):
  claude-cli   `claude -p` (Claude Code, uses your Claude login)          model: e.g. claude-sonnet-5-5
  anthropic    Anthropic Python SDK, needs ANTHROPIC_API_KEY in the env  model: e.g. claude-sonnet-5-5
  command      any shell command that reads the prompt on stdin and prints the answer (ollama, llm, a script)
  none         refuse (author by hand / in Claude Code)
"""
from __future__ import annotations

import os
import re
import shlex
import subprocess
from pathlib import Path

import yaml

PROMPTS = Path(__file__).resolve().parent / "prompts"


def complete(prompt: str, cfg: dict, timeout=1800) -> str:
    b = cfg.get("backend", "claude-cli")
    if b == "claude-cli":
        cmd = ["claude", "-p", "--output-format", "text"] + (["--model", cfg["model"]] if cfg.get("model") else [])
        r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=timeout)
        if r.returncode:
            raise RuntimeError(f"claude -p failed: {r.stderr[-800:]}")
        return r.stdout
    if b == "anthropic":
        import anthropic  # pip install anthropic

        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise RuntimeError("ANTHROPIC_API_KEY is not set")
        client = anthropic.Anthropic()
        msg = client.messages.create(model=cfg.get("model") or "claude-sonnet-5-5", max_tokens=32000,
                                     messages=[{"role": "user", "content": prompt}])
        return "".join(getattr(c, "text", "") for c in msg.content)
    if b == "command":
        if not cfg.get("command"):
            raise RuntimeError("llm.backend is 'command' but llm.command is empty")
        r = subprocess.run(shlex.split(cfg["command"]), input=prompt, capture_output=True, text=True, timeout=timeout)
        if r.returncode:
            raise RuntimeError(f"llm command failed: {r.stderr[-800:]}")
        return r.stdout
    if b == "none":
        raise RuntimeError("llm.backend is 'none': write the file yourself or use the Claude Code skills")
    raise ValueError(f"unknown llm backend {b!r}")


def fill(template: str, **kw) -> str:
    """Replace <<name>> markers (prompts contain YAML braces, so str.format is not usable)."""
    for k, v in kw.items():
        template = template.replace(f"<<{k}>>", str(v))
    return template


def extract_yaml(text: str):
    m = re.search(r"```(?:yaml|yml)?\s*\n(.*?)```", text, re.S)
    return yaml.safe_load(m.group(1) if m else text)


def _corpus(project, limit=400_000):
    p = project.work / "corpus.md"
    if not p.exists():
        raise FileNotFoundError("work/corpus.md missing: run `stemvid ingest` first")
    c = p.read_text()
    if len(c) > limit:
        c = c[:limit] + "\n\n[corpus truncated: author in Claude Code to read everything]\n"
    return c


def outline(project, goal="", n=None, log=print):
    prompt = fill((PROMPTS / "outline.md").read_text(), course=project.cfg["course"]["title"], goal=goal or "(none given)",
                                                         count=n or "as many as the material needs", corpus=_corpus(project))
    data = extract_yaml(complete(prompt, project.cfg["llm"]))
    if not isinstance(data, dict) or not isinstance(data.get("videos"), list) or not data["videos"]:
        raise ValueError("LLM did not return an outline with a non-empty `videos` list")
    for v in data["videos"]:
        missing = {"id", "title", "goal", "sources"} - set(v)
        if missing:
            raise ValueError(f"outline entry {v.get('id')} missing {sorted(missing)}")
    path = project.root / "outline.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True))
    log(f"wrote {path.relative_to(project.root)} ({len(data['videos'])} videos)")
    return data


def draft(project, vid, log=print):
    from stemvid.spec import lesson_from_spec

    ol = yaml.safe_load((project.root / "outline.yaml").read_text())
    entry = next((v for v in ol["videos"] if v["id"] == vid), None)
    if entry is None:
        raise KeyError(f"{vid} not in outline.yaml")
    prompt = fill((PROMPTS / "draft.md").read_text(), entry=yaml.safe_dump(entry, sort_keys=False), spec=(PROMPTS / "spec_reference.md").read_text(),
                                                       corpus=_corpus(project))
    data = extract_yaml(complete(prompt, project.cfg["llm"]))
    lesson_from_spec(data, f"draft {vid}")  # validate before writing
    path = project.lessons_dir / f"{vid}.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True))
    log(f"wrote {path.relative_to(project.root)}: run `stemvid stills {vid}` and look at the sheets")
    return path
