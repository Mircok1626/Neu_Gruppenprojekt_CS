# The Dashboard page is coded here.
"""Dashboard: the most important things from all pages at a glance.

The dashboard does not calculate anything itself. All values come from gemeinsam.py
(weather, germination readiness, infections, traffic light, model) and from the
journal (database). That is why it shows exactly the same as Calendar, Weather and Journal.

AI note: This code was created with the help of Claude (Anthropic, Claude Opus 5.5)
in November 2026. We checked, tested and adapted it ourselves.
"""

import datetime

import altair as alt
import pandas as pd
import streamlit as st

import gemeinsam as g   # shared data and functions (date, Agrometeo, model, season)

# Colours and weekdays as in the calendar (from gemeinsam.py)
WINE_RED = g.WEINROT
WEEKDAYS = g.WOCHENTAGE


# ---------------------------------------------------------------------------
# Fetch data from the other pages
# ---------------------------------------------------------------------------
today = g.heute()                              # date from the sidebar
today_ts = pd.Timestamp(today)                 # same date, for comparing with tables

daily_weather = g.wetter_seit_neujahr(today)       # as on the Weather page
germination_ready = g.keimbereitschaft(daily_weather)  # as on the Weather page
infections = g.lade_infektionen(today)         # as in the Calendar
sprayings = g.lade_spritzungen(today)          # from the Journal

# Traffic light for the next 14 days (as in the Calendar, Sunday blocked)
days = pd.date_range(today, periods=14)
try:
    weather = g.lade_wetter(today, days[-1].date())
except Exception:
    st.error("The weather from Open-Meteo could not be loaded.")
    st.stop()
# Rain = the same daily values as on the Weather page (see gemeinsam.py)
ratings = g.bewerte_tage(days, weather, True)

# Open infections: already happened, deadline not over yet, not yet sprayed
current = infections[(infections["start"] <= today_ts) & (infections["frist"] >= today_ts)]
open_ones = current[current["status"] == "open"]

# Until when does the last spraying protect? (no spraying: nothing protects)
if len(sprayings) > 0:
    protected_until = sprayings["datum"].iloc[-1] + pd.Timedelta(days=g.SCHUTZ_TAGE)
else:
    protected_until = None

# The next deadline and the green days before it
if len(open_ones) > 0:
    infection = open_ones.sort_values("frist").iloc[0]
    deadline = infection["frist"]
    good_days = [day for day, r in zip(days, ratings) if r[0] == 0 and day <= deadline]
else:
    deadline, good_days = None, []


# ---------------------------------------------------------------------------
# Title
# ---------------------------------------------------------------------------
st.caption(f"Zizers station · Season {today.year}")
if len(open_ones) > 0:
    st.title("Good morning. Action is needed today.")
else:
    st.title("Good morning. Everything is under control.")
if today != datetime.date.today():
    st.caption("Demo mode: the app shows what it would have displayed on the date in the sidebar.")


# ---------------------------------------------------------------------------
# Infection alert (wine-red box as on the other pages)
# ---------------------------------------------------------------------------
if len(open_ones) > 0:
    # Where does the infection come from? Measured (with degree hours) or predicted by the model
    if pd.notna(infection["gradstunden_bn"]):
        origin = f"{infection['gradstunden_bn']:.0f} degree hours with leaf wetness."
    else:
        origin = "Predicted by the model."
    # Next green day before the deadline
    if len(good_days) > 0:
        start_hour = ratings[list(days).index(good_days[0])][1]
        next_day = f"Next suitable day: {WEEKDAYS[good_days[0].weekday()]}, {good_days[0]:%d.%m.} from {start_hour}:00."
    else:
        next_day = "No suitable day before the deadline. Check the calendar."

    st.markdown(f"""
    <div style="background-color: {WINE_RED}; color: white; padding: 24px 32px; border-radius: 20px;">
        <p style="margin: 0; letter-spacing: 2px; color: #F3D9DF;">INFECTION ALERT</p>
        <h2 style="margin: 0; color: white;">Infection on {infection['start']:%d.%m.} – spray by
            {WEEKDAYS[deadline.weekday()]}, {deadline:%d.%m.}</h2>
        <p style="margin: 0;">{origin} {next_day}</p>
    </div>""", unsafe_allow_html=True)

    # Two links to the relevant pages
    link1, link2, _ = st.columns([1, 1, 3])
    link1.page_link("pages/kalender.py", label="View spray windows", icon=":material/calendar_month:")
    link2.page_link("pages/dosierung.py", label="Calculate spray mix", icon=":material/science:")
else:
    st.success("No open infection. Spraying is not necessary at the moment.", icon=":material/check_circle:")


