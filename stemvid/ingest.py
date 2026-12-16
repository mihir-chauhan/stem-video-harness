"""Turn whatever is in materials/ into something an author (Claude or a person) can read and cite.

    materials/slides.pdf        -> work/sources/slides/p001.txt, p001.png, ...   (cite as 'slides#1' or 'slides p.1')
    materials/lecture3.mp4      -> work/captions/lecture3.vtt (the same-named .vtt if present, else transcribed)
    materials/notes.md / .txt   -> work/sources/notes/notes.txt
    materials/urls.txt          -> work/sources/url-01/... (page text, fetched)
    everything                  -> work/corpus.md (one file with page markers) + work/sources.json (manifest)

Other formats (pptx, docx, epub): convert to PDF first (e.g. `soffice --headless --convert-to pdf deck.pptx`).
"""
from __future__ import annotations

import html
import json
import re
import shutil
import urllib.request
from pathlib import Path

from stemvid import asr

AUDIO_VIDEO = {".mp3", ".m4a", ".wav", ".aac", ".flac", ".ogg", ".mp4", ".mov", ".mkv", ".webm"}
TEXT = {".md", ".txt", ".tex", ".rst"}


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "source"


def ingest_pdf(path, dest, cfg):
    import pymupdf

    dest.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open(path)
    pages = []
    for i, page in enumerate(doc, start=1):
        text = page.get_text()
        (dest / f"p{i:03d}.txt").write_text(text)
        if cfg.get("page_images", True):
            z = cfg.get("image_width", 1600) / page.rect.width
            page.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False).save(dest / f"p{i:03d}.png")
        pages.append(dict(page=i, chars=len(text.strip())))
    doc.close()
    empty = [p["page"] for p in pages if p["chars"] < 5]
    return dict(kind="pdf", pages=len(pages), image_only_pages=empty)


def ingest_text(path, dest):
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, dest / (Path(path).stem + ".txt"))
    return dict(kind="text", chars=len(Path(path).read_text(errors="replace")))


def _html_to_text(raw):
    raw = re.sub(r"(?is)<(script|style|nav|footer|header)[^>]*>.*?</\1>", " ", raw)
    raw = re.sub(r"(?i)<br\s*/?>|</p>|</h\d>|</li>|</tr>", "\n", raw)
    text = html.unescape(re.sub(r"<[^>]+>", " ", raw))
    return "\n".join(ln.strip() for ln in re.sub(r"[ \t]+", " ", text).splitlines() if ln.strip())


def ingest_url(url, dest, timeout=30):
    if not url.lower().startswith(("http://", "https://")):
        raise ValueError(f"only http(s) URLs are fetched, not {url!r}")
    dest.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "stem-video-harness/0.1 (+ingest)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        ctype = r.headers.get("Content-Type", "")
        body = r.read()
    if "pdf" in ctype or url.lower().endswith(".pdf"):
        p = dest / "page.pdf"
        p.write_bytes(body)
        return None, p
    text = _html_to_text(body.decode("utf-8", errors="replace"))
    (dest / "page.txt").write_text(f"URL: {url}\n\n{text}")
    return dict(kind="url", url=url, chars=len(text)), None


