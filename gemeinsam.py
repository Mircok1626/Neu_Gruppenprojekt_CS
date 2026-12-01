"""Shared data and functions that several pages need (Calendar, Weather, Dashboard, Dosage, Journal).

Everything is written here only once, so that all pages calculate the same way:
- the date from the sidebar ("Today is")
- the Agrometeo data (measured) and the weather from Open-Meteo (forecast)
- temperature sum and germination readiness (= start of the spray season)
- the machine learning model that detects infections from the weather

AI note: This code was created with the help of Claude (Anthropic, Claude Opus 5.5)
in November 2026. We checked, tested and adapted it ourselves.
"""

import datetime as dt
import sqlite3

import pandas as pd
import requests
import streamlit as st
from sklearn.ensemble import RandomForestClassifier

# Zizers station
ZIZERS_LAT = 46.94
ZIZERS_LON = 9.56

# From this temperature sum (since 1 January, only the part above 8 °C) the spores are ready to germinate
KEIMBEREIT_AB = 140

# End of the spray season: softening of the grapes. PLACEHOLDER, confirm with the winegrower.
SAISON_ENDE = (8, 31)    # 31 August

# From this many degree hours with leaf wetness there is an infection (domain logic, Agrometeo)
GRADSTUNDEN_INFEKTION = 70

# Machine learning: weather features, training and test years, warning threshold
MERKMALE = ["temp_min", "temp_mittel", "temp_max", "niederschlag_mm", "regen_vortag", "tag_im_jahr"]
LERNJAHRE = [2019, 2020, 2021, 2022, 2023, 2024, 2025]
TESTJAHR = 2026
# The model consists of 300 trees that vote. If at least 25 % of them say
# "infection", the day counts as an infection. Chosen with 2025 (model trained on 2019 to 2024).
WARNSCHWELLE = 0.25


# ---------------------------------------------------------------------------
# Date from the sidebar
# ---------------------------------------------------------------------------
def heute():
    """The date selected in the sidebar on the left (default: today)."""
    return st.session_state.get("heute", dt.date.today())


# ---------------------------------------------------------------------------
# Agrometeo (measured)
# ---------------------------------------------------------------------------
def ergaenze_merkmale(df):
    """Adds two features that the model needs.

    regen_vortag: rain on the day before (wet soil and wet leaves have an after-effect)
    tag_im_jahr:  1 to 365, so that the model knows the time of year
    """
    df["niederschlag_mm"] = df["niederschlag_mm"].fillna(0)   # empty field means: no rain
    df["regen_vortag"] = df["niederschlag_mm"].shift(1).fillna(0)
    df["tag_im_jahr"] = df["datum"].dt.dayofyear
    return df


@st.cache_data
def lade_agrometeo(jahr):
    """Reads the Agrometeo table of one year (only measured days, no forecast)."""
    df = pd.read_csv(f"daten/zizers_{jahr}.csv")
    df = df[df["aus_wettervorhersage"] == 0].copy()
    df["datum"] = pd.to_datetime(df["datum"])
    df = ergaenze_merkmale(df)
    df = df.dropna(subset=["temp_min", "temp_mittel", "temp_max"])
    # The correct answer the model should learn: 1 = infection, 0 = none
    df["infektion"] = (df["infektion_staerke"] > 0).astype(int)
    # Length of the incubation in days. errors="coerce": invalid entries (e.g. "79%") become empty
    ende = pd.to_datetime(df["inkubation_aktuell"] + str(jahr), format="%d.%m.%Y", errors="coerce")
    df["dauer"] = (ende - df["datum"]).dt.days
    return df


# ---------------------------------------------------------------------------
# Open-Meteo (forecast)
# ---------------------------------------------------------------------------
ARCHIV_URL = "https://historical-forecast-api.open-meteo.com/v1/forecast"   # past (since about 2022)
PROGNOSE_URL = "https://api.open-meteo.com/v1/forecast"                    # forecast (only ~90 days back)


