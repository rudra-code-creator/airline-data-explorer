"""OpenFlights route network loader and interactive map builder."""

from __future__ import annotations

import csv
import html
import json
import re
import urllib.request
from collections import defaultdict
from pathlib import Path

from branca.element import MacroElement
from jinja2 import Template

from app_log import get_logger, log_event, log_phase
from themes import ThemeColors, map_tile_url

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
ROUTES_CACHE_PATH = DATA_DIR / "routes_by_parent.json"
CACHE_VERSION = 5
# Bump when map HTML/JS changes so old cached map_*.html files are not reused.
MAP_HTML_VERSION = 4

OPENFLIGHTS_BASE = "https://raw.githubusercontent.com/jpatokal/openflights/master/data"
ALL_AIRLINES_KEY = "__ALL_AIRLINES__"

AIRLINE_IATA_RE = re.compile(r"^[A-Z0-9]{2}$")
AIRPORT_IATA_RE = re.compile(r"^[A-Z]{3}$")

# Minimum length for substring matching fleet CSV names → OpenFlights airline names.
MIN_PHRASE_MATCH_LEN = 10
MAX_AUTO_IATA_CODES = 4

PARENT_IATA_OVERRIDES: dict[str, list[str]] = {
    "American Airlines": ["AA"],
    "Delta Air Lines": ["DL"],
    "United Airlines": ["UA"],
    "Lufthansa": ["LH"],
    "Air France/KLM": ["AF", "KL"],
    "British Airways": ["BA"],
    "IAG": ["BA", "IB", "VY", "EI"],
    "Emirates": ["EK"],
    "Qatar Airways": ["QR"],
    "Singapore Airlines": ["SQ"],
    "Cathay Pacific": ["CX"],
    "Qantas": ["QF"],
    "Air China": ["CA", "NX"],
    "China Eastern Airlines": ["MU"],
    "China Southern Airlines": ["CZ"],
    "Ryanair": ["FR"],
    "easyJet": ["U2"],
    "Southwest Airlines": ["WN"],
    "JetBlue Airways": ["B6"],
    "Turkish Airlines": ["TK"],
    "Etihad Airways": ["EY"],
    "Saudia": ["SV"],
    "Avianca": ["AV", "LR", "TA"],
    "Aeroflot": ["SU", "FV"],
    "ANA": ["NH"],
    "Japan Airlines": ["JL"],
    "Korean Air": ["KE"],
    "Asiana Airlines": ["OZ"],
    "IndiGo": ["6E"],
    "Air India": ["AI"],
    "LATAM": ["LA", "JJ", "LP", "XL"],
    "WestJet": ["WS"],
    "Air Canada": ["AC"],
    "Alaska Airlines": ["AS"],
    "Hawaiian Airlines": ["HA"],
    "Finnair": ["AY"],
    "SAS": ["SK"],
    "Norwegian": ["DY"],
    "Wizz Air": ["W6"],
    "Vueling": ["VY"],
    "TAP Air Portugal": ["TP"],
    "Aegean Airlines": ["A3", "OA"],
    "Ethiopian Airlines": ["ET"],
    "Kenya Airways": ["KQ"],
    "South African Airways": ["SA"],
    "EgyptAir": ["MS"],
    "Royal Jordanian": ["RJ"],
    "Oman Air": ["WY"],
    "Gulf Air": ["GF"],
    "Kuwait Airways": ["KU"],
    "Malaysia Airlines": ["MH"],
    "Thai Airways": ["TG"],
    "Vietnam Airlines": ["VN"],
    "Garuda Indonesia": ["GA"],
    "Philippine Airlines": ["PR"],
    "Air New Zealand": ["NZ"],
    "Air New Zealand Link": ["NZ"],
    "FedEx": ["FX"],
    "UPS Airlines": ["5X"],
    "Virgin Australia": ["VA"],
    "AirAsia": ["AK", "FD", "QZ", "Z2"],
    "TUI": ["BY", "X3", "6B", "OR", "TB"],
    "Jetstar": ["JQ", "GK", "3K"],
    "Scoot": ["TR"],
    "Norwegian Air Shuttle": ["DY", "D8", "DI"],
    "Widerøe": ["WF"],
    "AirAsia X": ["D7"],
    "HK Express": ["UO"],
    "Peach Aviation": ["MM"],
    "Spring Airlines": ["9C"],
    "Hainan Airlines": ["HU"],
    "Xiamen Airlines": ["MF"],
    "Sichuan Airlines": ["3U"],
    "Juneyao Airlines": ["HO"],
    "Air Transat": ["TS"],
    "WestJet": ["WS"],
    "Porter Airlines": ["PD"],
    "Spirit Airlines": ["NK"],
    "Frontier Airlines": ["F9"],
    "Allegiant Air": ["G4"],
    "Sun Country Airlines": ["SY"],
    "Azul Brazilian Airlines": ["AD"],
    "GOL": ["G3"],
    "Copa Airlines": ["CM"],
    "Volaris": ["Y4"],
    "VivaAerobus": ["VB"],
    "AirAsia India": ["I5"],
    "IndiGo": ["6E"],
    "SpiceJet": ["SG"],
    "Air India": ["AI"],
    "Pakistan International Airlines": ["PK"],
    "Biman Bangladesh Airlines": ["BG"],
    "SriLankan Airlines": ["UL"],
    "Nepal Airlines": ["RA"],
    "MIAT Mongolian Airlines": ["OM"],
    "Uzbekistan Airways": ["HY"],
    "Air Astana": ["KC"],
    "Aer Lingus": ["EI"],
    "Icelandair": ["FI"],
    "Air Baltic": ["BT"],
    "LOT Polish Airlines": ["LO"],
    "Czech Airlines": ["OK"],
    "Austrian Airlines": ["OS"],
    "Swiss International Air Lines": ["LX"],
    "Brussels Airlines": ["SN"],
    "TAP Portugal": ["TP"],
    "Iberia": ["IB"],
    "Vueling": ["VY"],
    "Air Europa": ["UX"],
    "Condor": ["DE"],
    "Eurowings": ["EW"],
    "Air Dolomiti": ["EN"],
    "Cathay Dragon": ["KA"],
    "Hong Kong Airlines": ["HX"],
    "HK Express": ["UO"],
    "China Airlines": ["CI"],
    "EVA Air": ["BR"],
    "StarFlyer": ["7G"],
    "Skymark Airlines": ["BC"],
    "Air Do": ["HD"],
    "Solaseed Air": ["6J"],
    "Air Tahiti Nui": ["TN"],
    "Fiji Airways": ["FJ"],
    "Air Vanuatu": ["NF"],
    "Air Calédonie": ["SB"],
}


