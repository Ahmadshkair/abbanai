"""ממיר Cabinet לרשימת לוחות (Panel) ובודק תקינות. זה מקור האמת היחיד לגיאומטריה."""
from __future__ import annotations

from .model import Cabinet, Panel

DRAWER_GAP = 0.3  # רווח בין חזיתות מגירות (ס"מ)
DRAWER_BOX_INSET = 2.0  # כמה קצר תיבת המגירה מהעומק הפנימי
DRAWER_BOX_THICK = 1.6
DOOR_GAP = 0.3  # רווח סביב הדלתות
DOOR_MIN_HEIGHT = 10.0


def drawers_top(c: Cabinet) -> float:
    """גובה (מהרצפה) של החלק העליון של מגדל המגירות."""
    base = c.plinth + c.thickness
    if not c.drawers:
        return base
    return base + sum(d.front_height for d in c.drawers) + DRAWER_GAP * len(c.drawers)


def validate(c: Cabinet) -> list[str]:
    errs: list[str] = []
    t = c.thickness
    if min(c.width, c.height, c.depth) <= 0 or t <= 0:
        errs.append("כל המידות חייבות להיות חיוביות.")
        return errs
    if c.width <= 2 * t + 5:
        errs.append("הרוחב קטן מדי ביחס לעובי הלוח.")
    if c.plinth < 0 or c.plinth + 2 * t + 5 >= c.height:
        errs.append("גובה הצוקל גדול מדי ביחס לגובה הארון.")
    if c.back_thickness >= c.depth:
        errs.append("עובי הגב גדול מהעומק.")
    if errs:
        return errs

    ceiling = c.height - t  # תחתית הגג
    top_drawers = drawers_top(c)
    if any(d.front_height <= 2 for d in c.drawers):
        errs.append("גובה חזית מגירה חייב להיות מעל 2 ס\"מ.")
    if top_drawers > ceiling:
        errs.append("המגירות גבוהות מהחלל הפנימי של הארון.")

    if c.doors not in (0, 1, 2):
        errs.append("מספר הדלתות חייב להיות 0, 1 או 2.")
    elif c.doors and ceiling - top_drawers - 2 * DOOR_GAP < DOOR_MIN_HEIGHT:
        errs.append("אין מספיק מקום לדלתות מעל המגירות.")

    hs = sorted(s.height for s in c.shelves)
    for i, h in enumerate(hs, 1):
        if h < top_drawers:
            errs.append(f"מדף בגובה {h:g} נמצא בתוך אזור המגירות (מתחת ל-{top_drawers:g}).")
        if h + t > ceiling:
            errs.append(f"מדף בגובה {h:g} חורג מהחלל הפנימי (מקסימום {ceiling - t:g}).")
    for a, b in zip(hs, hs[1:]):
        if b - a < t:
            errs.append(f"שני מדפים (בגבהים {a:g} ו-{b:g}) חופפים.")
    return errs


def build_panels(c: Cabinet) -> list[Panel]:
    t, W, H, D, bt, pl = c.thickness, c.width, c.height, c.depth, c.back_thickness, c.plinth
    m = c.material
    inner_w = W - 2 * t
    inner_d = D - bt  # עומק פנימי עד הגב
    P: list[Panel] = []

    P.append(Panel("דופן שמאל", "side", 0, 0, pl, t, D, H - pl, m))
    P.append(Panel("דופן ימין", "side", W - t, 0, pl, t, D, H - pl, m))
    P.append(Panel("גג", "top", t, 0, H - t, inner_w, D, t, m))
    P.append(Panel("תחתית", "bottom", t, 0, pl, inner_w, D, t, m))
    P.append(Panel("גב", "back", t, D - bt, pl + t, inner_w, bt, H - pl - 2 * t, m))
    if pl > 0:
        P.append(Panel("צוקל", "plinth", t, 3.0, 0, inner_w, t, pl, m))

    for i, s in enumerate(sorted(c.shelves, key=lambda s: s.height), 1):
        front = t if c.doors else 0  # עם דלתות המדף נסוג כדי לא להתנגש בהן
        P.append(Panel(f"מדף {i}", "shelf", t, front, s.height, inner_w, inner_d - 1.0 - front, t, m))

    z = pl + t
    box_w = inner_w - 2 * 1.3  # מקום למסילות
    box_d = inner_d - DRAWER_BOX_INSET
    for i, d in enumerate(c.drawers, 1):
        z += DRAWER_GAP
        fh = d.front_height
        g = f"drawer{i}"
        P.append(Panel(f"חזית מגירה {i}", "drawer_front", t + 0.15, 0, z, inner_w - 0.3, t, fh, m, g))
        bh = max(fh - 3.0, 1.0)
        bz = z + 1.5
        bx = t + 1.3
        by = t
        bd = box_d - t
        k = DRAWER_BOX_THICK
        P.append(Panel(f"מגירה {i} – דופן שמאל", "drawer_part", bx, by, bz, k, bd, bh, m, g))
        P.append(Panel(f"מגירה {i} – דופן ימין", "drawer_part", bx + box_w - k, by, bz, k, bd, bh, m, g))
        P.append(Panel(f"מגירה {i} – גב", "drawer_part", bx + k, by + bd - k, bz, box_w - 2 * k, k, bh, m, g))
        P.append(Panel(f"מגירה {i} – חזית פנימית", "drawer_part", bx + k, by, bz, box_w - 2 * k, k, bh, m, g))
        P.append(Panel(f"מגירה {i} – תחתית", "drawer_part", bx + k, by + k, bz, box_w - 2 * k, bd - 2 * k, 0.6, m, g))
        z += fh

    if c.doors:
        bottom = drawers_top(c) + DOOR_GAP
        dh = H - t - DOOR_GAP - bottom
        dw = (inner_w - DOOR_GAP * (c.doors + 1)) / c.doors
        for i in range(c.doors):
            name = "דלת" if c.doors == 1 else ("דלת שמאל", "דלת ימין")[i]
            x = t + DOOR_GAP + i * (dw + DOOR_GAP)
            P.append(Panel(name, "door", x, 0, bottom, dw, t, dh, m, f"door{i + 1}"))
    return P
