"""stemvid: course materials in, narrated explainer videos out.

  stemvid init DIR                 new course project
  stemvid ingest                   materials/ -> work/ (page text + images, captions, corpus.md)
  stemvid outline                  corpus -> outline.yaml (LLM; or write it in Claude Code)
  stemvid draft ID                 outline entry -> lessons/ID.yaml (LLM; or write it in Claude Code)
  stemvid cues NAME                numbered caption cues of a lecture (for original-narration anchors)
  stemvid stills ID                fast authoring loop: one PNG per beat, contact sheets, layout lint
  stemvid render ID | --all        narration + frames -> MP4, captions, chapters, transcript, checklist
  stemvid verify ID | --all        A/V sync, streams, audio integrity, captions
  stemvid asr-check ID             transcribe generated narration and diff it against the script
  stemvid package                  static site with every video
  stemvid run                      stills (lint) -> render -> verify -> package, for every lesson
  stemvid doctor                   check tools, fonts, TTS/ASR backends
  stemvid setup kokoro             download the local Kokoro voice (~340 MB, checksummed)
Run inside a project folder or pass -p DIR.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys


def _project(a):
    from stemvid.project import Project

    return Project(a.project)


def _lessons(p, a):
    if getattr(a, "all", False) or not a.lesson:
        return [f.stem for f in p.lesson_files()]
    return a.lesson


def cmd_init(a):
    from stemvid.project import init_project

    p = init_project(a.dir, a.title, a.short, a.mode)
    print(f"created {p.root}: put materials in materials/, then `stemvid -p {a.dir} ingest`")


def cmd_ingest(a):
    from stemvid.ingest import ingest

    m = ingest(_project(a), transcribe=not a.no_asr)
    print(f"{len(m)} sources -> work/corpus.md")


def cmd_outline(a):
    from stemvid.llm import outline

    outline(_project(a), a.goal, a.n)


def cmd_draft(a):
    from stemvid.llm import draft

    draft(_project(a), a.id)


def cmd_cues(a):
    from stemvid.ingest import dump_cues

    print("\n".join(dump_cues(_project(a), a.name)))


def cmd_stills(a):
    from stemvid.render import stills

    p = _project(a)
    bad = 0
    for lid in _lessons(p, a):
        rep = stills(p.load_lesson(lid), p)
        print(json.dumps(rep, indent=1))
        bad += len(rep["warnings"])
    if bad and a.strict:
        sys.exit(1)


def cmd_render(a):
    from stemvid.render import render

    p = _project(a)
    for lid in _lessons(p, a):
        render(p.load_lesson(lid), p)


def cmd_verify(a):
    from stemvid.verify import verify

    p = _project(a)
    ok = True
    for lid in _lessons(p, a):
        res = verify(p.load_lesson(lid), p)
        print(json.dumps(res, indent=1))
        ok &= res["ok"]
    sys.exit(0 if ok else 1)


def cmd_asr_check(a):
    from stemvid.asr import check_narration

    p = _project(a)
    for lid in _lessons(p, a):
        res = check_narration(p.load_lesson(lid), p)
        print(f"{lid}: match {res['match']} over {res['words']} words, {len(res['diffs'])} differences")
        for d in res["diffs"]:
            print(f"  [{d['beats']}] {d['script']!r} -> {d['heard']!r}")


def cmd_package(a):
    from stemvid.package import package

    p = _project(a)
    if a.hls:
        p.cfg["render"]["hls"] = True
    package(p, allow_stale=a.allow_stale)


def cmd_run(a):
    from stemvid.package import package
    from stemvid.render import render, stills
    from stemvid.verify import verify

    p = _project(a)
    failed = []
    for lid in _lessons(p, a):
        L = p.load_lesson(lid)
        rep = stills(L, p)
        if rep["warnings"]:
            print(f"{lid}: {len(rep['warnings'])} layout warnings:\n  " + "\n  ".join(rep["warnings"]))
            if a.strict:
                failed.append(lid)
                continue
        render(L, p)
        res = verify(L, p)
        print(f"{lid}: verify {'ok' if res['ok'] else 'FAILED'} ({res['frames_checked']} frames checked)")
        if not res["ok"]:
            print("  " + "\n  ".join(res["fails"]))
            failed.append(lid)
    package(p)
    if failed:
        print(f"FAILED: {failed}")
        sys.exit(1)


def cmd_doctor(a):
    from stemvid import asr
    from stemvid.tts import get_backend

    rows = []
    for tool in ("ffmpeg", "ffprobe"):
        rows.append((tool, shutil.which(tool) is not None, shutil.which(tool) or "not found: install FFmpeg"))
    try:
        import pymupdf  # noqa: F401

        rows.append(("pymupdf (PDF ingest)", True, "ok"))
    except ImportError:
        rows.append(("pymupdf (PDF ingest)", False, "pip install pymupdf"))
    try:
        p = _project(a)
        tcfg, acfg = p.cfg["tts"], p.cfg["asr"]
    except FileNotFoundError:
        p, tcfg, acfg = None, {"backend": "kokoro"}, {}
    ok, msg = get_backend(tcfg).available()
    rows.append((f"tts: {tcfg['backend']}", ok, msg))
    ok, msg = asr.available(acfg)
    rows.append(("asr: whisper.cpp (optional)", ok, msg))
    if shutil.which("ffmpeg"):
        v = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.split("\n")[0]
        rows.append(("ffmpeg version", True, v))
    for name, ok, msg in rows:
        print(f"{'OK ' if ok else 'NO '} {name:28s} {msg}")
    sys.exit(0 if all(ok for n, ok, _ in rows if "optional" not in n) else 1)


def cmd_setup(a):
    from stemvid.tts import download_kokoro

    if a.what == "kokoro":
        d = download_kokoro(a.dest)
        print(f"Kokoro ready in {d}. Set tts.models_dir or STEMVID_KOKORO_DIR if you used a custom location.")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="stemvid", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-p", "--project", default=".", help="course project folder (default: current directory)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init")
    s.add_argument("dir")
    s.add_argument("--title", default="My course")
    s.add_argument("--short", default="")
    s.add_argument("--mode", choices=["generate", "original"], default="generate")
    s.set_defaults(f=cmd_init)
    s = sub.add_parser("ingest")
    s.add_argument("--no-asr", action="store_true", help="don't transcribe lectures without captions")
    s.set_defaults(f=cmd_ingest)
    s = sub.add_parser("outline")
    s.add_argument("--goal", default="")
    s.add_argument("-n", type=int)
    s.set_defaults(f=cmd_outline)
    s = sub.add_parser("draft")
    s.add_argument("id")
    s.set_defaults(f=cmd_draft)
    s = sub.add_parser("cues")
    s.add_argument("name", help="media stem (lecture3), a .vtt path")
    s.set_defaults(f=cmd_cues)
    for name, f in (("stills", cmd_stills), ("render", cmd_render), ("verify", cmd_verify), ("asr-check", cmd_asr_check), ("run", cmd_run)):
        s = sub.add_parser(name)
        s.add_argument("lesson", nargs="*")
        s.add_argument("--all", action="store_true")
        if name in ("stills", "run"):
            s.add_argument("--strict", action="store_true", help="layout warnings are errors")
        s.set_defaults(f=f)
    s = sub.add_parser("package")
    s.add_argument("--hls", action="store_true")
    s.add_argument("--allow-stale", action="store_true", help="include videos whose lesson changed after rendering")
    s.set_defaults(f=cmd_package)
    s = sub.add_parser("doctor")
    s.set_defaults(f=cmd_doctor)
    s = sub.add_parser("setup")
    s.add_argument("what", choices=["kokoro"])
    s.add_argument("--dest")
    s.set_defaults(f=cmd_setup)
    a = ap.parse_args(argv)
    try:
        a.f(a)
    except (ValueError, KeyError, FileNotFoundError, FileExistsError, RuntimeError) as e:
        if os.environ.get("STEMVID_DEBUG"):
            raise
        msg = e.args[0] if isinstance(e, KeyError) and e.args else e
        print(f"stemvid {a.cmd}: error: {msg}  (STEMVID_DEBUG=1 for the traceback)", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