def hole_open_meteo(art, variablen, von, bis):
    """Gets "daily" or "hourly" values from Open-Meteo, from von to bis (both dates).

    The forecast address only knows about the last 90 days. That is why the part
    before today is always fetched from the archive and the rest from the forecast,
    and then both parts are put together.
    """
    von, bis = pd.Timestamp(von).date(), pd.Timestamp(bis).date()
    heute_echt = dt.date.today()
    stuecke = []
    if von < heute_echt:                                   # past part -> archive
        stuecke.append((ARCHIV_URL, von, min(bis, heute_echt - dt.timedelta(days=1))))
    if bis >= heute_echt:                                  # today and future -> forecast
        stuecke.append((PROGNOSE_URL, max(von, heute_echt), bis))

    teile = []
    for url, start, ende in stuecke:
        parameter = {"latitude": ZIZERS_LAT, "longitude": ZIZERS_LON, "timezone": "Europe/Zurich",
                     art: variablen, "start_date": str(start), "end_date": str(ende)}
        antwort = requests.get(url, params=parameter, timeout=10).json()
        if art not in antwort:   # Open-Meteo sends an error message instead of data
            raise ValueError(f"Open-Meteo: {antwort.get('reason', antwort)}")
        teile.append(pd.DataFrame(antwort[art]))
    return pd.concat(teile, ignore_index=True)


@st.cache_data(ttl=3600)
def lade_tageswetter(von, bis):
    """Loads the daily weather from Open-Meteo, with the same columns as Agrometeo."""
    daten = hole_open_meteo("daily", "temperature_2m_min,temperature_2m_mean,temperature_2m_max,precipitation_sum",
                            von, bis)
    df = pd.DataFrame({
        "datum": pd.to_datetime(daten["time"]),
        "temp_min": daten["temperature_2m_min"],
        "temp_mittel": daten["temperature_2m_mean"],
        "temp_max": daten["temperature_2m_max"],
        "niederschlag_mm": daten["precipitation_sum"],
    })
    return ergaenze_merkmale(df)


# ---------------------------------------------------------------------------
# Machine learning
# ---------------------------------------------------------------------------
@st.cache_resource   # train the model only once, not on every click
def trainiere_modell():
    """Trains the model with the training years and tests it with the test year.

    Returns: the model, the incubation length per month and the test results.
    """
    # All training years below each other in one big table
    lernen = pd.concat([lade_agrometeo(jahr) for jahr in LERNJAHRE])

    # Random Forest: 300 decision trees that vote together.
    # class_weight="balanced": infection days are rarer, so they count more.
    modell = RandomForestClassifier(n_estimators=300, min_samples_leaf=3,
                                    class_weight="balanced", random_state=0)
    modell.fit(lernen[MERKMALE], lernen["infektion"])

    # How long does the incubation last on average? Per month, from the training data.
    infektionen = lernen[(lernen["infektion"] == 1) & lernen["dauer"].notna()]
    dauer_pro_monat = infektionen.groupby(infektionen["datum"].dt.month)["dauer"].mean().round().to_dict()

    # Test with the test year (only days in the spray season): the model has never seen them
    test = lade_agrometeo(TESTJAHR)
    test = test[in_saison(test["datum"], keimbereitschaft(test))]
    vorhersage = (modell.predict_proba(test[MERKMALE])[:, 1] >= WARNSCHWELLE).astype(int)
    echt = test["infektion"]
    ergebnis = {
        "erkannt": int(((vorhersage == 1) & (echt == 1)).sum()),
        "total": int(echt.sum()),
        "verpasst": int(((vorhersage == 0) & (echt == 1)).sum()),
        "fehlalarme": int(((vorhersage == 1) & (echt == 0)).sum()),
    }
    return modell, dauer_pro_monat, ergebnis


def modell_risiko(df):
    """Share of the 300 trees that say "infection" (0 to 1), for every day."""
    if df.empty:
        return pd.Series([], dtype=float)
    modell, _, _ = trainiere_modell()
    return pd.Series(modell.predict_proba(df[MERKMALE])[:, 1], index=df.index)


def modell_sagt_infektion(df):
    """Returns True (infection) or False for every day, according to the model."""
    if df.empty:
        return pd.Series([], dtype=bool)
    return modell_risiko(df) >= WARNSCHWELLE


