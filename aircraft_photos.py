"""
Real aircraft photos via Wikipedia REST API (generic / manufacturer images).
Downloads once into data/aircraft_photo_cache/.
"""

from __future__ import annotations

import hashlib
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap

APP_DIR = Path(__file__).resolve().parent
CACHE_DIR = APP_DIR / "data" / "aircraft_photo_cache"

USER_AGENT = "IFB104-FleetExplorer/1.0 (educational; contact: local)"

# Map fleet CSV aircraft strings → Wikipedia article titles (generic type pages).
WIKI_TITLE_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"A380", re.I), "Airbus A380"),
    (re.compile(r"A350", re.I), "Airbus A350"),
    (re.compile(r"A340", re.I), "Airbus A340"),
    (re.compile(r"A330", re.I), "Airbus A330"),
    (re.compile(r"A321", re.I), "Airbus A321"),
    (re.compile(r"A320", re.I), "Airbus A320"),
    (re.compile(r"A319", re.I), "Airbus A319"),
    (re.compile(r"A310", re.I), "Airbus A310"),
    (re.compile(r"A300", re.I), "Airbus A300"),
    (re.compile(r"787", re.I), "Boeing 787 Dreamliner"),
    (re.compile(r"777", re.I), "Boeing 777"),
    (re.compile(r"767", re.I), "Boeing 767"),
    (re.compile(r"757", re.I), "Boeing 757"),
    (re.compile(r"747", re.I), "Boeing 747"),
    (re.compile(r"737", re.I), "Boeing 737"),
    (re.compile(r"E-?Jet|ERJ|Embraer", re.I), "Embraer E-Jet family"),
    (re.compile(r"CRJ", re.I), "Bombardier CRJ"),
    (re.compile(r"ATR", re.I), "ATR 72"),
    (re.compile(r"Dash\s*8|DHC-8", re.I), "De Havilland Canada Dash 8"),
    (re.compile(r"Superjet|SSJ", re.I), "Sukhoi Superjet 100"),
    (re.compile(r"MC-21", re.I), "Irkut MC-21"),
    (re.compile(r"Comac|C919", re.I), "Comac C919"),
    (re.compile(r"MD-80|MD-11|DC-10|McDonnell", re.I), "McDonnell Douglas MD-80"),
    (re.compile(r"Tu-154|Tupolev", re.I), "Tupolev Tu-154"),
    (re.compile(r"Antonov", re.I), "Antonov An-124"),
]

OEM_WIKI_FALLBACK: dict[str, str] = {
    "airbus": "Airbus A320",
    "boeing": "Boeing 737",
    "embraer": "Embraer E-Jet family",
    "regional": "ATR 72",
    "other": "Fixed-wing aircraft",
}

OEM_DETECT_RE = re.compile(
    r"(Airbus|Boeing|Embraer|ATR|Bombardier|Comac|Irkut|Sukhoi|De Havilland|McDonnell Douglas)",
    re.IGNORECASE,
)

_thumb_url_cache: dict[str, str | None] = {}


def wiki_title_for_type(aircraft_type: str) -> str:
    for pattern, title in WIKI_TITLE_RULES:
        if pattern.search(aircraft_type):
            return title
    match = OEM_DETECT_RE.search(aircraft_type)
    if match:
        name = match.group(1).lower()
        if "de havilland" in name or name in ("atr", "bombardier"):
            return OEM_WIKI_FALLBACK["regional"]
        if name == "embraer":
            return OEM_WIKI_FALLBACK["embraer"]
        if name == "airbus":
            return OEM_WIKI_FALLBACK["airbus"]
        if name == "boeing":
            return OEM_WIKI_FALLBACK["boeing"]
    return OEM_WIKI_FALLBACK["other"]


def _fetch_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})  # noqa: S310
    with urllib.request.urlopen(request, timeout=45) as resp:
        return json.loads(resp.read().decode("utf-8"))


def wikipedia_thumbnail_url(article_title: str) -> str | None:
    if article_title in _thumb_url_cache:
        return _thumb_url_cache[article_title]

    slug = urllib.parse.quote(article_title.replace(" ", "_"))
    api = f"https://en.wikipedia.org/api/rest_v1/page/summary/{slug}"
    try:
        data = _fetch_json(api)
        thumb = data.get("thumbnail") or {}
        url = thumb.get("source")
    except (OSError, json.JSONDecodeError, KeyError):
        url = None

    _thumb_url_cache[article_title] = url
    return url


def _cache_path(key: str) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:20]
    return CACHE_DIR / f"{digest}.jpg"


def _download_image(url: str, dest: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})  # noqa: S310
    with urllib.request.urlopen(request, timeout=60) as resp:
        dest.write_bytes(resp.read())


def load_aircraft_pixmap(aircraft_type: str, width: int = 260, height: int = 146) -> QPixmap:
    title = wiki_title_for_type(aircraft_type)
    url = wikipedia_thumbnail_url(title)
    if not url:
        return QPixmap()

    path = _cache_path(f"{title}|{url}")
    if not path.is_file() or path.stat().st_size < 800:
        try:
            _download_image(url, path)
        except OSError:
            return QPixmap()

    pixmap = QPixmap(str(path))
    if pixmap.isNull():
        return QPixmap()
    return pixmap.scaled(
        width,
        height,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