def ingest(project, log=print, transcribe=True):
    mat, work = project.materials, project.work
    if not mat.exists():
        raise FileNotFoundError(f"{mat} does not exist")
    (work / "sources").mkdir(parents=True, exist_ok=True)
    manifest = {}
    # PDFs first, so slides.pdf keeps the plain name `slides` (slides#3) even if slides.md is added later
    for f in sorted(mat.iterdir(), key=lambda f: (f.suffix.lower() != ".pdf", f.name)):
        if f.name.startswith(".") or f.name.lower() == "readme.md":
            continue
        name = slug(f.stem)
        if name in manifest or name.startswith("url-"):  # slides.pdf + slides.md, or a clash with url-NN
            name = slug(f.name)
        dest = work / "sources" / name
        if f.name != "urls.txt":
            shutil.rmtree(dest, ignore_errors=True)  # re-ingest: no stale pages from an older, longer file
        ext = f.suffix.lower()
        if f.name == "urls.txt":
            for k, url in enumerate([u.strip() for u in f.read_text().splitlines() if u.strip() and not u.startswith("#")], start=1):
                uname = f"url-{k:02d}"
                shutil.rmtree(work / "sources" / uname, ignore_errors=True)
                try:
                    info, pdf = ingest_url(url, work / "sources" / uname)
                    if pdf:
                        info = dict(ingest_pdf(pdf, work / "sources" / uname, project.cfg["ingest"]), url=url)
                    manifest[uname] = dict(file="urls.txt", **info)
                except Exception as e:  # one dead link must not stop the course
                    manifest[uname] = dict(file="urls.txt", kind="url", url=url, error=str(e))
                    log(f"WARNING: could not fetch {url}: {e}")
        elif ext == ".pdf":
            manifest[name] = dict(file=f.name, **ingest_pdf(f, dest, project.cfg["ingest"]))
        elif ext in TEXT:
            manifest[name] = dict(file=f.name, **ingest_text(f, dest))
        elif ext in AUDIO_VIDEO:
            vtt = f.with_suffix(".vtt")
            cap = work / "captions" / f"{f.stem}.vtt"
            cap.parent.mkdir(parents=True, exist_ok=True)
            if vtt.exists():
                shutil.copyfile(vtt, cap)
                how = "provided"
            elif transcribe:
                log(f"transcribing {f.name} ...")
                asr.transcribe(f, cap, project.cfg["asr"])
                how = "transcribed"
            else:
                how = "skipped"
            manifest[name] = dict(file=f.name, kind="media", captions=str(cap.relative_to(project.root)) if cap.exists() else None, captions_from=how)
        elif ext == ".vtt" and any(f.with_suffix(x).exists() for x in AUDIO_VIDEO):
            continue
        else:
            log(f"skipping {f.name} (unsupported type; convert to PDF or text)")
        if name in manifest:
            log(f"{f.name}: {manifest[name].get('kind')} " + ", ".join(f"{k}={v}" for k, v in manifest[name].items() if k in ("pages", "chars", "captions_from")))
    (work / "sources.json").write_text(json.dumps(manifest, indent=1))
    write_corpus(project, manifest)
    return manifest


def write_corpus(project, manifest):
    """One markdown file an LLM can read end to end, with a citation marker per page."""
    parts = [f"# Corpus for {project.cfg['course']['title']}\n",
             "Cite pages as `name p.N`; slide images for SlideImage are `name#N`.\n"]
    from stemvid.captions import read_vtt, stamp

    for name, info in manifest.items():
        d = project.work / "sources" / name
        if info.get("kind") == "pdf" or (info.get("kind") == "url" and (d / "p001.txt").exists()):
            parts.append(f"\n## {name} ({info.get('file')}, {info.get('pages')} pages)\n")
            for p in sorted(d.glob("p*.txt")):
                parts.append(f"\n### {name} p.{int(p.stem[1:])}\n\n{p.read_text().strip()}\n")
        elif info.get("kind") in ("text", "url") and not info.get("error"):
            for p in sorted(d.glob("*.txt")):
                parts.append(f"\n## {name} ({info.get('file') if info.get('kind') == 'text' else info.get('url')})\n\n{p.read_text().strip()}\n")
        elif info.get("kind") == "media" and info.get("captions"):
            parts.append(f"\n## {name} (lecture audio, {info['file']}; captions {info['captions_from']})\n\n")
            for k, c in enumerate(read_vtt(project.root / info["captions"])):
                parts.append(f"[cue {k} @{stamp(c['start'])}] {c['text']}\n")
    (project.work / "corpus.md").write_text("".join(parts))


def dump_cues(project, name):
    """Numbered caption cues of a lecture: what `at=` refers to in original-narration lessons."""
    from stemvid.captions import read_vtt, stamp

    p = Path(name)
    if not p.exists():
        p = project.work / "captions" / f"{Path(name).stem}.vtt"
    if not p.exists():
        p = project.root / name
    return [f"{k:4d} @{stamp(c['start'])}  {c['text']}" for k, c in enumerate(read_vtt(p))]

