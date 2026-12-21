"""מודל נתונים של ארון. כל המידות בס"מ. צירים: x=רוחב, y=עומק (0=חזית), z=גובה."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict


@dataclass
class Shelf:
    height: float  # גובה תחתית המדף מהרצפה (ס"מ)


@dataclass
class Drawer:
    front_height: float  # גובה חזית המגירה (ס"מ)


@dataclass
class Panel:
    name: str
    kind: str  # side, top, bottom, back, plinth, shelf, drawer_front, drawer_part
    x: float
    y: float
    z: float
    dx: float
    dy: float
    dz: float
    material: str = ""

    def dims_sorted(self) -> tuple[float, float, float]:
        """(אורך, רוחב, עובי) – מהגדול לקטן."""
        a, b, c = sorted((self.dx, self.dy, self.dz), reverse=True)
        return round(a, 1), round(b, 1), round(c, 1)


@dataclass
class Cabinet:
    width: float = 80.0
    height: float = 200.0
    depth: float = 50.0
    thickness: float = 1.8
    back_thickness: float = 0.6
    plinth: float = 8.0
    material: str = "MDF לבן"
    shelves: list[Shelf] = field(default_factory=lambda: [Shelf(100.0), Shelf(140.0)])
    drawers: list[Drawer] = field(default_factory=lambda: [Drawer(20.0), Drawer(20.0)])

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "Cabinet":
        d = dict(d)
        shelves = [Shelf(**s) for s in d.pop("shelves", [])]
        drawers = [Drawer(**s) for s in d.pop("drawers", [])]
        return Cabinet(**d, shelves=shelves, drawers=drawers)
