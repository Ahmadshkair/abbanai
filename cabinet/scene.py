"""ממיר את הלוחות לתיאור סצנה (JSON) עבור הצופה התלת-ממדי."""
from __future__ import annotations

from .model import Cabinet, Panel

DOOR_OPEN = 90  # מעלות


def _motion(p: Panel) -> dict | None:
    if p.pivot:
        return {"type": "hinge", "pivot": [round(v, 2) for v in p.pivot], "angle": p.swing * DOOR_OPEN}
    if p.slide:
        return {"type": "slide", "vector": [round(v, 2) for v in p.slide]}
    return None


def build_scene(c: Cabinet, panels: list[Panel], hidden: set[str] | None = None) -> dict:
    hidden = hidden or set()
    layout = "straight" if c.furniture == "dresser" else c.layout
    return {
        "parts": [{"name": p.name, "kind": p.kind,
                   "box": [round(v, 2) for v in (p.x, p.y, p.z, p.dx, p.dy, p.dz)],
                   "motion": _motion(p)}
                  for p in panels if p.kind not in hidden],
        "room": {"width": c.width, "height": c.height, "back": c.depth,
                 "left": layout in ("L", "U"), "right": layout == "U",
                 "front": min([0.0] + [p.y for p in panels])},
        "finish": {"name": c.finish, "color": c.color},
    }
