"""בדיקות לעיצוב החדש: גדלים, פריסות, שני מפלסים, סגנונות ותנועה."""
import itertools
import math
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from cabinet.builder import SHEET, build_panels, validate, warnings
from cabinet.cutlist import cutlist
from cabinet.model import Cabinet, Drawer, Shelf
from cabinet.scene import build_scene


def cab(**kw):
    base = dict(width=300, height=220, depth=60, doors=5, shelves=[Shelf(120)], drawers=[Drawer(20)])
    base.update(kw)
    return Cabinet(**base)


def of(panels, kind):
    return [p for p in panels if p.kind == kind]


def overlap(a, b, eps=0.01):
    return all(min(a[i] + a[i + 3], b[i] + b[i + 3]) - max(a[i], b[i]) > eps for i in range(3))


def box(p):
    return (p.x, p.y, p.z, p.dx, p.dy, p.dz)


def assert_buildable(c):
    assert validate(c) == []
    panels = build_panels(c)
    for p in panels:
        long, mid, _ = p.dims_sorted()
        assert long <= SHEET[0] and mid <= SHEET[1], p
    for d in of(panels, "door"):
        assert max(d.dx, d.dy) <= 60
    solid = [p for p in panels if p.kind not in ("handle", "grip", "mirror", "trim", "back")]
    for a, b in itertools.combinations(solid, 2):
        if not (a.group and a.group == b.group):
            assert not overlap(box(a), box(b)), (a, b)
    return panels


def test_fifteen_metres_raises_door_count():
    panels = assert_buildable(cab(width=1500, doors=15))
    assert len(of(panels, "door")) >= 25
    assert max(p.x + p.dx for p in panels) == pytest.approx(1500)


@pytest.mark.parametrize("n", [1, 2, 7, 15])
def test_requested_door_count_is_kept_when_buildable(n):
    assert len(of(assert_buildable(cab(width=n * 40, doors=n)), "door")) == n


def test_too_many_doors_for_width():
    assert any("דלתות" in e for e in validate(cab(width=100, doors=15)))


def test_three_metre_height_is_split():
    panels = assert_buildable(cab(height=300))
    assert max(p.z + p.dz for p in panels) == pytest.approx(300)


@pytest.mark.parametrize("field,value", [("width", 1501), ("height", 301), ("depth", 101), ("doors", 16),
                                         ("layout", "Z"), ("style", "x"), ("handle", "x"),
                                         ("color", "red;<script>")])
def test_limits(field, value):
    assert validate(cab(**{field: value}))


def test_drawer_columns():
    one = assert_buildable(cab(drawer_columns=1))
    three = assert_buildable(cab(drawer_columns=3))
    assert len(of(one, "drawer_front")) == 1 and len(of(three, "drawer_front")) == 3


def test_old_design_keeps_shape():
    d = dict(width=80, height=200, depth=50, thickness=1.8, back_thickness=0.6, plinth=8, material="MDF",
             shelves=[{"height": 100}], drawers=[{"front_height": 20}])
    c = Cabinet.from_dict(d)
    assert (c.layout, c.two_levels, c.handle, c.doors, c.mirror) == ("straight", False, "push", 0, False)
    panels = assert_buildable(c)
    assert len(of(panels, "side")) == 2 and not of(panels, "door") and not of(panels, "handle")


@pytest.mark.parametrize("layout", ["L", "U"])
@pytest.mark.parametrize("two", [False, True])
def test_corner_layouts(layout, two):
    c = cab(layout=layout, width=320, left_length=220, right_length=180, two_levels=two, height=230)
    panels = assert_buildable(c)
    assert min(p.x for p in panels if p.kind != "handle") >= -0.01
    assert max(p.x + p.dx for p in panels if p.kind != "handle") <= 320.01
    assert min(p.y for p in panels if p.kind == "side") == pytest.approx(c.depth - 220)
    assert of(panels, "filler")


@pytest.mark.parametrize("layout", ["L", "U"])
def test_open_doors_clear_the_other_parts(layout):
    c = cab(layout=layout, width=320, left_length=220, right_length=180, handle="push")
    panels = build_panels(c)
    fixed = [box(p) for p in panels if not p.group and p.kind != "back"]
    for d in of(panels, "door"):
        px, py = d.pivot
        a = math.radians(90 * d.swing)
        pts = [(px + (x - px) * math.cos(a) - (y - py) * math.sin(a),
                py + (x - px) * math.sin(a) + (y - py) * math.cos(a))
               for x in (d.x, d.x + d.dx) for y in (d.y, d.y + d.dy)]
        xs, ys = zip(*pts)
        swung = (min(xs), min(ys), d.z, max(xs) - min(xs), max(ys) - min(ys), d.dz)
        assert not any(overlap(swung, f, 0.5) for f in fixed), d


def test_side_length_too_short():
    assert any("קצר" in e for e in validate(cab(layout="L", left_length=70)))


def test_two_levels():
    c = cab(two_levels=True, height=230, shelves=[Shelf(40), Shelf(115), Shelf(180)])
    panels = assert_buildable(c)
    assert of(panels, "countertop")
    assert not [p for p in panels if p.kind != "back" and 90.01 < p.z + p.dz / 2 < 139.99]
    assert {p.z for p in of(panels, "shelf")} == {40, 180}
    assert any("115" in w for w in warnings(c))


