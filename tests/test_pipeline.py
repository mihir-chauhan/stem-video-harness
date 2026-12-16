"""End-to-end: ingest -> stills -> render -> verify -> package, in both narration modes, plus tamper tests that prove
the verifier actually fails on broken videos (a checker that never fails proves nothing)."""
import shutil
import subprocess
import textwrap

import numpy as np
import pytest
import soundfile as sf
from conftest import needs_ffmpeg

from stemvid.captions import write_vtt
from stemvid.package import package
from stemvid.render import render, stills
from stemvid.tts import SR, ToneBackend
from stemvid.verify import verify


@needs_ffmpeg
def test_generate_mode_end_to_end(tiny_project):
    L = tiny_project.load_lesson("l01")
    rep = stills(L, tiny_project)
    assert rep["warnings"] == [] and rep["beats"] == 5 and (tiny_project.out("l01") / "sheet00.jpg").exists()
    meta = render(L, tiny_project, log=lambda *a: None)
    out = tiny_project.out("l01")
    for f in ("l01.mp4", "l01.vtt", "l01-chapters.vtt", "transcript.txt", "checklist.md", "meta.json"):
        assert (out / f).exists(), f
    assert len(meta["chapters"]) == 3 and meta["mode"] == "generate"
    res = verify(L, tiny_project)
    assert res["ok"], res["fails"]
    assert res["frames_checked"] >= 8
    site = package(tiny_project, log=lambda *a: None)
    page = (site / "v" / "l01" / "index.html").read_text()
    assert 'kind="captions"' in page and "Read a table" in page and (site / "v" / "l01" / "l01.mp4").exists()
    assert "Tiny lesson" in (site / "index.html").read_text()


@needs_ffmpeg
def test_verify_catches_shifted_video(tiny_project):
    L = tiny_project.load_lesson("l01")
    render(L, tiny_project, log=lambda *a: None)
    mp4 = tiny_project.out("l01") / "l01.mp4"
    bad = mp4.with_name("shifted.mp4")
    # delay the picture by 2.5 s against the audio: every beat now shows the previous beat's picture
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp4), "-vf", "tpad=start_duration=2.5:start_mode=clone,trim=duration=999",
                    "-an", "-c:v", "libx264", str(bad.with_name("v.mp4"))], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(bad.with_name("v.mp4")), "-i", str(mp4), "-map", "0:v", "-map", "1:a",
                    "-c", "copy", "-shortest", str(bad)], check=True)
    shutil.move(bad, mp4)
    res = verify(L, tiny_project)
    assert not res["ok"] and any("beat" in f for f in res["fails"])


@needs_ffmpeg
def test_verify_catches_edited_script(tiny_project):
    L = tiny_project.load_lesson("l01")
    render(L, tiny_project, log=lambda *a: None)
    L.beats[1]["els"][1].values[0] = 99  # the lesson changed after rendering
    res = verify(L, tiny_project)
    assert not res["ok"]


def _lecture(project, sentences, codec="aac"):
    tone = ToneBackend({})
    pieces, cues, t = [], [], 0.0
    for s in sentences:
        a = tone.synth(s)
        cues.append(dict(start=t, end=t + len(a) / SR, text=s))
        pieces += [a, np.zeros(int(0.4 * SR), np.float32)]
        t += len(a) / SR + 0.4
    wav = project.materials / "lec.wav"
    sf.write(wav, np.concatenate(pieces), SR)
    ext = "m4a" if codec == "aac" else "mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-c:a", "aac" if codec == "aac" else "libmp3lame", str(project.materials / f"lec.{ext}")], check=True)
    wav.unlink()
    write_vtt(project.materials / "lec.vtt", cues)
    return f"materials/lec.{ext}"


ORIGINAL = """
id: o1
title: Original narration
narration: {{media: {media}, captions: materials/lec.vtt}}
scenes:
  - title: Part one
    elements:
      f: {{type: flow, x: 100, y: 200, w: 1400, h: 250, nodes: [push, flow, back]}}
    beats:
      - {{say: intro, at: 0, show: f}}
      - {{say: more, at: 2, hl: ["f:1"]}}
  - title: Part two
    elements:
      b: {{type: box, x: 300, y: 300, w: 800, h: 200, text: Done}}
    beats:
      - {{say: end, at: 3, show: b}}
checklist: [Explain the flow]
"""


@needs_ffmpeg
def test_original_mode_keeps_audio_bit_identical(tiny_project):
    media = _lecture(tiny_project, ["First sentence of the lecture here.", "Second one is a bit longer than the first one.",
                                    "Third sentence.", "The fourth and final sentence of this lecture."])
    (tiny_project.lessons_dir / "o1.yaml").write_text(ORIGINAL.format(media=media))
    L = tiny_project.load_lesson("o1")
    meta = render(L, tiny_project, log=lambda *a: None)
    assert meta["mode"] == "original" and meta["audio_copied"] and meta["checklist"] == ["Explain the flow"]
    res = verify(L, tiny_project)
    assert res["ok"], res["fails"]
    # captions are the lecture's own
    assert (tiny_project.out("o1") / "o1.vtt").read_text().count("-->") == 4


