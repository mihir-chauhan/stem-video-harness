"""The shipped examples: solvers are right, hand-typed numbers match the solvers, and every lesson loads and lays out
cleanly (no overlaps, nothing off-canvas, text fits)."""
import importlib.util
import re
import shutil
import subprocess
import sys

import pytest
import yaml
from conftest import ROOT

EX = ROOT / "examples"


def _solvers(name):
    spec = importlib.util.spec_from_file_location(f"solvers_{name.replace('-', '_')}", EX / name / "solvers.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_binary_search_solver_matches_brute_force():
    s = _solvers("binary-search")
    a = [3, 8, 15, 21, 34, 42, 57, 66]
    for x in range(0, 70):
        tr = s.binary_search_trace(a, x)
        if x in a:
            assert tr[-1]["action"] == "found" and a[tr[-1]["mid"]] == x
        else:
            assert tr[-1]["action"] == "not found" and tr[-1]["lo"] > tr[-1]["hi"]
        assert len([t for t in tr if t["mid"] is not None]) <= s.max_comparisons(len(a))
    assert [s.max_comparisons(n) for n in (1, 8, 16, 1024, 1_000_000)] == [1, 4, 5, 11, 20]


def test_ohms_law_table_matches_solver():
    s = _solvers("ohms-law")
    r = s.series_circuit(9, [1000, 2000])
    spec = yaml.safe_load((EX / "ohms-law" / "lessons" / "l01.yaml").read_text())
    rows = {row[0]: row[2] for row in spec["scenes"][2]["elements"]["t"]["rows"]}
    num = lambda v: float(re.match(r"[\d.]+", v).group())
    assert num(rows["R_total"]) * 1000 == r["r_total"]
    assert num(rows["I"]) / 1000 == pytest.approx(r["current"])
    assert [num(rows["V1"]), num(rows["V2"])] == pytest.approx(r["drops"])
    assert num(rows["check"]) == pytest.approx(sum(r["drops"]))


@pytest.mark.parametrize("example", ["binary-search", "ohms-law"])
def test_example_lessons_lay_out_cleanly(example, tmp_path, monkeypatch):
    pytest.importorskip("pymupdf")
    if example == "ohms-law" and shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg needed to build the synthetic lecture")
    dst = tmp_path / example
    shutil.copytree(EX / example, dst, ignore=shutil.ignore_patterns("materials", "work", "out", "site", ".cache"))
    monkeypatch.setenv("STEMVID_TTS_BACKEND", "tone")
    subprocess.run([sys.executable, str(dst / "make_materials.py"), "--tts", "tone"] if example == "ohms-law" else [sys.executable, str(dst / "make_materials.py")],
                   check=True, capture_output=True)
    from stemvid.ingest import ingest
    from stemvid.project import Project
    from stemvid.render import stills

    p = Project(dst)
    ingest(p, log=lambda *a: None)
    monkeypatch.syspath_prepend(str(dst))
    for f in p.lesson_files():
        rep = stills(p.load_lesson(f.stem), p, log=lambda *a: None)
        assert rep["warnings"] == [], (f.name, rep["warnings"])
    sys.modules.pop("solvers", None)


def test_no_personal_paths_or_secrets_in_repo():
    """Cheap guard; the real leak review is done by a separate reviewer before publishing."""
    pats = [r"/Users/[a-z]", r"/home/[a-z]+/", r"gh[pousr]_[A-Za-z0-9]{20,}", r"sk-[A-Za-z0-9-]{20,}", r"AKIA[0-9A-Z]{16}",
            r"[A-Za-z0-9._%+-]+@(?!users\.noreply\.github\.com|anthropic\.com)[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+", r"BEGIN (RSA|OPENSSH) PRIVATE KEY"]
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    if not files:
        files = [str(p.relative_to(ROOT)) for p in ROOT.rglob("*") if p.is_file() and not {".venv", ".git", "__pycache__", ".pytest_cache", ".ruff_cache"} & set(p.parts)]
    hits = []
    for f in files:
        p = ROOT / f
        if p.suffix in (".ttf", ".png", ".jpg", ".mp4", ".m4a", ".pdf") or not p.is_file():
            continue
        text = p.read_text(errors="ignore")
        hits += [(f, m.group()) for pat in pats for m in re.finditer(pat, text)]
    assert not hits, hits
