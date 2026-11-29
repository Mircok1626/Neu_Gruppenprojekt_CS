# The Journal page is coded here.
"""Journal page: the winegrower records when he sprayed what.

If you come from the Dosage page ("Add to journal"), the fields are
already filled in. You only check them and save.
The sprayings are stored in the same database as the vineyards.

AI note: This code was created with the help of Claude (Anthropic, Claude Opus 5.5)
in November 2026. We checked, tested and adapted it ourselves.
"""

import datetime
import sqlite3
import pandas as pd
import streamlit as st

st.title("Journal – what have I sprayed?")
st.caption("Every spraying with date, vineyard, product and amount.")

# Connection to the database (the same as on the Vineyard page)
con = sqlite3.connect("daten/spritzplaner.db")

# Create the table for the sprayings (only if it does not exist yet)
con.execute("""
    CREATE TABLE IF NOT EXISTS spritzungen (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        datum TEXT,
        parzelle TEXT,
        mittel TEXT,
        stadium TEXT,
        wasser_l_ha REAL,
        menge REAL,
        einheit TEXT,
        notiz TEXT
    )
""")

# Fetch the vineyards so they can be selected in the form.
# try/except: if the table does not exist yet, we use an empty list.
try:
    vineyard_names = list(pd.read_sql_query("SELECT name FROM parzellen", con)["name"])
except Exception:
    vineyard_names = []

# Fetch the proposal from the Dosage page.
# If there is none, "proposal" is an empty dictionary {} and the fields stay empty.
proposal = st.session_state.get("dosierung_vorschlag", {})

if proposal:
    st.info("The values from the dosage page have been filled in. Please check and save.")


# Form: record a new spraying
st.subheader("Record spraying")

with st.form("new_spraying", border=True):
    left, right = st.columns(2)   # form in two columns

    # Start value: the spray date from the Dosage page, otherwise the date from the sidebar
    today = st.session_state.get("heute", datetime.date.today())
    spray_date = left.date_input("Date", value=proposal.get("datum", today), format="DD.MM.YYYY")

    # Vineyard: list of the saved vineyards. The vineyard from the
    # Dosage page is preselected, if it exists.
    if vineyard_names:
        if proposal.get("parzelle") in vineyard_names:
            start_index = vineyard_names.index(proposal["parzelle"])
        else:
            start_index = 0
        vineyard = right.selectbox("Vineyard", vineyard_names, index=start_index)
    else:
        vineyard = right.text_input("Vineyard", placeholder="e.g. Sunny Slope")

    # proposal.get("mittel", "") means: take the value from the Dosage page,
    # and if there is none, show an empty field.
    product = left.text_input("Product", value=proposal.get("mittel", ""))
    stage = right.text_input("Vine stage", value=proposal.get("stadium", ""))
    water = left.number_input("Water (l/ha)", min_value=0, value=int(proposal.get("wasser_pro_ha", 0)))
    amount = right.number_input("Total amount of product", min_value=0.0, value=float(proposal.get("menge", 0.0)))
    unit = left.selectbox("Unit", ["kg", "l"], index=["kg", "l"].index(proposal.get("einheit", "kg")))
    note = right.text_input("Note", placeholder="e.g. light wind, everything sprayed")

    saved = st.form_submit_button("Save spraying", type="primary")


# Only if the button was clicked
if saved:
    if vineyard == "" or product == "" or amount == 0:
        st.error("Please enter at least vineyard, product and amount.")
    else:
        con.execute(
            "INSERT INTO spritzungen (datum, parzelle, mittel, stadium, wasser_l_ha, menge, einheit, notiz) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (str(spray_date), vineyard, product, stage, water, amount, unit, note),
        )
        con.commit()    # really save
        # Delete the proposal so that it does not appear again next time
        st.session_state.pop("dosierung_vorschlag", None)
        st.rerun()      # reload the page so the spraying appears in the table


# Fetch all sprayings from the database, newest first
sprayings = pd.read_sql_query("SELECT * FROM spritzungen ORDER BY datum DESC", con)

st.subheader("All sprayings")

if sprayings.empty:
    st.info("There are no sprayings yet. Record your first one above.")
else:
    st.dataframe(
        sprayings[["datum", "parzelle", "mittel", "stadium", "wasser_l_ha", "menge", "einheit", "notiz"]],
        hide_index=True,                                         # hide row numbers
        column_config={                                          # nicer column titles
            "datum": "Date",
            "parzelle": "Vineyard",
            "mittel": "Product",
            "stadium": "Stage",
            "wasser_l_ha": "Water (l/ha)",
            "menge": st.column_config.NumberColumn("Amount", format="%.2f"),
            "einheit": "Unit",
            "notiz": "Note",
        },
    )

    # Delete a spraying (collapsible, so you do not delete by accident)
    with st.expander("Delete spraying"):
        # Each spraying as readable text, e.g. "2026-05-17 · Sunny Slope · Folpet 80 WG"
        labels = sprayings["datum"] + " · " + sprayings["parzelle"] + " · " + sprayings["mittel"]
        choice = st.selectbox("Which spraying?", labels)
        if st.button("Delete"):
            # Find the id of the selected row and delete that row
            id_to_delete = int(sprayings[labels == choice]["id"].iloc[0])
            con.execute("DELETE FROM spritzungen WHERE id = ?", (id_to_delete,))
            con.commit()
            st.rerun()

st.divider()
st.caption("The sprayings are stored in the database and help you keep the records required for the Proof of Ecological Performance (ÖLN).S")