def _download_text(url: str) -> str:
    with urllib.request.urlopen(url, timeout=90) as resp:  # noqa: S310
        return resp.read().decode("utf-8", errors="replace")


def _parse_airports(text: str) -> dict[str, dict[str, object]]:
    airports: dict[str, dict[str, object]] = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        row = next(csv.reader([line]))
        if len(row) < 8:
            continue
        iata = (row[4] or "").strip().upper()
        if not AIRPORT_IATA_RE.fullmatch(iata):
            continue
        try:
            lat = float(row[6])
            lon = float(row[7])
        except ValueError:
            continue
        airports[iata] = {
            "name": row[1],
            "city": row[2],
            "country": row[3],
            "lat": lat,
            "lon": lon,
        }
    return airports


def _parse_airlines(text: str) -> list[dict[str, str]]:
    airlines: list[dict[str, str]] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        row = next(csv.reader([line]))
        if len(row) < 8:
            continue
        iata = (row[3] or "").strip().upper()
        if not AIRLINE_IATA_RE.fullmatch(iata):
            continue
        if (row[7] or "").strip() == "N":
            continue
        airlines.append({"name": row[1], "iata": iata, "country": row[6]})
    return airlines


def _normalize_name(name: str) -> str:
    return re.sub(r"\s+", " ", (name or "").strip().lower())


