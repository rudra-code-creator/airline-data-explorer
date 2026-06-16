"""
Airline fleet & orders explorer (IFB104).

Tabs: global overview stats, and per-airline fleet icons + route map.
Regular expressions are used on the backend for parsing CSV fields, classifying
aircraft families, and matching airline names to OpenFlights route data.
"""

from __future__ import annotations

import os

# Prefer PySide6 for matplotlib's QtAgg backend (must be set before Qt/matplotlib imports).
os.environ.setdefault("QT_API", "pyside6")

import csv
import json
import re
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from PySide6.QtCore import QEvent, QObject, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QAction,
    QFont,
    QFontDatabase,
    QGuiApplication,
    QKeyEvent,
    QKeySequence,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStatusBar,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app_log import get_logger, log_event, log_phase
from fleet_widgets import FleetTypeGallery
from route_network import (
    ALL_AIRLINES_KEY,
    CACHE_VERSION,
    ROUTES_CACHE_PATH,
    build_route_map_html,
    combine_all_routes,
    ensure_routes_cache,
    routes_linked_by_airport,
)
from themes import ThemeColors, build_qss, get_colors

student_number = 12819077
student_name = "Rudra Keshwani"
ALL_AIRLINES_LABEL = "— All airlines (worldwide routes) —"

try:
    from PySide6.QtWebEngineCore import QWebEngineProfile, QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView

    from fleet_web_page import FleetMapPage

    HAS_WEBENGINE = True
except ImportError:
    HAS_WEBENGINE = False

# --------------------------------------------------------------------------- paths
APP_DIR = Path(__file__).resolve().parent
DATA_PATH = APP_DIR / "data" / "airline_fleet_orders.csv"
DATA_SOURCE_URL = (
    "https://raw.githubusercontent.com/prasertcbs/basic-dataset/master/Fleet%20Data.csv"
)

# --------------------------------------------------------------------------- regex (backend only — not exposed in the UI)
COUNT_RE = re.compile(r"^\d+$")
MONEY_CLEAN_RE = re.compile(r"[^\d.]")
DECIMAL_AGE_RE = re.compile(r"^\d+(\.\d+)?$")
OEM_RE = re.compile(
    r"^(?P<oem>De Havilland Canada|McDonnell Douglas|British Aerospace|"
    r"Airbus|Boeing|Embraer|Bombardier|ATR|Antonov|Comac|Irkut|Sukhoi|Tupolev|"
    r"Viking Air|Yakovlev|Mitsubishi)\b",
    re.IGNORECASE,
)
AIRLINE_FILE_RE = re.compile(r"airline_fleet_orders\.csv$", re.IGNORECASE)

LABEL_SELECT_FLAGS = (
    Qt.TextInteractionFlag.TextSelectableByMouse
    | Qt.TextInteractionFlag.TextSelectableByKeyboard
)

ABOUT_HTML = """
<h2 style="margin-top:0;">Datasets &amp; libraries</h2>
<p><b>Fleet &amp; orders (CSV)</b><br>
<a href="https://github.com/prasertcbs/basic-dataset">prasertcbs/basic-dataset</a>
·
<a href="https://raw.githubusercontent.com/prasertcbs/basic-dataset/master/Fleet%20Data.csv">
Fleet Data.csv (raw)</a></p>
<p><b>Route network (OpenFlights)</b><br>
<a href="https://openflights.org/data.html">OpenFlights data portal</a>
·
<a href="https://github.com/jpatokal/openflights">jpatokal/openflights</a>
·
<a href="https://raw.githubusercontent.com/jpatokal/openflights/master/data/routes.dat">routes.dat</a>
·
<a href="https://raw.githubusercontent.com/jpatokal/openflights/master/data/airports.dat">airports.dat</a>
·
<a href="https://raw.githubusercontent.com/jpatokal/openflights/master/data/airlines.dat">airlines.dat</a></p>
<p><b>Aircraft photos</b><br>
<a href="https://www.mediawiki.org/wiki/API:REST_API">Wikipedia REST API</a>
(thumbnails cached under <code>data/aircraft_photo_cache/</code>)</p>
<p><b>Map tiles</b><br>
<a href="https://carto.com/attributions">CARTO</a>
(dark_matter / positron basemaps via Folium)</p>
<p><b>Application stack</b><br>
<a href="https://doc.qt.io/qtforpython-6/">PySide6</a>
·
<a href="https://doc.qt.io/qtforpython-6/modules/PySide6/QtWebEngineWidgets.html">PySide6 QtWebEngine</a>
·
<a href="https://matplotlib.org/">Matplotlib</a>
·
<a href="https://pythonvisualization.github.io/folium/">Folium</a>
·
<a href="https://www.python.org/">Python</a></p>
<p>Route maps show OpenFlights segments for IATA codes matched to each parent group
(phrase matching + manual overrides). After changing matching logic, use
<b>File → Reload data</b>.</p>
<p>Regex is used in the backend to parse numeric fields, classify OEMs, and match
airline names — not exposed in the UI.</p>
<p><b>Map tips:</b> click a cyan airport dot to highlight routes linked to that airport;
click empty map area to reset.</p>
"""


