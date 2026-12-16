import shutil
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


@pytest.fixture
def tiny_project(tmp_path, monkeypatch):
    """A one-lesson project using the deterministic `tone` TTS backend (no model download)."""
    from stemvid.project import init_project

    monkeypatch.setenv("STEMVID_TTS_BACKEND", "tone")
    p = init_project(tmp_path / "course", title="Tiny course", short="TC 1")
    (p.lessons_dir / "l01.yaml").write_text(textwrap.dedent("""
        id: l01
        title: Tiny lesson
        scenes:
          - title: First scene
            elements:
              a: {type: box, x: 100, y: 200, w: 500, h: 150, text: Alpha, color: blue}
              b: {type: cells, x: 900, y: 220, values: [1, 2, 3], labels: [0, 1, 2]}
            beats:
              - say: This is the first beat, it shows a box and stays up a while.
                show: a
              - say: Now an array appears next to it, with three cells and their positions.
                show: b
                term: [Array, "A row of numbered cells."]
          - title: Second scene
            elements:
              t: {type: table, x: 100, y: 200, header: [x, y], rows: [["1", "2"]], colw: 200}
            beats:
              - say: A new scene with a little table, and a highlighted cell for the last beat.
                show: t
                hl: ["t:0,1"]
        checklist: [Read a table]
        """))
    from stemvid.project import Project

    return Project(p.root)