def _names_for_matching(parent: str, subsidiary_names: list[str]) -> list[str]:
    """Fleet CSV names to compare against OpenFlights — avoid loose token matching."""
    parent_norm = _normalize_name(parent)
    names: list[str] = []
    if parent_norm:
        names.append(parent.strip())
    parent_lower = parent_norm
    for sub in subsidiary_names:
        sub = (sub or "").strip()
        if not sub:
            continue
        sub_norm = _normalize_name(sub)
        # Only use subsidiaries that clearly belong to this parent (not bare words like "Link").
        if parent_lower and (parent_lower in sub_norm or sub_norm in parent_lower):
            names.append(sub)
        elif len(sub_norm) >= MIN_PHRASE_MATCH_LEN + 4:
            names.append(sub)
    # Longest phrases first so "Air New Zealand Link" is tried before "Air New Zealand".
    return sorted(set(names), key=len, reverse=True)


def _phrase_match(fleet_name: str, openflights_name: str) -> bool:
    """
    True only when the full fleet CSV airline name appears inside the OpenFlights name
  (or vice versa for long OF names). Prevents 'New' or 'Link' matching unrelated carriers.
    """
    fleet = _normalize_name(fleet_name)
    of_name = _normalize_name(openflights_name)
    if len(fleet) < MIN_PHRASE_MATCH_LEN:
        return False
    if fleet in of_name:
        return True
    if len(of_name) >= MIN_PHRASE_MATCH_LEN and of_name in fleet:
        return True
    return False


def _iata_codes_for_parent(
    parent: str,
    airlines: list[dict[str, str]],
    subsidiary_names: list[str],
) -> list[str]:
    codes: set[str] = set(PARENT_IATA_OVERRIDES.get(parent, []))

    for fleet_name in _names_for_matching(parent, subsidiary_names):
        for airline in airlines:
            if _phrase_match(fleet_name, airline["name"]):
                codes.add(airline["iata"])

    code_list = sorted(codes)
    if len(code_list) > MAX_AUTO_IATA_CODES:
        log_event(
            "WARN: %s matched %d IATA codes %s — likely too broad; using overrides only",
            parent,
            len(code_list),
            code_list,
        )
        return sorted(set(PARENT_IATA_OVERRIDES.get(parent, [])))

    return code_list


def build_routes_cache(
    parent_names: list[str],
    subsidiaries_by_parent: dict[str, list[str]],
) -> dict[str, list[dict[str, object]]]:
    logger = get_logger()
    with log_phase("Download OpenFlights airports.dat"):
        airports_text = _download_text(f"{OPENFLIGHTS_BASE}/airports.dat")
    with log_phase("Download OpenFlights airlines.dat"):
        airlines_text = _download_text(f"{OPENFLIGHTS_BASE}/airlines.dat")
    with log_phase("Download OpenFlights routes.dat"):
        routes_text = _download_text(f"{OPENFLIGHTS_BASE}/routes.dat")

    with log_phase("Parse OpenFlights tables"):
        airports = _parse_airports(airports_text)
        airlines = _parse_airlines(airlines_text)
        log_event("Parsed %d airports, %d active airlines", len(airports), len(airlines))

    parent_to_iata: dict[str, list[str]] = {}
    for parent in parent_names:
        subs = subsidiaries_by_parent.get(parent, [])
        codes = _iata_codes_for_parent(parent, airlines, subs)
        parent_to_iata[parent] = codes
        if codes:
            log_event("IATA match: %-28s → %s", parent[:28], ", ".join(codes))
        else:
            log_event("IATA match: %-28s → (none) — routes may be empty for this group", parent[:28])

    iata_to_parents: dict[str, list[str]] = {}
    for parent, codes in parent_to_iata.items():
        for code in codes:
            iata_to_parents.setdefault(code, []).append(parent)

    routes_by_parent: dict[str, list[dict[str, object]]] = {p: [] for p in parent_names}

    with log_phase("Assign route segments to parent groups"):
        for line in routes_text.splitlines():
            if not line.strip():
                continue
            row = next(csv.reader([line]))
            if len(row) < 5:
                continue
            airline_iata = (row[0] or "").strip().upper()
            src = (row[2] or "").strip().upper()
            dst = (row[4] or "").strip().upper()
            if airline_iata in ("", "\\N") or not AIRLINE_IATA_RE.fullmatch(airline_iata):
                continue
            if not AIRPORT_IATA_RE.fullmatch(src) or not AIRPORT_IATA_RE.fullmatch(dst):
                continue
            if src not in airports or dst not in airports:
                continue
            for parent in iata_to_parents.get(airline_iata, []):
                a_src = airports[src]
                a_dst = airports[dst]
                routes_by_parent[parent].append(
                    {
                        "src": src,
                        "dst": dst,
                        "src_lat": a_src["lat"],
                        "src_lon": a_src["lon"],
                        "dst_lat": a_dst["lat"],
                        "dst_lon": a_dst["lon"],
                        "src_name": f"{a_src['city']} ({src})",
                        "dst_name": f"{a_dst['city']} ({dst})",
                    }
                )

    matched = sum(1 for p in parent_names if routes_by_parent[p])
    total_segments = sum(len(v) for v in routes_by_parent.values())
    log_event(
        "Route assignment: %d/%d parent groups have routes, %d total segments",
        matched,
        len(parent_names),
        total_segments,
    )
    return routes_by_parent


