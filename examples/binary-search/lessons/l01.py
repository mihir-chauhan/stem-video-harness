"""L01: binary search from zero. Every trace value on screen comes from solvers.py (tested), not typed by hand."""
from solvers import binary_search_trace, max_comparisons

from stemvid import Box, Cells, Chip, Flow, Lesson, SlideImage, Table

L = Lesson("l01", "Binary search, from zero", source="search-slides p.2-3, notes")
L.blurb = "Find a value in a sorted list by halving the range, traced step by step, including the not-found case."
A = [3, 8, 15, 21, 34, 42, 57, 66]


def array(S, title):
    return S.add("arr", Cells(160, 230, A, cw=150, ch=80, labels=list(range(len(A))), title=title))


# ---------------------------------------------------------------- 1. the problem
S = L.scene("Where is 42?", ref="search-slides p.3")
array(S, "a: eight numbers, smallest to largest")
S.add("q", Box(160, 450, 1200, 130, "Checking cells one by one could take 8 looks", "orange", sub="Can one look tell us more than one cell's worth?"))
S.say("Here is a list of eight numbers, written smallest to largest. Each box is a cell, and the small number under it is its position, starting at zero.",
      show="arr", term=("Sorted", "Every value is at least as big as the one before it."))
S.say("Our job: find where 42 is. The simplest plan is to check each cell from the left until we hit it.", show="q")
S.say("That works on any list, but on a list of a million numbers it can take a million looks. Because this list is sorted, we can do much better.")

# ---------------------------------------------------------------- 2. the idea
S = L.scene("One look rules out half", ref="search-slides p.3")
array(S, "a")
S.add("tip", Box(160, 450, 1200, 130, "Look in the middle first", "blue",
                 sub="If the middle value is too small, 42 can only be to its right; if too big, only to its left."))
S.say("Here is the trick. Instead of starting at the left, look at the middle cell.", show="arr tip")
S["arr"].mark(3, "yellow")
S.say("The middle cell, position three, holds 21. Is 42 to the left of it? It can't be: everything to the left is even smaller than 21.", hl="arr:3")
for i in range(4):
    S["arr"].mark(i, "dark")
S.say("So one look throws away the whole left half. Four cells gone in one step. That is the whole idea of binary search.",
      term=("Binary search", "Search a sorted list by checking the middle and discarding the half that cannot hold the target."))

# ---------------------------------------------------------------- 3. the slide's algorithm
S = L.scene("The algorithm on the slide", ref="search-slides p.2")
code_view = [0.0, 0.17, 0.56, 0.78]
S.add("slide", SlideImage(160, 140, 1280, 610, "search-slides#2"))
S.say("Here is the same idea written as code, from the slide. Let's read it one line at a time.", show="slide")
S["slide"].zoom = code_view
S["slide"].highlights = [[0.06, 0.222, 0.36, 0.284]]
S.say("Two markers, lo and hi, remember the part of the list where the target could still be. At the start that is everything: position zero to n minus one.",
      term=("lo, hi", "The left and right ends of the range that can still contain the target."))
S["slide"].zoom_from = code_view
S["slide"].highlights = [[0.06, 0.284, 0.42, 0.41]]
S.say("While that range is not empty, take the middle position: lo plus hi, divided by two, rounded down.")
S["slide"].highlights = [[0.06, 0.41, 0.52, 0.598]]
S.say("If the middle value is the target, we are done. If it is too small, move lo just past the middle. If it is too big, move hi just before it.")
S["slide"].highlights = [[0.06, 0.598, 0.40, 0.662]]
S.say("And if the range ever becomes empty, the target is not in the list.")

