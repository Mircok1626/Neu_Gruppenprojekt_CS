# The Dosage page is coded here.
"""Dosage: calculates a tank recipe for Folpet from vine stage, vineyard and sprayer.

The area can be taken from the saved vineyards (Vineyard page)
or, in an emergency, entered by hand.
Source of the numbers: Agroscope Transfer No. 626, list of plant protection
products for viticulture 2026, products against downy mildew.

AI note: This code was created with the help of Claude (Anthropic, Claude Opus 5.5)
in November 2026. We checked, tested and adapted it ourselves.
"""

import datetime
import math
import sqlite3
import altair as alt
import pandas as pd
import streamlit as st

# Vine stages and their base spray volume in litres per hectare.
# The more leaves the vine has, the larger the base spray volume.
STAGES = {
    "3–5 leaves": 600,
    "1st pre-bloom": 800,
    "2nd pre-bloom": 1000,
    "Bloom": 1200,
    "Post-bloom": 1600,
    "Grape zone only": 1200,
}

# We only use one product: Folpet 80 WG.
# According to Agroscope it is allowed in all stages and is not heat-sensitive.
PRODUCT = "Folpet 80 WG"
CONCENTRATION = 0.125   # concentration in percent
UNIT = "kg"             # Folpet 80 WG is a granulate and is weighed


# Title and subtitle
st.title("Dosage – how much product and water do I need?")
st.caption(f"A tank recipe for {PRODUCT} is calculated from the vine stage, vineyard and sprayer.")

# Fetch vineyards from the database (same database as on the Vineyard page).
# try/except: if the table does not exist yet, the page does not crash
# but simply continues with an empty table.
con = sqlite3.connect("daten/spritzplaner.db")
try:
    vineyards = pd.read_sql_query("SELECT name, flaeche_ha FROM parzellen", con)
except Exception:
    vineyards = pd.DataFrame(columns=["name", "flaeche_ha"])

# The page is split into two columns: inputs on the left, result on the right.
left, right = st.columns(2, gap="large")

with left:
    st.subheader("Inputs")

    # Vineyard: normally you pick a saved vineyard.
    # With the checkbox "Enter manually" you type in the area yourself (emergency).
    if vineyards.empty:
        # If there are no vineyards yet, only manual entry is possible.
        manual = True
        st.caption("No vineyards saved yet. Please enter the area manually.")
    else:
        manual = st.checkbox("Enter manually")

    if manual:
        vineyard = ""   # no vineyard selected
        area = st.number_input("Area (ha)", min_value=0.01, value=0.8, step=0.1)
    else:
        vineyard = st.selectbox("Vineyard", list(vineyards["name"]))
        # Find the row of the selected vineyard and read the area from it.
        row = vineyards[vineyards["name"] == vineyard].iloc[0]
        area = float(row["flaeche_ha"])

    # Spray date: is passed on to the journal.
    # The start value is the date in the sidebar on the left ("Today is"), which applies to all pages.
    spray_date = st.date_input("Planned spray date", value=st.session_state.get("heute", datetime.date.today()),
                               format="DD.MM.YYYY")

    # Vine stage: the winegrower has to choose it. index=None: the field starts empty,
    # so that a wrong stage (and therefore a wrong amount) is not left selected by accident.
    stage = st.selectbox("Vine stage", list(STAGES.keys()), index=None, placeholder="Please select")

    # Number fields: min_value = smallest value, value = start value
    water_per_ha = st.number_input("How many litres does your sprayer apply per hectare?",
                                   min_value=50, value=300, step=25)
    tank = st.number_input("Tank size (l)", min_value=20, value=200, step=10)


# Chart: amount per ha for each stage. It does not depend on the selected stage,
# so it comes before the stop and is always visible (on the page it appears below the columns).
st.subheader(f"{PRODUCT}: amount per ha by stage")

# Two empty lists: one for the names, one for the amounts.
stage_names = []
amounts = []
for name in STAGES:
    stage_names.append(name)
    amounts.append(CONCENTRATION / 100 * STAGES[name])

# Turn the two lists into a table (Altair needs a table)
table = pd.DataFrame({"Stage": stage_names, "Amount": amounts})

