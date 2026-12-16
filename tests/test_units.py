"""Fast unit tests: speech, captions, lessons, specs, elements, TTS, ASR text utilities."""
import numpy as np
import pytest
from PIL import Image, ImageDraw

from stemvid import Box, Cells, Code, Flow, Graph, Lesson, Lines, Sequence, Stack, Table, Text, Tree
from stemvid.asr import norm, number_words, word_diff
from stemvid.captions import parse_ts, read_vtt, sentence_cues, stamp, write_vtt
from stemvid.spec import SpecError, lesson_from_spec
from stemvid.speech import sentences, speakable
from stemvid.tts import CachedTTS, ToneBackend, get_backend

# ------------------------------------------------------------------ speech


def test_symbols_are_spoken():
    assert speakable("S = A ∪ (B − C)") == "S equals A union B minus C"
    assert "the empty set" in speakable("S = ∅")


def test_ascii_operators():
    assert speakable("while lo <= hi") == "while lo less than or equal to hi"
    assert speakable("a == b") == "a equals b"
    assert speakable("x^2 - 4 = 0") == "x to the power 2 minus 4 equals 0"


def test_hyphenated_words_stay():
    assert speakable("a well-known re-entry") == "a well-known re-entry"


def test_course_pronunciations_apply_first():
    assert speakable("Euler paths", {"Euler": "Oiler"}) == "Oiler paths"


def test_spell_out_keeps_plural():
    assert speakable("Two FFTs and one PID loop", spell_out=["FFT", "PID"]) == "Two F F Ts and one P I D loop"


def test_sentences_split():
    assert sentences("One. Two? Three!") == ["One.", "Two?", "Three!"]


# ------------------------------------------------------------------ captions


def test_stamp_roundtrip():
    for s in (0, 1.234, 61.5, 3725.001):
        assert abs(parse_ts(stamp(s)) - s) < 0.0011


def test_vtt_roundtrip(tmp_path):
    cues = [dict(start=0, end=1.5, text="Hello"), dict(start=1.5, end=3, text="a --> b")]
    write_vtt(tmp_path / "c.vtt", cues)
    back = read_vtt(tmp_path / "c.vtt")
    assert [c["text"] for c in back] == ["Hello", "a -> b"] and back[1]["end"] == 3


def test_reads_srt(tmp_path):
    (tmp_path / "c.srt").write_text("1\n00:00:01,000 --> 00:00:02,500\nHi <i>there</i>\n\n2\n00:00:03,000 --> 00:00:04,000\nBye\n")
    cues = read_vtt(tmp_path / "c.srt")
    assert cues[0] == dict(start=1.0, end=2.5, text="Hi there") and len(cues) == 2


def test_sentence_cues_cover_span():
    cues = sentence_cues("Short. A much longer second sentence.", 10, 5)
    assert cues[0]["start"] == 10 and abs(cues[-1]["end"] - 15) < 1e-9 and cues[0]["end"] < 12


# ------------------------------------------------------------------ lessons


def test_beats_snapshot_state_and_highlights_are_per_beat():
    L = Lesson("x1", "T")
    S = L.scene("S")
    c = S.add("c", Cells(100, 200, [1, 2, 3]))
    S.say("one", show="c", hl="c:1")
    c.set(0, 9)
    S.say("two")
    b0, b1 = L.beats
    assert b0["els"][0].values[0] == 1 and b1["els"][0].values[0] == 9  # deep snapshot
    assert b0["els"][0].hls == {1} and b1["els"][0].hls == set()  # highlight lasts one beat
    assert b0["chapter"] and not b1["chapter"]


def test_hide_and_tuple_highlights():
    L = Lesson("x1", "T")
    S = L.scene("S")
    S.add("t", Table(100, 200, ["a", "b"], [["1", "2"]], 100))
    S.add("g", Box(500, 200, 100, 100, "g"))
    S.say("x", show="t g", hl=[("t", 0, 1), "t:row,0", "g"])
    S.say("y", hide="g")
    assert {e.id for e in L.beats[0]["els"]} == {"t", "g"} and [e.id for e in L.beats[1]["els"]] == ["t"]
    assert L.beats[0]["els"][0].hls == {(0, 1), ("row", 0)}