@needs_ffmpeg
def test_original_mode_reencodes_non_aac(tiny_project):
    if "libmp3lame" not in subprocess.run(["ffmpeg", "-v", "error", "-encoders"], capture_output=True, text=True).stdout:
        pytest.skip("no mp3 encoder")
    media = _lecture(tiny_project, ["One two three four five.", "Six seven eight nine.", "Ten eleven twelve.", "Thirteen fourteen."], codec="mp3")
    (tiny_project.lessons_dir / "o1.yaml").write_text(ORIGINAL.format(media=media))
    L = tiny_project.load_lesson("o1")
    meta = render(L, tiny_project, log=lambda *a: None)
    assert not meta["audio_copied"]
    res = verify(L, tiny_project)
    assert res["ok"], res["fails"]


@needs_ffmpeg
def test_original_mode_rejects_bad_anchors(tiny_project):
    media = _lecture(tiny_project, ["a b c d", "e f g h", "i j k l", "m n o p"])
    spec = ORIGINAL.format(media=media).replace("at: 3", "at: 1")
    (tiny_project.lessons_dir / "o1.yaml").write_text(spec)
    with pytest.raises(ValueError, match="anchors must increase"):
        render(tiny_project.load_lesson("o1"), tiny_project, log=lambda *a: None)
    (tiny_project.lessons_dir / "o1.yaml").write_text(ORIGINAL.format(media=media).replace("at: 3", "at: 30"))
    with pytest.raises(ValueError, match="out of range"):
        render(tiny_project.load_lesson("o1"), tiny_project, log=lambda *a: None)
    (tiny_project.lessons_dir / "o1.yaml").write_text(ORIGINAL.format(media=media).replace("at: 0", "at: 1").replace("at: 2", "at: 2"))
    with pytest.raises(ValueError, match="first beat must start at 0"):
        render(tiny_project.load_lesson("o1"), tiny_project, log=lambda *a: None)


def test_ingest_pdf_text_and_corpus(tiny_project):
    pymupdf = pytest.importorskip("pymupdf")
    from stemvid.ingest import ingest

    doc = pymupdf.open()
    for i in range(2):
        doc.new_page(width=400, height=300).insert_text((40, 60), f"Slide number {i + 1}: entropy", fontsize=18)
    doc.save(tiny_project.materials / "Week 1 Slides.pdf")
    (tiny_project.materials / "notes.md").write_text("# Notes\nEntropy never decreases.")
    (tiny_project.materials / "notes.pdf").write_bytes((tiny_project.materials / "Week 1 Slides.pdf").read_bytes())  # same slug as notes.md
    import functools
    import http.server
    import threading

    web = tiny_project.root / "web"
    web.mkdir()
    (web / "page.html").write_text("<html><script>x()</script><p>Second law of thermodynamics</p></html>")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(web)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        (tiny_project.materials / "urls.txt").write_text(f"http://127.0.0.1:{srv.server_address[1]}/page.html\nfile:///etc/hosts\n")
        m = ingest(tiny_project, log=lambda *a: None)
    finally:
        srv.shutdown()
    assert m["week-1-slides"]["pages"] == 2 and m["notes"]["kind"] == "pdf" and m["notes-md"]["kind"] == "text"
    assert m["url-01"]["kind"] == "url" and "only http" in m["url-02"]["error"]
    assert "Second law" in (tiny_project.work / "sources" / "url-01" / "page.txt").read_text()
    src = tiny_project.work / "sources" / "week-1-slides"
    assert "Slide number 2" in (src / "p002.txt").read_text() and (src / "p001.png").exists()
    corpus = (tiny_project.work / "corpus.md").read_text()
    assert "### week-1-slides p.2" in corpus and "Entropy never decreases" in corpus
    assert tiny_project.resolve("week-1-slides#2").name == "p002.png"
    with pytest.raises(ValueError, match="inside the project"):
        tiny_project.resolve("/etc/hosts")
    # re-ingesting a shorter PDF leaves no stale pages
    doc = pymupdf.open()
    doc.new_page(width=400, height=300).insert_text((40, 60), "only page", fontsize=18)
    doc.save(tiny_project.materials / "Week 1 Slides.pdf")
    (tiny_project.materials / "urls.txt").unlink()
    ingest(tiny_project, log=lambda *a: None)
    assert not (src / "p002.txt").exists() and "### week-1-slides p.2" not in (tiny_project.work / "corpus.md").read_text()


def test_ingest_dead_url_does_not_stop_the_run(tiny_project):
    from stemvid.ingest import ingest

    (tiny_project.materials / "urls.txt").write_text("http://127.0.0.1:9/nothing-here\n")
    m = ingest(tiny_project, log=lambda *a: None)
    assert "error" in m["url-01"]