def combine_all_routes(routes_by_parent: dict[str, list[dict[str, object]]]) -> list[dict[str, object]]:
    """Merge every parent group's routes (dedupe identical src→dst segments)."""
    seen: set[tuple[str, str]] = set()
    combined: list[dict[str, object]] = []
    for routes in routes_by_parent.values():
        for route in routes:
            key = (str(route["src"]), str(route["dst"]))
            if key in seen:
                continue
            seen.add(key)
            combined.append(route)
    log_event("Combined worldwide network: %d unique route segments", len(combined))
    return combined


def _load_cache_file() -> dict[str, list[dict[str, object]]] | None:
    if not ROUTES_CACHE_PATH.is_file():
        return None
    with ROUTES_CACHE_PATH.open(encoding="utf-8") as handle:
        payload = json.load(handle)
    if isinstance(payload, dict) and payload.get("version") == CACHE_VERSION:
        return payload.get("routes", {})
    return None


def ensure_routes_cache(
    parent_names: list[str],
    subsidiaries_by_parent: dict[str, list[str]],
    force_rebuild: bool = False,
) -> dict[str, list[dict[str, object]]]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not force_rebuild:
        cached = _load_cache_file()
        if cached is not None:
            total = sum(len(v) for v in cached.values())
            log_event("Loaded route cache v%s — %d parent keys, %d segments", CACHE_VERSION, len(cached), total)
            return cached

    routes_by_parent = build_routes_cache(parent_names, subsidiaries_by_parent)
    with ROUTES_CACHE_PATH.open("w", encoding="utf-8") as handle:
        json.dump({"version": CACHE_VERSION, "routes": routes_by_parent}, handle)
    log_event("Wrote route cache → %s", ROUTES_CACHE_PATH)
    return routes_by_parent


def _city_from_airport_label(name: str, iata: str) -> str:
    """Turn 'Beijing (PEK)' or 'Beijing' into display city name."""
    text = (name or "").strip()
    if not text:
        return iata
    # Already "City (CODE)" from OpenFlights loader
    paren = re.match(r"^(.+?)\s*\(([A-Z0-9]{3})\)\s*$", text)
    if paren:
        return paren.group(1).strip()
    return text


def _endpoint_label(iata: str, name: str) -> str:
    city = _city_from_airport_label(name, iata)
    return f"{iata} ({city})"


def _route_segment_label(route: dict[str, object]) -> str:
    src = str(route["src"])
    dst = str(route["dst"])
    return (
        f"{_endpoint_label(src, str(route.get('src_name', src)))} → "
        f"{_endpoint_label(dst, str(route.get('dst_name', dst)))}"
    )


def _airport_title(name: str, iata: str) -> str:
    """Avoid 'Manila (MNL) (MNL)' when name already includes the code."""
    text = (name or "").strip()
    if not text:
        return f"{iata}"
    if iata.upper() in text.upper():
        return text
    return f"{text} ({iata})"


def _routes_linked_by_airport(routes: list[dict[str, object]]) -> dict[str, list[str]]:
    """Map each IATA code to human-readable route labels with city names."""
    by_hub: dict[str, list[str]] = defaultdict(list)
    for route in routes:
        src = str(route["src"])
        dst = str(route["dst"])
        label = _route_segment_label(route)
        by_hub[src].append(label)
        if dst != src:
            by_hub[dst].append(label)
    for iata in by_hub:
        # Stable order, dedupe while preserving first occurrence
        seen: set[str] = set()
        unique: list[str] = []
        for item in sorted(by_hub[iata]):
            if item not in seen:
                seen.add(item)
                unique.append(item)
        by_hub[iata] = unique
    return dict(by_hub)


