"""ממיר Cabinet לרשימת לוחות (Panel) ובודק תקינות. זה מקור האמת היחיד לגיאומטריה."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, replace

from .model import FINISHES, FURNITURE, HANDLES, LAYOUTS, STYLES, Cabinet, Drawer, Panel

SHEET = (280.0, 207.0)  # גודל לוח גולמי
MAX_DOOR, MIN_DOOR, MAX_DOORS = 60.0, 15.0, 15
MAX_MODULE = 120.0
FILLER = 12.0  # פס מילוי בפינה, כדי שדלתות ומגירות ייפתחו
BASE_H, COUNTER_T, UPPER_GAP, UPPER_D = 90.0, 3.0, 50.0, 35.0
SPLIT_H = 200.0  # גובה החלוקה של ארון גבוה מלוח
DOOR_MIN_HEIGHT = 10.0
MIN_DRAWER_FRONT, MIN_DRAWER_INNER = 8.0, 5.0
DRAWER_BOX_INSET = 2.0
DRAWER_BOX_THICK = 1.6
DRAWER_TRAVEL = 0.7
RAIL = 1.3  # מקום למסילה מכל צד
TRIM_T, MIRROR_T, HANDLE_OUT, GRIP = 0.8, 0.4, 2.5, 3.0
TOP_OVERHANG = 2.0  # כמה משטח השידה בולט קדימה


def _gap(c: Cabinet) -> float:
    return 0.15 if c.style == "minimal" else 0.3


def drawers_top(c: Cabinet) -> float:
    """גובה (מהרצפה) של החלק העליון של מגדל המגירות."""
    base = c.plinth + c.thickness
    if not c.drawers or c.drawer_columns <= 0:
        return base
    return base + sum(d.front_height for d in c.drawers) + _gap(c) * len(c.drawers)


@dataclass
class _Box:
    """מפלס (או חצי מפלס בארון גבוה)."""
    z0: float
    z1: float
    depth: float
    plinth: float
    drawers: bool


def _boxes(c: Cabinet) -> list[_Box]:
    if c.two_levels:
        levels = [_Box(0, BASE_H - COUNTER_T, c.depth, c.plinth, True),
                  _Box(BASE_H + UPPER_GAP, c.height, min(c.depth, UPPER_D), 0, False)]
    else:
        levels = [_Box(0, c.height, c.depth, c.plinth, True)]
    out = []
    for b in levels:
        if b.z1 - b.z0 - b.plinth > SHEET[0]:
            out += [_Box(b.z0, SPLIT_H, b.depth, b.plinth, b.drawers), _Box(SPLIT_H, b.z1, b.depth, 0, False)]
        else:
            out.append(b)
    return out


def _fits(c: Cabinet, b: _Box, h: float) -> bool:
    return b.z0 + b.plinth + c.thickness <= h and h + c.thickness <= b.z1 - c.thickness


def warnings(c: Cabinet) -> list[str]:
    if c.furniture == "dresser":
        return []
    boxes = _boxes(c)
    return [f"המדף בגובה {s.height:g} נופל על חיבור או רווח בין ארונות ולכן הושמט."
            for s in c.shelves if not any(_fits(c, b, s.height) for b in boxes)]


# ---------- חלוקה לקטעים ולתאים ----------

def _segments(c: Cabinet, depth: float) -> list[tuple[str, float, float]]:
    """(קיר, התחלה, סוף) של כל קטע שאפשר לשים בו דלתות."""
    corner = depth + FILLER
    left, right = c.layout in ("L", "U"), c.layout == "U"
    segs = []
    if left:
        segs.append(("left", 0.0, c.left_length - depth - FILLER))
    segs.append(("back", corner if left else 0.0, c.width - (corner if right else 0.0)))
    if right:
        segs.append(("right", FILLER, c.right_length - depth))
    return segs


def _door_counts(lengths: list[float], doors: int) -> list[int]:
    if doors <= 0:
        return [0] * len(lengths)
    counts = [math.ceil(s / MAX_DOOR - 1e-9) for s in lengths]
    for _ in range(doors - sum(counts)):
        i = max(range(len(lengths)), key=lambda i: lengths[i] / counts[i])
        counts[i] += 1
    return counts


def split_modules(length: float, doors: int) -> list[tuple[float, int]]:
    """מחלק קטע ישר לתאים: [(רוחב, מספר דלתות)]. בכל תא עד 2 דלתות ועד MAX_MODULE."""
    if doors <= 0:
        k = max(1, math.ceil(length / MAX_MODULE - 1e-9))
        return [(length / k, 0)] * k
    per = [2] * (doors // 2) + [1] * (doors % 2)
    return [(length * n / doors, n) for n in per]


def validate(c: Cabinet) -> list[str]:
    if c.furniture == "dresser":  # שדות של ארון מוסתרים בשידה ולכן לא נבדקים
        c = replace(c, doors=0, layout="straight")
    errs: list[str] = []
    t = c.thickness
    for value, lo, hi, label in ((c.width, 20, 1500, "הרוחב"), (c.height, 30, 300, "הגובה"),
                                 (c.depth, 15, 100, "העומק"), (t, 0.8, 5, "עובי הלוח"),
                                 (c.back_thickness, 0.3, 3, "עובי הגב"), (c.plinth, 0, 30, "גובה הצוקל")):
        if not lo <= value <= hi:
            errs.append(f"{label} חייב להיות בין {lo} ל-{hi} ס\"מ.")
    if not 0 <= c.doors <= MAX_DOORS:
        errs.append(f"מספר הדלתות חייב להיות בין 0 ל-{MAX_DOORS}.")
    if (c.furniture not in FURNITURE or c.layout not in LAYOUTS or c.style not in STYLES or c.handle not in HANDLES
            or c.finish not in FINISHES or not re.fullmatch(r"#[0-9a-fA-F]{6}", c.color)):
        errs.append("ערך לא מוכר בפריסה, בסגנון, בידית, בגימור או בצבע.")
    if errs:
        return errs
    if c.furniture == "dresser":
        return _validate_dresser(c)
    if c.width <= 2 * t + 5:
        errs.append("הרוחב קטן מדי ביחס לעובי הלוח.")
    if c.plinth + 2 * t + 5 >= c.height:
        errs.append("גובה הצוקל גדול מדי ביחס לגובה הארון.")
    if c.two_levels and c.height < BASE_H + UPPER_GAP + 30:
        errs.append(f"לשני מפלסים נדרש גובה של {BASE_H + UPPER_GAP + 30:g} ס\"מ לפחות.")
    if errs:
        return errs

    boxes = _boxes(c)
    for depth in {b.depth for b in boxes}:
        sides = {"L": [c.left_length], "U": [c.left_length, c.right_length]}.get(c.layout, [])
        if any(not depth + FILLER + 30 <= s <= 1500 for s in sides):
            errs.append("אורך קיר צדדי קצר מדי (או מעל 15 מטר).")
            return errs
        lengths = [b - a for _, a, b in _segments(c, depth)]
        if c.layout != "straight" and min(lengths) < MIN_DOOR + 2 * t:
            errs.append("הרוחב קצר מדי לפריסה עם פינה.")
            return errs
        counts = _door_counts(lengths, c.doors)
        if any(n and s / n < MIN_DOOR for s, n in zip(lengths, counts)):
            errs.append("יותר מדי דלתות לרוחב הזה.")
            return errs
        if c.layout == "U" and c.doors:  # דלתות הצד נפתחות זו מול זו
            side = max((b - a) / n for (wall, a, b), n in zip(_segments(c, depth), counts) if wall != "back")
            if side + HANDLE_OUT + 1 > c.width - 2 * depth:
                errs.append("הרוחב קטן מדי: דלתות הצד לא יוכלו להיפתח.")
                return errs

    if any(d.front_height < MIN_DRAWER_FRONT for d in c.drawers):
        errs.append(f"גובה חזית מגירה חייב להיות לפחות {MIN_DRAWER_FRONT:g} ס\"מ.")
    low = boxes[0]
    ceiling = low.z1 - t
    top_drawers = drawers_top(c)
    if top_drawers > ceiling:
        errs.append("המגירות גבוהות מהחלל הפנימי של הארון.")
    elif c.doors and ceiling - top_drawers - 2 * _gap(c) < DOOR_MIN_HEIGHT:
        errs.append("אין מספיק מקום לדלתות מעל המגירות.")

    hs = sorted(s.height for s in c.shelves)
    if not c.two_levels:
        for h in hs:
            if h < top_drawers:
                errs.append(f"מדף בגובה {h:g} נמצא בתוך אזור המגירות (מתחת ל-{top_drawers:g}).")
            if h + t > c.height - t:
                errs.append(f"מדף בגובה {h:g} חורג מהחלל הפנימי (מקסימום {c.height - 2 * t:g}).")
    else:
        for h in hs:
            if _fits(c, low, h) and h < top_drawers:
                errs.append(f"מדף בגובה {h:g} נמצא בתוך אזור המגירות (מתחת ל-{top_drawers:g}).")
    for a, b in zip(hs, hs[1:]):
        if b - a < t:
            errs.append(f"שני מדפים (בגבהים {a:g} ו-{b:g}) חופפים.")
    if not errs and any(p.kind == "drawer_part" and p.name.endswith("– גב") and p.dx < MIN_DRAWER_INNER
                        for p in build_panels(c)):
        errs.append("התאים צרים מדי למגירות. הפחיתו דלתות או עובי לוח.")
    return errs


# ---------- שידה ----------

def _dresser_front(c: Cabinet) -> float:
    """גובה חזית מגירה כך שהשורות ממלאות את כל הגובה הפנימי."""
    inner = c.height - c.thickness - c.plinth - c.thickness  # בלי המשטח, הצוקל והתחתית
    return (inner - _gap(c) * (c.dresser_rows + 1)) / c.dresser_rows


def _validate_dresser(c: Cabinet) -> list[str]:
    errs = []
    for value, lo, hi, label in ((c.width, 30, 280, "רוחב שידה"), (c.height, 40, 130, "גובה שידה"),
                                 (c.dresser_columns, 1, 4, "מספר הטורים"), (c.dresser_rows, 2, 6, "מספר השורות")):
        if not lo <= value <= hi:
            errs.append(f"{label} חייב להיות בין {lo} ל-{hi}.")
    if errs:
        return errs
    column = c.width / c.dresser_columns
    if column > MAX_MODULE:
        errs.append(f"טור רחב מ-{MAX_MODULE:g} ס\"מ. הוסיפו טורים.")
    elif column - 2 * c.thickness - 2 * RAIL - 2 * DRAWER_BOX_THICK < MIN_DRAWER_INNER:
        errs.append("הטורים צרים מדי למגירות. הפחיתו טורים.")
    if _dresser_front(c) < MIN_DRAWER_FRONT:
        errs.append("המגירות נמוכות מדי. הפחיתו שורות או הגדילו את הגובה.")
    return errs


def _build_dresser(c: Cabinet) -> list[Panel]:
    t = c.thickness
    fh = _dresser_front(c)
    builder = _Builder(replace(c, drawers=[Drawer(fh)] * c.dresser_rows, two_levels=False))
    box = _Box(0, c.height - t, c.depth, c.plinth, True)
    w = c.width / c.dresser_columns
    panels = []
    for i in range(c.dresser_columns):
        for p in builder.carcass(box, i * w, w):
            if p.kind == "top":  # המשטח העליון מחליף את הגג
                continue
            if p.kind == "back":
                p.dz += t
            panels.append(p)
        panels += builder.drawers(box, i * w, w)[0]
    panels.append(Panel("משטח עליון", "top", 0, -TOP_OVERHANG, box.z1, c.width, c.depth + TOP_OVERHANG, t,
                        c.material))
    return panels


# ---------- בניית תא ----------

def _frame(p: Panel, strip: float, **motion) -> list[Panel]:
    """מסגרת עיטור בולטת על חזית (סגנון קלאסי)."""
    m = 1.5
    w, h = p.dx - 2 * m, p.dz - 2 * m
    if strip <= 0.5 or w <= 2 * strip or h <= 2 * strip:
        return []
    x, z = p.x + m, p.z + m
    boxes = [(x, z, w, strip), (x, z + h - strip, w, strip),
             (x, z + strip, strip, h - 2 * strip), (x + w - strip, z + strip, strip, h - 2 * strip)]
    return [Panel("פס עיטור", "trim", bx, -TRIM_T, bz, bw, TRIM_T, bh, p.material, p.group, **motion)
            for bx, bz, bw, bh in boxes]


class _Builder:
    def __init__(self, c: Cabinet):
        self.c = c
        self.face = TRIM_T if c.style == "classic" else 0.0
        self.n_door = self.n_drawer = 0

    def carcass(self, b: _Box, x0: float, w: float) -> list[Panel]:
        c, t, d, m = self.c, self.c.thickness, b.depth, self.c.material
        iw, pl, bt = w - 2 * t, b.plinth, c.back_thickness
        z = b.z0 + pl
        h = b.z1 - z
        out = [Panel("דופן שמאל", "side", x0, 0, z, t, d, h, m),
               Panel("דופן ימין", "side", x0 + w - t, 0, z, t, d, h, m),
               Panel("גג", "top", x0 + t, 0, b.z1 - t, iw, d, t, m),
               Panel("תחתית", "bottom", x0 + t, 0, z, iw, d, t, m),
               Panel("גב", "back", x0 + t, d - bt, z + t, iw, bt, h - 2 * t, m)]
        if pl > 0:
            recess = 8.0 if c.style == "minimal" else 3.0
            out.append(Panel("צוקל", "plinth", x0 + t, recess, b.z0, iw, t, pl, m))
        if c.two_levels and b.z1 == BASE_H - COUNTER_T:
            out.append(Panel("משטח עבודה", "countertop", x0, 0, b.z1, w, d, COUNTER_T, m))
        return out

    def shelves(self, b: _Box, x0: float, w: float, front: float) -> list[Panel]:
        c, t = self.c, self.c.thickness
        dy = b.depth - c.back_thickness - 1.0 - front
        fitting = sorted(s.height for s in c.shelves if _fits(c, b, s.height))
        return [Panel(f"מדף {i}", "shelf", x0 + t, front, h, w - 2 * t, dy, t, c.material)
                for i, h in enumerate(fitting, 1)]

    def drawers(self, b: _Box, x0: float, w: float) -> tuple[list[Panel], float]:
        c, t, m, gap = self.c, self.c.thickness, self.c.material, _gap(self.c)
        iw = w - 2 * t
        z = b.z0 + b.plinth + t
        box_w = iw - 2 * RAIL
        bd = b.depth - c.back_thickness - DRAWER_BOX_INSET - t
        bx, k = x0 + t + RAIL, DRAWER_BOX_THICK
        out: list[Panel] = []
        for i, d in enumerate(c.drawers, 1):
            z += gap
            self.n_drawer += 1
            g = f"drawer{self.n_drawer}"
            motion = dict(slide=(0.0, -DRAWER_TRAVEL * bd))
            fh = d.front_height
            grip = GRIP if c.handle == "integrated" and fh > 2 * GRIP else 0.0
            front = Panel(f"חזית מגירה {i}", "drawer_front", x0 + t + gap / 2, 0, z,
                          iw - gap, t, fh - grip, m, g, **motion)
            out.append(front)
            if grip:
                out.append(Panel("אחיזה", "grip", front.x, t / 2, z + fh - grip, front.dx, t / 2, grip,
                                 m, g, **motion))
            if c.style == "classic":
                out += _frame(front, min(3.0, (front.dz - 3) / 3), **motion)
            if c.handle == "regular":
                hw = min(20.0, front.dx / 2)
                out.append(Panel("ידית", "handle", front.x + (front.dx - hw) / 2, -self.face - HANDLE_OUT,
                                 z + front.dz / 2 - 0.6, hw, HANDLE_OUT, 1.2, "", g, **motion))
            bh, bz = max(fh - 3.0, 1.0), z + 1.5
            for name, px, py, dx, dy, dz in (
                    ("דופן שמאל", bx, t, k, bd, bh),
                    ("דופן ימין", bx + box_w - k, t, k, bd, bh),
                    ("גב", bx + k, t + bd - k, box_w - 2 * k, k, bh),
                    ("חזית פנימית", bx + k, t, box_w - 2 * k, k, bh),
                    ("תחתית", bx + k, t + k, box_w - 2 * k, bd - 2 * k, 0.6)):
                out.append(Panel(f"מגירה {i} – {name}", "drawer_part", px, py, bz, dx, dy, dz, m, g, **motion))
            z += fh
        return out, z

    def doors(self, b: _Box, x0: float, w: float, n: int, bottom: float) -> list[Panel]:
        c, t, m, gap = self.c, self.c.thickness, self.c.material, _gap(self.c)
        bottom += gap
        dh = b.z1 - t - gap - bottom
        if dh < 1:
            return []
        iw = w - 2 * t
        dw = (iw - gap * (n + 1)) / n
        out: list[Panel] = []
        for i in range(n):
            self.n_door += 1
            g = f"door{self.n_door}"
            start = i == 0  # ציר בצד החיצוני של התא
            x = x0 + t + gap + i * (dw + gap)
            width = dw
            grip = 2.0 if c.handle == "integrated" else 0.0
            if grip:
                width -= grip
                if not start:
                    x += grip
            motion = dict(pivot=(x if start else x + width, 0.0), swing=-1 if start else 1)
            name = "דלת" if n == 1 else ("דלת שמאל", "דלת ימין")[i]
            door = Panel(name, "door", x, 0, bottom, width, t, dh, m, g, **motion)
            out.append(door)
            if grip:
                gx = x + width if start else x - grip
                out.append(Panel("אחיזה", "grip", gx, t / 2, bottom, grip, t / 2, dh, m, g, **motion))
            if c.style == "classic":
                out += _frame(door, 6.0, **motion)
            if c.mirror:
                inset = 7.5 if c.style == "classic" else 4.0
                if width > 2 * inset and dh > 2 * inset:
                    out.append(Panel("מראה", "mirror", x + inset, -MIRROR_T, bottom + inset,
                                     width - 2 * inset, MIRROR_T, dh - 2 * inset, "מראה", g, **motion))
            if c.handle == "regular":
                hl = min(18.0, dh / 3)
                hz = max(bottom, min(max(105 - hl / 2, bottom + 5), bottom + dh - 5 - hl))
                hx = x + width - 2.7 if start else x + 1.5
                out.append(Panel("ידית", "handle", hx, -self.face - HANDLE_OUT, hz, 1.2, HANDLE_OUT, hl,
                                 "", g, **motion))
        return out

    def module(self, b: _Box, x0: float, w: float, n: int, drawers: bool,
               filler: tuple[float, float] | None = None) -> list[Panel]:
        c, t = self.c, self.c.thickness
        out = self.carcass(b, x0, w)
        bottom = b.z0 + b.plinth + t
        if not filler:  # לתא פינה סגור אין גישה, ולכן אין בו מדפים
            out += self.shelves(b, x0, w, t if n else 0.0)
        if drawers:
            parts, bottom = self.drawers(b, x0, w)
            out += parts
        if n:
            out += self.doors(b, x0, w, n, bottom)
        if filler:
            out.append(Panel("פס מילוי", "filler", filler[0], 0, b.z0 + b.plinth + t,
                             filler[1] - filler[0], t, b.z1 - b.z0 - b.plinth - 2 * t, c.material))
        return out


def _place(p: Panel, wall: str, c: Cabinet, d: float) -> Panel:
    """ממקם לוח מקואורדינטות הקיר (x לאורך הקיר, y=0 בחזית) בחדר."""
    front = c.depth - d  # מישור החזית של הקיר האחורי
    if wall == "back":
        point = lambda x, y: (x, y + front)
        vector = lambda x, y: (x, y)
        p.x, p.y = point(p.x, p.y)
    elif wall == "left":  # סיבוב של 90°+, החזית פונה ימינה
        start = front - (c.left_length - d)
        point = lambda x, y: (d - y, start + x)
        vector = lambda x, y: (-y, x)
        p.x, p.y, p.dx, p.dy = d - (p.y + p.dy), start + p.x, p.dy, p.dx
    else:  # קיר ימין: החזית פונה שמאלה
        point = lambda x, y: (c.width - d + y, front - x)
        vector = lambda x, y: (y, -x)
        p.x, p.y, p.dx, p.dy = c.width - d + p.y, front - (p.x + p.dx), p.dy, p.dx
    if p.pivot:
        p.pivot = point(*p.pivot)
    if p.slide:
        p.slide = vector(*p.slide)
    return p


def build_panels(c: Cabinet) -> list[Panel]:
    panels = _build_dresser(c) if c.furniture == "dresser" else _build_wardrobe(c)
    for p in panels:
        p.thickness = _thickness(c, p)
    return panels


def _build_wardrobe(c: Cabinet) -> list[Panel]:
    builder = _Builder(c)
    panels: list[Panel] = []
    for b in _boxes(c):
        d = b.depth
        segs = _segments(c, d)
        counts = _door_counts([e - s for _, s, e in segs], c.doors)
        modules = []  # (קיר, x0, רוחב, דלתות)
        for (wall, start, end), n in zip(segs, counts):
            x = start
            for w, doors in split_modules(end - start, n):
                modules.append((wall, x, w, doors))
                x += w
        # מגירות: קודם בקיר האחורי
        order = sorted(range(len(modules)), key=lambda i: modules[i][0] != "back")
        with_drawers = set(order[:max(c.drawer_columns, 0)]) if b.drawers and c.drawers else set()
        for i, (wall, x, w, doors) in enumerate(modules):
            panels += [_place(p, wall, c, d) for p in builder.module(b, x, w, doors, i in with_drawers)]

        # תאי הפינה ופסי המילוי
        corners = []
        corner = d + FILLER
        if c.layout in ("L", "U"):
            corners.append(("back", 0.0, corner, (d, corner - c.thickness)))
            end = c.left_length - d
            corners.append(("left", end - FILLER, FILLER, (end - FILLER + c.thickness, end - c.thickness)))
        if c.layout == "U":
            x = c.width - corner
            corners.append(("back", x, corner, (x + c.thickness, c.width - d)))
            corners.append(("right", 0.0, FILLER, (c.thickness, FILLER - c.thickness)))
        for wall, x, w, filler in corners:
            panels += [_place(p, wall, c, d) for p in builder.module(b, x, w, 0, False, filler)]
    return panels


def _thickness(c: Cabinet, p: Panel) -> float:
    if p.kind == "drawer_part":
        return 0.6 if p.name.endswith("תחתית") else DRAWER_BOX_THICK
    special = {"back": c.back_thickness, "countertop": COUNTER_T, "trim": TRIM_T, "mirror": MIRROR_T,
               "handle": 0.0, "grip": 0.0}
    return special.get(p.kind, c.thickness)
