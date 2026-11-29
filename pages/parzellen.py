# The Vineyards page is coded here.
"""Vineyards: here the winegrower saves his vineyards (plots).

The table and column names in the database (parzellen, name, sorte, flaeche_ha, station)
stay in German, because the Dosage and Journal pages read them with these names.
"""

import sqlite3
import pandas as pd
import streamlit as st

# Weather stations with their coordinates (latitude, longitude).
# The Weather page can look up here where a station is located.
STATIONS = {
    "Zizers": (46.93, 9.56),
}

st.title("Vineyards – which vineyards do I have?")
st.caption("Your vineyards with area, grape variety and weather station.")

# Connection to the database. If the file does not exist yet, it is created.
# We talk to the database through "con".
con = sqlite3.connect("daten/spritzplaner.db")

# Create the table (only if it does not exist yet)
con.execute("""
    CREATE TABLE IF NOT EXISTS parzellen (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        sorte TEXT,
        flaeche_ha REAL,
        station TEXT
    )
""")

# Get all vineyards from the database
vineyards = pd.read_sql_query("SELECT * FROM parzellen", con)

# Message after saving: it is remembered, because the page reloads afterwards.
# st.toast shows the message for a few seconds at the bottom right.
if st.session_state.pop("vineyards_saved", False):
    st.toast("Changes saved.", icon=":material/check_circle:")

# Three key figures next to each other, each in a box with a border
column1, column2, column3 = st.columns(3)
with column1.container(border=True):
    st.metric("Vineyards", len(vineyards))
with column2.container(border=True):
    st.metric("Total area", f"{vineyards['flaeche_ha'].sum():.2f} ha")
with column3.container(border=True):
    st.metric("Weather stations", vineyards["station"].nunique())

# Show the vineyards as a table that can be edited directly
st.subheader("Overview")

if vineyards.empty:
    st.info("There are no vineyards yet. Create your first one below.")
else:
    st.caption("To change a value, click a cell, type the new value and then click «Save changes».")
    # st.data_editor shows a table in which the cells can be changed.
    # The column "id" is needed for saving, but it is not shown (None).
    edited = st.data_editor(
        vineyards[["id", "name", "sorte", "flaeche_ha", "station"]],
        hide_index=True,                                         # hide the row numbers 0, 1, 2
        column_config={                                          # nicer column titles
            "id": None,
            "name": "Name",
            "sorte": "Variety",
            "flaeche_ha": st.column_config.NumberColumn("Area (ha)", format="%.2f", min_value=0.01, step=0.01),
            "station": st.column_config.SelectboxColumn("Weather station", options=list(STATIONS.keys())),
        },
        key="vineyards_table",
    )

    if st.button("Save changes"):
        # Check: every vineyard needs a name and an area
        name_missing = edited["name"].fillna("").str.strip().eq("").any()
        area_missing = edited["flaeche_ha"].isna().any() or (edited["flaeche_ha"] <= 0).any()
        if name_missing or area_missing:
            st.error("Every vineyard needs a name and an area.")
        else:
            # Overwrite every row in the database with the values from the table
            for _, row in edited.iterrows():
                con.execute(
                    "UPDATE parzellen SET name = ?, sorte = ?, flaeche_ha = ?, station = ? WHERE id = ?",
                    (row["name"], row["sorte"], float(row["flaeche_ha"]), row["station"], int(row["id"])),
                )
            con.commit()    # really save
            st.session_state["vineyards_saved"] = True
            del st.session_state["vineyards_table"]   # reset the table, so that no old changes remain
            st.rerun()      # reload the page, so that the key figures at the top are correct too

# Form for a new vineyard
st.subheader("New vineyard")

with st.form("new_vineyard", border=True):
    left, right = st.columns(2)   # form in two columns
    name = left.text_input("Name", placeholder="e.g. Sunny Slope")
    variety = right.text_input("Variety", placeholder="e.g. Pinot Noir")
    area = left.number_input("Area (ha)", min_value=0.0, step=0.1)
    station = right.selectbox("Weather station", list(STATIONS.keys()))
    saved = st.form_submit_button("Save vineyard", type="primary")


# Only if the button was clicked
if saved:
    if name == "" or area == 0:
        st.error("Please enter name and area.")
    else:
        con.execute(
            "INSERT INTO parzellen (name, sorte, flaeche_ha, station) VALUES (?, ?, ?, ?)",
            (name, variety, area, station),
        )
        con.commit()    # really save
        st.rerun()      # reload the page, so that the vineyard appears in the table

# Delete a vineyard (collapsible, so that nothing is deleted by accident)
if not vineyards.empty:
    with st.expander("Delete vineyard"):
        choice = st.selectbox("Which vineyard?", vineyards["name"])
        if st.button("Delete"):
            con.execute("DELETE FROM parzellen WHERE name = ?", (choice,))
            con.commit()
            st.rerun()