def routes_linked_by_airport(routes: list[dict[str, object]]) -> dict[str, list[str]]:
    """Public alias for building per-airport route label lists."""
    return _routes_linked_by_airport(routes)


def _routes_js_payload(routes: list[dict[str, object]]) -> list[list[object]]:
    """Compact route list for JS: [src, dst, [[lat, lon], [lat, lon]]]."""
    return [
        [
            str(route["src"]),
            str(route["dst"]),
            [
                [float(route["src_lat"]), float(route["src_lon"])],
                [float(route["dst_lat"]), float(route["dst_lon"])],
            ],
        ]
        for route in routes
    ]


def _hubs_js_payload(
    hub_coords: dict[str, tuple[float, float, str]],
) -> dict[str, list[float]]:
    return {iata: [lat, lon] for iata, (lat, lon, _name) in hub_coords.items()}


def _hub_names_js_payload(
    hub_coords: dict[str, tuple[float, float, str]],
) -> dict[str, str]:
    return {iata: _airport_title(name, iata) for iata, (_lat, _lon, name) in hub_coords.items()}


class _FleetMapDataScript(MacroElement):
    """Embed route/hub index — Folium drops custom CircleMarker options like iata=."""

    def __init__(
        self,
        routes: list[dict[str, object]],
        hub_coords: dict[str, tuple[float, float, str]],
    ) -> None:
        super().__init__()
        self._name = "fleet_map_data"
        routes_js = json.dumps(_routes_js_payload(routes), separators=(",", ":"))
        hubs_js = json.dumps(_hubs_js_payload(hub_coords), separators=(",", ":"))
        names_js = json.dumps(_hub_names_js_payload(hub_coords), separators=(",", ":"))
        self._template = Template(
            f"""
            {{% macro script(this, kwargs) %}}
            window.FLEET_ROUTES = {routes_js};
            window.FLEET_HUBS = {hubs_js};
            window.FLEET_HUB_NAMES = {names_js};
            {{% endmacro %}}
            """
        )


class _RouteHighlightCss(MacroElement):
    """CSS so orange highlight polylines stay visible above Folium GeoJSON."""

    def __init__(self) -> None:
        super().__init__()
        self._name = "route_highlight_css"
        self._template = Template(
            """
            {% macro header(this, kwargs) %}
            <style>
            .leaflet-pane.fleet-highlight-pane path.fleet-highlight-route {
                stroke: #ff9500 !important;
                stroke-width: 7px !important;
                stroke-opacity: 1 !important;
                fill-opacity: 0 !important;
            }
            </style>
            {% endmacro %}
            """
        )