# ---------------------------------------------------------------------------
# Weather from 1 January until today + 14 days (for the Weather page and Calendar)
# ---------------------------------------------------------------------------
@st.cache_data(ttl=3600)
def wetter_seit_neujahr(stichtag):
    """Daily values from 1 January until 14 days after the reference date.

    Until the reference date: Agrometeo (measured, with leaf wetness, degree hours and infections).
    After that: forecast from Open-Meteo. There the model predicts the infections.
    If Agrometeo is missing days before the reference date, these also come from Open-Meteo.
    Column "quelle": "measured" (Agrometeo), "estimated" (Open-Meteo, before the reference date)
    or "forecast" (Open-Meteo, after the reference date).
    """
    stichtag = pd.Timestamp(stichtag)
    bis = stichtag + pd.Timedelta(days=14)

    # 1) Measured days from Agrometeo until the reference date
    try:
        gemessen = lade_agrometeo(stichtag.year)
        gemessen = gemessen[gemessen["datum"] <= stichtag].copy()
    except FileNotFoundError:
        gemessen = pd.DataFrame(columns=["datum"])
    gemessen["quelle"] = "measured"
    gemessen["infektion"] = gemessen.get("infektion", pd.Series(dtype=int)).astype(bool)

    # 2) Everything after that (or whatever Agrometeo is missing) from Open-Meteo
    if len(gemessen) > 0:
        ab = gemessen["datum"].max() + pd.Timedelta(days=1)
    else:
        ab = pd.Timestamp(year=stichtag.year, month=1, day=1)
    try:
        prognose = lade_tageswetter(ab.date(), bis.date())
    except Exception:
        prognose = pd.DataFrame(columns=["datum"])
    # The first Open-Meteo day: "rain on the day before" is the last measured Agrometeo day
    if len(prognose) > 0 and len(gemessen) > 0:
        prognose.loc[prognose.index[0], "regen_vortag"] = gemessen["niederschlag_mm"].iloc[-1]
    # After the reference date: forecast. Before it (if Agrometeo is missing): estimated by the model
    prognose["quelle"] = ["forecast" if d > stichtag else "estimated" for d in prognose["datum"]]
    prognose["infektion"] = modell_sagt_infektion(prognose) if len(prognose) > 0 else pd.Series(dtype=bool)

    df = pd.concat([gemessen, prognose], ignore_index=True).sort_values("datum").reset_index(drop=True)
    # Make sure "datum" stays a date (even if Open-Meteo could not be reached)
    df["datum"] = pd.to_datetime(df["datum"])
    # Safely create the columns that only Agrometeo has (they stay empty for the forecast)
    for spalte in ["blattnaesse_std", "gradstunden_bn", "dauer", "infektion_staerke"]:
        if spalte not in df:
            df[spalte] = float("nan")

    # 3) Temperature sum since 1 January: every day counts as much as it is warmer than 8 °C
    df["temperatursumme"] = (df["temp_mittel"] - 8).clip(lower=0).cumsum()
    df["keimbereit"] = df["temperatursumme"] >= KEIMBEREIT_AB
    # Before germination readiness there is no infection
    df["infektion"] = df["infektion"].astype(bool) & df["keimbereit"]
    return df


def keimbereitschaft(df):
    """First day on which the temperature sum reaches 140 (None if not reached yet)."""
    summe = (df["temp_mittel"] - 8).clip(lower=0).cumsum()
    tage = df.loc[summe >= KEIMBEREIT_AB, "datum"]
    if len(tage) == 0:
        return None
    return tage.min()


def in_saison(daten, keimbereit):
    """True for days in the spray season: from germination readiness until the end of the season (31 Aug)."""
    if keimbereit is None:
        return pd.Series(False, index=daten.index)
    zahl = daten.dt.month * 100 + daten.dt.day   # e.g. 15 May = 515
    return (daten >= keimbereit) & (zahl <= SAISON_ENDE[0] * 100 + SAISON_ENDE[1])


# ---------------------------------------------------------------------------
# Sprayings, infections and traffic light (for Calendar and Dashboard)
# ---------------------------------------------------------------------------
# Formula 4 from the domain logic: a spray coating protects for about 10 days (confirm with the winegrower)
SCHUTZ_TAGE = 10

# Start values of the traffic light: (yellow from, red from, unit), still to be confirmed with the winegrower
STANDARD = {"Rain": (0.5, 2.0, "mm"), "Wind": (15.0, 25.0, "km/h")}


def lade_spritzungen(stichtag):
    """Gets all sprayings from the journal up to the reference date (important for the demo mode)."""
    try:
        con = sqlite3.connect("daten/spritzplaner.db")
        df = pd.read_sql_query("SELECT datum, mittel FROM spritzungen", con)
        con.close()
    except Exception:
        # If the table does not exist yet, nothing has been sprayed yet
        df = pd.DataFrame(columns=["datum", "mittel"])
    df["datum"] = pd.to_datetime(df["datum"])
    df = df[df["datum"] <= pd.Timestamp(stichtag)]
    return df.sort_values("datum")


