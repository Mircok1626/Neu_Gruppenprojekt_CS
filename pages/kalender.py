# The Calendar page is coded here.
"""Calendar - when can I spray?

The page detects infections with its own machine learning model:
the model learned from the Agrometeo data 2019 to 2025 which weather
leads to an infection. For past days the page uses the infections
measured by Agrometeo (with the real incubation period).
For the forecast days the model looks at the weather from Open-Meteo
and says on which days there is an infection. Together with the hourly
weather, the page shows a traffic light for 14 days that tells you when you can spray.

The date ("Today is"), the Agrometeo data, the germination readiness and the
model come from gemeinsam.py, so that the Calendar and the Weather page calculate the same way.

AI note: this code was generated with Claude (Anthropic, Claude Opus 5.5) on
17.11.2026 and then checked and adapted by us.
"""

import altair as alt
import pandas as pd
import streamlit as st

import gemeinsam as g   # shared data and functions (date, Agrometeo, model, season)

# Colours and weekdays are in gemeinsam.py, so that Calendar and Dashboard look the same
WINE_RED = g.WEINROT
GOLD = g.GOLD
WEEKDAYS = g.WOCHENTAGE

# We only spray with Folpet 80 WG (as on the Dosage page).
# Folpet is not heat-sensitive, so only rain and wind count in the traffic light.

# Start values of the traffic light and protection duration are in gemeinsam.py (g.STANDARD, g.SCHUTZ_TAGE)


# ---------------------------------------------------------------------------
# Traffic light (sprayings, infections, weather and rating come from gemeinsam.py)
# ---------------------------------------------------------------------------
def reset_defaults():
    """Resets the thresholds of the traffic light to the start values."""
    for name, (yellow, red, unit) in g.STANDARD.items():
        st.session_state[name + "_gelb"] = yellow   # keys are also read by gemeinsam.py
        st.session_state[name + "_rot"] = red


# Set the start values when the page is opened for the first time
if "Rain_gelb" not in st.session_state:
    reset_defaults()

st.title("Calendar: When can I spray?")

# The date is chosen in the sidebar on the left and applies to all pages
today = g.heute()
block_sundays = st.checkbox("Block Sundays", value=True)

# Placeholders, so that the traffic light and incubations appear above the thresholds
traffic_light_area = st.container()
incubation_area = st.container()

with st.expander("Traffic light thresholds"):
    for name, (yellow, red, unit) in g.STANDARD.items():
        g1, g2 = st.columns(2)
        g1.number_input(f"{name} yellow from ({unit})", key=name + "_gelb", step=0.5)
        g2.number_input(f"{name} red from ({unit})", key=name + "_rot", step=0.5)
    st.button("Default values", on_click=reset_defaults)

# Train the model (only happens the first time, afterwards it is stored)
model, duration_per_month, result = g.trainiere_modell()

# Load data
days = pd.date_range(today, periods=14)
try:
    weather = g.lade_wetter(today, days[-1].date())
except Exception:
    st.error("The weather from Open-Meteo could not be loaded.")
    st.stop()

# Daily values from 1 January to 14 days after today (from gemeinsam.py):
# measured by Agrometeo until today, afterwards forecast from Open-Meteo with the model
daily_weather = g.wetter_seit_neujahr(today)
# The spray season begins with germination readiness (temperature sum 140, see Weather page)
germination_ready = g.keimbereitschaft(daily_weather)

# Sprayings from the journal and all infections with deadline and status (from gemeinsam.py)
sprayings = g.lade_spritzungen(today)
infections = g.lade_infektionen(today)
# Only the infections of the last 14 days and the next 14 days
infections = infections[infections["start"] >= pd.Timestamp(today) - pd.Timedelta(days=14)]

# Ongoing incubations: bars that reach into the 14 days
ongoing = infections[(infections["start"] <= days[-1]) & (infections["ende"] > days[0])].copy()
# Infections that already happened and whose deadline is not over yet
current = ongoing[(ongoing["start"] <= days[0]) & (ongoing["frist"] >= days[0])]
# Of these, only those not yet sprayed against are open
open_ones = current[current["status"] == "open"]
covered = current[current["status"] == "sprayed"]

# Until when does the last spraying protect? (no spraying: then nothing protects)
if len(sprayings) > 0:
    protected_until = sprayings["datum"].iloc[-1] + pd.Timedelta(days=g.SCHUTZ_TAGE)
