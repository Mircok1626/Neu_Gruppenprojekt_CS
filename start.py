# The start page is coded here.
"""Start page of the Spray Planner with banner and navigation tiles.

AI note: This code was created with the help of Claude (Anthropic, Claude Opus 5.5)
in November 2026. We checked, tested and adapted it ourselves.
"""

import base64
import streamlit as st


def lade_bild(pfad):
    """Reads an image and converts it into text (Base64).

    HTML in Streamlit cannot load images from the project folder directly.
    That is why the image is converted into text and written straight into the HTML.
    """
    with open(pfad, "rb") as datei:          # "rb" = read as an image file (bytes)
        return base64.b64encode(datei.read()).decode()


def zeige_banner():
    """Shows the wine-red welcome banner with the vineyard photo in the background.

    A colour gradient lies over the photo: strong wine red on the left (where
    the text is), more and more transparent towards the right, so that you can see the photo.
    """
    bild = lade_bild("bilder/rebberg.jpg")

    st.markdown(f"""
    <div style="
        background-image:
            linear-gradient(90deg, rgba(123,30,58,0.95) 0%, rgba(123,30,58,0.75) 45%, rgba(123,30,58,0.15) 100%),
            url(data:image/jpeg;base64,{bild});
        background-size: cover;
        background-position: center 62%;
        color: white;
        padding: 80px 40px;
        border-radius: 20px;
        margin-bottom: 24px;
    ">
        <p style="margin: 0; font-size: 14px; letter-spacing: 2px; text-transform: uppercase; color: #F3D9DF;">
            Welcome back
        </p>
        <h1 style="margin: 0; padding: 8px 0; font-size: 52px; color: white;">
            Spray Planner
        </h1>
        <p style="margin: 0; font-size: 19px; color: #F8E8EC;">
            Your crop protection planning in one place: vineyards, dosage, dates and weather.
        </p>
    </div>
    """, unsafe_allow_html=True)


def zeige_kacheln():
    """Shows six tiles that lead to the individual pages of the app.

    The tiles are arranged in two rows with three columns each.
    Each tile contains an icon, a title, a short description
    and a link to the matching page.
    """
    st.subheader("Where would you like to go?")

    kacheln = [
        {"titel": "Dashboard", "text": "Overview of everything at a glance", "icon": "bar_chart", "seite": "pages/dashboard.py"},
        {"titel": "Dosage", "text": "Calculate products and amounts", "icon": "science", "seite": "pages/dosierung.py"},
        {"titel": "Journal", "text": "Record treatments", "icon": "description", "seite": "pages/journal.py"},
        {"titel": "Calendar", "text": "Plan spray dates", "icon": "calendar_month", "seite": "pages/kalender.py"},
        {"titel": "Vineyards", "text": "Manage areas", "icon": "map", "seite": "pages/parzellen.py"},
        {"titel": "Weather", "text": "Check conditions before spraying", "icon": "cloud", "seite": "pages/wetter.py"},
    ]

    # Two rows with three columns each = six places for the tiles
    spalten = st.columns(3) + st.columns(3)

    # zip puts one column and one tile together at a time
    for spalte, kachel in zip(spalten, kacheln):
        with spalte:
            with st.container(border=True):
                st.markdown(f"#### :material/{kachel['icon']}: {kachel['titel']}")
                st.caption(kachel["text"])
                st.page_link(kachel["seite"], label="Open", icon=":material/arrow_forward:")


zeige_banner()
zeige_kacheln()
