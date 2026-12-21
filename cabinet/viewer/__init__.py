"""רכיב Streamlit: צופה תלת-ממדי ב-Three.js (קבצים מקומיים, ללא בנייה)."""
from pathlib import Path

import streamlit.components.v1 as components

_viewer = components.declare_component("cabinet_viewer", path=str(Path(__file__).parent))


def show(scene: dict, height: int = 640, key: str = "viewer") -> None:
    _viewer(scene=scene, height=height, key=key, default=None)