# ---------------------------------------------------------------- 4. trace: found
S = L.scene("Trace: searching for 42", ref="notes")
arr = array(S, "a")
cols = ["step", "lo", "hi", "mid", "a[mid]", "what we do"]
T = S.add("t", Table(160, 430, cols, [[""] * 6 for _ in range(2)], colw=[110, 110, 110, 110, 160, 600]))
steps = binary_search_trace(A, 42)
S.say("Let's run the code on our list and target 42, keeping a table of every step.", show="arr t")
for k, st in enumerate(steps):
    arr.point("lo", st["lo"]).point("hi", st["hi"]).point("mid", None)
    T.set(k, 0, str(k + 1)).set(k, 1, str(st["lo"])).set(k, 2, str(st["hi"]))
    S.say(f"Step {k + 1}. The range runs from lo equals {st['lo']} to hi equals {st['hi']}.", hl=[("t", k, 1), ("t", k, 2)])
    arr.point("mid", st["mid"])
    arr.mark(st["mid"], "yellow")
    T.set(k, 3, str(st["mid"])).set(k, 4, str(st["value"]))
    S.say(f"The middle is {st['lo']} plus {st['hi']}, over two, rounded down: {st['mid']}. The value there is {st['value']}.",
          spoken=f"The middle is {st['lo']} plus {st['hi']}, over two, rounded down, which is {st['mid']}. The value there is {st['value']}.",
          hl=f"arr:{st['mid']} t:{k},3 t:{k},4")
    if st["action"] == "found":
        arr.mark(st["mid"], "green")
        T.set(k, 5, f"{st['value']} = 42: found at {st['mid']}").mark(k, 5, "green")
        S.say(f"{st['value']} is our target, so we return position {st['mid']}. Two looks instead of six.", hl=f"t:{k},5")
    else:
        for i in range(st["lo"], st["mid"] + 1):
            arr.mark(i, "dark")
        T.set(k, 5, f"{st['value']} < 42: lo = mid + 1")
        S.say(f"{st['value']} is smaller than 42, so 42 must be to the right. Move lo to mid plus one, which is {st['mid'] + 1}.", hl=f"t:{k},5")

# ---------------------------------------------------------------- 5. trace: not found
S = L.scene("Trace: searching for 40, which is missing", ref="search-slides p.3")
arr = array(S, "a")
steps = binary_search_trace(A, 40)
T = S.add("t", Table(160, 430, cols, [[""] * 6 for _ in range(len(steps))], colw=[110, 110, 110, 110, 160, 600], rowh=50))
S.say("Now a target that is not there: 40. Watch how the search knows when to stop.", show="arr t")
for k, st in enumerate(steps):
    arr.point("mid", None)
    if st["action"] == "not found":
        arr.point("lo", None).point("hi", None)
        T.set(k, 0, str(k + 1)).set(k, 1, str(st["lo"])).set(k, 2, str(st["hi"])).set(k, 5, "lo > hi: not found").mark(k, 5, "red")
        S.say(f"Now lo is {st['lo']} and hi is {st['hi']}. lo has passed hi, so the range is empty, and 40 is not in the list. We return minus one.",
              hl=f"t:{k},1 t:{k},2 t:{k},5", term=("Empty range", "lo > hi: no positions are left that could hold the target."))
        break
    arr.point("lo", st["lo"]).point("hi", st["hi"]).point("mid", st["mid"])
    arr.mark(st["mid"], "yellow")
    T.set(k, 0, str(k + 1)).set(k, 1, str(st["lo"])).set(k, 2, str(st["hi"])).set(k, 3, str(st["mid"])).set(k, 4, str(st["value"]))
    go = "right" if st["action"] == "go right" else "left"
    T.set(k, 5, f"{st['value']} {'<' if go == 'right' else '>'} 40: {'lo = mid + 1' if go == 'right' else 'hi = mid - 1'}")
    S.say(f"Range {st['lo']} to {st['hi']}, middle {st['mid']}, value {st['value']}. That is too {'small' if go == 'right' else 'big'}, so go {go}.",
          hl=f"arr:{st['mid']} t:{k},5")
    lo_drop, hi_drop = (st["lo"], st["mid"]) if go == "right" else (st["mid"], st["hi"])
    for i in range(lo_drop, hi_drop + 1):
        arr.mark(i, "dark")

# ---------------------------------------------------------------- 6. why it is fast
S = L.scene("Why it is fast: halving", ref="search-slides p.2")
halves = [8]
while halves[-1] > 1:
    halves.append(halves[-1] // 2)
S.add("flow", Flow(160, 150, 1280, 200, [f"{n} cell{'s' if n > 1 else ''} left" for n in halves]))
ns = [8, 16, 1024, 1_000_000]
S.add("t", Table(160, 420, ["list size n", "worst case looks"], [[f"{n:,}", str(max_comparisons(n))] for n in ns], colw=[400, 400]))
S.add("c", Chip(1000, 470, "about log2(n) + 1", "purple"))
S.say("Every look cuts the range in half. Eight cells become four, then two, then one.", show="flow")
S.say("So the number of looks is how many times you can halve n before reaching one, plus one for the last check.", show="t", hl="t:row,0",
      term=("log2(n)", "How many times you can halve n before you reach 1. For n = 8 it is 3."))
S.say("For a million numbers that is only twenty looks, instead of up to a million.", show="c", hl="t:row,3")

L.checklist([
    "Say why the list must be sorted before binary search works",
    "Compute mid = (lo + hi) // 2 and update lo or hi correctly",
    "Fill in a trace table for any target, including one that is missing",
    "Explain why the loop stops when lo > hi",
])
