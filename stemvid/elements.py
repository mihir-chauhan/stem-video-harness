"""Drawable elements. Coordinates are in the fixed 1600x900 canvas.

Every element is added to a scene hidden, then shown / highlighted / changed beat by beat. An element draws itself
with `draw(im, d, ctx)`; `ctx.t` is seconds since its beat started and `ctx.dur` the beat length, so elements that set
`animated = True` (slide zooms, progressive reveals, moving dots) can change frame by frame. Static elements are
rendered once per beat.

To add a new kind of drawing, subclass `El` in your lesson file (or a plugin module): implement `draw` and `bbox`.
"""
from __future__ import annotations

import math

from PIL import Image, ImageDraw

from stemvid import theme as th
from stemvid.theme import W, font, wrap
from stemvid.theme import text_width as tw


def T():
    return th.THEME


def col(c):
    return T().col(c)


def _fit(d, s, width, height, size, bold=False, mono=False, ctx=None, who=""):
    return th.fit(d, s, width, height, size, bold, mono, warn=getattr(ctx, "warn", None), who=who)


def _ease(k):
    k = min(1.0, max(0.0, k))
    return k * k * (3 - 2 * k)


def reveal_count(ctx, n, frac=0.45, lo=0.25, hi=1.3):
    """How many of n items are visible at ctx.t when they appear in order over the first `frac` of the beat."""
    if n <= 1 or ctx is None or ctx.still_final:
        return n
    step = min(hi, max(lo, ctx.dur * frac / n))
    return min(n, 1 + int(ctx.t / step))


class El:
    overlay = False  # overlays (arrows, frames, tags) are ignored by the overlap lint
    animated = False  # True = drawn every frame, not once per beat

    def __init__(self):
        self.visible = False
        self.hls = set()
        self.id = None

    def highlight(self, sub):
        self.hls.add(sub)

    def bbox(self):
        return None

    def draw(self, im, d, ctx):  # pragma: no cover - interface
        raise NotImplementedError


class Box(El):
    """Rounded box with a bold title and an optional smaller second line (sub)."""

    def __init__(self, x, y, w, h, text, color="blue", sub=None, size=30, mono=False, align="center"):
        super().__init__()
        self.x, self.y, self.w, self.h = x, y, w, h
        self.text, self.color, self.sub, self.size, self.mono, self.align = text, color, sub, size, mono, align

    def bbox(self):
        return (self.x, self.y, self.x + self.w, self.y + self.h)

    def draw(self, im, d, ctx):
        fill, bord, txt = col(self.color)
        hot = bool(self.hls)
        d.rounded_rectangle(self.bbox(), radius=14, fill=fill, outline=T().highlight if hot else bord, width=6 if hot else 3)
        pad = 16
        inner = self.h - 2 * pad
        if self.sub:
            f1, l1, h1 = _fit(d, self.text, self.w - 2 * pad, inner * 0.5, self.size, True, self.mono, ctx, self.id)
            f2, l2, h2 = _fit(d, self.sub, self.w - 2 * pad, inner * 0.5, max(th.MIN_FONT, self.size - 6), False, self.mono, ctx, self.id)
            total = len(l1) * h1 + len(l2) * h2 + 6
        else:
            f1, l1, h1 = _fit(d, self.text, self.w - 2 * pad, inner, self.size, True, self.mono, ctx, self.id)
            l2, h2, f2 = [], 0, None
            total = len(l1) * h1
        y = self.y + (self.h - total) / 2
        for ln in l1:
            x = self.x + pad if self.align == "left" else self.x + (self.w - tw(d, ln, f1)) / 2
            d.text((x, y), ln, font=f1, fill=txt)
            y += h1
        y += 6
        for ln in l2:
            x = self.x + pad if self.align == "left" else self.x + (self.w - tw(d, ln, f2)) / 2
            d.text((x, y), ln, font=f2, fill=T().ink)
            y += h2


class Text(El):
    def __init__(self, x, y, text, size=30, color=None, bold=False, mono=False, w=700, align="left"):
        super().__init__()
        self.x, self.y, self.text, self.size, self.color = x, y, text, size, color
        self.bold, self.mono, self.w, self.align = bold, mono, w, align
        self._h = size * 1.3

    def bbox(self):
        return (self.x, self.y, self.x + self.w, self.y + self._h)

    def draw(self, im, d, ctx):
        f = font(self.size, self.bold, self.mono)
        lines = wrap(d, self.text, f, self.w)
        y = self.y
        c = self.color or T().ink
        c = T().palette[c][2] if c in T().palette else c
        if self.hls:
            d.rounded_rectangle((self.x - 10, self.y - 6, self.x + self.w + 10, self.y + len(lines) * self.size * 1.3 + 6), radius=10, fill=T().highlight_fill)
        for ln in lines:
            x = self.x if self.align == "left" else self.x + (self.w - tw(d, ln, f)) / 2
            d.text((x, y), ln, font=f, fill=c)
            y += self.size * 1.3
        self._h = y - self.y
        if self.size < th.MIN_FONT and ctx:
            ctx.warn(f"font below {th.MIN_FONT}px in {self.id}")


