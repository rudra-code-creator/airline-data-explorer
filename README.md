# Airline Data Explorer

![Airline Data Explorer banner](docs/banner.png)

An interactive desktop app for exploring airline fleet data and route networks, built with PySide6.

This project combines real fleet/order data, OpenFlights routes, and aircraft photos into a visual analytics experience with two views:
- **Overview** for cross-airline comparisons.
- **Airline focus** for deep-diving a selected airline’s fleet and network.

---

## Features

- Overview dashboard with key totals and a **scrollable airline fleet chart**.
- OEM breakdown visuals (Airbus, Boeing, and others).
- Airline-focused route map with **click-to-highlight airport connections in orange**.
- Fleet-by-aircraft cards with photo thumbnails.
- Full left-panel connection list with city names (no truncation).
- Light and dark themes (dark default).
- All displayed text is selectable and copyable.

---

## Tech stack

- Python 3.9+
- PySide6 + PySide6-Addons (Qt WebEngine)
- Matplotlib
- Folium

---

## Quick start

### 1) Clone the repository

```powershell
git clone https://github.com/rudra-code-creator/airline-data-explorer
cd airline-data-explorer
```

### 2) Create a virtual environment

Windows:

```powershell
python -m venv .venv
.venv\Scripts\activate
```

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3) Install dependencies

```powershell
pip install -r requirements.txt
```

### 4) Run the app

```powershell
python main.py
```

On first run, the app may take longer while it downloads/builds data caches.

---

## How to use

### Overview tab

- Compare all airline groups at a glance.
- Browse the full fleet chart using horizontal scrolling.
- Review OEM share distribution.

### Airline focus tab

1. Pick a parent airline group from the dropdown.
2. Explore fleet stats and aircraft-type cards in the left panel.
3. Use the map on the right:
   - Click a cyan airport marker to highlight connected routes in orange.
   - See every connected segment listed in **Airport connections**.
   - Click empty map space to clear selection.

---

## Data sources

- Fleet & orders: https://github.com/prasertcbs/basic-dataset
- Routes, airports, airlines: https://openflights.org/data.html
- Aircraft images: https://www.mediawiki.org/wiki/API:REST_API
- Map tiles: CARTO (via Folium)

> OpenFlights is community-maintained and route matching is approximate (not an official timetable).

---

## Troubleshooting

- Blank map panel: install PySide6-Addons and restart.
- Routes unavailable: check internet, then use **File → Reload data**.
- Slow first startup: expected while route cache is built.

---

## Background

Originally developed as an IFB104 assignment project at QUT, then polished for public portfolio use.
