"""Light and dark UI palettes (DESIGN.md dark + accessible light variant)."""

from __future__ import annotations

from typing import TypedDict


class ThemeColors(TypedDict):
    primary: str
    primary_active: str
    primary_glow: str
    canvas: str
    canvas_deep: str
    surface_card: str
    surface_elevated: str
    surface_strong: str
    hairline: str
    hairline_strong: str
    body: str
    body_strong: str
    muted: str
    on_primary: str
    accent_cyan: str
    semantic_success: str
    map_route: str
    map_highlight: str
    map_hub: str
    chart_surface: str


DARK: ThemeColors = {
    "primary": "#0007cd",
    "primary_active": "#0005a3",
    "primary_glow": "#1a26ff",
    "canvas": "#0f0f0f",
    "canvas_deep": "#000000",
    "surface_card": "#181818",
    "surface_elevated": "#222222",
    "surface_strong": "#2a2a2a",
    "hairline": "#222222",
    "hairline_strong": "#333333",
    "body": "#a8a8a8",
    "body_strong": "#ffffff",
    "muted": "#888888",
    "on_primary": "#ffffff",
    "accent_cyan": "#00d4ff",
    "semantic_success": "#33d17a",
    "map_route": "#4a5fc1",
    "map_highlight": "#ff9500",
    "map_hub": "#00d4ff",
    "chart_surface": "#181818",
}

LIGHT: ThemeColors = {
    "primary": "#0007cd",
    "primary_active": "#0005a3",
    "primary_glow": "#334dff",
    "canvas": "#f3f4f6",
    "canvas_deep": "#ffffff",
    "surface_card": "#ffffff",
    "surface_elevated": "#f8fafc",
    "surface_strong": "#e5e7eb",
    "hairline": "#e5e7eb",
    "hairline_strong": "#d1d5db",
    "body": "#4b5563",
    "body_strong": "#111827",
    "muted": "#6b7280",
    "on_primary": "#ffffff",
    "accent_cyan": "#0284c7",
    "semantic_success": "#15803d",
    "map_route": "#4338ca",
    "map_highlight": "#ea580c",
    "map_hub": "#0369a1",
    "chart_surface": "#ffffff",
}


def get_colors(*, dark: bool) -> ThemeColors:
    return DARK if dark else LIGHT


def build_qss(colors: ThemeColors) -> str:
    c = colors
    return f"""
QWidget {{
    font-family: 'Inter', 'Segoe UI', ui-sans-serif, system-ui, sans-serif;
}}
QMainWindow {{ background: {c["canvas"]}; }}
QMenuBar {{
    background: {c["canvas"]};
    color: {c["body_strong"]};
    min-height: 64px;
    padding: 0 24px;
    font-size: 14px;
    font-weight: 500;
    border-bottom: 1px solid {c["hairline"]};
}}
QMenuBar::item {{ padding: 8px 12px; background: transparent; }}
QMenuBar::item:selected {{ background: {c["surface_elevated"]}; }}
QMenu {{
    background: {c["surface_strong"]};
    color: {c["body_strong"]};
    border: 1px solid {c["hairline_strong"]};
}}
QStatusBar {{
    background: {c["canvas"]};
    color: {c["muted"]};
    border-top: 1px solid {c["hairline"]};
    font-size: 13px;
}}
QLabel {{
    selection-background-color: {c["primary"]};
    selection-color: {c["on_primary"]};
}}
QTabWidget::pane {{
    border: 1px solid {c["hairline"]};
    border-radius: 12px;
    background: {c["canvas_deep"]};
    top: -1px;
}}
QTabBar::tab {{
    background: {c["surface_card"]};
    color: {c["body"]};
    padding: 10px 20px;
    margin-right: 4px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    font-size: 14px;
    font-weight: 500;
}}
QTabBar::tab:selected {{
    background: {c["surface_elevated"]};
    color: {c["body_strong"]};
    border-bottom: 2px solid {c["primary"]};
}}
QFrame#TerminalGrid {{
    background: {c["canvas_deep"]};
    border: 1px solid {c["hairline"]};
    border-radius: 16px;
}}
QFrame#TerminalPane {{
    background: {c["surface_card"]};
    border: 1px solid {c["hairline_strong"]};
    border-radius: 12px;
}}
QLabel#SectionBadge {{
    color: {c["body_strong"]};
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.88px;
    background: {c["surface_elevated"]};
    border-radius: 9999px;
    padding: 4px 10px;
}}
QLabel#PaneTitle {{
    color: {c["body_strong"]};
    font-size: 16px;
    font-weight: 600;
}}
QLabel#HintText {{
    color: {c["muted"]};
    font-size: 13px;
}}
QPushButton#BtnSecondary {{
    background: {c["surface_elevated"]};
    color: {c["body_strong"]};
    border: 1px solid {c["hairline_strong"]};
    border-radius: 8px;
    padding: 10px 18px;
    min-height: 40px;
    font-size: 14px;
    font-weight: 500;
}}
QComboBox {{
    background: {c["surface_card"]};
    color: {c["body_strong"]};
    border: 1px solid {c["hairline"]};
    border-radius: 8px;
    padding: 8px 16px;
    min-height: 40px;
    font-size: 14px;
}}
QComboBox QAbstractItemView {{
    background: {c["surface_strong"]};
    color: {c["body_strong"]};
    selection-background-color: {c["primary"]};
    selection-color: {c["on_primary"]};
}}
QTextEdit#CodeBlock {{
    background: {c["canvas_deep"]};
    color: {c["body"]};
    border: 1px solid {c["hairline"]};
    border-radius: 12px;
    padding: 20px;
    font-family: "JetBrains Mono", "Fira Code", monospace;
    font-size: 13px;
    selection-background-color: {c["primary"]};
    selection-color: {c["on_primary"]};
}}
QSplitter::handle:vertical {{ background: {c["hairline"]}; height: 2px; }}
QSplitter::handle:horizontal {{ background: {c["hairline"]}; width: 2px; }}
QWidget#MatplotlibHost {{ background-color: {c["canvas_deep"]}; border: none; }}
QWidget#MapHost {{ background-color: {c["canvas_deep"]}; border: none; }}
QScrollBar:vertical {{
    background: {c["canvas_deep"]};
    width: 12px;
}}
QScrollBar::handle:vertical {{
    background: {c["surface_elevated"]};
    min-height: 24px;
    border-radius: 6px;
}}
"""


def map_tile_url(*, dark: bool) -> str:
    return "CartoDB dark_matter" if dark else "CartoDB positron"