def pruefe_schutz(infektionen, spritzungen):
    """Gives every infection a status: "sprayed" or "open".

    sprayed: there was a spraying in the 10 days before the infection (the coating was already there)
             or after the infection, but still before the deadline.
    open:    neither, the winegrower still has to spray.
    """
    status = []
    for _, infektion in infektionen.iterrows():
        ergebnis = "open"
        for spritztag in spritzungen["datum"]:
            vorher_geschuetzt = spritztag <= infektion["start"] <= spritztag + pd.Timedelta(days=SCHUTZ_TAGE)
            rechtzeitig_nachher = infektion["start"] < spritztag <= infektion["frist"]
            if vorher_geschuetzt or rechtzeitig_nachher:
                ergebnis = "sprayed"
        status.append(ergebnis)
    infektionen["status"] = status
    return infektionen


def lade_infektionen(stichtag):
    """All infections of the spray season until 14 days after the reference date.

    For every infection: start, ende (end of incubation), frist (spray by) and status.
    """
    _, dauer_pro_monat, _ = trainiere_modell()
    tageswetter = wetter_seit_neujahr(stichtag)
    saison = in_saison(tageswetter["datum"], keimbereitschaft(tageswetter))
    infektionen = tageswetter[tageswetter["infektion"] & saison].copy()
    infektionen["start"] = infektionen["datum"]
    # Incubation length: real length from Agrometeo, for the forecast the learned monthly average
    dauer = infektionen["dauer"].fillna(infektionen["datum"].dt.month.map(dauer_pro_monat)).fillna(10)
    infektionen["ende"] = infektionen["start"] + pd.to_timedelta(dauer, unit="D")
    # Formula 3: spray by = infection + 80 % of the incubation length
    infektionen["frist"] = (infektionen["start"] + (infektionen["ende"] - infektionen["start"]) * 0.8).dt.floor("D")
    return pruefe_schutz(infektionen, lade_spritzungen(stichtag))


@st.cache_data(ttl=3600)   # reload every hour, otherwise the forecast never gets updated
def lade_wetter(von, bis):
    """Loads the hourly weather (rain, wind) for Zizers from Open-Meteo."""
    wetter = hole_open_meteo("hourly", "precipitation,wind_speed_10m", von, bis)
    wetter["time"] = pd.to_datetime(wetter["time"])
    return wetter


def bewerte_tag(tag, wetter, sonntag_sperren, tagesregen):
    """Returns traffic light level (0 green, 1 yellow, 2 red), best start time and reasons for one day.

    Rain: the daily rain from wetter_seit_neujahr(), i.e. EXACTLY the same value as the
          rain bar on the Weather page (Agrometeo measured until today, then Open-Meteo).
    Wind and best start time: hourly values from Open-Meteo (Agrometeo has no hours and no future).
    The thresholds come from the Calendar. If they were not changed there, the start values apply.
    """
    stunden = wetter[wetter["time"].dt.date == tag.date()]
    stufe, start, gruende = 0, 6, []

    if stunden.empty:
        stufe = 1
        gruende.append("no hourly weather")
    else:
        # Values per clock hour 0..23 (also correct on the days of the time change)
        stunde = stunden["time"].dt.hour
        regen_h = stunden.groupby(stunde)["precipitation"].sum().reindex(range(24), fill_value=0)
        wind_h = stunden.groupby(stunde)["wind_speed_10m"].max().reindex(range(24))

        # Best start time: hour between 6 and 14 o'clock with the least rain in the following 6 hours
        wenig_regen = 999
        for h in range(6, 15):
            regen = regen_h.loc[h:h + 5].sum()      # hours h, h+1, ..., h+5
            if regen < wenig_regen:
                start, wenig_regen = h, regen
        wind = wind_h.loc[start:start + 5].max()
        if pd.notna(wind) and wind >= st.session_state.get("Wind_gelb", STANDARD["Wind"][0]):
            stufe = 2 if wind >= st.session_state.get("Wind_rot", STANDARD["Wind"][1]) else 1
            gruende.append(f"Wind {wind:.1f} km/h")

    # Rain: same number as on the Weather page
    if pd.isna(tagesregen):
        stufe = max(stufe, 1)
        gruende.append("no rain data")
    elif tagesregen >= st.session_state.get("Rain_gelb", STANDARD["Rain"][0]):
        stufe = max(stufe, 2 if tagesregen >= st.session_state.get("Rain_rot", STANDARD["Rain"][1]) else 1)
        gruende.append(f"Rain {tagesregen:.1f} mm")

    if sonntag_sperren and tag.weekday() == 6:
        stufe = 2
        gruende.append("Sunday")
    return stufe, start, gruende


