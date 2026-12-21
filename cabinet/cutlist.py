"""רשימת חיתוך: איחוד לוחות זהים לשורה אחת עם כמות."""
from __future__ import annotations

import io

import pandas as pd

from .model import Panel

HARDWARE = {"handle", "grip"}  # פרזול, לא נחתך מלוח
COLS = ["שם", "אורך (ס\"מ)", "רוחב (ס\"מ)", "עובי (ס\"מ)", "כמות", "חומר"]


def cutlist(panels: list[Panel]) -> pd.DataFrame:
    rows: dict[tuple, dict] = {}
    for p in panels:
        if p.kind in HARDWARE:
            continue
        a, b, c = p.dims_sorted()
        # מאחדים לפי שם בסיס (ללא מספור) ומידות
        base = p.name
        if p.kind == "shelf":
            base = "מדף"
        elif p.kind == "drawer_front":
            base = "חזית מגירה"
        elif p.kind == "door":
            base = "דלת"
        elif p.kind == "drawer_part":
            base = "מגירה – " + p.name.split("–")[-1].strip()
        elif p.kind == "side":
            base = "דופן"
        key = (base, a, b, c, p.material)
        if key in rows:
            rows[key]["כמות"] += 1
        else:
            rows[key] = {COLS[0]: base, COLS[1]: a, COLS[2]: b, COLS[3]: c, COLS[4]: 1, COLS[5]: p.material}
    df = pd.DataFrame(list(rows.values()), columns=COLS)
    return df.sort_values([COLS[1], COLS[2]], ascending=False).reset_index(drop=True)


def to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8-sig")  # BOM כדי ש-Excel יציג עברית


def to_excel_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    df.to_excel(buf, index=False, sheet_name="רשימת חיתוך")
    return buf.getvalue()
