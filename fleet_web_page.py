"""WebEngine page that receives airport clicks from the Folium map via fleetapp:// URLs."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QUrl, QUrlQuery
from PySide6.QtWebEngineCore import QWebEnginePage

from app_log import log_event

if TYPE_CHECKING:
    from main import FleetExplorerWindow


class FleetMapPage(QWebEnginePage):
    """Intercept fleetapp:// navigations from map JavaScript (works with file:// HTML)."""

    def __init__(self, profile, parent, window: FleetExplorerWindow) -> None:
        super().__init__(profile, parent)
        self._window = window
        self.navigationRequested.connect(self._on_navigation_requested)

    def _handle_fleetapp_url(self, url: QUrl) -> bool:
        if url.scheme() != "fleetapp":
            return False
        host = url.host()
        if host == "clear":
            log_event("Map bridge: clear airport selection")
            self._window.clear_airport_connections()
            return True
        if host == "select":
            query = QUrlQuery(url.query())
            iata = query.queryItemValue("iata", QUrl.ComponentFormattingOption.FullyDecoded)
            label = query.queryItemValue("label", QUrl.ComponentFormattingOption.FullyDecoded)
            if iata:
                log_event("Map bridge: select airport %s", iata)
                self._window.show_airport_connections(iata, label or iata)
            return True
        return False

    def _on_navigation_requested(self, request) -> None:
        if self._handle_fleetapp_url(request.url()):
            request.reject()
            return
        request.accept()

    def acceptNavigationRequest(self, url: QUrl, nav_type, is_main_frame: bool) -> bool:
        if self._handle_fleetapp_url(url):
            return False
        return super().acceptNavigationRequest(url, nav_type, is_main_frame)