def test_term_persists_until_cleared_and_validates():
    L = Lesson("x1", "T")
    S = L.scene("S")
    S.say("a", term=("Word", "Meaning"))
    S.say("b")
    S.say("c", term=False)
    assert [b["term"] for b in L.beats] == [("Word", "Meaning"), ("Word", "Meaning"), None]
    with pytest.raises(ValueError, match="term must be"):
        S.say("d", term=("a", "b", "c"))


def test_bad_ids_rejected():
    with pytest.raises(ValueError):
        Lesson("bad id!", "T")
    S = Lesson("ok", "T").scene("S")
    S.add("a", Box(0, 0, 1, 1, "a"))
    with pytest.raises(ValueError, match="duplicate"):
        S.add("a", Box(0, 0, 1, 1, "a"))
    with pytest.raises(KeyError, match="no element"):
        S.say("x", show="nope")


def test_checklist_scene_one_beat_per_item():
    L = Lesson("x1", "T")
    L.scene("S").say("hi")
    L.checklist(["A", "B"])
    assert L.checklist_items == ["A", "B"] and len(L.beats) == 4 and L.beats[-1]["text"] == "B"
    assert [t for _, t in L.chapters] == ["S", "Exam checklist"]


# ------------------------------------------------------------------ YAML specs

SPEC = {
    "id": "s1", "title": "Spec",
    "scenes": [{"title": "Sc", "elements": {"arr": {"type": "Cells", "x": 100, "y": 200, "values": [1, 2]}},
                "beats": [{"say": "a", "show": "arr"}, {"say": "b", "do": [{"arr.mark": [1, "green"]}, {"arr.point": ["lo", 0]}], "hl": ["arr:1"]}]}],
}


def test_spec_builds_lesson_and_applies_ops():
    L = lesson_from_spec(SPEC)
    el = L.beats[1]["els"][0]
    assert el.marks == {1: "green"} and el.pointers == {"lo": 0} and el.hls == {1}


@pytest.mark.parametrize("mutate, msg", [
    (lambda d: d.update(bogus=1), "unknown lesson keys"),
    (lambda d: d["scenes"][0]["elements"]["arr"].update(type="hologram"), "unknown type"),
    (lambda d: d["scenes"][0]["beats"][1].update(do=[{"arr._secret": 1}]), "private"),
    (lambda d: d["scenes"][0]["beats"][1].update(do=[{"arr.nothing": 1}]), "has no"),
    (lambda d: d["scenes"][0]["beats"][0].pop("say"), "missing `say`"),
    (lambda d: d["scenes"][0]["elements"]["arr"].update(wat=3), "cells"),
])
def test_spec_errors_are_clear(mutate, msg):
    import copy

    d = copy.deepcopy(SPEC)
    mutate(d)
    with pytest.raises(SpecError, match=msg):
        lesson_from_spec(d)


def test_original_mode_checklist_without_anchors_is_site_only():
    import copy

    d = copy.deepcopy(SPEC)
    d["narration"] = {"media": "m.m4a"}
    d["checklist"] = ["Do X"]
    L = lesson_from_spec(d)
    assert L.checklist_items == ["Do X"] and len(L.beats) == 2


# ------------------------------------------------------------------ elements + lint


class _Ctx:
    t, dur, still_final = 0.5, 4.0, False

    def __init__(self):
        self.warnings = []

    def warn(self, m):
        self.warnings.append(m)


def _draw(el, ctx=None):
    im = Image.new("RGB", (1600, 900), "white")
    el.id = "e"
    el.draw(im, ImageDraw.Draw(im), ctx or _Ctx())
    return np.asarray(im)


@pytest.mark.parametrize("el", [
    Box(100, 200, 400, 120, "Hello", sub="world"), Text(100, 200, "Some text", w=600), Lines(100, 200, ["a", ("b", "green")]),
    Code(100, 200, 600, ["x = 1", "y = 2"]), Cells(100, 300, [1, 2, 3], labels=[0, 1, 2], title="arr"),
    Table(100, 200, ["a", "b"], [["1", "2"], ["3", "4"]], 150, title="t"),
    Graph({"A": (100, 200, 120, 80), "B": (400, 400, 120, 80)}, [("A", "B", {"label": "go"}), ("B", "B")]),
    Flow(100, 200, 1400, 300, ["a", "b", "c", "d", "e"]), Sequence(100, 200, 1400, 500, ["C", "S"], [[0, 1, "req"], [1, 1, "work"], [1, 0, "resp"]]),
    Stack(500, 200, 500, 450, [["stack", 2, "0xFF"], ["heap", 1]], pointers={"SP": 0}), Tree(100, 200, 1400, 450, ["r", "a", "b"], [-1, 0, 0]),
])
def test_every_element_draws_something(el):
    assert (_draw(el) < 250).any()


