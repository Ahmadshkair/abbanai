"""ציור הלוחות בתלת-ממד עם Plotly."""
from __future__ import annotations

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
}

_FACES = [(0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6), (0, 4, 5), (0, 5, 1),
          (1, 5, 6), (1, 6, 2), (2, 6, 7), (2, 7, 3), (3, 7, 4), (3, 4, 0)]
_EDGES = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7)]


def _corners(p: Panel):
    x0, x1, y0, y1, z0, z1 = p.x, p.x + p.dx, p.y, p.y + p.dy, p.z, p.z + p.dz
    return [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
            (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]


def figure(panels: list[Panel], width: float, height: float, depth: float,
           hide_front: bool = False, hide_kinds: set[str] | None = None) -> go.Figure:
    hide_kinds = set(hide_kinds or ())
    fig = go.Figure()
    for p in panels:
        if p.kind in hide_kinds:
            continue
        v = _corners(p)
        fig.add_trace(go.Mesh3d(
            x=[c[0] for c in v], y=[c[1] for c in v], z=[c[2] for c in v],
            i=[f[0] for f in _FACES], j=[f[1] for f in _FACES], k=[f[2] for f in _FACES],
            color=COLORS.get(p.kind, "#cccccc"), flatshading=True, opacity=1.0,
            name=p.name, hovertemplate=f"{p.name}<br>{p.dx:g}×{p.dy:g}×{p.dz:g} ס\"מ<extra></extra>",
            lighting=dict(ambient=0.6, diffuse=0.8), showlegend=False,
        ))
        xs, ys, zs = [], [], []
        for a, b in _EDGES:
            xs += [v[a][0], v[b][0], None]
            ys += [v[a][1], v[b][1], None]
            zs += [v[a][2], v[b][2], None]
        fig.add_trace(go.Scatter3d(x=xs, y=ys, z=zs, mode="lines",
                                   line=dict(color="#3a2e24", width=2), hoverinfo="skip", showlegend=False))
    m = max(width, height, depth)
    fig.update_layout(
        scene=dict(
            xaxis=dict(title="רוחב", range=[-5, width + 5]),
            yaxis=dict(title="עומק", range=[depth + 5, -5]),  # חזית (y=0) פונה אל המסתכל
            zaxis=dict(title="גובה", range=[0, height + 5]),
            aspectmode="manual",
            aspectratio=dict(x=width / m, y=depth / m, z=height / m),
            camera=dict(eye=dict(x=1.4, y=-1.8, z=0.9)),
        ),
        margin=dict(l=0, r=0, t=0, b=0), height=650,
    )
    return fig
