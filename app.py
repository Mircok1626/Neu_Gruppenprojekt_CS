# Main file: all pages are put together here, so that Streamlit can build one app.
#
# AI note: This code was created with the help of Claude (Anthropic, Claude Opus 5.5)
# in November 2026. We checked, tested and adapted it ourselves.

import datetime as dt

import streamlit as st

st.set_page_config(page_title="Spray Planner", page_icon="🍇", layout="wide")

# All pages of the app: file, title in the menu and icon
seiten = [
    st.Page("start.py", title="Home", icon=":material/home:", default=True),
    st.Page("pages/dashboard.py", title="Dashboard", icon=":material/bar_chart:"),
    st.Page("pages/dosierung.py", title="Dosage", icon=":material/science:"),
    st.Page("pages/journal.py", title="Journal", icon=":material/description:"),
    st.Page("pages/kalender.py", title="Calendar", icon=":material/calendar_month:"),
    st.Page("pages/parzellen.py", title="Vineyards", icon=":material/map:"),
    st.Page("pages/wetter.py", title="Weather", icon=":material/cloud:"),
]

# Navigation first, so that the menu is at the top of the sidebar
navigation = st.navigation(seiten)

# Date on the left in the sidebar. It applies to all pages (key="heute").
# The pages read it with gemeinsam.heute() or st.session_state["heute"].
# An earlier date shows what the app would have displayed back then (demo).
st.sidebar.date_input("Today is", value=dt.date.today(), min_value=dt.date(2024, 1, 1),
                      max_value=dt.date.today(), format="DD.MM.YYYY", key="heute")
st.sidebar.caption("Applies to all pages. An earlier date shows what the app would have displayed back then.")

# Show the page that is selected in the menu
navigation.run()