class Lines(El):
    """Worked-example lines. Items: str, or (str, color). Highlight sub = line index. `upto(n)` reveals the first n."""

    def __init__(self, x, y, lines, size=28, mono=True, w=700, gap=1.45, title=None):
        super().__init__()
        self.x, self.y, self.lines, self.size, self.mono, self.w, self.gap, self.title = x, y, list(lines), size, mono, w, gap, title
        self.shown = len(self.lines)

    def upto(self, n):
        self.shown = n
        return self

    def _items(self):
        return [(ln, None) if isinstance(ln, str) else (ln[0], ln[1]) for ln in self.lines[: self.shown]]

    def bbox(self):
        n = sum(max(1, math.ceil(len(t) * self.size * (0.6 if self.mono else 0.52) / self.w)) for t, _ in self._items())
        return (self.x, self.y, self.x + self.w, self.y + (n + (1 if self.title else 0)) * self.size * self.gap)

    def draw(self, im, d, ctx):
        y = self.y
        f = font(self.size, False, self.mono)
        fb = font(self.size, True, self.mono)
        if self.title:
            d.text((self.x, y), self.title, font=font(self.size - 2, True), fill=T().muted)
            y += self.size * self.gap
        for i, (t, c) in enumerate(self._items()):
            wl = wrap(d, t, f, self.w)
            if i in self.hls:
                d.rounded_rectangle((self.x - 10, y - 5, self.x + self.w + 10, y + len(wl) * self.size * self.gap - self.size * (self.gap - 1) + 7),
                                    radius=8, fill=T().highlight_fill, outline=T().highlight, width=3)
            for ln in wl:
                fill = (T().palette[c][2] if c in T().palette else c) if c else T().ink
                d.text((self.x, y), ln, font=fb if i in self.hls else f, fill=fill)
                y += self.size * self.gap


class Code(El):
    """Light code panel, one row per line. Highlight sub = line index; `mark(i, color)` tints a row."""

    def __init__(self, x, y, w, lines, size=26, title=None, rowh=None):
        super().__init__()
        self.x, self.y, self.w, self.lines, self.size, self.title = x, y, w, list(lines), size, title
        self.rowh = rowh or int(size * 1.6)
        self.marks = {}

    def mark(self, i, color):
        self.marks[i] = color
        return self

    def bbox(self):
        top = self.y + (self.size + 14 if self.title else 0)
        return (self.x, self.y, self.x + self.w, top + self.rowh * len(self.lines))

    def draw(self, im, d, ctx):
        y = self.y
        if self.title:
            d.text((self.x, y), self.title, font=font(self.size - 2, True), fill=T().muted)
            y += self.size + 14
        f = font(self.size, False, True)
        fb = font(self.size, True, True)
        for i, ln in enumerate(self.lines):
            hot = i in self.hls
            fill = col(self.marks[i])[0] if i in self.marks else "#ffffff"
            d.rectangle((self.x, y, self.x + self.w, y + self.rowh), fill=T().highlight_fill if hot else fill, outline=T().rule, width=2)
            if hot:
                d.rectangle((self.x - 2, y - 2, self.x + self.w + 2, y + self.rowh + 2), outline=T().highlight, width=5)
            ff = fb if hot else f
            if tw(d, ln, ff) > self.w - 24 and ctx:
                ctx.warn(f"code line too wide in {self.id}: {ln!r}")
            d.text((self.x + 12, y + (self.rowh - self.size) / 2 - 2), ln, font=ff, fill=T().ink)
            y += self.rowh