else:
    protected_until = None

# Rate every day
# Rain = the same daily values as on the Weather page (see gemeinsam.py)
ratings = g.bewerte_tage(days, weather, block_sundays)

with traffic_light_area:
    # Show the last spraying from the journal
    if len(sprayings) > 0:
        last = sprayings.iloc[-1]
        if protected_until >= pd.Timestamp(today):
            st.success(f"Last spraying according to journal: {last['datum']:%d.%m.} with {last['mittel']} "
                       f"→ protected until {protected_until:%d.%m.}")
        else:
            st.warning(f"Last spraying according to journal: {last['datum']:%d.%m.} with {last['mittel']} "
                       f"→ protection ended on {protected_until:%d.%m.}")
    else:
        st.caption("No spraying recorded in the journal yet.")

    # Deadline box (wine red): the next deadline determines the planning
    if len(open_ones) > 0:
        infection = open_ones.sort_values("frist").iloc[0]
        deadline = infection["frist"]
        good_days = [day for day, r in zip(days, ratings) if r[0] == 0 and day <= deadline]
        if len(good_days) > 0:
            start_hour = ratings[list(days).index(good_days[0])][1]
            recommendation = f"Recommended: {WEEKDAYS[good_days[0].weekday()]}, {good_days[0]:%d.%m.} from {start_hour}:00"
        else:
            recommendation = "No green day before the deadline. Check the yellow days."
        # The weather on the day of the infection (from Open-Meteo), so you can see why a warning is given
        weather_text = f"{infection['niederschlag_mm']:.1f} mm rain, {infection['temp_mittel']:.0f} °C"
        # Are there more open infections? Then point them out.
        if len(open_ones) > 1:
            more = f"<br>Plus {len(open_ones) - 1} more infection(s), see «Ongoing incubations»."
        else:
            more = ""
        st.markdown(f"""
        <div style="background-color: {WINE_RED}; color: white; padding: 20px; border-radius: 15px;">
            <p style="margin: 0; color: #F3D9DF;">Infection on {infection['start']:%d.%m.} · Weather on that day: {weather_text}</p>
            <h3 style="margin: 0; color: white;">Spray by {WEEKDAYS[deadline.weekday()]}, {deadline:%d.%m.}</h3>
            <p style="margin: 0;">{recommendation}{more}</p>
        </div>""", unsafe_allow_html=True)
        st.caption("Deadline = last safe spray day before the disease breaks out.")
    else:
        deadline, good_days = None, []
        if g.in_saison(pd.Series([pd.Timestamp(today)]), germination_ready).iloc[0]:
            if len(covered) > 0:
                st.info(f"No open infection. {len(covered)} infection(s) are covered by "
                        "your sprayings. Spraying is not necessary at the moment.")
            else:
                st.info("No open infection. Spraying is not necessary at the moment.")
        else:
            if germination_ready is None or pd.Timestamp(today) < germination_ready:
                st.info("The spray season has not started yet: the spores are not yet "
                        "ready to germinate (temperature sum below 140, see Weather page).")
            else:
                st.info("The spray season is over (from the end of August). "
                        "No spraying against downy mildew now.")

    # Spray windows: 14 days (same display as on the Dashboard, from gemeinsam.py)
    g.zeige_spritzfenster("Spray windows: 14 days", days, ratings, good_days, deadline,
                          open_ones, protected_until, sprayings)