class _RouteHighlightScript(MacroElement):
    """Highlight via embedded FLEET_ROUTES data (hub.options.iata is stripped by Folium)."""

    def __init__(self, colors: ThemeColors, map_name: str, hubs_group_name: str) -> None:
        super().__init__()
        self._name = "route_highlight_script"
        hub_color = colors["map_hub"]
        orange = "#ff9500"
        self._template = Template(
            f"""
            {{% macro script(this, kwargs) %}}
            (function() {{
                var map = {map_name};
                var hubsLayer = {hubs_group_name};
                var highlightOverlay = L.featureGroup().addTo(map);
                var ignoreMapClickUntil = 0;
                var ORANGE = '{orange}';
                var hubDefault = {{
                    radius: 6,
                    color: '{hub_color}',
                    fillColor: '{hub_color}',
                    fillOpacity: 0.9,
                    weight: 1
                }};
                var hubSelected = {{
                    radius: 11,
                    color: '#ffffff',
                    weight: 2,
                    fillColor: ORANGE,
                    fillOpacity: 1.0
                }};

                function ensureHighlightPane() {{
                    if (!map.getPane('fleet-highlight-pane')) {{
                        map.createPane('fleet-highlight-pane');
                        map.getPane('fleet-highlight-pane').style.zIndex = 650;
                        map.getPane('fleet-highlight-pane').classList.add('fleet-highlight-pane');
                    }}
                }}

                function hubIata(marker) {{
                    if (!marker.getLatLng) {{
                        return null;
                    }}
                    var ll = marker.getLatLng();
                    var hubs = window.FLEET_HUBS || {{}};
                    var best = null;
                    var bestDist = 0.25;
                    for (var code in hubs) {{
                        if (!hubs.hasOwnProperty(code)) {{
                            continue;
                        }}
                        var h = hubs[code];
                        var d = Math.abs(h[0] - ll.lat) + Math.abs(h[1] - ll.lng);
                        if (d < bestDist) {{
                            bestDist = d;
                            best = code;
                        }}
                    }}
                    return best;
                }}

                function fleetAppNavigate(path) {{
                    var frame = document.getElementById('fleet-bridge-frame');
                    if (!frame) {{
                        frame = document.createElement('iframe');
                        frame.id = 'fleet-bridge-frame';
                        frame.style.cssText = 'display:none;width:0;height:0;border:0';
                        document.body.appendChild(frame);
                    }}
                    frame.src = path;
                }}

                function notifyAirportSelected(iata) {{
                    var names = window.FLEET_HUB_NAMES || {{}};
                    var label = names[iata] || iata;
                    window._fleetPendingSelect = {{iata: iata, label: label}};
                    fleetAppNavigate(
                        'fleetapp://select?iata=' + encodeURIComponent(iata) +
                        '&label=' + encodeURIComponent(label)
                    );
                }}

                function notifyAirportCleared() {{
                    window._fleetPendingClear = true;
                    fleetAppNavigate('fleetapp://clear');
                }}

                function bindHubClicks() {{
                    if (!hubsLayer || !hubsLayer.eachLayer) {{
                        return;
                    }}
                    hubsLayer.eachLayer(function(hub) {{
                        if (!hub.getLatLng || hub._fleetHubClickBound) {{
                            return;
                        }}
                        hub._fleetHubClickBound = true;
                        hub.on('click', function(evt) {{
                            L.DomEvent.stopPropagation(evt);
                            if (evt.originalEvent) {{
                                L.DomEvent.stopPropagation(evt.originalEvent);
                            }}
                            ignoreMapClickUntil = Date.now() + 400;
                            var iata = hubIata(hub);
                            if (iata) {{
                                highlightAirport(iata, hub);
                            }}
                        }});
                    }});
                }}

                function highlightAirport(iata, marker) {{
                    var routes = window.FLEET_ROUTES || [];
                    ensureHighlightPane();
                    highlightOverlay.clearLayers();

                    for (var i = 0; i < routes.length; i++) {{
                        var seg = routes[i];
                        var src = seg[0];
                        var dst = seg[1];
                        var coords = seg[2];
                        if (src !== iata && dst !== iata) {{
                            continue;
                        }}
                        L.polyline(coords, {{
                            color: ORANGE,
                            weight: 7,
                            opacity: 1,
                            interactive: false,
                            pane: 'fleet-highlight-pane',
                            className: 'fleet-highlight-route'
                        }}).addTo(highlightOverlay);
                    }}

                    if (highlightOverlay.bringToFront) {{
                        highlightOverlay.bringToFront();
                    }}

                    hubsLayer.eachLayer(function(hub) {{
                        if (hubIata(hub) === iata) {{
                            hub.setStyle(hubSelected);
                            hub.bringToFront();
                        }} else if (hub.getLatLng) {{
                            hub.setStyle(hubDefault);
                        }}
                    }});
                    notifyAirportSelected(iata);
                }}

                function resetHighlight() {{
                    highlightOverlay.clearLayers();
                    hubsLayer.eachLayer(function(hub) {{
                        if (hub.getLatLng) {{
                            hub.setStyle(hubDefault);
                        }}
                    }});
                    notifyAirportCleared();
                }}

                map.whenReady(function() {{
                    ensureHighlightPane();
                    bindHubClicks();
                    map.on('click', function() {{
                        if (Date.now() < ignoreMapClickUntil) {{
                            return;
                        }}
                        resetHighlight();
                    }});
                }});
            }})();
            {{% endmacro %}}
            """
        )