class Cells(El):
    """A row of cells (an array, a register file, a set drawn as slots). Highlight sub = index.
    `labels` = small text under each cell (indices). `pointers` = {name: index} drawn as labelled arrows above."""

    def __init__(self, x, y, values, cw=80, ch=60, labels=None, title=None, color="blue", size=26, mono=True):
        super().__init__()
        self.x, self.y, self.values, self.cw, self.ch = x, y, list(values), cw, ch
        self.labels, self.title, self.color, self.size, self.mono = labels, title, color, size, mono
        self.marks = {}
        self.pointers = {}

    def mark(self, i, color):
        if color is None:
            self.marks.pop(i, None)
        else:
            self.marks[i] = color
        return self

    def set(self, i, v):
        self.values[i] = v
        return self

    def point(self, name, i):
        """Put a named pointer (e.g. lo, mid, hi) above cell i; i=None removes it."""
        if i is None:
            self.pointers.pop(name, None)
        else:
            self.pointers[name] = i
        return self

    def _labels(self, d):
        """One label per pointed-at cell ('lo, mid'), centred over it: (text, cx, x0, x1)."""
        by = {}
        for name, i in self.pointers.items():
            by.setdefault(i, []).append(name)
        f = font(24, True)
        out = []
        for i, names in sorted(by.items()):
            s = ", ".join(names)
            cx = self.x + i * self.cw + self.cw / 2
            w = tw(d, s, f)
            out.append((s, cx, cx - w / 2, cx + w / 2))
        return out

    def bbox(self):
        bottom = self.y + self.ch + (32 if self.labels else 0) + (36 if self.title else 0)
        return (self.x, self.y - (48 if self.pointers else 0), self.x + self.cw * len(self.values), bottom)

    def draw(self, im, d, ctx):
        y = self.y
        for i, v in enumerate(self.values):
            x = self.x + i * self.cw
            fill, bord, _ = col(self.marks.get(i, self.color))
            d.rectangle((x, y, x + self.cw, y + self.ch), fill=fill, outline=bord, width=2)
            if v != "":
                f, ls, lh = _fit(d, str(v), self.cw - 8, self.ch - 6, self.size, False, self.mono, ctx, self.id)
                yy = y + (self.ch - len(ls) * lh) / 2
                for ln in ls:
                    d.text((x + (self.cw - tw(d, ln, f)) / 2, yy), ln, font=f, fill=T().ink)
                    yy += lh
            if self.labels:
                lab = str(self.labels[i])
                f = font(22)
                d.text((x + (self.cw - tw(d, lab, f)) / 2, y + self.ch + 4), lab, font=f, fill=T().muted)
        if self.title:  # caption under the array, so pointer labels above never collide with it
            d.text((self.x, y + self.ch + (32 if self.labels else 0) + 4), self.title, font=font(24, True), fill=T().muted)
        for i in self.hls:
            if isinstance(i, int):
                x = self.x + i * self.cw
                d.rectangle((x - 3, y - 3, x + self.cw + 3, y + self.ch + 3), outline=T().highlight, width=6)
        labels = self._labels(d)
        f = font(24, True)
        for k, (s, cx, x0, _x1) in enumerate(labels):
            d.text((x0, y - 46), s, font=f, fill=T().highlight)
            d.line((cx, y - 16, cx, y - 4), fill=T().highlight, width=4)
            _arrowhead(d, (cx, y - 2), math.pi / 2, T().highlight, 12)
            if ctx and k and x0 < labels[k - 1][3] + 6:
                ctx.warn(f"pointer labels collide in {self.id}: {labels[k - 1][0]!r} and {s!r} (use wider cells)")


class Table(El):
    """Grid with a header row. rows: list of lists of str ('' = empty cell). Highlight sub = (r, c), ('row', r) or ('col', c).
    r indexes data rows from 0; the header is not counted. `set(r, c, v)`, `mark(r, c, color)`, `show_rows(n)`."""

    def __init__(self, x, y, header, rows, colw, rowh=52, size=26, mono=False, title=None, hcolor="blue", firstcol_bold=True):
        super().__init__()
        self.x, self.y, self.header, self.rows = x, y, list(header), [list(r) for r in rows]
        self.colw = colw if isinstance(colw, list) else [colw] * len(header)
        self.rowh, self.size, self.mono, self.title, self.hcolor, self.fcb = rowh, size, mono, title, hcolor, firstcol_bold
        self.marks = {}
        self.nrows = len(self.rows)

    def set(self, r, c, v):
        self.rows[r][c] = v
        return self

    def mark(self, r, c, color):
        self.marks[(r, c)] = color
        return self

    def show_rows(self, n):
        self.nrows = n
        return self

    def bbox(self):
        top = self.y + (36 if self.title else 0)
        return (self.x, self.y, self.x + sum(self.colw), top + self.rowh * (len(self.rows) + 1))

    def _cell(self, r, c):
        top = self.y + (36 if self.title else 0)
        x = self.x + sum(self.colw[:c])
        y = top + self.rowh * (r + 1)
        return (x, y, x + self.colw[c], y + self.rowh)

    def draw(self, im, d, ctx):
        y = self.y
        if self.title:
            d.text((self.x, y), self.title, font=font(24, True), fill=T().muted)
            y += 36
        _, hb, _ = col(self.hcolor)
        x = self.x
        for c, h in enumerate(self.header):
            d.rectangle((x, y, x + self.colw[c], y + self.rowh), fill=hb, outline="#ffffff", width=2)
            f, ls, lh = _fit(d, h, self.colw[c] - 12, self.rowh - 6, self.size, True, self.mono, ctx, self.id)
            yy = y + (self.rowh - len(ls) * lh) / 2
            for ln in ls:
                d.text((x + (self.colw[c] - tw(d, ln, f)) / 2, yy), ln, font=f, fill="#ffffff")
                yy += lh
            x += self.colw[c]
        hot = set()
        for h in self.hls:
            if isinstance(h, tuple) and h[0] == "row":
                hot |= {(h[1], c) for c in range(len(self.header))}
            elif isinstance(h, tuple) and h[0] == "col":
                hot |= {(r, h[1]) for r in range(len(self.rows))}
            elif isinstance(h, tuple):
                hot.add(tuple(h))
        for r in range(min(self.nrows, len(self.rows))):
            for c in range(len(self.header)):
                x0, y0, x1, y1 = self._cell(r, c)
                m = self.marks.get((r, c))
                fill = T().highlight_fill if (r, c) in hot else (col(m)[0] if m else ("#ffffff" if c else "#f1f5f9"))
                d.rectangle((x0, y0, x1, y1), fill=fill, outline=T().rule, width=2)
                v = str(self.rows[r][c])
                if v:
                    f, ls, lh = _fit(d, v, self.colw[c] - 12, self.rowh - 6, self.size, c == 0 and self.fcb, self.mono, ctx, self.id)
                    yy = y0 + (self.rowh - len(ls) * lh) / 2
                    for ln in ls:
                        d.text((x0 + (self.colw[c] - tw(d, ln, f)) / 2, yy), ln, font=f, fill=T().ink)
                        yy += lh
        for r, c in hot:
            if r < min(self.nrows, len(self.rows)):
                x0, y0, x1, y1 = self._cell(r, c)
                d.rectangle((x0 - 2, y0 - 2, x1 + 2, y1 + 2), outline=T().highlight, width=5)


