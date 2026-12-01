This ist the descripiton of Group number 8
#🍇 Spray Planner

Spray Planner helps winegrowers plan their sprays against downy mildew. Each morning it tells the winegrower whether spraying is needed, by when, on which day and how much product to use.

Group project of group 8 for Fundamentals and Methods of Computer Science, University of St. Gallen (HSG), autumn 2026.

Online version: [ADD STREAMLIT LINK]


##The problem
Downy mildew infects the leaves when they stay wet and warm long enough, after rain or a damp night with dew. From that moment the winegrower has only 5 to 13 days (depending on the temperature) to spray, otherwise the disease breaks out. Today he reads the Agrometeo tables himself every day, calculates the deadline and looks for a dry day without wind. Spraying too late costs harvest. Spraying too often "to be safe" costs money and harms the environment.
Our principle: spray only when it is necessary, but then in time.


##How to run the app
```
pip install -r requirements.txt
streamlit run app.py
```

Python 3.10 or newer and an internet connection (weather from Open-Meteo) are needed. The first start takes a few seconds, because the model is trained once.


##Walkthrough: one morning in July
This is just one example to see the whole flow (warning->spraying->protected). The app works for any date: by default it shows today.

Set "Today is" in the sidebar to 03.07.2026 (the app then shows what it would have displayed on that day). The journal must not contain any other spraying.

1. Vineyards: create "Zizers Halde", 0.8 ha, Pinot Noir, station Zizers. (pages/parzellen.py)
2. Dashboard: "Action is needed today": infection on 01.07., spray by 05.07. (pages/dashboard.py)
3. Weather: why? Over 11mm rain on 01.07. and 314 degree hours with leaf wetness (threshold 70). (pages/wetter.py)
4. Calendar: traffic light for 14 days, the gold frame marks the recommended spray day before the deadline. (pages/kalender.py)
5. Dosage: stage "Post-bloom", 300l/ha, tank 200l ->1.60 kg Folpet 80 WG in 240l water. Click "Add to journal". (pages/dosierung.py)
6. Journal: check the pre-filled fields and click "Save spraying". (pages/journal.py)
7. Dashboard: now "Everything is under control", protected until 13.07., both infections "sprayed".


The calculations behind all pages (infections, deadlines, traffic light, model) are in gemeinsam.py.


##Data and machine learning:
- Agrometeo (station Zizers, CSV in daten/): measured weather, leaf wetness and infections
- Open-Meteo (API): weather forecast
- SQLite (daten/spritzplaner.db): vineyards and sprayings
- Agroscope (Transfer No. 626, 2026): dosage of Folpet

A Random Forest (scikit-learn) learned from the Agrometeo data 2019-2025 which weather leads to an infection, and was tested with 2026. For days with Agrometeo data the app uses the measured infections, the model is only used for the forecast.


##Project structure:
app.py            navigation and date in the sidebar
start.py          start page
gemeinsam.py      shared logic: data, model, infections, deadlines, traffic light
pages/            dashboard, wetter (Weather), kalender (Calendar),
                  dosierung (Dosage), journal, parzellen (Vineyards)
daten/            Agrometeo CSV files and the database
bilder/           image for the start page

We started in German and translated the user interface into English at the end, so file and variable names are partly German.


##Limits, team and AI use:
Only one weather station (Zizers). Some values are placeholders to confirm with a winegrower (end of season, 10 days of protection, traffic light thresholds). The app is a decision aid and not official crop protection advice.

Team: Jil Graf, Penelope Papas, Mara Meier, Mirco Kurz, Gavin Zweifel

The code was created with the help of Claude (Anthropic, Claude Opus 5.5) in November 2026. We checked, tested and adapted it ourselves. Each file contains an AI note.