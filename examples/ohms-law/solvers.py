"""Reference solver for the worked example. tests/test_examples.py checks that every number in lessons/l01.yaml's
table matches this, so a typo in the hand-written spec fails CI."""


def series_circuit(v, resistances):
    """Battery voltage v (V) driving resistors in series (ohms) -> dict(r_total, current, drops)."""
    r_total = sum(resistances)
    i = v / r_total
    return dict(r_total=r_total, current=i, drops=[i * r for r in resistances])
