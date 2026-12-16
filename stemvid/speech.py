"""Turn caption text into text a TTS voice reads correctly.

Captions keep normal notation ("A ∪ (B − C) ⊆ U"); the voice gets spoken words ("A union B minus C is a subset of U").
Generic math symbols are built in. Each course adds its own rules in course.yaml:

    pronounce:            # regex -> replacement, applied first, in order
      '\\bdx\\b': d x
      'Euler': Oiler
    spell_out: [DNA, FFT, PID]   # acronyms read letter by letter (plural 's' kept: FFTs -> F F Ts)
"""
from __future__ import annotations

import re

OPERATORS = [  # ASCII operators between operands, as in code and formulas
    (r"\s*<=\s*", " less than or equal to "), (r"\s*>=\s*", " greater than or equal to "), (r"\s*==\s*", " equals "),
    (r"\s*!=\s*", " is not equal to "), (r"(?<=[\w)\]]) *< *(?=[\w(])", " less than "), (r"(?<=[\w)\]]) *> *(?=[\w(])", " greater than "),
    (r"(?<=[\w)\]]) *= *(?=[\w(])", " equals "), (r"(?<=[\w)\]]) *\+ *(?=[\w(])", " plus "), (r"(?<=[\w)\]]) +- +(?=[\w(])", " minus "),
    (r"(?<=[\w)\]]) *\* *(?=[\w(])", " times "), (r"(?<=\w)\^(?=\w)", " to the power "),
]

SYMBOLS = [
    ("ε", " epsilon "), ("∅", " the empty set "), ("∪", " union "), ("∩", " intersect "), ("→", " goes to "),
    ("⇒", " implies "), ("⟹", " implies "), ("⇔", " if and only if "), ("φ", " phi "), ("Φ", " phi "), ("θ", " theta "),
    ("λ", " lambda "), ("μ", " mu "), ("σ", " sigma "), ("Σ", " the sum of "), ("π", " pi "), ("Δ", " delta "),
    ("α", " alpha "), ("β", " beta "), ("γ", " gamma "), ("ω", " omega "), ("Ω", " ohms "), ("∞", " infinity "),
    ("≠", " not equal to "), ("≈", " approximately "), ("⊆", " is a subset of "), ("⊂", " is a proper subset of "),
    ("∈", " is in "), ("∉", " is not in "), ("∀", " for all "), ("∃", " there exists "), ("¬", " not "),
    ("∧", " and "), ("∨", " or "), ("−", " minus "), ("×", " times "), ("÷", " divided by "), ("·", " times "),
    ("≥", " at least "), ("≤", " at most "), ("±", " plus or minus "), ("√", " the square root of "), ("²", " squared "),
    ("³", " cubed "), ("°", " degrees "), ("—", ", "), ("–", " to "), ("…", "..."), (r"\$", " dollars "),
    (r"\{", " "), (r"\}", " "), (r"\[", " "), (r"\]", " "),
]


def speakable(text: str, pronounce: dict | None = None, spell_out=()) -> str:
    t = str(text)
    for pat, rep in (pronounce or {}).items():
        t = re.sub(pat, rep, t)
    for ac in spell_out or ():
        t = re.sub(rf"\b{re.escape(ac)}(s?)\b", lambda m, a=ac: " ".join(a) + m.group(1), t)
    for pat, rep in OPERATORS + SYMBOLS:
        t = re.sub(pat, rep, t)
    t = re.sub(r"[()]", " ", t)
    t = re.sub(r"\s+([,.;:?!])", r"\1", t)
    return re.sub(r"\s+", " ", t).strip()


def sentences(text: str):
    return [s for s in re.split(r"(?<=[.?!])\s+", str(text).strip()) if s]