def test_cli_init_and_doctor(tmp_path, monkeypatch):
    from stemvid.cli import main

    main(["init", str(tmp_path / "c"), "--title", "Physics 1", "--short", "PHYS 1"])
    assert "Physics 1" in (tmp_path / "c" / "course.yaml").read_text()
    monkeypatch.setenv("STEMVID_TTS_BACKEND", "tone")
    with pytest.raises(SystemExit) as e:
        main(["-p", str(tmp_path / "c"), "doctor"])
    assert e.value.code in (0, 1)


def test_unknown_config_key_rejected(tmp_path):
    from stemvid.project import Project

    (tmp_path / "course.yaml").write_text("course: {title: x}\ncolour: red\n")
    with pytest.raises(ValueError, match="unknown keys"):
        Project(tmp_path)


def test_llm_command_backend_outline_and_draft(tiny_project, tmp_path):
    import sys

    from stemvid.llm import draft, outline

    (tiny_project.work / "corpus.md").write_text("# Corpus\n### notes p.1\nArrays.\n")
    fake = tmp_path / "fake_llm.py"
    fake.write_text(textwrap.dedent('''
        import sys
        prompt = sys.stdin.read()
        if "Plan the curriculum" in prompt:
            print("```yaml\\nvideos:\\n  - {id: l09, title: Arrays, goal: Index an array, sources: [notes p.1]}\\n```")
        else:
            print("```yaml\\nid: l09\\ntitle: Arrays\\nscenes:\\n  - title: S\\n    beats:\\n      - say: Hello.\\n```")
    '''))
    tiny_project.cfg["llm"] = {"backend": "command", "command": f"{sys.executable} {fake}"}
    data = outline(tiny_project, log=lambda *a: None)
    assert data["videos"][0]["id"] == "l09"
    p = draft(tiny_project, "l09", log=lambda *a: None)
    assert tiny_project.load_lesson("l09").title == "Arrays" and p.name == "l09.yaml"


def test_cues_dump(tiny_project):
    from stemvid.ingest import dump_cues

    write_vtt(tiny_project.root / "x.vtt", [dict(start=0, end=1, text="a"), dict(start=1, end=2, text="b")])
    lines = dump_cues(tiny_project, "x.vtt")
    assert lines[1].split()[0] == "1" and lines[1].endswith("b")



@needs_ffmpeg
def test_verify_catches_stale_render_after_yaml_edit(tiny_project):
    """A one-character edit to the lesson file after rendering must fail verify, even if the pixels barely change."""
    import sys as _sys

    render(tiny_project.load_lesson("l01"), tiny_project, log=lambda *a: None)
    assert verify(tiny_project.load_lesson("l01"), tiny_project)["ok"]
    f = tiny_project.lessons_dir / "l01.yaml"
    f.write_text(f.read_text().replace("values: [1, 2, 3]", "values: [1, 2, 4]"))
    r = subprocess.run([_sys.executable, "-m", "stemvid.cli", "-p", str(tiny_project.root), "verify", "l01"], capture_output=True, text=True)
    assert r.returncode == 1 and "changed since this video was rendered" in r.stdout


def test_fingerprint_is_stable_across_processes(tiny_project):
    import sys as _sys

    code = ("import sys; from stemvid.project import Project; from stemvid.render import fingerprint; "
            "p = Project(sys.argv[1]); print(fingerprint(p.load_lesson('l01'), p))")
    outs = {subprocess.run([_sys.executable, "-c", code, str(tiny_project.root)], capture_output=True, text=True,
                           env={**__import__("os").environ, "PYTHONHASHSEED": str(seed)}).stdout for seed in (1, 2, 3)}
    assert len(outs) == 1 and len(outs.pop().strip()) == 16


def test_cli_errors_are_one_line(tiny_project):
    import sys as _sys

    f = tiny_project.lessons_dir / "l01.yaml"
    f.write_text(f.read_text().replace("- say: This is the first", "- sya: This is the first"))
    r = subprocess.run([_sys.executable, "-m", "stemvid.cli", "-p", str(tiny_project.root), "stills", "l01"], capture_output=True, text=True)
    assert r.returncode == 1 and "Traceback" not in r.stderr and "unknown keys ['sya']" in r.stderr


@needs_ffmpeg
def test_package_skips_stale_renders(tiny_project):
    render(tiny_project.load_lesson("l01"), tiny_project, log=lambda *a: None)
    f = tiny_project.lessons_dir / "l01.yaml"
    f.write_text(f.read_text().replace("text: Alpha", "text: Beta"))
    logs = []
    with pytest.raises(RuntimeError, match="nothing rendered"):
        package(tiny_project, log=logs.append)
    assert any("skipping l01" in m for m in logs)
    assert (package(tiny_project, log=lambda *a: None, allow_stale=True) / "v" / "l01" / "index.html").exists()