def _make_label_selectable(label: QLabel) -> None:
    label.setTextInteractionFlags(LABEL_SELECT_FLAGS)
    label.setFocusPolicy(Qt.FocusPolicy.ClickFocus)


class _CopyPushButtonFilter(QObject):
    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: ARG002
        if event.type() == QEvent.Type.KeyPress and isinstance(event, QKeyEvent):
            if event.matches(QKeySequence.StandardKey.Copy):
                focus = QApplication.focusWidget()
                if isinstance(focus, QPushButton) and focus.text():
                    QGuiApplication.clipboard().setText(focus.text())
                    return True
        return False


def ensure_dataset() -> None:
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DATA_PATH.is_file() and DATA_PATH.stat().st_size > 1000:
        return
    urllib.request.urlretrieve(DATA_SOURCE_URL, DATA_PATH)  # noqa: S310


def parse_count(value: str) -> int:
    text = (value or "").strip()
    if not text:
        return 0
    return int(text) if COUNT_RE.fullmatch(text) else 0


def parse_money(value: str) -> float:
    text = (value or "").strip()
    if not text:
        return 0.0
    cleaned = MONEY_CLEAN_RE.sub("", text)
    if not cleaned:
        return 0.0
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def parse_age(value: str) -> float | None:
    text = (value or "").strip()
    if not text:
        return None
    if DECIMAL_AGE_RE.fullmatch(text):
        return float(text)
    return None


def classify_oem(aircraft_type: str) -> str:
    match = OEM_RE.match((aircraft_type or "").strip())
    if match:
        return match.group("oem").title()
    return "Other"


def load_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("CSV has no header row.")
        headers = [h.strip() for h in reader.fieldnames]
        rows = [{k.strip(): (v or "").strip() for k, v in raw.items()} for raw in reader]
    return headers, rows


def rows_for_parent(rows: list[dict[str, str]], parent: str) -> list[dict[str, str]]:
    return [r for r in rows if r.get("Parent Airline", "") == parent]


def compute_global_stats(rows: list[dict[str, str]]) -> dict[str, object]:
    parents = {r.get("Parent Airline", "") for r in rows if r.get("Parent Airline")}
    operators = {r.get("Airline", "") for r in rows if r.get("Airline")}
    total_current = total_future = total_orders = 0
    total_cost = 0.0
    oem_counts: dict[str, int] = defaultdict(int)
    by_parent_current: dict[str, int] = defaultdict(int)

    for row in rows:
        current = parse_count(row.get("Current", ""))
        total_current += current
        total_future += parse_count(row.get("Future", ""))
        total_orders += parse_count(row.get("Orders", ""))
        total_cost += parse_money(row.get("Total Cost (Current)", ""))
        oem = classify_oem(row.get("Aircraft Type", ""))
        oem_counts[oem] += current + parse_count(row.get("Future", ""))
        parent = row.get("Parent Airline", "Unknown") or "Unknown"
        by_parent_current[parent] += current

    all_parents = sorted(by_parent_current.items(), key=lambda kv: kv[1], reverse=True)
    top_parents = all_parents[:12]
    top_oem = sorted(oem_counts.items(), key=lambda kv: kv[1], reverse=True)[:6]

    return {
        "parent_count": len(parents),
        "operator_count": len(operators),
        "row_count": len(rows),
        "total_current": total_current,
        "total_future": total_future,
        "total_orders": total_orders,
        "total_cost": total_cost,
        "all_parents": all_parents,
        "top_parents": top_parents,
        "top_oem": top_oem,
    }


