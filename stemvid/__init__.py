"""stem-video-harness: turn STEM course materials into narrated, first-principles explainer videos.

Lesson files do `from stemvid import *` to get the DSL: Lesson, Scene and every element type."""
from stemvid.elements import (  # noqa: F401
    Arrow,
    Box,
    Cells,
    Chip,
    Code,
    El,
    Flow,
    Graph,
    Lines,
    Rect,
    Sequence,
    SlideImage,
    Stack,
    Table,
    Text,
    Tree,
)
from stemvid.lesson import Lesson, Scene  # noqa: F401

__version__ = "0.1.0"
__all__ = ["Lesson", "Scene", "El", "Box", "Text", "Lines", "Code", "Cells", "Table", "Graph", "Arrow", "Chip", "Rect",
           "SlideImage", "Flow", "Sequence", "Stack", "Tree"]
