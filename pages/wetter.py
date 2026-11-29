"""Weather page: why does the app warn?

Shows temperature, rain, degree hours with leaf wetness and whether the spores are ready to germinate.
Since 1 January the values come measured from Agrometeo (with real leaf wetness), but only
up to the last day for which there is Agrometeo data. If days are missing up to "today" (date on the left
in the sidebar), they come from Open-Meteo (estimated). After today the forecast from
Open-Meteo follows. For all Open-Meteo days the model (gemeinsam.py) predicts the infections.

AI note: This code was created with the help of Claude (Anthropic, Claude Opus 5.5)
in November 2026. We checked, tested and adapted it ourselves.
"""

import altair as alt
import pandas as pd
import streamlit as st

import gemeinsam as g   # shared data and functions (date, Agrometeo, model, season)

WINE_RED = "#7B1E3A"
BLUE = "#5B8DBE"
GREY_DOT = "#8A8A8A"
FORECAST_AREA = "#F1E8E0"
ESTIMATED_AREA = "#E8EDF3"   # days without Agrometeo data before today (estimated by Open-Meteo)


def show_title(year):
    """Shows title and subtitle, the same as on the other pages."""
    st.title("Weather – why does the app warn?")
    st.caption(f"Zizers station · Season {year}: temperature, precipitation, leaf wetness and infections at a glance.")


def legend(entries):
    """Shows a legend as a row with small symbols (entries: list of (symbol HTML, text))."""
    parts = [f"<span style='margin-left:16px; white-space:nowrap;'>{symbol} {text}</span>"
             for symbol, text in entries]
    st.markdown("<div style='text-align:right; font-size:13px; margin-bottom:4px;'>"
                + "".join(parts) + "</div>", unsafe_allow_html=True)


def symbol_line(colour):
    return f"<span style='display:inline-block; width:18px; height:3px; background:{colour}; vertical-align:middle;'></span>"


def symbol_box(colour, border="none"):
    return (f"<span style='display:inline-block; width:12px; height:12px; background:{colour}; "
            f"border:{border}; border-radius:2px; vertical-align:middle;'></span>")


def symbol_dot(colour):
    return (f"<span style='display:inline-block; width:11px; height:11px; background:{colour}; "
            f"border-radius:50%; vertical-align:middle;'></span>")


def forecast_area(df, today):
    """Light brown area over the forecast (everything after today)."""
    span = pd.DataFrame({"start": [today], "end": [df["datum"].max() + pd.Timedelta(days=1)]})
    return alt.Chart(span).mark_rect(color=FORECAST_AREA).encode(x="start:T", x2="end:T")


def estimated_area(df, last_measured_day, today):
    """Light blue area over the days without Agrometeo data (after the last measured day until today)."""
    start = max(last_measured_day + pd.Timedelta(days=1), df["datum"].min())
    span = pd.DataFrame({"start": [start], "end": [today]})
    return alt.Chart(span).mark_rect(color=ESTIMATED_AREA).encode(x="start:T", x2="end:T")


def today_line(today):
    """Dashed vertical line at today."""
    return alt.Chart(pd.DataFrame({"today": [today]})).mark_rule(
        color="#333333", strokeDash=[4, 4]).encode(x="today:T")


def zoom_horizontal():
    """Allows zooming in (mouse wheel) and panning (dragging), but only along the time axis.

    encodings=["x"]: only the date axis moves. The axes for temperature, rain
    and degree hours stay fixed, so nothing can slip into the negative.
    A double-click in the chart resets the zoom.
    """
    return alt.selection_interval(bind="scales", encodings=["x"])