# Bars: x = stage, y = amount. The y-axis runs from 0 to a bit above
# the largest amount (× 1.2), so nothing goes negative and there is room for the numbers on top.
bars = alt.Chart(table).mark_bar(color="#7B1E3A", cornerRadiusTopLeft=6, cornerRadiusTopRight=6).encode(
    x=alt.X("Stage:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)),   # names horizontal
    y=alt.Y("Amount:Q", title=f"{UNIT} per ha", scale=alt.Scale(domain=[0, max(amounts) * 1.2])),
    tooltip=[alt.Tooltip("Stage:N", title="Stage"), alt.Tooltip("Amount:Q", title=f"{UNIT} per ha", format=".2f")],
)

# Write the number directly above each bar (e.g. "1.50")
labels = alt.Chart(table).mark_text(dy=-10, fontWeight="bold", color="#7B1E3A").encode(
    x=alt.X("Stage:N", sort=None),
    y="Amount:Q",
    text=alt.Text("Amount:Q", format=".2f"),
)

# Layer bars and numbers on top of each other and display them
st.altair_chart((bars + labels).properties(height=320), width="stretch")

st.divider()
st.caption("Source: Agroscope, list of plant protection products for viticulture 2026. "
           "Always follow the product label. The app is a decision aid.")


# Without a stage we cannot calculate: show a hint and stop here
if stage is None:
    right.info("Please select the vine stage on the left first.")
    st.stop()

# Get the base spray volume for the selected stage
base_volume = STAGES[stage]

# Formula 1: product per hectare
product_per_ha = CONCENTRATION / 100 * base_volume

# Formula 2: product for the whole vineyard
product_total = product_per_ha * area

# Formula 3: water for the whole vineyard
# round(..., 1): round to 0.1 litres, otherwise the computer calculates e.g. 200.00000001 l
water_total = round(water_per_ha * area, 1)

# Formula 4: how often does the tank have to be filled? math.ceil rounds up.
tank_fills = math.ceil(water_total / tank)

# Formula 5: water and product for each individual fill.
# Every fill is full, only the last one gets the remainder.
fills = []
remaining_water = water_total
for number in range(1, tank_fills + 1):
    water = min(tank, remaining_water)                  # full tank or the remainder
    product = product_per_ha * water / water_per_ha     # product matching this water
    fills.append((number, water, product))
    remaining_water = remaining_water - water


with right:
    # Singular or plural: "1 tank fill" or "2 tank fills"
    if tank_fills == 1:
        title = "1 tank fill"
    else:
        title = f"{tank_fills} tank fills"

    # Each fill as its own line in the wine-red box
    lines = ""
    for number, water, product in fills:
        lines += f"<b>Fill {number}:</b> {water:.0f} l water + {product:.2f} {UNIT} {PRODUCT}<br>"

    # Wine-red box as on the start page (HTML with f-string)
    st.markdown(f"""
<div style="background-color:#7B1E3A; color:white; padding:24px 32px; border-radius:20px;">
<p style="margin:0; letter-spacing:2px; color:#F3D9DF;">TANK RECIPE · {PRODUCT}</p>
<h2 style="color:white;">{title}</h2>
<p style="font-size:18px; margin:0 0 12px 0;">
{lines}
</p>
<p style="margin:0; color:#F3D9DF;">
Total: {product_total:.2f} {UNIT} {PRODUCT} in {water_total:.0f} l water
</p>
</div>
""", unsafe_allow_html=True)

    st.write("")  # some spacing

    # The formulas in a collapsible section, directly below the tank recipe
    with st.expander("How it is calculated"):
        st.markdown("""
1. Product per ha = concentration ÷ 100 × basic spray volume
2. Product total = product per ha × area
3. Water total = water per ha × area
4. Tank fills = water total ÷ tank size, rounded up
5. Product per fill = product per ha × water in this fill ÷ water per ha
""")

    # Button: remember the values for the journal.
    # st.session_state is a storage that all pages can read.
    if st.button("Add to journal"):
        st.session_state["dosierung_vorschlag"] = {
            "datum": spray_date,
            "parzelle": vineyard,
            "stadium": stage,
            "mittel": PRODUCT,
            "flaeche": area,
            "wasser_pro_ha": water_per_ha,
            "menge": round(product_total, 2),
            "einheit": UNIT,
        }
        st.switch_page("pages/journal.py")   # switch directly to the journal