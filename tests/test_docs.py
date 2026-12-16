"""Code in the README and docs must actually run."""
import re
import sys

import pytest
from conftest import ROOT


def _blocks(path, must_contain):
    return [b for b in re.findall(r"```python\n(.*?)```", (ROOT / path).read_text(), re.S) if must_contain in b]


def test_readme_dsl_example_runs(tiny_project, monkeypatch):
    from stemvid.render import stills

    monkeypatch.syspath_prepend(str(ROOT / "examples" / "binary-search"))
    sys.modules.pop("solvers", None)
    (code,) = _blocks("README.md", "binary_search_trace")
    ns = {}
    exec(code, ns)
    rep = stills(ns["L"], tiny_project, log=lambda *a: None)
    assert rep["beats"] >= 3 and rep["warnings"] == []
    sys.modules.pop("solvers", None)


def test_custom_element_example_in_authoring_doc_runs(tiny_project):
    from stemvid import Lesson
    from stemvid.render import compose

    (code,) = _blocks("docs/authoring.md", "class Pendulum")
    ns = {}
    exec(code, ns)
    L = Lesson("p1", "Pendulum")
    S = L.scene("Swing")
    S.add("p", ns["Pendulum"](800, 200, 300, 0.6))
    S.say("It swings.", show="p")
    a = compose(L, tiny_project, 0, 0.0, 3)
    b = compose(L, tiny_project, 0, 1.0, 3)
    assert a.tobytes() != b.tobytes()  # animated


def test_tts_plugin_example_is_valid_python():
    (code,) = _blocks("docs/plugins.md", "class OpenAITTS")
    compile(code, "plugins.md", "exec")
    pytest.importorskip("numpy")
