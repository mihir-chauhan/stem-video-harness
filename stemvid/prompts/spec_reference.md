# Lesson spec reference

Canvas 1600x900. Header (course, lesson, scene title, source ref) is drawn for you above y=112.
Body area: y 128-880, or y 128-768 while a definition (`term`) bar is shown. Suggested columns: left x 60-900,
right x 960-1540. Minimum font 22 px (aim for 26-30).

## Lesson

```yaml
id: l03                         # file name stem; letters, digits, - and _
title: Dijkstra's algorithm
source: Lecture 7 slides         # shown on the site
blurb: One line for the index page
narration:                       # ONLY for original-narration mode (keep the lecture's own audio)
  media: materials/lecture7.m4a
  captions: materials/lecture7.vtt   # or omitted: work/captions/<stem>.vtt from `stemvid ingest`
scenes: [...]
checklist: [Things the student can do afterwards]   # adds a closing "Exam checklist" scene
checklist_at: [40, 41, 42]       # original mode: cue anchors for the intro + each item
```

## Scene

```yaml
- title: Relaxing an edge        # becomes a chapter
  ref: slides p.12-14            # shown top right as "Source: ..."
  elements:                      # all start hidden
    g: {type: graph, nodes: {...}, edges: [...]}
  beats: [...]
```

## Beat

```yaml
- say: Caption text, also spoken (generate mode).
  spoken: optional different text for the voice (e.g. "d of v" for d[v])
  show: g t                      # ids to reveal (space separated or a list)
  hide: old
  hl: [g:B, "t:2,3", "t:row,1", "g:A>B", code:4, cells:2]   # highlight for this beat only
  term: [Relaxation, Trying a shorter path to v through u and keeping it if it is shorter.]   # or false to clear
  do: [{t.set: [1, 2, "7"]}, {g.color: [B, green]}, {arr.point: [mid, 3]}]  # state changes before this beat
  pause: 0.35                    # extra silence after the beat (generate mode)
  at: 12                         # original mode: start at caption cue 12 (see `stemvid cues`)
  t: 81.5                        # original mode: or start at 81.5 s
```

A beat's picture stays until the next beat. In generate mode it lasts exactly as long as its speech.

## Element types (`type:` is case-insensitive)

| type | arguments | state changes (`do:`) | highlight sub |
|---|---|---|---|
| box | x, y, w, h, text, color=blue, sub=None, size=30, mono=False, align=center | | |
| text | x, y, text, size=30, color, bold, mono, w=700, align | | |
| lines | x, y, lines (str or [str, color]), size=28, mono=True, w=700, title | upto(n) | line index |
| code | x, y, w, lines, size=26, title, rowh | mark(i, color) | line index |
| cells | x, y, values, cw=80, ch=60, labels, title, color | set(i, v), mark(i, color or null), point(name, i or null) | index |
| table | x, y, header, rows, colw (int or list), rowh=52, size=26, title, hcolor | set(r, c, v), mark(r, c, color), show_rows(n) | "r,c", "row,r", "col,c" |
| graph | nodes {name: {x, y, w, h, body: [lines], color, label}}, edges [[a, b, {label, bend, dashed, color}]] | color(n, c), tag(n, text, side, color), add_edge(a, b, opts), hide(n), unhide(n), edge_color(a, b, c) | node name, "a>b" |
| arrow | p [x, y], q [x, y], label, color, bend, dashed | | |
| chip | x, y, text, color, size | | |
| rect | x, y, w, h, color, label, dashed=True, fillit | | |
| slideimage | x, y, w, h, src ("slides#3" or a path), highlights [[x1, y1, x2, y2] fractions], zoom [x1, y1, x2, y2], zoom_from, zoom_at=1.2, caption | highlights, zoom (set) | the element id frames the whole page (adds to `highlights`) |
| flow | x, y, w, h, nodes [labels], edges [[a, b]], active [i], color=teal, rows | | index |
| sequence | x, y, w, h, actors [names], messages [[from, to, label]] | | message index |
| stack | x, y, w, h, regions [[label, size, left_label]], pointers {name: i}, active | point(name, i) | region index |
| tree | x, y, w, h, nodes [labels], parents [-1 or parent index], active [i] | | |

Colours: blue, purple, green, orange, yellow, red, gray, white, teal, pink, dark.
Convention: yellow = lit / reached / in the set; green = final / done; orange = current / header; red = conflict or
barrier; dark = unreachable. The gold outline is the highlight (what the narration is talking about right now).

slideimage, flow, sequence and tree animate within a beat (zoom, items appearing in order, a token moving along
arrows), so give those beats at least ~3 s.
