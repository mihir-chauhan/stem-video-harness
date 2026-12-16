"""Lessons, scenes and narrated beats.

A lesson is a list of *beats*. A beat = one narration chunk + the exact diagram state while it is spoken. Elements are
added hidden, then revealed / highlighted / changed beat by beat, so the picture is in sync with the voice by
construction (a beat's picture is on screen for exactly as long as its narration).

    from stemvid import *
    L = Lesson('l01', 'Binary search', source='Slides 1-3')
    S = L.scene('Halving the search range', ref='slides p.2')
    S.add('arr', Cells(100, 300, [2, 5, 8, 13]))
    S.say('Here is a sorted array.', show='arr', term=('Sorted', 'Each value is at least the one before it.'))

Two narration modes share this model:
- generate: each beat's `text` is spoken by a TTS backend; beat length = measured audio length.
- original: the lecture's own audio is kept; each beat is anchored to a caption cue (`at=` cue index) or a time (`t=`).
"""
from __future__ import annotations

import copy
import re

from stemvid.elements import Lines


def _ids(x):
    if not x:
        return []
    if isinstance(x, str):
        return x.split()
    return list(x)


def _sub(s):
    if re.fullmatch(r"\d+", s):
        return int(s)
    if re.fullmatch(r"\d+,\d+", s):
        return tuple(int(x) for x in s.split(","))
    m = re.fullmatch(r"(row|col),(\d+)", s)
    if m:
        return (m.group(1), int(m.group(2)))
    return s


class Scene:
    def __init__(self, lesson, title, ref="", chapter=True):
        self.lesson, self.title, self.ref, self.chapter = lesson, title, ref, chapter
        self.els, self.order, self.term = {}, [], None

    def add(self, id, el, show=False):
        if id in self.els:
            raise ValueError(f"duplicate element id {id!r} in scene {self.title!r}")
        el.id = id
        el.visible = show
        self.els[id] = el
        self.order.append(id)
        return el

    def __getitem__(self, k):
        return self.els[k]

    def clear(self):
        for e in self.els.values():
            e.visible = False
        return self

    def _el(self, k):
        if k not in self.els:
            raise KeyError(f"scene {self.title!r} has no element {k!r} (have: {', '.join(self.order)})")
        return self.els[k]

    def say(self, text, show=None, hide=None, hl=None, term=None, spoken=None, pause=0.35, at=None, t=None):
        """Record one beat.

        show / hide: element ids ('a b' or a list). hl: highlight for this beat only: 'id', 'id:sub' or tuples,
        e.g. table cell ('t', 2, 3) or 't:2,3', a row ('t', ('row', 2)), graph node 'g:B3', edge 'g:B1>B2', line 'code:4'.
        term: (name, definition) shows a definition bar until the next term (False clears it).
        spoken: what the voice says when it should differ from the caption `text`.
        at / t: original-narration mode only: anchor this beat to caption cue `at` (index) or time `t` (seconds)."""
        for i in _ids(show):
            self._el(i).visible = True
        for i in _ids(hide):
            self._el(i).visible = False
        for h in hl if isinstance(hl, list) else _ids(hl):
            if isinstance(h, tuple):
                el = self._el(h[0])
                el.visible = True
                el.highlight(h[1] if len(h) == 2 else tuple(h[1:]))
            elif ":" in h:
                k, sub = h.split(":", 1)
                el = self._el(k)
                el.visible = True
                el.highlight(_sub(sub))
            else:
                el = self._el(h)
                el.visible = True
                el.highlight("*")
        if term is False:
            self.term = None
        elif term:
            if len(term) != 2:
                raise ValueError(f"term must be (name, definition), got {len(term)} parts: {term!r} (in YAML, quote text that has commas)")
            self.term = tuple(term)
        snap = [copy.deepcopy(self.els[i]) for i in self.order if self.els[i].visible]
        self.lesson.beats.append(dict(scene=self.title, ref=self.ref, chapter=self.chapter, els=snap, term=self.term,
                                      text=str(text).strip(), spoken=spoken, pause=pause, at=at, t=t))
        self.chapter = False
        for e in self.els.values():
            e.hls = set()
        return self


class Lesson:
    def __init__(self, id, title, source="", course=None):
        if not re.fullmatch(r"[A-Za-z0-9_-]+", id):
            raise ValueError(f"lesson id must be letters, digits, - or _: {id!r}")
        self.id, self.title, self.source, self.course = id, title, source, course
        self.beats = []
        self.checklist_items = []
        self.blurb = ""
        self.narration = None  # original-narration mode: dict(media=..., captions=...)

    def scene(self, title, ref="", chapter=True):
        return Scene(self, title, ref, chapter)

    def checklist(self, items, intro="Before the exam, make sure you can do each of these by hand.", title="Exam checklist", ref="", at=None):
        """Closing scene: one checklist item revealed per beat, each spoken. Also written to checklist.md.
        `at` (original mode) = list of cue anchors, one for the intro plus one per item."""
        self.checklist_items = list(items)
        S = self.scene(title, ref)
        S.add("list", Lines(100, 180, [f"[ ]  {x}" for x in items], size=34, mono=False, w=1400, gap=1.8))
        anchors = list(at) if at else [None] * (len(items) + 1)
        S.say(intro, show="list", at=anchors[0])  # the whole list first, then each item lit in turn
        for k, item in enumerate(items):
            S.say(item, hl=f"list:{k}", at=anchors[k + 1])
        return S

    @property
    def chapters(self):
        return [(i, b["scene"]) for i, b in enumerate(self.beats) if b["chapter"]]