def show_combo_chart(df, today, last_measured_day):
    """Chart 1: temperature (line), rain (bars) and infections (dots)."""
    # Are there days before today without Agrometeo data? (NaT means: no Agrometeo data at all)
    no_measurement = pd.isna(last_measured_day)
    gap = no_measurement or last_measured_day < today
    if no_measurement:
        last_measured_day = df["datum"].min() - pd.Timedelta(days=1)

    with st.container(border=True):
        st.subheader("Temperature, rain and infections")
        entries = [
            (symbol_line(WINE_RED), "Daily mean °C"),
            (symbol_box(BLUE), "Rain mm"),
            (symbol_dot(WINE_RED), "Infection"),
            (symbol_dot(GREY_DOT), "Infection weather, but spores not yet ready to germinate"),
        ]
        if gap:
            entries.append((symbol_box(ESTIMATED_AREA, "1px solid #C8D2DE"), "Estimated (no Agrometeo data)"))
        entries.append((symbol_box(FORECAST_AREA, "1px solid #D8C8B8"), "Forecast"))
        legend(entries)

        x_axis = alt.X("datum:T", title=None, axis=alt.Axis(format="%d.%m."))
        base = alt.Chart(df).encode(x=x_axis)
        info = [alt.Tooltip("datum:T", title="Date", format="%d.%m.%Y"),
                alt.Tooltip("temp_mittel:Q", title="Daily mean °C", format=".1f"),
                alt.Tooltip("niederschlag_mm:Q", title="Rain mm", format=".1f"),
                alt.Tooltip("quelle:N", title="Source")]

        rain = base.mark_bar(color=BLUE, opacity=0.8).encode(
            y=alt.Y("niederschlag_mm:Q", title="Rain (mm)", axis=alt.Axis(orient="right")), tooltip=info)
        temperature = base.mark_line(color=WINE_RED, strokeWidth=2.5).encode(
            y=alt.Y("temp_mittel:Q", title="Temperature (°C)", axis=alt.Axis(orient="left")), tooltip=info
        ).add_params(zoom_horizontal())   # zoom applies to all parts, because they share the same date axis

        # Dots at the top of the chart: infection (wine red) or infection weather before germination readiness (grey)
        dot_data = df[df["infektion"] | df["before_ready"]].copy()
        dot_data["kind"] = dot_data["infektion"].map({True: "Infection", False: "not yet ready to germinate"})
        dots = alt.Chart(dot_data).mark_circle(size=120, opacity=1).encode(
            x=x_axis, y=alt.value(12),
            color=alt.Color("kind:N", scale=alt.Scale(domain=["Infection", "not yet ready to germinate"],
                                                      range=[WINE_RED, GREY_DOT]), legend=None),
            tooltip=[alt.Tooltip("datum:T", title="Date", format="%d.%m.%Y"),
                     alt.Tooltip("kind:N", title="Type"), alt.Tooltip("quelle:N", title="Source")])

        areas = [forecast_area(df, today)]
        if gap:
            areas.append(estimated_area(df, last_measured_day, today))
        chart = alt.layer(*areas, rain, temperature, today_line(today), dots
                          ).resolve_scale(y="independent").properties(height=280)
        st.altair_chart(chart, width="stretch")

        # Caption: until when are there really measurements from Agrometeo?
        if no_measurement:
            source_text = ("No Agrometeo measurements in this period: all values come from Open-Meteo "
                           "(estimated up to today, then forecast). ")
        elif gap:
            source_text = (f"Measured by Agrometeo up to {last_measured_day:%d.%m.%Y} (last day with Agrometeo data). "
                           f"From {last_measured_day + pd.Timedelta(days=1):%d.%m.} to today the values come from "
                           "Open-Meteo (estimated), after today it is the forecast from Open-Meteo. ")
        else:
            source_text = "Measured by Agrometeo up to today, then forecast from Open-Meteo. "
        st.caption(source_text
                   + "Infections on days without Agrometeo data are predicted by the model (as in the calendar). "
                   "Zoom: mouse wheel in the chart, pan: drag, reset: double-click.")