def compute_airline_stats(rows: list[dict[str, str]], parent: str) -> str:
    subset = rows_for_parent(rows, parent)
    if not subset:
        return f"No fleet rows for {parent}."

    current = future = orders = 0
    cost = 0.0
    types: dict[str, int] = defaultdict(int)
    for row in subset:
        c = parse_count(row.get("Current", ""))
        current += c
        future += parse_count(row.get("Future", ""))
        orders += parse_count(row.get("Orders", ""))
        cost += parse_money(row.get("Total Cost (Current)", ""))
        if c:
            types[row.get("Aircraft Type", "?")] += c

    top_types = sorted(types.items(), key=lambda kv: kv[1], reverse=True)[:6]
    type_line = ", ".join(f"{name} ({n})" for name, n in top_types) or "n/a"

    return "\n".join(
        [
            f"Parent group: {parent}",
            f"Fleet rows (aircraft types): {len(subset)}",
            f"In service (Current): {current:,}",
            f"Pipeline (Future): {future:,}",
            f"Orders column: {orders:,}",
            f"Current fleet value: ${cost:,.0f}",
            f"Largest types in service: {type_line}",
        ]
    )


class FleetExplorerWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Global airline fleet & orders")
        self.resize(1280, 860)

        self._rows: list[dict[str, str]] = []
        self._parent_names: list[str] = []
        self._routes_by_parent: dict[str, list[dict[str, object]]] = {}
        self._combined_routes: list[dict[str, object]] = []
        self._dark_mode = True
        self._colors: ThemeColors = get_colors(dark=True)
        self._current_map_label = ""
        self._current_map_routes: list[dict[str, object]] = []
        self._map_routes_by_hub: dict[str, list[str]] = {}
        self._map_poll_timer: QTimer | None = None
        self._log = get_logger()

        with log_phase("Build main window UI"):
            self._build_ui()
            self._apply_theme()

        log_event("Window ready — scheduling background data load")
        QTimer.singleShot(0, self._load_data)

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(24, 16, 24, 24)

        shell = QFrame()
        shell.setObjectName("TerminalGrid")
        shell_layout = QVBoxLayout(shell)
        shell_layout.setContentsMargins(24, 24, 24, 24)

        top_bar = QHBoxLayout()
        top_bar.addStretch()
        self.theme_btn = QPushButton()
        self.theme_btn.setObjectName("BtnSecondary")
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_btn.clicked.connect(self._toggle_theme)
        top_bar.addWidget(self.theme_btn)
        shell_layout.addLayout(top_bar)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_overview_tab(), "Overview")
        self.tabs.addTab(self._build_airline_tab(), "Airline focus")
        shell_layout.addWidget(self.tabs, 1)
        outer.addWidget(shell, 1)

        menu = self.menuBar()
        file_menu = menu.addMenu("&File")
        reload_action = QAction("&Reload data", self)
        reload_action.triggered.connect(self._load_data)
        file_menu.addAction(reload_action)
        quit_action = QAction("E&xit", self)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        view_menu = menu.addMenu("&View")
        self._theme_action = QAction("Switch to &light mode", self)
        self._theme_action.triggered.connect(self._toggle_theme)
        view_menu.addAction(self._theme_action)

        help_menu = menu.addMenu("&Help")
        about_action = QAction("&About datasets", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)

        self.setStatusBar(QStatusBar())

    def _build_overview_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(16)

        badge = QLabel("GLOBAL OVERVIEW")
        badge.setObjectName("SectionBadge")
        _make_label_selectable(badge)
        title = QLabel("Worldwide airline fleet & orders")
        title.setObjectName("PaneTitle")
        _make_label_selectable(title)

        self.overview_summary = QTextEdit()
        self.overview_summary.setObjectName("CodeBlock")
        self.overview_summary.setReadOnly(True)
        self.overview_summary.setMaximumHeight(180)
        self.overview_summary.setTextInteractionFlags(LABEL_SELECT_FLAGS)

        charts_row = QHBoxLayout()
        charts_row.setSpacing(16)

        bar_title = QLabel("All airline groups — in-service fleet (scroll)")
        bar_title.setObjectName("PaneTitle")
        _make_label_selectable(bar_title)
        self.bar_scroll = QScrollArea()
        self.bar_scroll.setWidgetResizable(False)
        self.bar_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.bar_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.bar_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self._bar_chart_host = QWidget()
        self._bar_chart_layout = QVBoxLayout(self._bar_chart_host)
        self._bar_chart_layout.setContentsMargins(0, 0, 0, 0)
        self.bar_figure = Figure(figsize=(9, 16))
        self.bar_canvas = FigureCanvas(self.bar_figure)
        self.bar_canvas.setObjectName("MatplotlibHost")
        self.bar_canvas.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._bar_chart_layout.addWidget(self.bar_canvas)
        self.bar_scroll.setWidget(self._bar_chart_host)

        bar_col = QVBoxLayout()
        bar_col.addWidget(bar_title)
        bar_col.addWidget(self.bar_scroll, 1)

        self.pie_figure = Figure(figsize=(4.5, 4.5))
        self.pie_canvas = FigureCanvas(self.pie_figure)
        self.pie_canvas.setObjectName("MatplotlibHost")
        self.pie_canvas.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.pie_canvas.setMaximumWidth(420)

        pie_col = QVBoxLayout()
        pie_title = QLabel("OEM share")
        pie_title.setObjectName("PaneTitle")
        _make_label_selectable(pie_title)
        pie_col.addWidget(pie_title)
        pie_col.addWidget(self.pie_canvas, 1)

        charts_row.addLayout(bar_col, 3)
        charts_row.addLayout(pie_col, 1)

        layout.addWidget(badge, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(title)
        layout.addWidget(self.overview_summary)
        layout.addLayout(charts_row, 1)
        return tab

    def _build_airline_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(16)

        header = QHBoxLayout()
        badge = QLabel("AIRLINE FOCUS")
        badge.setObjectName("SectionBadge")
        _make_label_selectable(badge)
        lbl = QLabel("Parent airline group")
        lbl.setObjectName("PaneTitle")
        _make_label_selectable(lbl)
        self.airline_combo = QComboBox()
        self.airline_combo.setMinimumWidth(360)
        self.airline_combo.currentIndexChanged.connect(self._on_airline_selection_changed)
        header.addWidget(badge, 0, Qt.AlignmentFlag.AlignLeft)
        header.addSpacing(16)
        header.addWidget(lbl)
        header.addWidget(self.airline_combo, 1)
        layout.addLayout(header)

        split = QSplitter(Qt.Orientation.Horizontal)

        fleet_pane = QFrame()
        fleet_pane.setObjectName("TerminalPane")
        fleet_layout = QVBoxLayout(fleet_pane)
        fleet_title = QLabel("In-service fleet by aircraft type")
        fleet_title.setObjectName("PaneTitle")
        _make_label_selectable(fleet_title)
        self.fleet_gallery = FleetTypeGallery()
        self.airline_stats = QTextEdit()
        self.airline_stats.setObjectName("CodeBlock")
        self.airline_stats.setReadOnly(True)
        self.airline_stats.setMaximumHeight(120)
        self.airline_stats.setTextInteractionFlags(LABEL_SELECT_FLAGS)
        fleet_layout.addWidget(fleet_title)

        self.airport_connections_section = QWidget()
        connections_layout = QVBoxLayout(self.airport_connections_section)
        connections_layout.setContentsMargins(0, 4, 0, 8)
        self.airport_connections_title = QLabel("Airport connections")
        self.airport_connections_title.setObjectName("PaneTitle")
        _make_label_selectable(self.airport_connections_title)
        self.airport_connections_subtitle = QLabel()
        self.airport_connections_subtitle.setWordWrap(True)
        _make_label_selectable(self.airport_connections_subtitle)
        self.airport_connections_list = QTextEdit()
        self.airport_connections_list.setObjectName("CodeBlock")
        self.airport_connections_list.setReadOnly(True)
        self.airport_connections_list.setMinimumHeight(160)
        self.airport_connections_list.setTextInteractionFlags(LABEL_SELECT_FLAGS)
        connections_layout.addWidget(self.airport_connections_title)
        connections_layout.addWidget(self.airport_connections_subtitle)
        connections_layout.addWidget(self.airport_connections_list, 1)
        self.airport_connections_section.setVisible(False)
        fleet_layout.addWidget(self.airport_connections_section, 1)

        fleet_layout.addWidget(self.airline_stats)
        fleet_layout.addWidget(self.fleet_gallery, 2)

        map_pane = QFrame()
        map_pane.setObjectName("TerminalPane")
        map_layout = QVBoxLayout(map_pane)
        map_title = QLabel("Route network (OpenFlights — pan & zoom)")
        map_title.setObjectName("PaneTitle")
        _make_label_selectable(map_title)
        self.map_host = QWidget()
        self.map_host.setObjectName("MapHost")
        self.map_layout = QVBoxLayout(self.map_host)
        self.map_layout.setContentsMargins(0, 0, 0, 0)
        if HAS_WEBENGINE:
            self.route_map = QWebEngineView()
            self.route_map.setMinimumHeight(320)
            map_page = FleetMapPage(
                QWebEngineProfile.defaultProfile(),
                self.route_map,
                self,
            )
            self.route_map.setPage(map_page)
            settings = self.route_map.settings()
            settings.setAttribute(
                QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True
            )
            settings.setAttribute(
                QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True
            )
            settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
            self.route_map.loadFinished.connect(self._on_map_load_finished)
            self.map_layout.addWidget(self.route_map)
            self._map_fallback_label: QLabel | None = None
        else:
            self.route_map = None
            self._map_fallback_label = QLabel(
                "Install PySide6 Addons for the interactive map:\n"
                "pip install PySide6-Addons folium"
            )
            self._map_fallback_label.setWordWrap(True)
            self._map_fallback_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.map_layout.addWidget(self._map_fallback_label)
        self.map_hint = QLabel(
            "Click an airport (cyan dot) to highlight routes in orange and list every "
            "connection in the left panel. Click empty map area to clear."
        )
        self.map_hint.setObjectName("HintText")
        self.map_hint.setWordWrap(True)
        _make_label_selectable(self.map_hint)
        map_layout.addWidget(map_title)
        map_layout.addWidget(self.map_hint)
        map_layout.addWidget(self.map_host, 1)

        split.addWidget(fleet_pane)
        split.addWidget(map_pane)
        split.setStretchFactor(0, 2)
        split.setStretchFactor(1, 3)
        split.setSizes([520, 680])
        layout.addWidget(split, 1)
        return tab

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if not getattr(self, "_status_labels_selectable", False):
            for w in self.statusBar().findChildren(QLabel):
                _make_label_selectable(w)
            self._status_labels_selectable = True

    def _load_data(self) -> None:
        with log_phase("Load fleet CSV dataset"):
            try:
                ensure_dataset()
            except OSError as exc:
                QMessageBox.critical(self, "Dataset missing", str(exc))
                return

            if not AIRLINE_FILE_RE.search(DATA_PATH.name):
                QMessageBox.warning(self, "Unexpected file", "Expected airline_fleet_orders.csv.")

            try:
                _, self._rows = load_rows(DATA_PATH)
            except (OSError, ValueError) as exc:
                QMessageBox.critical(self, "Load error", str(exc))
                return

            self._parent_names = sorted(
                {r.get("Parent Airline", "") for r in self._rows if r.get("Parent Airline")}
            )
            log_event("Fleet CSV: %d rows, %d parent groups", len(self._rows), len(self._parent_names))

        subsidiaries: dict[str, list[str]] = defaultdict(list)
        for row in self._rows:
            parent = row.get("Parent Airline", "")
            airline = row.get("Airline", "")
            if parent and airline and airline not in subsidiaries[parent]:
                subsidiaries[parent].append(airline)

        if ROUTES_CACHE_PATH.is_file():
            try:
                with ROUTES_CACHE_PATH.open(encoding="utf-8") as handle:
                    cached = json.load(handle)
                if not isinstance(cached, dict) or cached.get("version") != CACHE_VERSION:
                    log_event("Removing stale route cache (version mismatch)")
                    ROUTES_CACHE_PATH.unlink(missing_ok=True)
            except (OSError, json.JSONDecodeError):
                ROUTES_CACHE_PATH.unlink(missing_ok=True)

        self.statusBar().showMessage("Loading OpenFlights routes (watch terminal for progress)…")
        QApplication.processEvents()
        try:
            with log_phase("Load / build OpenFlights route cache"):
                self._routes_by_parent = ensure_routes_cache(
                    self._parent_names, dict(subsidiaries)
                )
        except OSError as exc:
            self._routes_by_parent = {}
            log_event("Route cache failed: %s", exc)
            QMessageBox.warning(
                self,
                "Routes unavailable",
                f"Could not load OpenFlights routes:\n{exc}\n\nFleet view will still work.",
            )

        with log_phase("Combine worldwide route network"):
            self._combined_routes = combine_all_routes(self._routes_by_parent)

        self.airline_combo.blockSignals(True)
        self.airline_combo.clear()
        self.airline_combo.addItem(ALL_AIRLINES_LABEL, ALL_AIRLINES_KEY)
        for parent in self._parent_names:
            count = len(self._routes_by_parent.get(parent, []))
            self.airline_combo.addItem(f"{parent} ({count:,} routes)", parent)
        self.airline_combo.blockSignals(False)

        with log_phase("Refresh overview charts"):
            self._refresh_overview()

        log_event("Selecting default view: all airlines worldwide")
        self.airline_combo.setCurrentIndex(0)
        self.statusBar().showMessage(
            f"Ready — {len(self._rows)} fleet rows · {len(self._parent_names)} groups · "
            f"{len(self._combined_routes):,} unique worldwide route segments."
        )
        log_event("=== Data load complete — UI ready ===")

    def _refresh_overview(self) -> None:
        stats = compute_global_stats(self._rows)
        all_parents: list[tuple[str, int]] = stats["all_parents"]  # type: ignore[assignment]
        top_parent_lines = "\n".join(
            f"  · {name}: {count:,} in service" for name, count in all_parents
        )
        top_oem_lines = ", ".join(f"{name} ({n})" for name, n in stats["top_oem"])

        self.overview_summary.setPlainText(
            "\n".join(
                [
                    f"Parent airline groups: {stats['parent_count']}",
                    f"Operating brands in dataset: {stats['operator_count']}",
                    f"Aircraft-type rows: {stats['row_count']}",
                    f"Worldwide in-service fleet (Current): {stats['total_current']:,}",
                    f"Pipeline (Future): {stats['total_future']:,}",
                    f"Announced orders (Orders column): {stats['total_orders']:,}",
                    f"Reported current fleet value: ${stats['total_cost']:,.0f}",
                    f"OEM mix (in service + future): {top_oem_lines}",
                    "",
                    "Largest parent groups by in-service aircraft:",
                    top_parent_lines,
                ]
            )
        )
        self._draw_overview_charts(stats)

    def _draw_overview_charts(self, stats: dict[str, object]) -> None:
        c = self._colors
        all_parents: list[tuple[str, int]] = stats["all_parents"]  # type: ignore[assignment]
        top_oem: list[tuple[str, int]] = stats["top_oem"]  # type: ignore[assignment]

        n = len(all_parents)
        log_event("Drawing overview bar chart for %d airline groups", n)

        bar_height_in = max(10, n * 0.42)
        bar_width_in = 10.0
        dpi = self.bar_figure.get_dpi()
        pixel_h = int(bar_height_in * dpi) + 24
        pixel_w = int(bar_width_in * dpi)

        self.bar_figure.set_size_inches(bar_width_in, bar_height_in)
        self.bar_figure.clear()
        self.bar_figure.patch.set_facecolor(c["canvas_deep"])
        ax_bar = self.bar_figure.add_subplot(1, 1, 1)
        ax_bar.set_facecolor(c["chart_surface"])
        ax_bar.tick_params(colors=c["body"], labelsize=7)
        ax_bar.title.set_color(c["body_strong"])
        for spine in ax_bar.spines.values():
            spine.set_color(c["hairline_strong"])

        if all_parents:
            labels = [name[:34] for name, _ in all_parents][::-1]
            values = [val for _, val in all_parents][::-1]
            ax_bar.barh(labels, values, color=c["primary"], height=0.78)
        ax_bar.set_title(
            f"All {n} parent groups in dataset — in-service aircraft (scroll to see every bar)",
            fontsize=11,
            fontweight=500,
        )
        ax_bar.set_xlabel("Aircraft in service", color=c["body"])
        self.bar_figure.subplots_adjust(left=0.38, right=0.98, top=0.96, bottom=0.04)

        self._bar_chart_host.setMinimumHeight(pixel_h)
        self._bar_chart_host.setMinimumWidth(pixel_w)
        self.bar_canvas.setMinimumHeight(pixel_h)
        self.bar_canvas.setMinimumWidth(pixel_w)
        self.bar_canvas.resize(pixel_w, pixel_h)
        self.bar_scroll.verticalScrollBar().setValue(0)
        self.bar_canvas.draw()

        self.pie_figure.clear()
        self.pie_figure.patch.set_facecolor(c["canvas_deep"])
        ax_pie = self.pie_figure.add_subplot(1, 1, 1)
        ax_pie.set_facecolor(c["chart_surface"])
        if top_oem:
            ax_pie.pie(
                [v for _, v in top_oem],
                labels=[name[:14] for name, _ in top_oem],
                colors=[
                    c["primary"],
                    c["accent_cyan"],
                    c["semantic_success"],
                    "#7b3aed",
                    c["muted"],
                    c["hairline_strong"],
                ],
                textprops={"color": c["body"], "fontsize": 8},
            )
        ax_pie.set_title("OEM mix", fontsize=11, fontweight=500)
        self.pie_figure.tight_layout()
        self.pie_canvas.draw()

    def _on_airline_selection_changed(self, _index: int) -> None:
        key = self.airline_combo.currentData()
        label = self.airline_combo.currentText()
        log_event("Airline selection changed → %s", label)
        self.clear_airport_connections()

        if key == ALL_AIRLINES_KEY:
            self.airline_stats.setPlainText(
                "\n".join(
                    [
                        "Worldwide route network (all matched airline groups).",
                        f"Unique route segments on map: {len(self._combined_routes):,}",
                        f"Parent groups in fleet CSV: {len(self._parent_names)}",
                        "",
                        "Select a single airline below to view fleet photos and per-group stats.",
                    ]
                )
            )
            self.fleet_gallery.set_fleet_rows(
                [],
                parse_count,
                empty_message="Select one airline from the dropdown to view fleet photos and counts.",
            )
            self._load_route_map("All airlines (worldwide network)", self._combined_routes)
            return

        parent = str(key)
        subset = rows_for_parent(self._rows, parent)
        with log_phase(f"Update fleet gallery for {parent}"):
            self.airline_stats.setPlainText(compute_airline_stats(self._rows, parent))
            self.fleet_gallery.set_fleet_rows(subset, parse_count)
        routes = self._routes_by_parent.get(parent, [])
        self._load_route_map(parent, routes)

    def _airline_display_name(self) -> str:
        key = self.airline_combo.currentData()
        if key == ALL_AIRLINES_KEY:
            return "all airlines"
        text = self.airline_combo.currentText().strip()
        paren = text.rfind(" (")
        if paren > 0 and text.endswith(")"):
            return text[:paren].strip()
        return text or "selected airline"

    def show_airport_connections(self, iata: str, airport_label: str) -> None:
        code = iata.strip().upper()
        connected = self._map_routes_by_hub.get(code, [])
        airline = self._airline_display_name()
        self.airport_connections_title.setText(f"Airport connections for {airline}")
        self.airport_connections_subtitle.setText(
            f"{airport_label} — {len(connected):,} connected route segment(s)"
        )
        self.airport_connections_list.setPlainText("\n".join(connected))
        self.airport_connections_section.setVisible(True)
        self.airport_connections_section.raise_()
        self.airport_connections_list.verticalScrollBar().setValue(0)
        self.statusBar().showMessage(
            f"{airport_label}: {len(connected):,} routes listed (orange on map)"
        )
        log_event("Airport panel updated: %s (%d routes)", code, len(connected))

    def clear_airport_connections(self) -> None:
        if not hasattr(self, "airport_connections_section"):
            return
        self.airport_connections_section.setVisible(False)
        self.airport_connections_subtitle.clear()
        self.airport_connections_list.clear()

    def _load_route_map(self, label: str, routes: list[dict[str, object]]) -> None:
        self._current_map_label = label
        self._current_map_routes = routes
        self._map_routes_by_hub = routes_linked_by_airport(routes)
        self.clear_airport_connections()
        if self._map_poll_timer is not None:
            self._map_poll_timer.stop()
        if not HAS_WEBENGINE or self.route_map is None:
            log_event("WebEngine not available — map skipped")
            return
        log_event("Loading map view: %s (%d segments)", label, len(routes))
        self.statusBar().showMessage(f"Building map for {label} ({len(routes):,} segments)…")
        QApplication.processEvents()
        try:
            html_path = build_route_map_html(
                label,
                routes,
                dark=self._dark_mode,
                colors=self._colors,
            )
            file_url = QUrl.fromLocalFile(html_path)
            self.route_map.setUrl(file_url)
            self.statusBar().showMessage(
                f"Map: {label} — {len(routes):,} route segments."
                if routes
                else f"Map: {label} — no routes matched."
            )
        except Exception as exc:  # noqa: BLE001
            log_event("Map error: %s", exc)
            self.statusBar().showMessage(f"Map error: {exc}")
            QMessageBox.warning(self, "Map could not load", str(exc))

    def _on_map_load_finished(self, ok: bool) -> None:
        log_event("WebEngine map loadFinished ok=%s", ok)
        if not ok:
            self.statusBar().showMessage("Map page failed to load — check internet for map tiles.")
            return
        if self.route_map is None:
            return
        if self._map_poll_timer is None:
            self._map_poll_timer = QTimer(self)
            self._map_poll_timer.setInterval(200)
            self._map_poll_timer.timeout.connect(self._poll_map_airport_bridge)
        self._map_poll_timer.start()

    def _poll_map_airport_bridge(self) -> None:
        if not self.route_map:
            return
        self.route_map.page().runJavaScript(
            """
            (function() {
                if (window._fleetPendingClear) {
                    window._fleetPendingClear = false;
                    return {action: 'clear'};
                }
                if (window._fleetPendingSelect) {
                    var p = window._fleetPendingSelect;
                    window._fleetPendingSelect = null;
                    return {action: 'select', iata: p.iata, label: p.label};
                }
                return null;
            })();
            """,
            self._on_map_bridge_poll_result,
        )

    def _on_map_bridge_poll_result(self, result: object) -> None:
        if not isinstance(result, dict):
            return
        action = result.get("action")
        if action == "clear":
            self.clear_airport_connections()
        elif action == "select":
            iata = str(result.get("iata", ""))
            label = str(result.get("label", iata))
            if iata:
                self.show_airport_connections(iata, label)

    def _toggle_theme(self) -> None:
        self._dark_mode = not self._dark_mode
        self._apply_theme()

    def _apply_theme(self) -> None:
        self._colors = get_colors(dark=self._dark_mode)
        self.setStyleSheet(build_qss(self._colors))
        if self._dark_mode:
            self._theme_action.setText("Switch to &light mode")
            self.theme_btn.setText("Switch to light mode")
        else:
            self._theme_action.setText("Switch to &dark mode")
            self.theme_btn.setText("Switch to dark mode")
        if self._rows:
            self._refresh_overview()
        self.fleet_gallery.apply_theme(self._colors)
        if self._current_map_label:
            self._load_route_map(self._current_map_label, self._current_map_routes)

    def _show_about(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("About datasets")
        dlg.resize(560, 480)
        layout = QVBoxLayout(dlg)
        body = QLabel(ABOUT_HTML)
        body.setWordWrap(True)
        body.setTextFormat(Qt.TextFormat.RichText)
        body.setOpenExternalLinks(True)
        body.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextBrowserInteraction
            | Qt.TextInteractionFlag.LinksAccessibleByMouse
        )
        layout.addWidget(body)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        buttons.accepted.connect(dlg.accept)
        layout.addWidget(buttons)
        dlg.exec()


def main() -> None:
    log_event("=== Fleet Explorer starting ===")
    with log_phase("Create QApplication"):
        app = QApplication(sys.argv)
        app.setStyle("Fusion")
        app._copy_push_btn_filter = _CopyPushButtonFilter(app)  # noqa: SLF001
        app.installEventFilter(app._copy_push_btn_filter)
        families = {f.lower(): f for f in QFontDatabase.families()}
        app.setFont(QFont(families.get("inter", "Segoe UI"), 12))

    with log_phase("Create and show main window"):
        window = FleetExplorerWindow()
        window.show()

    log_event("Entering Qt event loop (data load runs on first timer tick)")
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