with incubation_area:
    st.subheader("Ongoing incubations")
    if len(ongoing) == 0:
        st.write("No ongoing incubations in these 14 days.")
    else:
        # Name of the bar, e.g. "06.08. · open" or "20.07. · sprayed (forecast)"
        # Open, but the deadline is already over: say so clearly (spraying came too late)
        status_text = ongoing["status"].where(~((ongoing["status"] == "open") & (ongoing["frist"] < days[0])),
                                              "deadline missed")
        ongoing["label"] = (ongoing["start"].dt.strftime("%d.%m.") + " · " + status_text
                            + ongoing["quelle"].map({"measured": "", "estimated": " (estimated)", "forecast": " (forecast)"}))
        # Colour: measured open = wine red, measured sprayed = green,
        # estimated (forecast) = the same colours, but lighter
        ongoing["kind"] = ongoing["status"]
        forecast_row = ongoing["quelle"] != "measured"   # estimated by the model
        ongoing.loc[forecast_row & (ongoing["status"] == "open"), "kind"] = "open (forecast)"
        ongoing.loc[forecast_row & (ongoing["status"] == "sprayed"), "kind"] = "sprayed (forecast)"
        ongoing["deadline_text"] = "spray by " + ongoing["frist"].dt.strftime("%d.%m.")

        x_axis = alt.X("start:T", title=None, scale=alt.Scale(domain=[min(days[0], ongoing["start"].min()), days[-1] + pd.Timedelta(days=1)]),
                       axis=alt.Axis(format="%d.%m.", tickCount=14, grid=True))
        # labelLimit=0: show the whole name, do not cut it off with "..."
        y_axis = alt.Y("label:N", title=None, sort=alt.SortField("start"),
                       axis=alt.Axis(labelLimit=0, labelFontSize=13))  # sorted by date
        colours = alt.Scale(domain=["open", "sprayed", "open (forecast)", "sprayed (forecast)"],
                            range=[WINE_RED, "#6AA84F", "#D9A5B3", "#C5E0B4"])
        # What appears when hovering with the mouse (without "kind", with nice titles)
        bar_info = [alt.Tooltip("start:T", title="Start", format="%d.%m."),
                    alt.Tooltip("label:N", title="Name"),
                    alt.Tooltip("ende:T", title="End", format="%d.%m.")]
        deadline_info = [alt.Tooltip("label:N", title="Name"),
                         alt.Tooltip("frist:T", title="Spray by", format="%d.%m.")]

        # Bars from the day of infection to the end of incubation
        bars = alt.Chart(ongoing).mark_bar(height=18, cornerRadius=4, clip=True).encode(
            x=x_axis, x2="ende:T", y=y_axis,
            color=alt.Color("kind:N", scale=colours, title=None, legend=alt.Legend(orient="bottom")),
            tooltip=bar_info)
        # Gold tick at the deadline, label right next to it
        ticks = alt.Chart(ongoing).mark_tick(color=GOLD, thickness=3, size=24, clip=True).encode(
            x="frist:T", y=y_axis, tooltip=deadline_info)
        # White text on the dark red bar, otherwise dark text (easier to read)
        labels = alt.Chart(ongoing).mark_text(align="left", dx=6, fontWeight="bold", clip=True).encode(
            x="frist:T", y=y_axis, text="deadline_text:N",
            color=alt.value("black"),   # black on all bars, easy to read
            tooltip=deadline_info)

        # Dashed line at today, so you can see which deadlines are already over
        today_rule = alt.Chart(pd.DataFrame({"t": [days[0]]})).mark_rule(color="#333333", strokeDash=[4, 4]).encode(x="t:T")
        chart = (bars + ticks + labels + today_rule).properties(height=48 * len(ongoing) + 30)
        st.altair_chart(chart, width="stretch")
        st.caption("Bar: from the day of infection to the end of incubation. "
                   "Gold line: spraying must be done by then.")

# Explanation of the model (collapsible)
with st.expander("How does the calendar detect infections? (Machine Learning)"):
    st.markdown(
        "A **Random Forest** (300 decision trees) learned from the Agrometeo data "
        "**2019 to 2025** (7 years) which weather leads to an infection: "
        "temperature (min, mean, max), rain on the day and the day before, and the time of year. "
        "For past days with Agrometeo data, the calendar uses the measured infections from Agrometeo. "
        "For all other days (past days without Agrometeo data and the forecast), the model looks at "
        "the weather from Open-Meteo and says whether there will be an infection: yes or no. Warnings are only given during the spray season: "
        "from germination readiness (temperature sum 140) until the end of August."
    )
    st.markdown(f"**Test with the {g.TESTJAHR} season** (days the model never saw during training):")
    k1, k2, k3 = st.columns(3)
    k1.metric("Infections detected", f"{result['erkannt']} of {result['total']}")
    k2.metric("Missed", result["verpasst"])
    k3.metric("False alarms", result["fehlalarme"])
    st.caption("A missed infection is more dangerous than a false alarm. "
               "The model learns from the station's measurements, but in the calendar it gets "
               "the weather from Open-Meteo. These values differ slightly.")

# Footer
st.divider()
st.caption("Data sources: weather from Open-Meteo, training data for the model from Agrometeo (Zizers station). "
           "The app is a decision aid and not official crop protection advice.")