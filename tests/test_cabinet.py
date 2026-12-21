import sys, pathlib

import pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from cabinet.model import Cabinet, Shelf, Drawer
from cabinet.builder import build_panels, validate, drawers_top
from cabinet.cutlist import cutlist


def simple(**kw):
    return Cabinet(width=80, height=200, depth=50, thickness=2, back_thickness=0.5, plinth=10,
                   shelves=kw.get("shelves", [Shelf(100)]), drawers=kw.get("drawers", [Drawer(20), Drawer(20)]), doors=2, drawer_columns=1)


def test_panel_counts():
    c = simple()
    panels = build_panels(c)
    kinds = [p.kind for p in panels]
    assert kinds.count("side") == 2 and kinds.count("shelf") == 1
    assert kinds.count("drawer_front") == 2
    assert kinds.count("drawer_part") == 10
    assert kinds.count("plinth") == 1


def test_side_dimensions():
    c = simple()
    side = next(p for p in build_panels(c) if p.kind == "side")
    assert (side.dx, side.dy, side.dz) == (2, 50, 190)


def test_cutlist_merges_identical():
    df = cutlist(build_panels(simple(shelves=[Shelf(100), Shelf(130)])))
    row = df[df["שם"] == "דופן"].iloc[0]
    assert row["כמות"] == 2
    shelf = df[df["שם"] == "מדף"].iloc[0]
    assert shelf["כמות"] == 2


def test_valid_default():
    assert validate(Cabinet()) == []


def test_shelf_in_drawer_zone():
    c = simple(shelves=[Shelf(20)])
    assert any("מגירות" in e for e in validate(c))


def test_overlapping_shelves():
    c = simple(shelves=[Shelf(100), Shelf(101)])
    assert any("חופפים" in e for e in validate(c))


def test_drawers_too_tall():
    c = simple(drawers=[Drawer(100), Drawer(100)])
    assert any("גבוהות" in e for e in validate(c))


def test_roundtrip_dict():
    c = simple()
    assert Cabinet.from_dict(c.to_dict()) == c


def doored(n, **kw):
    c = simple(**kw)
    c.doors = n
    return c


def doors_of(c):
    return [p for p in build_panels(c) if p.kind == "door"]


@pytest.mark.parametrize("n", [0, 1, 2])
def test_door_count(n):
    c = doored(n)
    c.width = 50 if n == 1 else 80  # דלת אחת רחבה מ-60 ס"מ מפוצלת לשתיים
    assert len(doors_of(c)) == n


def test_doors_fit_opening_above_drawers():
    c = doored(2)
    left, right = doors_of(c)
    assert left.z > drawers_top(c) and left.z + left.dz < c.height - c.thickness
    assert left.x > c.thickness and right.x + right.dx < c.width - c.thickness
    assert left.x + left.dx < right.x
    assert left.dx == pytest.approx(right.dx)


def test_shelves_sit_behind_doors():
    for n in (1, 2):
        panels = build_panels(doored(n))
        door = next(p for p in panels if p.kind == "door")
        shelf = next(p for p in panels if p.kind == "shelf")
        assert shelf.y >= door.y + door.dy
        assert shelf.y + shelf.dy <= 50 - 0.5  # לא חודר לגב


def test_invalid_door_count():
    assert any("דלתות" in e for e in validate(doored(16)))


def test_no_room_for_doors():
    c = doored(2, drawers=[Drawer(90), Drawer(88)], shelves=[])
    assert any("דלתות" in e for e in validate(c))


def test_old_design_file_has_no_doors():
    d = simple().to_dict()
    d.pop("doors")
    assert Cabinet.from_dict(d).doors == 0


def test_cutlist_merges_doors():
    df = cutlist(build_panels(doored(2)))
    assert df[df["שם"] == "דלת"].iloc[0]["כמות"] == 2
