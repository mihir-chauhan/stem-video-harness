"""Reference solvers for this course. Every computed value a lesson shows comes from here (and these are tested in
tests/test_examples.py), never typed by hand: the same rule the original course pipelines used."""


def binary_search_trace(a, x):
    """Steps of binary search for x in sorted a: list of dict(lo, hi, mid, value, action). Last step's action is
    'found' or the search ends with lo > hi ('not found')."""
    assert all(a[i] <= a[i + 1] for i in range(len(a) - 1)), "input must be sorted"
    lo, hi, steps = 0, len(a) - 1, []
    while lo <= hi:
        mid = (lo + hi) // 2
        if a[mid] == x:
            steps.append(dict(lo=lo, hi=hi, mid=mid, value=a[mid], action="found"))
            return steps
        if a[mid] < x:
            steps.append(dict(lo=lo, hi=hi, mid=mid, value=a[mid], action="go right"))
            lo = mid + 1
        else:
            steps.append(dict(lo=lo, hi=hi, mid=mid, value=a[mid], action="go left"))
            hi = mid - 1
    steps.append(dict(lo=lo, hi=hi, mid=None, value=None, action="not found"))
    return steps


def max_comparisons(n):
    """Worst-case number of probes for n elements: floor(log2 n) + 1."""
    return n.bit_length()