def show_degree_hours_chart(df, today):
    """Chart 2: degree hours with leaf wetness, from which the infections arise."""
    measured = df[df["quelle"] == "measured"].copy()
    with st.container(border=True):
        st.subheader("Infections: When was the leaf wet and warm for long enough?")
        st.caption(f"Degree hours = temperature of all hours with a wet leaf added up. "
                   f"From {g.GRADSTUNDEN_INFEKTION} degree hours there is an infection, "
                   f"but only once the spores are ready to germinate. Measured by Agrometeo.")
        if measured.empty:
            st.info("There are no measured values from Agrometeo for this period.")
            return
        legend([(symbol_box(WINE_RED), "Infection"),
                (symbol_box("#C9A3B0"), "no infection"),
                (symbol_line(WINE_RED), f"Threshold {g.GRADSTUNDEN_INFEKTION} degree hours")])

        measured["outcome"] = measured["infektion"].map({True: "Infection", False: "no infection"})
        bars = alt.Chart(measured).mark_bar().encode(
            x=alt.X("datum:T", title=None, axis=alt.Axis(format="%d.%m."),
                    scale=alt.Scale(domain=[df["datum"].min(), df["datum"].max()])),
            y=alt.Y("gradstunden_bn:Q", title="Degree hours with leaf wetness"),
            color=alt.Color("outcome:N", scale=alt.Scale(domain=["Infection", "no infection"],
                                                         range=[WINE_RED, "#C9A3B0"]), legend=None),
            tooltip=[alt.Tooltip("datum:T", title="Date", format="%d.%m.%Y"),
                     alt.Tooltip("blattnaesse_std:Q", title="Leaf wet (hours)", format=".1f"),
                     alt.Tooltip("gradstunden_bn:Q", title="Degree hours", format=".0f"),
                     alt.Tooltip("blattzahl:Q", title="Leaves per shoot", format=".0f"),
                     alt.Tooltip("outcome:N", title="Result")])
        threshold = alt.Chart(pd.DataFrame({"y": [g.GRADSTUNDEN_INFEKTION]})).mark_rule(
            color=WINE_RED, strokeDash=[4, 4]).encode(y="y:Q")
        chart = alt.layer(bars.add_params(zoom_horizontal()), threshold, today_line(today)).properties(height=250)
        st.altair_chart(chart, width="stretch")
        st.caption("Not every day above the threshold is an infection: Agrometeo also checks whether the vine "
                   "already has enough leaves that the fungus can attack (e.g. at the end of April often only 2 small leaves).")


def show_germination_readiness(df, today, germination_ready):
    """Info banner: has the temperature sum of 140 been reached (spores ready to germinate, spray season begins)?"""
    # Temperature sum on today's date (since 1 January, only the part above 8 °C)
    until_today = df[df["datum"] <= today]
    total = until_today["temperatursumme"].iloc[-1] if len(until_today) > 0 else 0

    if germination_ready is not None and germination_ready <= today:
        st.success(f"The temperature sum of {g.KEIMBEREIT_AB} was reached on {germination_ready:%d.%m.%Y}: "
                   "The spores are ready to germinate, the spray season has begun.",
                   icon=":material/check_circle:")
    else:
        st.info(f"The spores are not yet ready to germinate: temperature sum {total:.0f} of {g.KEIMBEREIT_AB}. "
                "The spray season only begins after that.", icon=":material/info:")


def main_page():
    """Builds the complete Weather page."""
    today = pd.Timestamp(g.heute())   # date from the sidebar
    show_title(today.year)

    period = st.radio(
        "Period",
        ["Since 1 Jan", "3 weeks + forecast"],
        index=1,
        horizontal=True,
        label_visibility="collapsed"
    )

    try:
        with st.spinner("Loading weather data..."):
            df_all = g.wetter_seit_neujahr(today.date())
    except Exception as e:
        st.error(f"Error loading the weather data: {e}")
        return

    germination_ready = g.keimbereitschaft(df_all)
    # Grey dot: degree hours for an infection reached, but the spores are not yet ready to germinate
    df_all["before_ready"] = ((df_all["gradstunden_bn"].fillna(0) >= g.GRADSTUNDEN_INFEKTION)
                              & ~df_all["keimbereit"])

    if period == "3 weeks + forecast":
        df_shown = df_all[df_all["datum"] >= today - pd.Timedelta(days=21)]
    else:
        df_shown = df_all

    # Last day with measurements from Agrometeo (NaT if there are none)
    last_measured_day = df_all.loc[df_all["quelle"] == "measured", "datum"].max()

    show_combo_chart(df_shown, today, last_measured_day)
    show_degree_hours_chart(df_shown, today)
    show_germination_readiness(df_all, today, germination_ready)

    with st.expander("Show raw data & calculations"):
        columns = ["datum", "quelle", "temp_mittel", "niederschlag_mm", "blattnaesse_std",
                   "gradstunden_bn", "temperatursumme", "keimbereit", "infektion"]
        st.dataframe(df_shown[[c for c in columns if c in df_shown]], width="stretch", hide_index=True)
        st.caption("Source: Agrometeo (measured) and Open-Meteo (estimated and forecast) · Zizers station")


main_page()