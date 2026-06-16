"""Fleet cards: real aircraft photo + in-service count per type."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from aircraft_photos import load_aircraft_pixmap
from themes import DARK, ThemeColors


class FleetTypeGallery(QScrollArea):
    """One Wikimedia aircraft photo and a large count per type."""

    PHOTO_W = 260
    PHOTO_H = 146

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self._colors: ThemeColors = DARK
        self._last_rows: list[dict[str, str]] | None = None
        self._last_parse_count = None
        self._last_empty_message: str | None = None
        self._container = QWidget()
        self._grid = QGridLayout(self._container)
        self._grid.setSpacing(16)
        self._grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.setWidget(self._container)

    def apply_theme(self, colors: ThemeColors) -> None:
        self._colors = colors
        if self._last_rows is not None and self._last_parse_count is not None:
            self.set_fleet_rows(
                self._last_rows,
                self._last_parse_count,
                empty_message=self._last_empty_message,
            )

    def set_fleet_rows(
        self,
        rows: list[dict[str, str]],
        parse_count,
        *,
        empty_message: str | None = None,
    ) -> None:
        self._last_rows = rows
        self._last_parse_count = parse_count
        self._last_empty_message = empty_message
        c = self._colors
        while self._grid.count():
            item = self._grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        by_type: dict[str, int] = {}
        for row in rows:
            ac_type = row.get("Aircraft Type", "Unknown")
            count = parse_count(row.get("Current", ""))
            if count > 0:
                by_type[ac_type] = by_type.get(ac_type, 0) + count

        if not by_type:
            empty = QLabel(empty_message or "No in-service aircraft for this airline.")
            empty.setWordWrap(True)
            empty.setStyleSheet(f"color: {c['body']};")
            self._grid.addWidget(empty, 0, 0)
            return

        col_count = 3
        for index, (ac_type, total) in enumerate(
            sorted(by_type.items(), key=lambda kv: kv[1], reverse=True)
        ):
            card = self._make_card(ac_type, total)
            row_i, col_i = divmod(index, col_count)
            self._grid.addWidget(card, row_i, col_i)

    def _make_card(self, ac_type: str, total: int) -> QFrame:
        c = self._colors
        card = QFrame()
        card.setObjectName("TerminalPane")
        layout = QVBoxLayout(card)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        photo = QLabel()
        photo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        photo.setFixedSize(self.PHOTO_W, self.PHOTO_H)
        photo.setStyleSheet(
            f"background: {c['canvas_deep']}; border: 1px solid {c['hairline_strong']}; "
            "border-radius: 8px;"
        )
        pixmap = load_aircraft_pixmap(ac_type, self.PHOTO_W, self.PHOTO_H)
        if pixmap.isNull():
            photo.setText("Photo loading…\n(retry after internet)")
            photo.setStyleSheet(
                f"color: {c['muted']}; background: {c['surface_card']}; "
                f"border: 1px solid {c['hairline_strong']}; border-radius: 8px;"
            )
        else:
            photo.setPixmap(pixmap)

        count_lbl = QLabel(str(total))
        count_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        count_lbl.setStyleSheet(
            f"color: {c['body_strong']}; font-size: 36px; font-weight: 600; letter-spacing: -1px;"
        )

        unit_lbl = QLabel("in service")
        unit_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        unit_lbl.setStyleSheet(f"color: {c['body']}; font-size: 13px;")

        name_lbl = QLabel(ac_type)
        name_lbl.setWordWrap(True)
        name_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        name_lbl.setStyleSheet(
            f"color: {c['body_strong']}; font-size: 14px; font-weight: 600;"
        )

        layout.addWidget(photo)
        layout.addWidget(count_lbl)
        layout.addWidget(unit_lbl)
        layout.addWidget(name_lbl)
        return card
