"""Write a tiny, fully synthetic course into materials/: a 3-page slide PDF and a notes file.
Stands in for real slides (which you would never commit). Run: python make_materials.py"""
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
INK, MUTED, BLUE, PALE = (0.11, 0.14, 0.19), (0.4, 0.42, 0.46), (0.23, 0.51, 0.96), (0.86, 0.92, 1.0)


def slide(doc, title):
    page = doc.new_page(width=960, height=540)
    page.insert_text((48, 70), title, fontsize=30, fontname="helv", color=INK)
    page.draw_line((48, 86), (912, 86), color=MUTED, width=1)
    return page


def main():
    out = HERE / "materials"
    out.mkdir(exist_ok=True)
    doc = pymupdf.open()
    p = slide(doc, "EX 101 - Searching sorted data")
    p.insert_text((48, 150), "Lecture 4: binary search", fontsize=22, fontname="helv", color=MUTED)
    p.insert_text((48, 190), "Example course material for stem-video-harness (synthetic).", fontsize=16, fontname="helv", color=MUTED)

    p = slide(doc, "Binary search")
    code = ["lo = 0;  hi = n - 1", "while lo <= hi:", "    mid = (lo + hi) // 2", "    if a[mid] == x: return mid",
            "    if a[mid] < x:  lo = mid + 1", "    else:           hi = mid - 1", "return -1   # not found"]
    for i, line in enumerate(code):
        p.insert_text((70, 140 + i * 34), line, fontsize=20, fontname="cour", color=INK)
    p.insert_text((560, 150), "Precondition: a is sorted.", fontsize=18, fontname="helv", color=INK)
    p.insert_text((560, 185), "Each step halves [lo, hi].", fontsize=18, fontname="helv", color=INK)
    p.insert_text((560, 220), "Cost: O(log n) comparisons.", fontsize=18, fontname="helv", color=INK)

    p = slide(doc, "The invariant")
    vals = [3, 8, 15, 21, 34, 42, 57, 66]
    for i, v in enumerate(vals):
        r = pymupdf.Rect(80 + i * 96, 170, 170 + i * 96, 230)
        p.draw_rect(r, color=BLUE, fill=PALE, width=1.5)
        p.insert_text((r.x0 + 30, r.y0 + 40), str(v), fontsize=20, fontname="helv", color=INK)
        p.insert_text((r.x0 + 40, r.y1 + 24), str(i), fontsize=14, fontname="helv", color=MUTED)
    p.insert_text((80, 320), "If x is in a, it is in a[lo..hi].", fontsize=22, fontname="helv", color=INK)
    p.insert_text((80, 360), "Everything left of lo is < x; everything right of hi is > x.", fontsize=18, fontname="helv", color=MUTED)
    doc.save(out / "search-slides.pdf")
    (out / "notes.md").write_text(
        "# Notes: binary search\n\nWorked example from class: a = [3, 8, 15, 21, 34, 42, 57, 66], search for x = 42.\n"
        "Common mistakes: forgetting that a must be sorted; using lo < hi and missing the last element;\n"
        "writing lo = mid instead of lo = mid + 1, which can loop forever.\n"
    )
    print("wrote", out)


if __name__ == "__main__":
    main()
