import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from cabinet.model import Cabinet, Shelf, Drawer
from cabinet.builder import build_panels, validate, drawers_top
from cabinet.cutlist import cutlist


def simple(**kw):
    return Cabinet(width=80, height=200, depth=50, thickness=2, back_thickness=0.5, plinth=10,
                   shelves=kw.get("shelves", [Shelf(100)]), drawers=kw.get("drawers", [Drawer(20), Drawer(20)]))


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
