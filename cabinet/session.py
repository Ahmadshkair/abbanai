"""מצב העיצוב בין ריצות: טעינה ומעבר בין סוגי רהיט."""
from __future__ import annotations

from .model import Cabinet


def open_design(state, design: Cabinet) -> None:
    """פותח עיצוב, ושומר קודם את מה שנערך כדי שמעבר בין סוגים יחזיר אותו."""
    current = state.get("current")
    if current is not None:
        state.setdefault("stash", {})[current.furniture] = current
    state["base"] = design  # משתנה רק בטעינה: אחרת הטבלאות מאבדות עריכות
    state["current"] = design
    state["ver"] = state.get("ver", 0) + 1
