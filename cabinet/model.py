"""מודל נתונים של ארון. כל המידות בס"מ. צירים: x=רוחב, y=עומק (0=חזית), z=גובה."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, fields, asdict

FURNITURE = ("wardrobe", "dresser")
LAYOUTS = ("straight", "L", "U")
STYLES = ("modern", "classic", "minimal")
HANDLES = ("regular", "integrated", "push")
FINISHES = ("oak", "walnut", "ash", "painted")


@dataclass
class Shelf:
    height: float  # גובה תחתית המדף מהרצפה (ס"מ)


@dataclass
class Drawer:
    front_height: float  # גובה חזית המגירה (ס"מ)


@dataclass
class Panel:
    name: str
    kind: str  # side, top, bottom, back, plinth, shelf, drawer_front, drawer_part, door,
    #           countertop, filler, trim, mirror, handle, grip
    x: float
    y: float
    z: float
    dx: float
    dy: float
    dz: float
    material: str = ""
    group: str = ""  # חלקים שנעים יחד: drawer1, door1...
    pivot: tuple[float, float] | None = None  # ציר דלת
    swing: int = 0  # כיוון הפתיחה (+1 / -1)
    slide: tuple[float, float] | None = None  # וקטור שליפה מלא של מגירה
    thickness: float = 0.0  # עובי הלוח הגולמי

    def dims_sorted(self) -> tuple[float, float, float]:
        """(אורך, רוחב, עובי) – מהגדול לקטן."""
        sizes = [self.dx, self.dy, self.dz]
        if self.thickness:  # בפס צר המידה הקטנה אינה העובי
            sizes.remove(min(sizes, key=lambda s: abs(s - self.thickness)))
            a, b = sorted(sizes, reverse=True)
            return round(a, 1), round(b, 1), round(self.thickness, 1)
        a, b, c = sorted(sizes, reverse=True)
        return round(a, 1), round(b, 1), round(c, 1)


@dataclass
class Cabinet:
    width: float = 240.0
    height: float = 220.0
    depth: float = 60.0
    thickness: float = 1.8
    back_thickness: float = 0.6
    plinth: float = 8.0
    material: str = "MDF לבן"
    doors: int = 5  # דלתות בכל מפלס; 0 = ללא
    shelves: list[Shelf] = field(default_factory=lambda: [Shelf(100.0), Shelf(160.0)])
    drawers: list[Drawer] = field(default_factory=lambda: [Drawer(20.0), Drawer(20.0)])
    drawer_columns: int = 2
    layout: str = "straight"
    left_length: float = 220.0  # אורך הקיר השמאלי, מהקיר האחורי
    right_length: float = 220.0
    two_levels: bool = False
    style: str = "modern"
    handle: str = "regular"
    mirror: bool = False
    finish: str = "oak"
    color: str = "#ffffff"  # גוון שמוכפל בטקסטורה; לבן = ללא שינוי

    furniture: str = "wardrobe"
    dresser_columns: int = 2
    dresser_rows: int = 3

    @staticmethod
    def dresser(**kw) -> "Cabinet":
        """שידה: מגירות בלבד, במידות ברירת מחדל נמוכות."""
        base = dict(furniture="dresser", width=120.0, height=80.0, depth=45.0, doors=0, shelves=[])
        return Cabinet(**{**base, **kw})

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "Cabinet":
        d = dict(d)
        # עיצובים שנשמרו בגרסאות קודמות: ללא דלתות/ידיות, ומגירות לכל הרוחב
        d.setdefault("doors", 0)
        d.setdefault("handle", "push")
        d.setdefault("drawer_columns", 99)
        try:
            shelves = [Shelf(_number(s["height"])) for s in d.pop("shelves", [])]
            drawers = [Drawer(_number(s["front_height"])) for s in d.pop("drawers", [])]
            types = {f.name: f.type for f in fields(Cabinet)}
            cast = {"float": _number, "int": int, "bool": bool, "str": _text}
            kw = {k: cast[types[k]](v) if k in types else v for k, v in d.items()}
        except OverflowError as e:
            raise ValueError("מספר גדול מדי") from e
        c = Cabinet(**kw, shelves=shelves, drawers=drawers)
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", c.color):
            raise ValueError("צבע לא תקין")
        return c


def _number(v) -> float:
    n = float(v)
    if not math.isfinite(n):
        raise ValueError("מספר לא תקין")
    return n


def _text(v) -> str:
    return "".join(ch for ch in str(v) if ch.isprintable())