def test_two_levels_need_height():
    assert any("מפלסים" in e for e in validate(cab(two_levels=True, height=150)))


def test_handles():
    regular = build_panels(cab(handle="regular"))
    assert len(of(regular, "handle")) == len(of(regular, "door")) + len(of(regular, "drawer_front"))
    integrated = build_panels(cab(handle="integrated"))
    push = build_panels(cab(handle="push"))
    assert of(integrated, "grip") and not of(integrated, "handle")
    assert not of(push, "grip") and not of(push, "handle")
    assert of(integrated, "drawer_front")[0].dz < of(push, "drawer_front")[0].dz


def test_classic_style_and_mirror_move_with_doors():
    panels = build_panels(cab(style="classic", mirror=True))
    doors = {d.group: d for d in of(panels, "door")}
    for p in of(panels, "trim") + of(panels, "mirror"):
        if p.group.startswith("door"):
            assert p.pivot == doors[p.group].pivot and p.swing == doors[p.group].swing
    assert of(panels, "trim") and len(of(panels, "mirror")) == len(doors)
    assert not of(build_panels(cab(style="modern")), "trim")


def test_cutlist_skips_hardware_and_lists_glass():
    df = cutlist(build_panels(cab(handle="regular", mirror=True)))
    assert not df["שם"].str.contains("ידית").any()
    assert df[df["שם"] == "מראה"].iloc[0]["חומר"] == "מראה"


def test_scene_motion():
    c = cab(width=80, doors=2, handle="push", drawers=[Drawer(20)])
    scene = build_scene(c, build_panels(c))
    doors = [p for p in scene["parts"] if p["kind"] == "door"]
    for d in doors:
        m, (x, y, z, dx, dy, dz) = d["motion"], d["box"]
        assert m["type"] == "hinge" and m["angle"] in (-90, 90)
        # הקצה הרחוק מהציר נע קדימה (y שלילי)
        far = x + dx if m["pivot"][0] == pytest.approx(x) else x
        assert (far - m["pivot"][0]) * math.sin(math.radians(m["angle"])) < 0
    drawer = [p for p in scene["parts"] if p["motion"] and p["motion"]["type"] == "slide"]
    assert len(drawer) == 6 and len({tuple(p["motion"]["vector"]) for p in drawer}) == 1
    assert drawer[0]["motion"]["vector"][1] < 0
    assert scene["room"]["width"] == 80 and scene["finish"]["name"] == "oak"


# ---------- באגים שנמצאו בסקירה ----------

def test_table_input_does_not_follow_edits(monkeypatch):
    """אם נתוני הקלט של הטבלה משתנים אחרי עריכה, Streamlit מאבד את העריכה הבאה."""
    import streamlit
    from streamlit.testing.v1 import AppTest

    seen = []

    def fake_editor(data, **kw):
        seen.append((kw["key"], data.iloc[:, 0].tolist()))
        return data + 1

    monkeypatch.setattr(streamlit, "data_editor", fake_editor)
    app = AppTest.from_file(str(pathlib.Path(__file__).resolve().parents[1] / "app.py")).run(timeout=60)
    app.run(timeout=60)
    assert len(seen) == 4 and seen[:2] == seen[2:]


def test_two_levels_shelf_cannot_cross_drawers():
    assert any("מגירות" in e for e in validate(cab(two_levels=True, shelves=[Shelf(40)],
                                                   drawers=[Drawer(20), Drawer(20)])))


@pytest.mark.parametrize("bad", [{"color": "red"}, {"color": None}, {"doors": 1e999}, {"width": float("nan")}])
def test_bad_upload_is_a_value_error(bad):
    with pytest.raises(ValueError):
        Cabinet.from_dict({**cab().to_dict(), **bad})


def test_upload_strips_control_characters():
    assert Cabinet.from_dict({**cab().to_dict(), "material": "a\x01b"}).material == "ab"


def test_narrow_u_doors_cannot_open():
    bad = cab(layout="U", width=165, doors=3, drawers=[], shelves=[])
    assert any("להיפתח" in e for e in validate(bad))
    assert validate(cab(layout="U", width=200, doors=3, drawers=[], shelves=[])) == []


def test_drawers_too_narrow_for_thick_boards():
    c = cab(width=45, doors=3, thickness=5, drawer_columns=99, shelves=[])
    assert any("צרים" in e for e in validate(c))


def test_drawer_front_minimum():
    assert any("מגירה" in e for e in validate(cab(drawers=[Drawer(5)])))


def test_cutlist_reports_real_thickness():
    df = cutlist(build_panels(cab(plinth=1.0, drawers=[Drawer(8)])))
    assert set(df[df["שם"] == "צוקל"]["עובי (ס\"מ)"]) == {1.8}
    assert set(df[df["שם"] == "מגירה – דופן ימין"]["עובי (ס\"מ)"]) == {1.6}


def test_no_shelves_in_closed_corners():
    panels = build_panels(cab(layout="L", width=320, shelves=[Shelf(120)]))
    fillers = of(panels, "filler")
    for s in of(panels, "shelf"):
        assert not (s.x < 60 and s.y + s.dy > 0)  # תא הפינה
    assert fillers
