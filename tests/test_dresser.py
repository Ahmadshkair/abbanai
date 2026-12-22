"""בדיקות לשידה: מגירות בלבד, משטח עליון, ומעבר בין סוגי רהיט."""
import itertools
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cabinet.builder import build_panels, validate, warnings
from cabinet.cutlist import cutlist
from cabinet.model import Cabinet
from cabinet.scene import build_scene


def dresser(**kw):
    c = Cabinet.dresser()
    for k, v in kw.items():
        setattr(c, k, v)
    return c


def of(panels, kind):
    return [p for p in panels if p.kind == kind]


def test_defaults():
    c = Cabinet.dresser()
    assert (c.furniture, c.width, c.height, c.depth) == ("dresser", 120, 80, 45)
    assert validate(c) == [] and warnings(c) == []


@pytest.mark.parametrize("cols,rows", [(1, 2), (2, 3), (4, 6)])
def test_drawer_grid_fills_height(cols, rows):
    c = dresser(height=100, dresser_columns=cols, dresser_rows=rows)
    panels = build_panels(c)
    fronts = of(panels, "drawer_front")
    assert len(fronts) == cols * rows
    assert len({round(f.dz, 3) for f in fronts}) == 1
    top = of(panels, "top")
    assert len(top) == 1 and top[0].z + top[0].dz == pytest.approx(100)
    assert top[0].dx == pytest.approx(c.width) and top[0].y < 0  # בולט קדימה
    assert 0 < top[0].z - max(f.z + f.dz for f in fronts) < 0.5  # אין חלל ריק


def test_no_doors_shelves_or_wardrobe_options():
    panels = build_panels(dresser(doors=5, two_levels=True, layout="U", mirror=True))
    for kind in ("door", "shelf", "mirror", "countertop", "filler"):
        assert not of(panels, kind), kind
    scene = build_scene(dresser(layout="U"), panels)
    assert not scene["room"]["left"] and not scene["room"]["right"]


def test_parts_do_not_collide():
    panels = [p for p in build_panels(dresser()) if p.kind not in ("back", "handle")]
    for a, b in itertools.combinations(panels, 2):
        if a.group and a.group == b.group:
            continue
        over = [min(a.x + a.dx, b.x + b.dx) - max(a.x, b.x), min(a.y + a.dy, b.y + b.dy) - max(a.y, b.y),
                min(a.z + a.dz, b.z + b.dz) - max(a.z, b.z)]
        assert not all(o > 0.01 for o in over), (a, b)


@pytest.mark.parametrize("kw", [dict(width=281), dict(height=131), dict(height=39), dict(dresser_columns=5),
                                dict(dresser_rows=1), dict(width=250, dresser_columns=2),
                                dict(height=40, dresser_rows=6), dict(width=30, dresser_columns=4)])
def test_limits(kw):
    assert validate(dresser(**kw))


def test_cutlist_has_top_surface():
    df = cutlist(build_panels(dresser()))
    assert df[df["שם"] == "משטח עליון"].iloc[0]["כמות"] == 1


def test_old_files_load_as_wardrobe():
    d = Cabinet().to_dict()
    for k in ("furniture", "dresser_columns", "dresser_rows"):
        d.pop(k)
    assert Cabinet.from_dict(d).furniture == "wardrobe"
    assert Cabinet.from_dict(Cabinet.dresser().to_dict()) == Cabinet.dresser()


def test_switching_type_in_app_and_back():
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(ROOT / "app.py")).run(timeout=60)

    def width():
        return next(n for n in app.number_input if n.label.startswith("רוחב"))

    width().set_value(300.0).run(timeout=60)
    app.radio[0].set_value("dresser").run(timeout=60)
    assert not app.exception and not app.error and width().value == 120
    app.radio[0].set_value("wardrobe").run(timeout=60)
    assert not app.exception and width().value == 300  # הארון נשמר


def test_loading_a_design_keeps_the_edited_one_for_its_type():
    from cabinet.session import open_design

    edited = Cabinet(width=400)
    state = {"base": Cabinet(), "current": edited, "ver": 1, "stash": {"wardrobe": Cabinet(width=300)}}
    open_design(state, Cabinet.dresser())
    assert state["base"].furniture == "dresser" and state["ver"] == 2
    assert state["stash"]["wardrobe"] == edited


def test_dresser_ignores_hidden_wardrobe_fields():
    assert validate(dresser(doors=20, layout="Z")) == []
