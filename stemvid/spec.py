"""Load a lesson from a Python file (the DSL) or a YAML/JSON spec (declarative, easy for an LLM to write).

YAML spec:

    id: l01
    title: Binary search
    source: Slides 1-3
    narration:                     # optional; present = original-narration mode
      media: materials/lecture1.m4a
      captions: materials/lecture1.vtt
    scenes:
      - title: Halving the range
        ref: slides p.2
        elements:
          arr: {type: cells, x: 100, y: 300, values: [2, 5, 8, 13], labels: [0, 1, 2, 3]}
        beats:
          - say: Here is a sorted array.
            show: arr
            term: [Sorted, Each value is at least the one before it.]
          - say: We look at the middle.
            do: [{arr.point: [mid, 1]}, {arr.mark: [1, yellow]}]
            hl: [arr:1]
    checklist: [Find mid without overflow, Stop when lo > hi]
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import yaml

from stemvid import elements as E
from stemvid.lesson import Lesson

KINDS = {name.lower(): getattr(E, name) for name in E.__all__ if isinstance(getattr(E, name), type)}
BEAT_KEYS = {"say", "spoken", "show", "hide", "hl", "term", "pause", "at", "t", "do"}
SCENE_KEYS = {"title", "ref", "elements", "beats", "chapter"}
LESSON_KEYS = {"id", "title", "source", "narration", "scenes", "checklist", "checklist_at", "checklist_intro", "blurb"}


class SpecError(ValueError):
    pass


def _element(eid, spec):
    spec = dict(spec)
    kind = str(spec.pop("type", "")).lower()
    if kind not in KINDS or kind == "el":
        raise SpecError(f"element {eid!r}: unknown type {kind!r} (one of {sorted(k for k in KINDS if k != 'el')})")
    try:
        return KINDS[kind](**spec)
    except TypeError as e:
        raise SpecError(f"element {eid!r} ({kind}): {e}") from None


def _apply(scene, op):
    if not isinstance(op, dict) or len(op) != 1:
        raise SpecError(f"`do` items must be one-key maps like {{arr.mark: [3, green]}}, got {op!r}")
    (target, args), = op.items()
    if "." not in target:
        raise SpecError(f"`do` target must be element.method, got {target!r}")
    eid, attr = target.split(".", 1)
    if attr.startswith("_"):
        raise SpecError(f"private attribute not allowed: {target}")
    el = scene._el(eid)
    if not hasattr(el, attr):
        raise SpecError(f"element {eid!r} ({type(el).__name__}) has no {attr!r}")
    member = getattr(el, attr)
    if callable(member):
        args = args if isinstance(args, list) else [args]
        member(*args)
    else:
        setattr(el, attr, args)


def lesson_from_spec(d, origin="spec"):
    if not isinstance(d, dict):
        raise SpecError(f"{origin}: top level must be a mapping")
    bad = set(d) - LESSON_KEYS
    if bad:
        raise SpecError(f"{origin}: unknown lesson keys {sorted(bad)}")
    for k in ("id", "title", "scenes"):
        if k not in d:
            raise SpecError(f"{origin}: missing {k!r}")
    L = Lesson(str(d["id"]), d["title"], d.get("source", ""))
    L.blurb = d.get("blurb", "")
    if d.get("narration"):
        L.narration = dict(d["narration"])
    for si, sd in enumerate(d["scenes"]):
        bad = set(sd) - SCENE_KEYS
        if bad:
            raise SpecError(f"{origin}: scene {si}: unknown keys {sorted(bad)}")
        S = L.scene(sd["title"], sd.get("ref", ""), sd.get("chapter", True))
        for eid, es in (sd.get("elements") or {}).items():
            S.add(eid, _element(eid, es))
        if not sd.get("beats"):
            raise SpecError(f"{origin}: scene {sd['title']!r} has no beats")
        for bi, bd in enumerate(sd["beats"]):
            bad = set(bd) - BEAT_KEYS
            if bad:
                raise SpecError(f"{origin}: scene {si} beat {bi}: unknown keys {sorted(bad)}")
            if "say" not in bd:
                raise SpecError(f"{origin}: scene {si} beat {bi}: missing `say`")
            for op in bd.get("do") or []:
                _apply(S, op)
            term = bd.get("term")
            S.say(bd["say"], show=bd.get("show"), hide=bd.get("hide"), hl=bd.get("hl"), term=term, spoken=bd.get("spoken"),
                  pause=bd.get("pause", 0.35), at=bd.get("at"), t=bd.get("t"))
    if d.get("checklist") and L.narration and not d.get("checklist_at"):
        L.checklist_items = list(d["checklist"])  # original audio has no checklist narration: list it on the site only
    elif d.get("checklist"):
        kw = {"at": d.get("checklist_at")}
        if d.get("checklist_intro"):
            kw["intro"] = d["checklist_intro"]
        L.checklist(d["checklist"], **kw)
    return L


def load_lesson(path, project=None):
    path = Path(path)
    if path.suffix in (".yaml", ".yml", ".json"):
        text = path.read_text()
        d = json.loads(text) if path.suffix == ".json" else yaml.safe_load(text)
        L = lesson_from_spec(d, str(path.name))
    elif path.suffix == ".py":
        for p in (str(path.parent), str(project.root) if project else None):
            if p and p not in sys.path:
                sys.path.insert(0, p)
        spec = importlib.util.spec_from_file_location(f"lesson_{path.stem}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        L = getattr(mod, "L", None) or getattr(mod, "lesson", None)
        if not isinstance(L, Lesson):
            raise SpecError(f"{path.name}: must define a Lesson named L")
    else:
        raise SpecError(f"unsupported lesson file: {path}")
    if not L.beats:
        raise SpecError(f"{path.name}: lesson has no beats")
    L.path = path
    return L
