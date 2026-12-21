"""ציור הלוחות בתלת-ממד עם Plotly, כולל אנימציה."""
from __future__ import annotations

import math
from dataclasses import dataclass

import plotly.graph_objects as go

from .model import Panel

COLORS = {
    "side": "#c8a27a",
    "top": "#c8a27a",
    "bottom": "#c8a27a",
    "back": "#a9815a",
    "plinth": "#6b5a4a",
    "shelf": "#e0be94",
    "drawer_front": "#8fb4d9",
    "drawer_part": "#b7cfe6",
    "door": "#d9b48a",
}

DOOR_OPEN = 100.0  # זווית פתיחה (מעלות)
DRAWER_TRAVEL = 0.7  # איזה חלק מעומק המגירה נשלף
CAMERA_EYE = (1.4, -1.8, 0.9)


@dataclass(frozen=True)
class Pose:
    door_angle: float = 0.0  # מעלות
    drawer_out: float = 0.0  # 0 = סגור, 1 = פתוח
    azimuth: float = 0.0  # סיבוב התצוגה (מעלות)

_FACES = [(0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6), (0, 4, 5), (0, 5, 1),
          (1, 5, 6), (1, 6, 2), (2, 6, 7), (2, 7, 3), (3, 7, 4), (3, 4, 0)]
_EDGES = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7)]


def _corners(p: Panel):
    x0, x1, y0, y1, z0, z1 = p.x, p.x + p.dx, p.y, p.y + p.dy, p.z, p.z + p.dz
    return [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
            (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]


def vertices(p: Panel, pose: Pose, slide: float):
    """פינות הלוח במצב נתון. slide = מרחק השליפה המלא של מגירה (ס"מ)."""
    v = _corners(p)
    if p.group.startswith("drawer"):
        return [(x, y - slide * pose.drawer_out, z) for x, y, z in v]
    if p.group.startswith("door") and pose.door_angle:
        right = p.group == "door2"  # ציר בצד החיצוני של הארון
        hx, hy = (p.x + p.dx if right else p.x), p.y
        a = math.radians(pose.door_angle if right else -pose.door_angle)
        cos, sin = math.cos(a), math.sin(a)
        return [(hx + (x - hx) * cos - (y - hy) * sin, hy + (x - hx) * sin + (y - hy) * cos, z)
                for x, y, z in v]
    return v


def animation_poses(doors: bool = True, drawers: bool = True) -> list[Pose]:
    """פתיחת דלתות, שליפת מגירות, סיבוב מלא וסגירה."""
    def steps(n):
        return [(1 - math.cos(math.pi * i / n)) / 2 for i in range(1, n + 1)]  # התחלה וסוף רכים

    angle, out = (DOOR_OPEN if doors else 0.0), (1.0 if drawers else 0.0)
    poses = [Pose()]
    if doors:
        poses += [Pose(angle * s) for s in steps(14)]
    if drawers:
        poses += [Pose(angle, s) for s in steps(14)]
    poses += [Pose(angle, out, 360 * i / 60) for i in range(1, 61)]
    if drawers:
        poses += [Pose(angle, 1 - s) for s in steps(10)]
    if doors:
        poses += [Pose(angle * (1 - s)) for s in steps(10)]
    return poses


def _camera_eye(azimuth: float) -> dict:
    x, y, z = CAMERA_EYE
    r, a = math.hypot(x, y), math.atan2(y, x) + math.radians(azimuth)
    return dict(x=r * math.cos(a), y=r * math.sin(a), z=z)


def _xyz(v) -> dict:
    return dict(x=[c[0] for c in v], y=[c[1] for c in v], z=[c[2] for c in v])


def _edge_xyz(v) -> dict:
    return {axis: [val for a, b in _EDGES for val in (v[a][i], v[b][i], None)]
            for i, axis in enumerate("xyz")}


def figure(panels: list[Panel], width: float, height: float, depth: float,
           hide_front: bool = False, hide_kinds: set[str] | None = None) -> go.Figure:
    hide_kinds = set(hide_kinds or ())
    shown = [p for p in panels if p.kind not in hide_kinds]
    slide = DRAWER_TRAVEL * max((p.dy for p in panels if p.kind == "drawer_part"), default=0.0)
    fig = go.Figure()
    for p in shown:
        v = vertices(p, Pose(), slide)
        fig.add_trace(go.Mesh3d(
            **_xyz(v),
            i=[f[0] for f in _FACES], j=[f[1] for f in _FACES], k=[f[2] for f in _FACES],
            color=COLORS.get(p.kind, "#cccccc"), flatshading=True, opacity=1.0,
            name=p.name, hovertemplate=f"{p.name}<br>{p.dx:g}×{p.dy:g}×{p.dz:g} ס\"מ<extra></extra>",
            lighting=dict(ambient=0.6, diffuse=0.8), showlegend=False,
        ))
        fig.add_trace(go.Scatter3d(**_edge_xyz(v), mode="lines",
                                   line=dict(color="#3a2e24", width=2), hoverinfo="skip", showlegend=False))

    # כל לוח הוא שני עקומים (משטח + קווי מתאר); הפריימים מעדכנים רק את מה שזז
    moving = [(n, p) for n, p in enumerate(shown) if p.group]
    poses = animation_poses(doors=any(p.kind == "door" for p in shown),
                            drawers=any(p.group.startswith("drawer") for p in shown))
    frames = []
    for pose in poses:
        data, traces = [], []
        for n, p in moving:
            v = vertices(p, pose, slide)
            data += [go.Mesh3d(**_xyz(v)), go.Scatter3d(**_edge_xyz(v))]
            traces += [2 * n, 2 * n + 1]
        frames.append(go.Frame(data=data, traces=traces,
                               layout=dict(scene=dict(camera=dict(eye=_camera_eye(pose.azimuth))))))
    fig.frames = frames

    # טווחים שמכילים גם דלתות ומגירות פתוחות, סימטריים כדי שהסיבוב יהיה סביב מרכז הארון
    extremes = [Pose(a, 1.0) for a in range(0, int(DOOR_OPEN) + 1, 10)]
    pts = [c for p in shown for pose in extremes for c in vertices(p, pose, slide)]
    pad_x = max([5.0] + [max(-x, x - width) for x, _, _ in pts])
    pad_y = max([5.0] + [max(-y, y - depth) for _, y, _ in pts])
    spans = (width + 2 * pad_x, depth + 2 * pad_y, height + 5)
    m = max(spans)
    fig.update_layout(
        scene=dict(
            xaxis=dict(title="רוחב", range=[-pad_x, width + pad_x]),
            yaxis=dict(title="עומק", range=[-pad_y, depth + pad_y]),  # חזית (y=0) פונה אל המסתכל
            zaxis=dict(title="גובה", range=[0, height + 5]),
            aspectmode="manual",
            aspectratio=dict(x=spans[0] / m, y=spans[1] / m, z=spans[2] / m),
            camera=dict(eye=_camera_eye(0)),
        ),
        updatemenus=[dict(
            type="buttons", showactive=False, x=0, y=1, xanchor="left", yanchor="top",
            buttons=[dict(label="▶ נגן", method="animate", args=[None, dict(
                frame=dict(duration=60, redraw=True), transition=dict(duration=0),
                fromcurrent=False, mode="immediate")])],
        )],
        margin=dict(l=0, r=0, t=0, b=0), height=650,
    )
    return fig
