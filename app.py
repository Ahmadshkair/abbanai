import json
from dataclasses import replace

import pandas as pd
import streamlit as st

from cabinet import viewer
from cabinet.builder import MAX_DOORS, build_panels, validate, warnings
from cabinet.cutlist import cutlist, to_csv_bytes, to_excel_bytes
from cabinet.model import Cabinet, Drawer, Shelf
from cabinet.scene import build_scene
from cabinet.session import open_design

st.set_page_config(page_title="מעצב ארונות", page_icon="🪵", layout="wide")
st.markdown(
    """
<style>
html, body, [data-testid="stAppViewContainer"], [data-testid="stSidebar"] { direction: rtl; text-align: right; }
[data-testid="stSidebar"] * { text-align: right; }
[data-testid="stDataFrame"], [data-testid="stDataEditor"], [data-testid="stSlider"] { direction: ltr; }
.block-container { padding-top: 1.5rem; max-width: 100%; }
[data-testid="stMetric"] { background: #fff; border: 1px solid #e7e2dc; border-radius: 12px; padding: 10px 16px; }
h1 { font-size: 1.7rem !important; padding-top: 0 !important; }
</style>
""",
    unsafe_allow_html=True,
)

SHELF_COL, DRAWER_COL = "גובה תחתית המדף (ס\"מ)", "גובה חזית (ס\"מ)"
MATERIALS = ["MDF לבן", "MDF אפור", "סנדוויץ' אלון", "סנדוויץ' אגוז", "עץ מלא", "אחר"]
LAYOUT_NAMES = {"straight": "ישר", "L": "פינתי (ר)", "U": "בצורת ח"}
FURNITURE_NAMES = {"wardrobe": "ארון", "dresser": "שידה"}
STYLE_NAMES = {"modern": "מודרני", "classic": "קלאסי עם פאנלים", "minimal": "מינימליסטי"}
HANDLE_NAMES = {"regular": "ידית רגילה", "integrated": "ידית אינטגרלית", "push": "לחיצה לפתיחה"}
FINISH_NAMES = {"oak": "אלון", "walnut": "אגוז", "ash": "מילה", "painted": "צבע אטום"}
HIDE = {"דלתות": {"door", "trim", "mirror"}, "חזיתות מגירות": {"drawer_front"}, "גב": {"back"},
        "דפנות": {"side"}}


if "base" not in st.session_state:
    open_design(st.session_state, Cabinet())
c0: Cabinet = st.session_state.base
v = st.session_state.ver  # משנה מפתחות ווידג'טים כשטוענים קובץ


def switch_furniture():
    """כל סוג רהיט שומר את המידות שלו; הסגנון והגימור עוברים איתך."""
    new = st.session_state[f"ft{st.session_state.ver}"]
    current = st.session_state.current
    stash = st.session_state.setdefault("stash", {})
    stash[current.furniture] = current
    shared = {k: getattr(current, k) for k in ("style", "handle", "finish", "color", "material", "thickness",
                                               "back_thickness", "plinth")}
    target = stash.get(new) or (Cabinet.dresser() if new == "dresser" else Cabinet())
    open_design(st.session_state, replace(target, **shared))


def number(label, value, lo, hi, step, key):
    return st.number_input(label, lo, hi, min(max(value, lo), hi), step, key=f"{key}{v}")


def choice(label, names, value, key):
    options = list(names)
    return st.selectbox(label, options, index=options.index(value) if value in options else 0,
                        format_func=names.get, key=f"{key}{v}")