# ------------------------------------------------------------------------------------------------ edges
def _border(rect, toward):
    x0, y0, x1, y1 = rect
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    dx, dy = toward[0] - cx, toward[1] - cy
    if dx == 0 and dy == 0:
        return (cx, cy)
    sx = (x1 - x0) / 2 / abs(dx) if dx else 1e9
    sy = (y1 - y0) / 2 / abs(dy) if dy else 1e9
    s = min(sx, sy)
    return (cx + dx * s, cy + dy * s)


def _arrowhead(d, p, ang, c, size=18):
    d.polygon([p, (p[0] - size * math.cos(ang - 0.45), p[1] - size * math.sin(ang - 0.45)),
               (p[0] - size * math.cos(ang + 0.45), p[1] - size * math.sin(ang + 0.45))], fill=c)


def _curve(a, b, bend):
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1
    return (mx - dy / L * bend, my + dx / L * bend)


def _bez(a, c, b, n=40):
    return [((1 - t) ** 2 * a[0] + 2 * (1 - t) * t * c[0] + t * t * b[0], (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * c[1] + t * t * b[1])
            for t in [i / n for i in range(n + 1)]]


def _dashed(d, pts, c, w):
    on, acc = True, 0
    for p, q in zip(pts, pts[1:]):
        if on:
            d.line([p, q], fill=c, width=w)
        acc += math.hypot(q[0] - p[0], q[1] - p[1])
        if acc > 12:
            on, acc = not on, 0


def _label(d, p, s, color, size=22):
    f = font(size, True)
    w = tw(d, s, f)
    d.rounded_rectangle((p[0] - w / 2 - 8, p[1] - size / 2 - 6, p[0] + w / 2 + 8, p[1] + size / 2 + 6), radius=8, fill="#ffffff", outline=color, width=2)
    d.text((p[0] - w / 2, p[1] - size / 2 - 2), s, font=f, fill=color)


def draw_edge(d, ra, rb, bend=0, color=None, width=4, label=None, dashed=False, lsize=22, head=True, dot=None):
    """Edge between two rects (a point is a zero-size rect). `dot` in [0, 1] draws a moving token along it."""
    color = color or T().ink
    if ra == rb and ra[0] != ra[2]:  # self loop on the right side
        x1, ym = ra[2], (ra[1] + ra[3]) / 2
        pts = [(x1, ym - 18)] + [(x1 + 60 * math.sin(math.pi * t / 30), ym - 18 + 36 * t / 30) for t in range(31)]
        d.line(pts, fill=color, width=width)
        _arrowhead(d, pts[-1], math.pi, color)
        if label:
            _label(d, (x1 + 78 + tw(d, label, font(lsize, True)) / 2, ym), label, color, lsize)
        return
    ca = ((ra[0] + ra[2]) / 2, (ra[1] + ra[3]) / 2)
    cb = ((rb[0] + rb[2]) / 2, (rb[1] + rb[3]) / 2)
    ctrl = _curve(ca, cb, bend)
    a = _border(ra, ctrl if bend else cb)
    b = _border(rb, ctrl if bend else ca)
    ctrl = _curve(a, b, bend)
    pts = _bez(a, ctrl, b)
    if dashed:
        _dashed(d, pts[:-2], color, width)
    else:
        d.line(pts[:-1], fill=color, width=width, joint="curve")
    if head:
        ang = math.atan2(pts[-1][1] - pts[-3][1], pts[-1][0] - pts[-3][0])
        _arrowhead(d, b, ang, color)
    if dot is not None:
        p = pts[min(len(pts) - 1, int((dot % 1) * (len(pts) - 1)))]
        d.ellipse((p[0] - 9, p[1] - 9, p[0] + 9, p[1] + 9), fill=T().highlight, outline=T().bg, width=2)
    if label:
        _label(d, pts[len(pts) // 2], label, color, lsize)


class Graph(El):
    """Nodes (boxes with a bold name and optional mono body lines) and directed edges.
    nodes: {name: (x, y, w, h)} or {name: dict(x=, y=, w=, h=, body=[...], color=, label=)};
    edges: [(a, b)] or (a, b, dict(bend=, label=, color=, dashed=)).
    Highlight sub: node name, or 'a>b' for an edge. g.color(n, c), g.tag(n, text, side='r'|'l'|'t'|'b'), g.hide/unhide."""

    def __init__(self, nodes, edges=(), size=26, body_size=24, directed=True):
        super().__init__()
        self.nodes, self.order = {}, []
        for k, v in nodes.items():
            if isinstance(v, (tuple, list)):
                v = dict(x=v[0], y=v[1], w=v[2], h=v[3])
            v = dict(v)
            v.setdefault("body", [])
            v.setdefault("color", "blue")
            v.setdefault("label", k)
            self.nodes[k] = v
            self.order.append(k)
        self.edges = []
        for e in edges:
            self.add_edge(*e)
        self.size, self.body_size, self.directed = size, body_size, directed
        self.hidden, self.tags, self.ecolor = set(), {}, {}

    def add_edge(self, a, b, opts=None):
        self.edges.append((a, b, dict(opts or {})))
        return self

    def color(self, n, c):
        self.nodes[n]["color"] = c
        return self

    def hide(self, *names):
        self.hidden |= set(names)
        return self

    def unhide(self, *names):
        self.hidden -= set(names)
        return self

    def tag(self, n, text, side="r", color="purple", size=24):
        if text is None:
            self.tags.pop(n, None)
        else:
            self.tags[n] = (text, side, color, size)
        return self

    def edge_color(self, a, b, c):
        self.ecolor[(a, b)] = c
        return self

    def rect(self, n):
        v = self.nodes[n]
        return (v["x"], v["y"], v["x"] + v["w"], v["y"] + v["h"])

    def bbox(self):
        rs = [self.rect(n) for n in self.order if n not in self.hidden]
        if not rs:
            return None
        return (min(r[0] for r in rs), min(r[1] for r in rs), max(r[2] for r in rs), max(r[3] for r in rs))

    def draw(self, im, d, ctx):
        for a, b, o in self.edges:
            if a in self.hidden or b in self.hidden or o.get("hidden"):
                continue
            hot = f"{a}>{b}" in self.hls
            if hot:
                c = T().highlight
            elif (a, b) in self.ecolor:
                c = col(self.ecolor[(a, b)])[1]
            else:
                c = col(o["color"])[1] if o.get("color") else "#4b5563"
            draw_edge(d, self.rect(a), self.rect(b), o.get("bend", 0), c, 7 if hot else 4, o.get("label"), o.get("dashed", False), head=self.directed)
        for n in self.order:
            if n in self.hidden:
                continue
            v = self.nodes[n]
            r = self.rect(n)
            fill, bord, txt = col(v["color"])
            hot = n in self.hls
            d.rounded_rectangle(r, radius=12, fill=fill, outline=T().highlight if hot else bord, width=7 if hot else 3)
            if v["body"]:
                d.text((r[0] + 12, r[1] + 6), v["label"], font=font(self.size, True), fill=txt)
                fb = font(self.body_size, False, True)
                y = r[1] + 6 + self.size * 1.25
                for ln in v["body"]:
                    if tw(d, ln, fb) > v["w"] - 20 and ctx:
                        ctx.warn(f"node body too wide {self.id}.{n}: {ln!r}")
                    d.text((r[0] + 12, y), ln, font=fb, fill=T().ink)
                    y += self.body_size * 1.3
                if y > r[3] + 2 and ctx:
                    ctx.warn(f"node body too tall {self.id}.{n}")
            else:
                f, ls, lh = _fit(d, v["label"], v["w"] - 12, v["h"] - 8, self.size, True, False, ctx, f"{self.id}.{n}")
                yy = r[1] + (v["h"] - len(ls) * lh) / 2
                for ln in ls:
                    d.text((r[0] + (v["w"] - tw(d, ln, f)) / 2, yy), ln, font=f, fill=txt)
                    yy += lh
        for n, (text, side, c, size) in self.tags.items():
            if n in self.hidden:
                continue
            r = self.rect(n)
            f = font(size, True)
            w = tw(d, text, f)
            fill, bord, txt = col(c)
            if side == "r":
                x, y = r[2] + 10, (r[1] + r[3]) / 2 - size / 2 - 6
            elif side == "l":
                x, y = r[0] - 10 - w - 16, (r[1] + r[3]) / 2 - size / 2 - 6
            elif side == "t":
                x, y = (r[0] + r[2]) / 2 - w / 2 - 8, r[1] - size - 18
            else:
                x, y = (r[0] + r[2]) / 2 - w / 2 - 8, r[3] + 6
            d.rounded_rectangle((x, y, x + w + 16, y + size + 12), radius=8, fill=fill, outline=bord, width=2)
            d.text((x + 8, y + 4), text, font=f, fill=txt)
            if (x < 0 or x + w + 16 > W) and ctx:
                ctx.warn(f"tag off screen {self.id}.{n}")


class Arrow(El):
    overlay = True

    def __init__(self, p, q, label=None, color="gray", bend=0, dashed=False, width=4):
        super().__init__()
        self.p, self.q, self.label, self.color, self.bend, self.dashed, self.width = p, q, label, color, bend, dashed, width

    def draw(self, im, d, ctx):
        c = T().highlight if self.hls else col(self.color)[1]
        draw_edge(d, (*self.p, *self.p), (*self.q, *self.q), self.bend, c, self.width + (3 if self.hls else 0), self.label, self.dashed)


class Chip(El):
    """Small pill (a verdict, a counter)."""

    overlay = True

    def __init__(self, x, y, text, color="green", size=26):
        super().__init__()
        self.x, self.y, self.text, self.color, self.size = x, y, text, color, size

    def bbox(self):
        return (self.x, self.y, self.x + self.size * 0.62 * len(self.text) + 28, self.y + self.size + 16)

    def draw(self, im, d, ctx):
        f = font(self.size, True)
        w = tw(d, self.text, f)
        fill, bord, txt = col(self.color)
        d.rounded_rectangle((self.x, self.y, self.x + w + 28, self.y + self.size + 16), radius=(self.size + 16) // 2, fill=fill,
                            outline=T().highlight if self.hls else bord, width=5 if self.hls else 3)
        d.text((self.x + 14, self.y + 6), self.text, font=f, fill=txt)


class Rect(El):
    """Plain region / frame (e.g. around a loop body). An overlay, so it can surround other elements."""

    overlay = True

    def __init__(self, x, y, w, h, color="orange", label=None, dashed=True, fillit=False):
        super().__init__()
        self.x, self.y, self.w, self.h, self.color, self.label, self.dashed, self.fillit = x, y, w, h, color, label, dashed, fillit

    def draw(self, im, d, ctx):
        fill, bord, txt = col(self.color)
        r = (self.x, self.y, self.x + self.w, self.y + self.h)
        if self.fillit:
            ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
            rgb = tuple(int(fill[i:i + 2], 16) for i in (1, 3, 5))
            ImageDraw.Draw(ov).rounded_rectangle(r, radius=18, fill=rgb + (110,))
            im.paste(Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB"))
        if self.dashed:
            pts = [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3]), (r[0], r[1])]
            for p, q in zip(pts, pts[1:]):
                n = max(2, int(math.hypot(q[0] - p[0], q[1] - p[1]) // 16))
                for i in range(0, n, 2):
                    a = (p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n)
                    b = (p[0] + (q[0] - p[0]) * (i + 1) / n, p[1] + (q[1] - p[1]) * (i + 1) / n)
                    d.line([a, b], fill=bord, width=4)
        else:
            d.rounded_rectangle(r, radius=18, outline=bord, width=4)
        if self.label:
            d.text((r[0] + 10, r[1] - 34), self.label, font=font(24, True), fill=txt)


# ------------------------------------------------------------------------------------------------ source material
class SlideImage(El):
    """A page of the original material (a slide, a textbook figure), with highlighted regions and an optional zoom.

    src: 'name#page' (resolved against the project's ingested sources, e.g. 'slides#3' -> work/sources/slides/p003.png)
         or a path relative to the project root.
    highlights: [[x1, y1, x2, y2], ...] as FRACTIONS of the page; they appear one by one, the newest pulses.
    zoom: [x1, y1, x2, y2] fraction box; the view eases into it starting `zoom_at` seconds into the beat.
    zoom_from: the view to start from (default: the whole page); set it equal to `zoom` to stay zoomed across beats."""

    animated = True

    def __init__(self, x, y, w, h, src, highlights=(), zoom=None, zoom_at=1.2, caption=None, zoom_from=None):
        super().__init__()
        self.x, self.y, self.w, self.h, self.src = x, y, w, h, src
        self.highlights, self.zoom, self.zoom_at, self.caption = [list(r) for r in highlights], zoom, zoom_at, caption
        self.zoom_from = zoom_from
        self._cache = None

    def bbox(self):
        return (self.x, self.y, self.x + self.w, self.y + self.h + (34 if self.caption else 0))

    def _image(self, ctx):
        if self._cache is None:
            p = ctx.resolve(self.src)
            self._cache = Image.open(p).convert("RGB")
        return self._cache

    def __deepcopy__(self, memo):  # snapshots share the decoded image
        import copy as _copy

        new = self.__class__.__new__(self.__class__)
        for k, v in self.__dict__.items():
            new.__dict__[k] = v if k == "_cache" else _copy.deepcopy(v, memo)
        return new

    def draw(self, im, d, ctx):
        orig = self._image(ctx)
        if self.zoom:
            k = 1.0 if ctx.still_final else _ease((ctx.t - self.zoom_at) / 1.6)
            z, a = self.zoom, self.zoom_from or [0, 0, 1, 1]
            view = [a[j] + (z[j] - a[j]) * k for j in range(4)]
        else:
            view = [0, 0, 1, 1]
        crop = orig.crop((int(view[0] * orig.width), int(view[1] * orig.height), int(view[2] * orig.width), int(view[3] * orig.height)))
        s = min(self.w / crop.width, self.h / crop.height)
        crop = crop.resize((max(1, int(crop.width * s)), max(1, int(crop.height * s))), Image.LANCZOS)
        ox, oy = self.x + (self.w - crop.width) // 2, self.y + (self.h - crop.height) // 2
        d.rectangle((ox - 2, oy - 2, ox + crop.width + 1, oy + crop.height + 1), outline=T().rule, width=2)
        im.paste(crop, (int(ox), int(oy)))
        d = ImageDraw.Draw(im)
        n = reveal_count(ctx, len(self.highlights))
        for j, r in enumerate(self.highlights[:n]):
            x1, y1, x2, y2 = [(r[i] - view[i % 2]) / (view[2 + i % 2] - view[i % 2]) for i in range(4)]
            if x2 < 0 or y2 < 0 or x1 > 1 or y1 > 1:
                continue
            newest = j == n - 1
            pulse = 0 if ctx.still_final or not newest else int(2 * abs(math.sin(ctx.t * 3)))
            box = (ox + x1 * crop.width, oy + y1 * crop.height, ox + x2 * crop.width, oy + y2 * crop.height)
            d.rectangle(box, outline=T().highlight, width=5 + pulse)
        if "*" in self.hls:  # hl on the element itself: frame the whole page
            d.rectangle((ox - 6, oy - 6, ox + crop.width + 5, oy + crop.height + 5), outline=T().highlight, width=6)
        if self.caption:
            d.text((self.x, self.y + self.h + 6), self.caption, font=font(22, True), fill=T().muted)


# ------------------------------------------------------------------------------------------------ mechanism diagrams
class Flow(El):
    """A pipeline / causal chain in a rectangle: nodes appear in order and a token moves along the arrows.
    nodes: labels (use '\\n' for two lines); edges default to a chain; active: indices to emphasise."""

    animated = True

    def __init__(self, x, y, w, h, nodes, edges=None, active=(), color="teal", rows=None, reveal=True):
        super().__init__()
        self.x, self.y, self.w, self.h, self.nodes = x, y, w, h, list(nodes)
        self.edges = edges if edges is not None else [(i, i + 1) for i in range(len(nodes) - 1)]
        self.active, self.color, self.rows, self.reveal = set(active if not isinstance(active, int) else [active]), color, rows, reveal

    def bbox(self):
        return (self.x, self.y, self.x + self.w, self.y + self.h)

    def _layout(self):
        n = len(self.nodes)
        rows = self.rows or (1 if n <= 4 else 2)
        cols = math.ceil(n / rows)
        gap = 70
        bw = min(320, (self.w - (cols - 1) * gap) / cols)
        bh = min(130, (self.h - (rows - 1) * 80) / rows)
        x0 = self.x + (self.w - (cols * bw + (cols - 1) * gap)) / 2
        y0 = self.y + (self.h - (rows * bh + (rows - 1) * 80)) / 2
        return [(x0 + (k % cols) * (bw + gap), y0 + (k // cols) * (bh + 80), bw, bh) for k in range(n)]

    def draw(self, im, d, ctx):
        pos = self._layout()
        n = reveal_count(ctx, len(self.nodes)) if self.reveal else len(self.nodes)
        phase = 0 if ctx.still_final else ctx.t / 2
        for j, (a, b) in enumerate(self.edges):
            if a >= n or b >= n:
                continue
            ra = (pos[a][0], pos[a][1], pos[a][0] + pos[a][2], pos[a][1] + pos[a][3])
            rb = (pos[b][0], pos[b][1], pos[b][0] + pos[b][2], pos[b][1] + pos[b][3])
            bend = 120 if pos[b][0] < pos[a][0] and pos[a][1] == pos[b][1] else 0
            draw_edge(d, ra, rb, bend, col(self.color)[1], 5, dot=None if ctx.still_final else phase + j * 0.17)
        for k in range(n):
            x, y, w, h = pos[k]
            hot = k in self.active or str(k) in {str(h) for h in self.hls}
            fill, bord, txt = col("orange" if hot else self.color)
            d.rounded_rectangle((x, y, x + w, y + h), radius=16, fill=fill, outline=T().highlight if hot else bord, width=5 if hot else 3)
            f, ls, lh = _fit(d, self.nodes[k], w - 24, h - 16, 30, True, False, ctx, self.id)
            yy = y + (h - len(ls) * lh) / 2
            for ln in ls:
                d.text((x + (w - tw(d, ln, f)) / 2, yy), ln, font=f, fill=txt)
                yy += lh


class Sequence(El):
    """Message sequence chart: actors with lifelines; messages [from, to, label] appear one at a time.
    from == to draws a local-action box. The newest message is highlighted."""

    animated = True

    def __init__(self, x, y, w, h, actors, messages, reveal=True):
        super().__init__()
        self.x, self.y, self.w, self.h, self.actors, self.messages, self.reveal = x, y, w, h, list(actors), [list(m) for m in messages], reveal

    def bbox(self):
        return (self.x, self.y, self.x + self.w, self.y + self.h)

    def draw(self, im, d, ctx):
        n = len(self.actors)
        cw = self.w / n
        xs = [self.x + cw * i + cw / 2 for i in range(n)]
        for i, a in enumerate(self.actors):
            bw = min(cw - 30, 300)
            Box(xs[i] - bw / 2, self.y, bw, 64, a, "teal", size=26).draw(im, d, ctx)
            for yy in range(int(self.y + 72), int(self.y + self.h), 18):
                d.line((xs[i], yy, xs[i], yy + 9), fill=col("teal")[1], width=2)
        m = len(self.messages)
        shown = reveal_count(ctx, m) if self.reveal else m
        gap = min(70, (self.h - 90) / max(1, m))
        phase = 0 if ctx.still_final else ctx.t / 2
        for j, (a, b, label) in enumerate(self.messages[:shown]):
            y = self.y + 90 + j * gap
            hot = j == shown - 1 or j in self.hls
            c = T().highlight if hot else T().ink
            f = font(22, True)
            if a == b:
                w = tw(d, label, f)
                d.rounded_rectangle((xs[a] - w / 2 - 14, y - 4, xs[a] + w / 2 + 14, y + 32), radius=8, fill=T().highlight_fill if hot else "#ffffff", outline=c, width=2)
                d.text((xs[a] - w / 2, y), label, font=f, fill=T().ink)
            else:
                p0 = (xs[a] + (8 if b > a else -8), y + 28)
                p1 = (xs[b] - (10 if b > a else -10), y + 28)
                draw_edge(d, (*p0, *p0), (*p1, *p1), 0, c, 5 if hot else 3, dot=(phase if hot and not ctx.still_final else None))
                w = tw(d, label, f)
                d.text(((xs[a] + xs[b]) / 2 - w / 2, y - 2), label, font=f, fill=c)


class Stack(El):
    """Vertical memory/region layout: regions [[label, relative_size, optional_left_label], ...] top to bottom,
    pointers {name: region_index} drawn as arrows from the right."""

    def __init__(self, x, y, w, h, regions, pointers=None, active=()):
        super().__init__()
        self.x, self.y, self.w, self.h, self.regions = x, y, w, h, [list(r) for r in regions]
        self.pointers = dict(pointers or {})
        self.active = set(active if not isinstance(active, int) else [active])

    def bbox(self):
        return (self.x, self.y, self.x + self.w, self.y + self.h)

    def point(self, name, i):
        if i is None:
            self.pointers.pop(name, None)
        else:
            self.pointers[name] = i
        return self

    def draw(self, im, d, ctx):
        tot = sum(r[1] for r in self.regions)
        y = self.y
        ys = []
        for k, r in enumerate(self.regions):
            h = self.h * r[1] / tot
            ys.append((y, h))
            hot = k in self.active or k in self.hls
            fill, bord, _ = col("orange" if hot else "teal")
            d.rectangle((self.x, y, self.x + self.w, y + h), fill=fill, outline=bord, width=3 if hot else 2)
            f, ls, lh = _fit(d, r[0], self.w - 20, h - 4, 30, True, False, ctx, self.id)
            yy = y + (h - len(ls) * lh) / 2
            for ln in ls:
                d.text((self.x + (self.w - tw(d, ln, f)) / 2, yy), ln, font=f, fill=T().ink)
                yy += lh
            if len(r) > 2 and r[2]:
                fm = font(22, False, True)
                d.text((self.x - 16 - tw(d, r[2], fm), y - 2), r[2], font=fm, fill=T().muted)
            y += h
        for name, idx in self.pointers.items():
            yy, hh = ys[idx]
            py = yy + hh / 2
            px = self.x + self.w + 70
            d.text((px + 12, py - 16), name, font=font(26, True), fill=T().highlight)
            draw_edge(d, (px, py, px, py), (self.x + self.w + 4, py, self.x + self.w + 4, py), 0, T().highlight, 5)


class Tree(El):
    """Rooted tree laid out by depth: nodes [labels], parents [-1 for root, else parent index]; active = path to emphasise."""

    animated = True

    def __init__(self, x, y, w, h, nodes, parents, active=(), reveal=True):
        super().__init__()
        self.x, self.y, self.w, self.h, self.nodes, self.parents = x, y, w, h, list(nodes), list(parents)
        self.active, self.reveal = set(active if not isinstance(active, int) else [active]), reveal

    def bbox(self):
        return (self.x, self.y, self.x + self.w, self.y + self.h)

    def layout(self):
        n = len(self.nodes)
        depth = [0] * n
        for i in range(n):
            k = i
            while self.parents[k] >= 0:
                depth[i] += 1
                k = self.parents[k]
        levels = {}
        for i in range(n):
            levels.setdefault(depth[i], []).append(i)
        lh = min(150, self.h / (max(levels) + 1))
        pos = {}
        for lv, ids in levels.items():
            cw = self.w / len(ids)
            bw = min(260, cw - 24)
            for j, i in enumerate(ids):
                pos[i] = (self.x + cw * j + (cw - bw) / 2, self.y + lv * lh, bw, min(84, lh - 40))
        return pos

    def draw(self, im, d, ctx):
        pos = self.layout()
        n = reveal_count(ctx, len(self.nodes)) if self.reveal else len(self.nodes)
        for i in range(n):
            p = self.parents[i]
            if p >= 0:
                a, b = pos[p], pos[i]
                hot = i in self.active and p in self.active
                draw_edge(d, (a[0], a[1], a[0] + a[2], a[1] + a[3]), (b[0], b[1], b[0] + b[2], b[1] + b[3]), 0,
                          T().highlight if hot else col("teal")[1], 5 if hot else 3)
        for i in range(n):
            x, y, w, h = pos[i]
            hot = i in self.active or i in self.hls
            Box(x, y, w, h, self.nodes[i], "orange" if hot else "teal", size=26).draw(im, d, ctx)


__all__ = ["El", "Box", "Text", "Lines", "Code", "Cells", "Table", "Graph", "Arrow", "Chip", "Rect", "SlideImage", "Flow",
           "Sequence", "Stack", "Tree", "draw_edge", "reveal_count"]