def test_cells_pointer_and_highlight_change_pixels():
    a = Cells(100, 300, [1, 2, 3])
    base = _draw(a)
    a.point("mid", 1).highlight(1)
    assert (base != _draw(a)).any()


def test_text_that_cannot_fit_warns():
    ctx = _Ctx()
    _draw(Box(100, 200, 60, 40, "a very long label that will never fit in this box"), ctx)
    assert any("does not fit" in w for w in ctx.warnings)


def test_animated_flow_reveals_over_time():
    f = Flow(100, 200, 1400, 300, ["a", "b", "c", "d"])
    early, late = _Ctx(), _Ctx()
    early.t, late.t = 0.0, 3.9
    assert (_draw(f, early) != _draw(f, late)).any()


def test_layout_lint_catches_overlap_and_offcanvas(tiny_project):
    from stemvid.render import compose

    L = Lesson("x1", "T")
    S = L.scene("S")
    S.add("a", Box(100, 200, 400, 200, "a"))
    S.add("b", Box(300, 300, 400, 200, "b"))
    S.add("c", Box(1500, 300, 400, 100, "c"))
    S.say("x", show="a b c")
    warnings = []
    compose(L, tiny_project, 0, None, 3, 0.5, warnings, lint=True)
    assert any("overlaps" in w for w in warnings) and any("outside body" in w for w in warnings)


# ------------------------------------------------------------------ TTS + ASR text


def test_tone_backend_length_tracks_words():
    t = ToneBackend({})
    a, b = t.synth("one two"), t.synth("one two three four")
    assert a.dtype == np.float32 and 1.8 < len(b) / len(a) < 2.2 and np.abs(a).max() > 0.01


def test_tts_cache_reuses_audio(tmp_path):
    calls = []

    class Counting(ToneBackend):
        def synth(self, text):
            calls.append(text)
            return super().synth(text)

    tts = CachedTTS(Counting({"voice": "v"}), tmp_path)
    x, y = tts("hello there"), tts("hello there")
    assert len(calls) == 1 and np.allclose(x, y, atol=1e-4)


def test_custom_backend_by_module_path():
    assert isinstance(get_backend({"backend": "stemvid.tts:ToneBackend"}), ToneBackend)
    with pytest.raises(ValueError):
        get_backend({"backend": "nope"})


def test_number_words():
    assert number_words(42) == ["forty", "two"] and number_words(1_000_000) == ["one", "million"]
    assert norm("It's 1,024!") == ["its", "one", "thousand", "twenty", "four"]


def test_word_diff_ignores_digits_and_spacing():
    ratio, diffs = word_diff("Step 3 uses the FFT", "step three uses the f f t")
    assert not diffs  # only spacing differs
    ratio, diffs = word_diff("the loop halts", "the loop stops")
    assert diffs == [("halts", "stops")] and ratio == 2 / 3
    ratio, diffs = word_diff("forty two cats", "42 cats")
    assert ratio == 1 and not diffs


def test_pointer_labels_share_a_row_and_collisions_warn():
    a = Cells(100, 300, [1, 2, 3], cw=40)
    a.point("lo", 0).point("mid", 1).point("hi", 1)
    ctx = _Ctx()
    _draw(a, ctx)
    assert any("pointer labels collide" in w for w in ctx.warnings)
    wide = Cells(100, 300, [1, 2, 3], cw=150)
    wide.point("lo", 0).point("mid", 1).point("hi", 1)
    ctx = _Ctx()
    _draw(wide, ctx)
    assert ctx.warnings == [] and wide.bbox()[1] == 300 - 48


def test_say_backend_reports_ok_message():
    import shutil as _sh

    from stemvid.tts import SayBackend

    ok, msg = SayBackend({}).available()
    assert (ok, msg == "ok") == (_sh.which("say") is not None, _sh.which("say") is not None)