with st.sidebar:
    furniture = st.radio("סוג הרהיט", list(FURNITURE_NAMES), format_func=FURNITURE_NAMES.get, horizontal=True,
                         index=list(FURNITURE_NAMES).index(c0.furniture) if c0.furniture in FURNITURE_NAMES else 0,
                         key=f"ft{v}", on_change=switch_furniture)
    dresser = furniture == "dresser"
    with st.expander("📐 מידות", expanded=True):
        width = number("רוחב (ס\"מ)", float(c0.width), *((30.0, 280.0) if dresser else (20.0, 1500.0)), 10.0, "w")
        height = number("גובה (ס\"מ)", float(c0.height), *((40.0, 130.0) if dresser else (30.0, 300.0)), 5.0, "h")
        depth = number("עומק (ס\"מ)", float(c0.depth), 15.0, 100.0, 1.0, "d")
        thickness = number("עובי לוח", float(c0.thickness), 0.8, 5.0, 0.1, "t")
        back_t = number("עובי גב", float(c0.back_thickness), 0.3, 3.0, 0.1, "b")
        plinth = number("גובה צוקל (0 = ללא)", float(c0.plinth), 0.0, 30.0, 0.5, "p")
    layout, left_length, right_length, two_levels = c0.layout, c0.left_length, c0.right_length, c0.two_levels
    doors, drawer_columns = c0.doors, c0.drawer_columns
    dresser_columns, dresser_rows = c0.dresser_columns, c0.dresser_rows
    shelves, drawers = c0.shelves, c0.drawers
    if dresser:
        with st.expander("🗄️ מגירות", expanded=True):
            dresser_columns = st.slider("טורים", 1, 4, min(max(c0.dresser_columns, 1), 4), key=f"co_n{v}")
            dresser_rows = st.slider("שורות", 2, 6, min(max(c0.dresser_rows, 2), 6), key=f"ro_n{v}")
    else:
        with st.expander("🏠 פריסה", expanded=True):
            layout = choice("צורה", LAYOUT_NAMES, c0.layout, "ly")
            if layout != "straight":
                left_length = number("אורך קיר שמאל (ס\"מ)", float(left_length), 60.0, 1500.0, 10.0, "ll")
            if layout == "U":
                right_length = number("אורך קיר ימין (ס\"מ)", float(right_length), 60.0, 1500.0, 10.0, "rl")
            two_levels = st.toggle("שני מפלסים (תחתון ועליון)", c0.two_levels, key=f"2l{v}")
        with st.expander("🚪 דלתות ומגירות", expanded=True):
            doors = st.slider("מספר דלתות (בכל מפלס, 0 = ללא)", 0, MAX_DOORS,
                              min(max(c0.doors, 0), MAX_DOORS), key=f"do{v}")
            drawer_columns = int(number("עמודות מגירות", int(c0.drawer_columns), 0, 99, 1, "dc"))
            st.caption("מגירות בכל עמודה (מלמטה למעלה)")
            drawers_df = st.data_editor(
                pd.DataFrame({DRAWER_COL: [d.front_height for d in c0.drawers]}, dtype=float),
                num_rows="dynamic", width="stretch", key=f"dr{v}",
                column_config={DRAWER_COL: st.column_config.NumberColumn(min_value=8.0, max_value=100.0, step=0.5)},
            )
            st.caption("מדפים")
            shelves_df = st.data_editor(
                pd.DataFrame({SHELF_COL: [s.height for s in c0.shelves]}, dtype=float),
                num_rows="dynamic", width="stretch", key=f"sh{v}",
                column_config={SHELF_COL: st.column_config.NumberColumn(min_value=0.0, max_value=300.0, step=0.5)},
            )
            shelves = [Shelf(float(x)) for x in shelves_df[SHELF_COL].dropna()]
            drawers = [Drawer(float(x)) for x in drawers_df[DRAWER_COL].dropna()]
    with st.expander("✨ סגנון", expanded=True):
        style = choice("סגנון", STYLE_NAMES, c0.style, "st")
        handle = choice("ידיות", HANDLE_NAMES, c0.handle, "ha")
        mirror = False if dresser else st.toggle("מראה על הדלתות", c0.mirror, key=f"mi{v}")
    with st.expander("🎨 חומר וגוון", expanded=True):
        mats = MATERIALS if c0.material in MATERIALS else MATERIALS + [c0.material]
        material = st.selectbox("חומר (לרשימת החיתוך)", mats, index=mats.index(c0.material), key=f"m{v}")
        finish = choice("גימור", FINISH_NAMES, c0.finish, "fi")
        color = st.color_picker("גוון (לבן = צבע טבעי)", c0.color, key=f"co{v}")
    with st.expander("💾 שמירה וטעינה"):
        uploaded = st.file_uploader("טעינת עיצוב (JSON)", type="json")
        if uploaded is not None and st.session_state.get("loaded_name") != uploaded.file_id:
            st.session_state.loaded_name = uploaded.file_id
            try:
                open_design(st.session_state, Cabinet.from_dict(json.load(uploaded)))
                st.rerun()
            except (ValueError, TypeError, KeyError, AttributeError) as e:
                st.error(f"הקובץ לא תקין: {e}")
        save_slot = st.empty()

cab = Cabinet(
    width=width, height=height, depth=depth, thickness=thickness, back_thickness=back_t, plinth=plinth,
    material=material, doors=doors, drawer_columns=drawer_columns, layout=layout,
    left_length=left_length, right_length=right_length, two_levels=two_levels, style=style,
    handle=handle, mirror=mirror, finish=finish, color=color,
    shelves=shelves, drawers=drawers, furniture=furniture, dresser_columns=dresser_columns,
    dresser_rows=dresser_rows,
)
st.session_state.current = cab  # לשמירה בעת מעבר בין סוגי רהיט (לא מזין את הווידג'טים)
save_slot.download_button("שמירת עיצוב (JSON)", json.dumps(cab.to_dict(), ensure_ascii=False, indent=2),
                          file_name="cabinet.json", mime="application/json", width="stretch")

st.title("🪵 מעצב רהיטים לנגריה")
errors = validate(cab)
if errors:
    for e in errors:
        st.error(e)
    st.stop()
for w in warnings(cab):
    st.warning(w)

panels = build_panels(cab)
df = cutlist(panels)
wood = df[df["חומר"] != "מראה"]
area = (wood["אורך (ס\"מ)"] * wood["רוחב (ס\"מ)"] * wood["כמות"]).sum() / 10_000
built_doors = sum(p.kind == "door" for p in panels)

for column, (label, value) in zip(st.columns(4), (
        ("דלתות", built_doors), ("מגירות", sum(p.kind == "drawer_front" for p in panels)),
        ("חלקים לחיתוך", int(df["כמות"].sum())), ("שטח לוחות (מ\"ר)", f"{area:.1f}"))):
    column.metric(label, value)
if cab.doors and built_doors and cab.doors * (2 if two_levels else 1) < built_doors:
    st.info("נוספו דלתות כדי שאף דלת לא תהיה רחבה מ-60 ס\"מ, או כדי לכסות את כל חלקי הארון.")

tab3d, tabcut = st.tabs(["תלת-ממד", "רשימת חיתוך"])
with tab3d:
    hide = st.multiselect("הסתרת חלקים", list(HIDE), placeholder="בחרו חלקים להסתרה")
    hidden = set().union(*(HIDE[h] for h in hide)) if hide else set()
    viewer.show(build_scene(cab, panels, hidden))
with tabcut:
    st.dataframe(df, width="stretch", hide_index=True)
    c1, c2 = st.columns(2)
    c1.download_button("הורדה כ-CSV", to_csv_bytes(df), "cutlist.csv", "text/csv")
    c2.download_button("הורדה כ-Excel", to_excel_bytes(df), "cutlist.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