def bewerte_tage(tage, wetter, sonntag_sperren):
    """Rates all days. The daily rain comes from the same table as on the Weather page."""
    tageswetter = wetter_seit_neujahr(tage[0].date())
    regen_pro_tag = dict(zip(tageswetter["datum"].dt.normalize(), tageswetter["niederschlag_mm"]))
    return [bewerte_tag(tag, wetter, sonntag_sperren, regen_pro_tag.get(tag.normalize(), float("nan")))
            for tag in tage]


# ---------------------------------------------------------------------------
# Display of the spray windows (Calendar: 14 days, Dashboard: 7 days)
# ---------------------------------------------------------------------------
# Colours from the concept
WEINROT = "#7B1E3A"
GOLD = "#C9A227"
GRAU = "#EEEEEE"                              # days on which the coating of the last spraying still protects
FARBEN = ["#D9EAD3", "#FFF2CC", "#F4CCCC"]    # green, yellow, red
AMPEL = ["suitable", "marginal", "not possible"]
WOCHENTAGE = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def kaestchen(farbe, rand="1px solid #CCCCCC"):
    """Small coloured square for the legend (drawn with HTML, because Streamlit has no such element)."""
    return (f"<span style='display:inline-block; width:12px; height:12px; background:{farbe}; "
            f"border:{rand}; border-radius:3px; margin:0 4px 0 14px; vertical-align:middle;'></span>")


def zeige_spritzfenster(titel, tage, bewertung, gute, frist, offen, geschuetzt_bis, spritzungen):
    """Shows heading, legend and one tile per day (7 days per row)."""
    # Heading on the left, legend on the right, both on the same line (display:flex)
    st.markdown(
        "<div style='display:flex; justify-content:space-between; align-items:center; "
        "flex-wrap:wrap; margin-bottom:12px;'>"
        f"<span style='font-size:1.5rem; font-weight:600;'>{titel}</span>"
        "<span style='font-size:13px;'>"
        + kaestchen(FARBEN[0]) + "Suitable"
        + kaestchen(FARBEN[1]) + "Marginal"
        + kaestchen(FARBEN[2]) + "Not possible"
        + kaestchen(GRAU) + "Protected"
        + kaestchen("white", f"3px solid {GOLD}") + "Recommended"
        + "</span></div>", unsafe_allow_html=True)

    # One row with 7 columns for every 7 days
    spalten = []
    for _ in range(0, len(tage), 7):
        spalten = spalten + st.columns(7)

    for spalte, tag, (stufe, start, gruende) in zip(spalten, tage, bewertung):
        marken = []
        if tag == tage[0]:
            marken.append("today")
        if len(gute) > 0 and tag == gute[-1] and tag != gute[0]:
            marken.append("last chance")
        if tag == frist:
            marken.append("deadline")
        if tag in list(spritzungen["datum"]):
            marken.append("sprayed")

        # Still protected and no open infection: spraying is not necessary, so no traffic light
        if len(offen) == 0 and geschuetzt_bis is not None and tag <= geschuetzt_bis:
            farbe, text, gruende = GRAU, "protected<br>not needed", []
        else:
            farbe, text = FARBEN[stufe], AMPEL[stufe] + (f"<br>from {start}:00" if stufe < 2 else "")
        rahmen = f"3px solid {GOLD}" if len(gute) > 0 and tag == gute[0] else "1px solid #CCCCCC"

        # The tile itself: a box drawn with HTML (background colour, border, rounded corners)
        spalte.markdown(f"""
        <div style="background-color: {farbe}; border: {rahmen}; border-radius: 10px;
                    padding: 8px; min-height: 150px; font-size: 13px; margin-bottom: 8px;">
            <b>{WOCHENTAGE[tag.weekday()]} {tag:%d.%m.}</b><br>{text}<br>
            <small>{", ".join(gruende)}</small><br>
            <b style="color: {WEINROT};">{" · ".join(marken)}</b>
        </div>""", unsafe_allow_html=True)
