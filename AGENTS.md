## Learned User Preferences

- Follow `DESIGN.md` at the project root for all UI styling (dark Composio-inspired palette, typography, and surface tokens).
- All text shown in the application must be selectable and copyable with Ctrl+C.
- Do not add marketing banners or long introductory copy in the GUI.
- Prefer split layouts: main shell with controls left and analytics right; on Airline focus, in-service fleet by type left and route network map right.
- Use a tabbed UI: an Overview tab for fleet-wide statistics and an Airline focus tab for per-airline exploration.
- Do not expose a regex pattern input on the frontend; keep regular expressions in backend data processing only.
- On Overview, use a scrollable bar chart so every airline can be viewed, not only the top few.
- On Airline focus, show real-life aircraft photos (generic OEM liveries are fine) with counts per aircraft type.
- The route network map should display the full route set for the selected airline (and support a combined all-airlines worldwide view).
- Provide a light/dark theme toggle; default to dark per `DESIGN.md`.
- The About datasets dialog must include clickable URL links to fleet CSV, OpenFlights, Wikipedia photos, map tiles, and library sources.
- On the route map, clicking an airport highlights connected routes in orange; list every connected segment with city names in the left-panel “Airport connections” section (no truncation, hide when nothing is selected).

## Learned Workspace Facts

- IFB104 Assignment 2: standalone PySide6 interactive data viewer with a Qt front end and Python back-end processing.
- Bundled dataset: `data/airline_fleet_orders.csv` from `prasertcbs/basic-dataset` (Fleet Data.csv on GitHub); auto-downloads from the fixed raw URL if missing.
- `DESIGN.md` defines the Composio-style dark UI specification for this repository.
- Backend regex parses counts, currency, and ages; classifies OEM families; and filters data—not via a user-facing pattern field.
- Route network visualization uses OpenFlights route data, cached in versioned `data/routes_by_parent.json`; parent groups are matched via IATA overrides and phrase-based airline-name linking (community data, not official timetables).
- Aircraft images are sourced from Wikipedia (generic OEM liveries acceptable), cached under `data/aircraft_photo_cache/`.
- Dependencies include PySide6, PySide6-Addons (Qt WebEngine), matplotlib, and Folium (`requirements.txt`).
- `app_log.py` logs phased startup and major UI events to the terminal for debugging load time.
- `themes.py` defines light/dark palettes; maps use CARTO tiles (dark_matter / positron) via Folium.
