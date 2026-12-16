"""Build a static site from the rendered lessons: an index, one page per video (player, captions, chapters, speed,
transcript, exam checklist) and a course-wide checklist. Plain HTML/CSS/JS, no build step, works from any static host
(GitHub Pages, Cloudflare Pages, a USB stick). Put auth in front of it yourself if the material is not public."""
from __future__ import annotations

import html
import json
import shutil
from pathlib import Path

from stemvid.captions import stamp

ASSETS = Path(__file__).resolve().parent / "site"


def _e(s):
    return html.escape(str(s), quote=True)


def _mins(s):
    m, r = divmod(int(round(s)), 60)
    return f"{m}:{r:02d}"


def _page(title, course, body, depth=0):
    up = "../" * depth
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_e(title)}</title><link rel="stylesheet" href="{up}style.css"></head>
<body><header class="top"><a href="{up}index.html">{_e(course)}</a></header>
<main>{body}</main>
<footer>Made with stem-video-harness</footer>
<script src="{up}player.js"></script></body></html>
"""


def _stale(project, meta):
    """True when the lesson file changed after this video was rendered (same check as `stemvid verify`)."""
    from stemvid.render import fingerprint

    try:
        return meta.get("fingerprint") != fingerprint(project.load_lesson(meta["id"]), project)
    except FileNotFoundError:
        return True


def package(project, log=print, allow_stale=False):
    site = project.root / "site"
    shutil.rmtree(site, ignore_errors=True)
    (site / "v").mkdir(parents=True)
    for f in ("style.css", "player.js"):
        shutil.copyfile(ASSETS / f, site / f)
    course = project.cfg["course"]["title"]
    lessons = []
    for d in sorted(p for p in project.out().iterdir() if (p / "meta.json").exists()) if project.out().exists() else []:
        meta = json.loads((d / "meta.json").read_text())
        ver = d / "verify.json"
        meta["verified"] = ver.exists() and json.loads(ver.read_text()).get("ok", False)
        if not allow_stale and _stale(project, meta):
            log(f"WARNING: skipping {meta['id']}: the lesson changed since it was rendered (re-render, or --allow-stale)")
            continue
        lessons.append((d, meta))
    if not lessons:
        raise RuntimeError("nothing rendered yet: run `stemvid render --all` first")
    items, all_checks = [], []
    for d, m in lessons:
        vid = m["id"]
        dst = site / "v" / vid
        dst.mkdir()
        for f in (f"{vid}.mp4", f"{vid}.vtt", f"{vid}-chapters.vtt", "transcript.txt"):
            shutil.copyfile(d / f, dst / f)
        if (d / "hls").exists():
            shutil.copytree(d / "hls", dst / "hls")
        chapters = "".join(f'<li><button data-t="{s}"><span class="t">{_mins(s)}</span> {_e(t)}</button></li>' for s, t in m["chapters"])
        checks = "".join(f"<li><label><input type=checkbox> {_e(x)}</label></li>" for x in m.get("checklist") or [])
        all_checks += [(m["title"], x) for x in m.get("checklist") or []]
        transcript = (d / "transcript.txt").read_text()
        src = "hls/index.m3u8" if (d / "hls").exists() else f"{vid}.mp4"
        body = f"""<h1>{_e(m['title'])}</h1>
<p class="meta">{_mins(m['duration'])} · {len(m['chapters'])} chapters{(' · ' + _e(m['source'])) if m.get('source') else ''}</p>
<figure class="player"><video id="v" controls playsinline preload="metadata" data-src="{_e(src)}" src="{vid}.mp4">
<track kind="captions" src="{vid}.vtt" srclang="en" label="English" default>
<track kind="chapters" src="{vid}-chapters.vtt" srclang="en"></video>
<div class="speed" role="group" aria-label="Playback speed">{''.join(f'<button data-rate="{r}">{r}×</button>' for r in ('0.75', '1', '1.25', '1.5', '2'))}</div></figure>
<section><h2>Chapters</h2><ol class="chapters">{chapters}</ol></section>
{f'<section><h2>Exam checklist</h2><ul class="checks">{checks}</ul></section>' if checks else ''}
<section><details><summary>Transcript</summary><pre class="transcript">{_e(transcript)}</pre></details></section>"""
        (dst / "index.html").write_text(_page(f"{m['title']} · {course}", course, body, depth=2))
        items.append(f"""<li><a href="v/{vid}/index.html"><span class="title">{_e(m['title'])}</span>
<span class="meta">{_mins(m['duration'])} · {len(m['chapters'])} chapters</span>{f'<span class="blurb">{_e(m["blurb"])}</span>' if m.get('blurb') else ''}</a></li>""")
    checklist = ""
    if all_checks:
        checklist = "<section><h2>Everything to be able to do</h2><ul class=\"checks\">" + "".join(
            f"<li><label><input type=checkbox> {_e(x)} <span class=\"from\">{_e(t)}</span></label></li>" for t, x in all_checks) + "</ul></section>"
    body = f"<h1>{_e(course)}</h1><p class=\"meta\">{len(lessons)} videos · {_mins(sum(m['duration'] for _, m in lessons))} total</p><ol class=\"videos\">{''.join(items)}</ol>{checklist}"
    (site / "index.html").write_text(_page(course, course, body))
    log(f"site: {site.relative_to(project.root)}/index.html ({len(lessons)} videos)")
    return site


__all__ = ["package", "stamp"]