def build_route_map_html(
    label: str,
    routes: list[dict[str, object]],
    *,
    dark: bool = True,
    colors: ThemeColors | None = None,
) -> str:
    import folium

    from themes import get_colors

    palette = colors or get_colors(dark=dark)

    with log_phase(f"Build Folium map ({label}, {len(routes):,} segments)"):
        if routes:
            lats = [float(r["src_lat"]) for r in routes] + [float(r["dst_lat"]) for r in routes]
            lons = [float(r["src_lon"]) for r in routes] + [float(r["dst_lon"]) for r in routes]
            center = [sum(lats) / len(lats), sum(lons) / len(lons)]
            zoom = 2 if len(routes) > 5000 else 3 if len(routes) > 500 else 4
        else:
            center = [20, 0]
            zoom = 2

        route_map = folium.Map(
            location=center,
            zoom_start=zoom,
            tiles=map_tile_url(dark=dark),
            control_scale=True,
            width="100%",
            height="100%",
        )

        routes_by_hub = _routes_linked_by_airport(routes)

        lines = folium.FeatureGroup(name="Routes", show=True)
        hub_coords: dict[str, tuple[float, float, str]] = {}
        geo_features: list[dict[str, object]] = []

        for route in routes:
            src = str(route["src"])
            dst = str(route["dst"])
            hub_coords[src] = (
                float(route["src_lat"]),
                float(route["src_lon"]),
                str(route["src_name"]),
            )
            hub_coords[dst] = (
                float(route["dst_lat"]),
                float(route["dst_lon"]),
                str(route["dst_name"]),
            )
            geo_features.append(
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [
                            [float(route["src_lon"]), float(route["src_lat"])],
                            [float(route["dst_lon"]), float(route["dst_lat"])],
                        ],
                    },
                    "properties": {
                        "src_iata": src,
                        "dst_iata": dst,
                        "route_label": _route_segment_label(route),
                    },
                }
            )

        if geo_features:

            def _route_style(_feature: dict[str, object]) -> dict[str, object]:
                return {
                    "color": palette["map_route"],
                    "weight": 1.0,
                    "opacity": 0.4,
                }

            routes_geojson = folium.GeoJson(
                {"type": "FeatureCollection", "features": geo_features},
                style_function=_route_style,
                name="Route segments",
            )
            routes_geojson.add_to(lines)
        else:
            routes_geojson = None

        lines.add_to(route_map)

        hubs = folium.FeatureGroup(name="Airports", show=True)
        for iata, (lat, lon, name) in hub_coords.items():
            route_count = len(routes_by_hub.get(iata, []))
            title = _airport_title(name, iata)
            folium.CircleMarker(
                location=[lat, lon],
                radius=6,
                color=palette["map_hub"],
                fill=True,
                fill_color=palette["map_hub"],
                fill_opacity=0.9,
                weight=1,
                tooltip=(
                    f"{title} — {route_count:,} routes. "
                    "Click to highlight on map and list connections in the left panel."
                ),
                iata=iata,
            ).add_to(hubs)
        hubs.add_to(route_map)

        folium.Marker(
            location=center,
            popup=(
                f"{label}<br>{len(routes):,} route segments<br>"
                "<small>Click an airport (cyan dot) to highlight its routes.</small>"
            ),
        ).add_to(route_map)

        if not routes:
            folium.Marker(
                location=center,
                popup="No routes in this view. Reload data or pick another airline.",
            ).add_to(route_map)

        if routes_geojson is not None and routes:
            route_map.get_root().add_child(_RouteHighlightCss())
            route_map.get_root().add_child(_FleetMapDataScript(routes, hub_coords))
            route_map.get_root().add_child(
                _RouteHighlightScript(palette, route_map.get_name(), hubs.get_name())
            )

        theme_tag = "dark" if dark else "light"
        safe_name = re.sub(r"[^A-Za-z0-9]+", "_", label).strip("_") or "network"
        html_path = DATA_DIR / f"map_{safe_name[:36]}_{theme_tag}_v{MAP_HTML_VERSION}.html"
        route_map.save(str(html_path))
        log_event("Map HTML saved → %s", html_path.name)
        return str(html_path.resolve())
