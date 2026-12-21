import sys, pathlib

import pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from cabinet.model import Cabinet, Shelf, Drawer
from cabinet.builder import build_panels, validate, drawers_top
from cabinet.cutlist import cutlist
from cabinet.render3d import Pose, animation_poses, figure, vertices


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


def doored(n, **kw):
    c = simple(**kw)
    c.doors = n
    return c


def doors_of(c):
    return [p for p in build_panels(c) if p.kind == "door"]


@pytest.mark.parametrize("n", [0, 1, 2])
def test_door_count(n):
    assert len(doors_of(doored(n))) == n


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
    assert any("דלתות" in e for e in validate(doored(3)))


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


def test_doors_swing_outward_on_outer_hinges():
    c = doored(2)
    left, right = doors_of(c)
    for door, hinge_x in ((left, left.x), (right, right.x + right.dx)):
        v = vertices(door, Pose(door_angle=90), slide=30)
        assert min(y for _, y, _ in v) == pytest.approx(-door.dx)  # יוצאת קדימה
        assert min(abs(x - hinge_x) for x, _, _ in v) == pytest.approx(0)
        assert max(abs(x - hinge_x) for x, _, _ in v) <= door.dy + 1e-9


def test_drawer_parts_slide_together():
    panels = build_panels(doored(2))
    parts = [p for p in panels if p.group == "drawer1"]
    assert len(parts) == 6
    for p in parts:
        assert min(y for _, y, _ in vertices(p, Pose(drawer_out=0.5), slide=30)) == pytest.approx(p.y - 15)
    side = next(p for p in panels if p.kind == "side")
    assert vertices(side, Pose(90, 1.0), 30) == vertices(side, Pose(), 30)


def test_animation_opens_slides_rotates_and_closes():
    poses = animation_poses()
    assert poses[0] == poses[-1] == Pose()
    assert max(p.door_angle for p in poses) >= 90
    assert max(p.drawer_out for p in poses) == 1
    assert max(p.azimuth for p in poses) == 360


def test_figure_has_play_button_and_frames():
    fig = figure(build_panels(doored(2)), 80, 200, 50)
    assert len(fig.frames) == len(animation_poses())
    assert fig.layout.updatemenus[0].buttons[0].method == "animate"


def test_camera_starts_in_front():
    fig = figure(build_panels(doored(2)), 80, 200, 50)
    lo, hi = fig.layout.scene.yaxis.range
    assert lo < hi and fig.layout.scene.camera.eye.y < 0  # y=0 היא החזית
