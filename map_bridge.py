"""Qt WebChannel bridge: map airport clicks → main window panel."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Slot

if TYPE_CHECKING:
    from main import FleetExplorerWindow

class MapBridge(QObject):
    """Exposed to Leaflet as window.fleetBridge via QWebChannel."""

    def __init__(self, window: FleetExplorerWindow) -> None:
        super().__init__(window)
        self._window = window

    @Slot(str, str)
    def selectAirport(self, iata: str, airport_label: str) -> None:
        self._window.show_airport_connections(iata, airport_label)

    @Slot()
    def clearAirport(self) -> None:
        self._window.clear_airport_connections()
