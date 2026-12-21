import json

import pandas as pd
import streamlit as st

from cabinet.builder import build_panels, drawers_top, validate
from cabinet.cutlist import cutlist, to_csv_bytes, to_excel_bytes
from cabinet.model import Cabinet, Drawer, Shelf
from cabinet.render3d import figure

st.set_page_config(page_title="מעצב ארונות", page_icon="🪵", layout="wide")
st.markdown(
    """
<style>
html, body, [data-testid="stAppViewContainer"], [data-testid="stSidebar"] { direction: rtl; text-align: right; }
[data-testid="stSidebar"] * { text-align: right; }
.stPlotlyChart, [data-testid="stDataFrame"], [data-testid="stDataEditor"] { direction: ltr; }
</style>
""",
    unsafe_allow_html=True,
)

SHELF_COL, DRAWER_COL = "גובה תחתית המדף (ס\"מ)", "גובה חזית (ס\"מ)"
MATERIALS = ["MDF לבן", "MDF אפור", "סנדוויץ' אלון", "סנדוויץ' אגוז", "עץ מלא", "אחר"]


def load_into_state(c: Cabinet):
    st.session_state.cab = c
    st.session_state.ver = st.session_state.get("ver", 0) + 1


if "cab" not in st.session_state:
    load_into_state(Cabinet())
c0: Cabinet = st.session_state.cab
v = st.session_state.ver  # משנה מפתחות ווידג'טים כשטוענים קובץ

st.title("🪵 מעצב ארונות לנגריה")

with st.sidebar:
    st.header("מידות כלליות (ס\"מ)")
    width = st.number_input("רוחב", 20.0, 500.0, float(c0.width), 1.0, key=f"w{v}")
    height = st.number_input("גובה", 30.0, 300.0, float(c0.height), 1.0, key=f"h{v}")
    depth = st.number_input("עומק", 15.0, 100.0, float(c0.depth), 1.0, key=f"d{v}")
    thickness = st.number_input("עובי לוח", 0.8, 5.0, float(c0.thickness), 0.1, key=f"t{v}")
    back_t = st.number_input("עובי גב", 0.3, 3.0, float(c0.back_thickness), 0.1, key=f"b{v}")
    plinth = st.number_input("גובה צוקל (0 = ללא)", 0.0, 30.0, float(c0.plinth), 0.5, key=f"p{v}")
    mats = MATERIALS if c0.material in MATERIALS else MATERIALS + [c0.material]
    material = st.selectbox("חומר", mats, index=mats.index(c0.material), key=f"m{v}")
    doors = st.selectbox("דלתות", [0, 1, 2], index=[0, 1, 2].index(c0.doors) if c0.doors in (0, 1, 2) else 0,
                         key=f"do{v}")

    st.divider()
    st.header("שמירה וטעינה")
    uploaded = st.file_uploader("טעינת עיצוב (JSON)", type="json")
    if uploaded is not None and st.session_state.get("loaded_name") != (uploaded.name, uploaded.size):
        try:
            load_into_state(Cabinet.from_dict(json.load(uploaded)))
            st.session_state.loaded_name = (uploaded.name, uploaded.size)
            st.rerun()
        except Exception as e:  # noqa: BLE001
            st.error(f"הקובץ לא תקין: {e}")

left, right = st.columns([1, 2], gap="large")

with left:
    st.subheader("מגירות (מלמטה למעלה)")
    drawers_df = st.data_editor(
        pd.DataFrame({DRAWER_COL: [d.front_height for d in c0.drawers]}, dtype=float),
        num_rows="dynamic", width="stretch", key=f"dr{v}",
        column_config={DRAWER_COL: st.column_config.NumberColumn(min_value=3.0, max_value=100.0, step=0.5)},
    )
    st.subheader("מדפים")
    shelves_df = st.data_editor(
        pd.DataFrame({SHELF_COL: [s.height for s in c0.shelves]}, dtype=float),
        num_rows="dynamic", width="stretch", key=f"sh{v}",
        column_config={SHELF_COL: st.column_config.NumberColumn(min_value=0.0, max_value=300.0, step=0.5)},
    )

cab = Cabinet(
    width=width, height=height, depth=depth, thickness=thickness, back_thickness=back_t,
    plinth=plinth, material=material, doors=doors,
    shelves=[Shelf(float(x)) for x in shelves_df[SHELF_COL].dropna()],
    drawers=[Drawer(float(x)) for x in drawers_df[DRAWER_COL].dropna()],
)
st.session_state.cab = cab

errors = validate(cab)
with left:
    if errors:
        for e in errors:
            st.error(e)
    else:
        st.caption(f"מגדל המגירות מגיע לגובה {drawers_top(cab):g} ס\"מ. אפשר להניח מדפים מעל גובה זה.")
    st.download_button("💾 שמירת עיצוב (JSON)", json.dumps(cab.to_dict(), ensure_ascii=False, indent=2),
                       file_name="cabinet.json", mime="application/json")

panels = build_panels(cab) if not errors else []

with right:
    tab3d, tabcut = st.tabs(["תלת-ממד", "רשימת חיתוך"])
    with tab3d:
        if errors:
            st.warning("תקנו את השגיאות כדי לראות את הארון.")
        else:
            hide = st.multiselect("הסתרת חלקים", ["גב", "דופן", "גג", "דלתות", "חזיתות מגירות"], default=[])
            kinds = {"גב": {"back"}, "דופן": {"side"}, "גג": {"top"}, "חזיתות מגירות": {"drawer_front"}, "דלתות": {"door"}}
            hidden = set().union(*(kinds[h] for h in hide)) if hide else set()
            st.plotly_chart(figure(panels, width, height, depth, hide_kinds=hidden), width="stretch")
    with tabcut:
        if errors:
            st.warning("תקנו את השגיאות כדי לראות את רשימת החיתוך.")
        else:
            df = cutlist(panels)
            st.dataframe(df, width="stretch", hide_index=True)
            st.caption(f"סה\"כ {int(df['כמות'].sum())} חלקים.")
            c1, c2 = st.columns(2)
            c1.download_button("הורדה כ-CSV", to_csv_bytes(df), "cutlist.csv", "text/csv")
            c2.download_button("הורדה כ-Excel", to_excel_bytes(df), "cutlist.xlsx",
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