# ---------------------------------------------------------------------------
# Three key figures
# ---------------------------------------------------------------------------
col1, col2, col3 = st.columns(3)

# 1) Germination readiness (Weather page)
with col1.container(border=True):
    if germination_ready is not None and germination_ready <= today_ts:
        st.metric("Ready to germinate since", f"{germination_ready:%d.%m.}")
    else:
        st.metric("Ready to germinate since", "not yet")
    temp_sum = daily_weather.loc[daily_weather["datum"] <= today_ts, "temperatursumme"].max()
    st.caption(f"Temperature sum {temp_sum:.0f} / {g.KEIMBEREIT_AB}")

# 2) Ongoing incubations: infection happened, incubation not finished yet
with col2.container(border=True):
    ongoing = infections[(infections["start"] <= today_ts) & (infections["ende"] > today_ts)]
    st.metric("Ongoing incubations", len(ongoing))
    if len(ongoing) > 0:
        st.caption(f"Oil spots from {ongoing['ende'].min():%d.%m.}")
    else:
        st.caption("None")

# 3) Last spraying (Journal)
with col3.container(border=True):
    if len(sprayings) > 0:
        last = sprayings["datum"].iloc[-1]
        st.metric("Last spraying", f"{last:%d.%m.}")
        if protected_until >= today_ts:
            st.caption(f"Protected until {protected_until:%d.%m.}")
        else:
            st.caption("Not protected")
    else:
        st.metric("Last spraying", "–")
        st.caption("Not protected")


# ---------------------------------------------------------------------------
# Spray windows: exactly the same display as in the Calendar, but only the first 7 days
# ---------------------------------------------------------------------------
with st.container(border=True):
    g.zeige_spritzfenster("Spray windows – next 7 days", days[:7], ratings[:7], good_days, deadline,
                          open_ones, protected_until, sprayings)


# ---------------------------------------------------------------------------
# Bottom: two columns, infection table and risk according to the model
# ---------------------------------------------------------------------------
left, right = st.columns([3, 2])

# Left: infections of the last 3 weeks (and the predicted ones)
with left.container(border=True):
    st.subheader("Infections of the last 3 weeks")
    three_weeks = infections[infections["start"] >= today_ts - pd.Timedelta(days=21)]
    if three_weeks.empty:
        st.write("No infections in the last 3 weeks.")
    else:
        table = pd.DataFrame({
            "Date": three_weeks["start"].dt.strftime("%d.%m.%Y"),
            "Incubation end": three_weeks["ende"].dt.strftime("%d.%m."),
            "Spray by": three_weeks["frist"].dt.strftime("%d.%m."),
            "Status": three_weeks["status"],
            "Source": three_weeks["quelle"],
        })
        st.dataframe(table, hide_index=True, width="stretch")

# Right: how sure is the model? (share of trees that say "infection")
with right.container(border=True):
    st.subheader("Infection risk (model)")
    st.caption("Random Forest based on the weather forecast")
    upcoming = daily_weather[daily_weather["datum"] >= today_ts].head(7).copy()
    if upcoming.empty:
        st.write("No weather data for the next days.")
    else:
        model, _, _ = g.trainiere_modell()
        upcoming["Risk"] = model.predict_proba(upcoming[g.MERKMALE])[:, 1] * 100
        upcoming["Day"] = [WEEKDAYS[d.weekday()] for d in upcoming["datum"]]
        upcoming["is_peak"] = upcoming["Risk"] == upcoming["Risk"].max()

        # Bars: the day with the highest risk is dark, the others are light
        bars = alt.Chart(upcoming).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
            x=alt.X("Day:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("Risk:Q", title="Risk (%)", scale=alt.Scale(domain=[0, 110]), axis=alt.Axis(values=[0, 25, 50, 75, 100])),
            color=alt.condition(alt.datum.is_peak, alt.value(WINE_RED), alt.value("#D9A5B3")),
        )
        # Write the number above each bar
        labels = alt.Chart(upcoming).mark_text(dy=-8, fontWeight="bold", color=WINE_RED).encode(
            x=alt.X("Day:N", sort=None), y="Risk:Q", text=alt.Text("Risk:Q", format=".0f"),
        )
        st.altair_chart((bars + labels).properties(height=220), width="stretch")

        peak = upcoming[upcoming["is_peak"]].iloc[0]
        st.caption(f"Highest risk on {peak['Day']}, {peak['datum']:%d.%m.} ({peak['Risk']:.0f} %). "
                   f"The model warns from {g.WARNSCHWELLE * 100:.0f} %.")


# Footer
st.divider()
st.caption("Data: Agrometeo station Zizers · Open-Meteo. "
           "The app is a decision aid and not official crop protection advice.")
