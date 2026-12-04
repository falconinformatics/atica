"""Editable table (:class:`TableEditor`) used for BOM lines, packaging levels and stock lists."""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..services import AppState
from ..utils.icons import icon
from .forms import UnitCombo


class TableEditor(QWidget):
    """A small spreadsheet-like editor.

    ``unit_columns`` maps a column index to the measurement categories offered in that column's
    unit selector.  ``readonly_first`` locks the given column of row 0 to a fixed text (used for the base
    packaging level, which always contains exactly 1).
    """

    changed = Signal()

    def __init__(
        self,
        columns: Sequence[str],
        state: AppState,
        *,
        unit_columns: Optional[Dict[int, Sequence[str]]] = None,
        locked_first_cell: Optional[tuple[int, str]] = None,
        placeholders: Optional[Sequence[str]] = None,
        min_height: int = 140,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._state = state
        self._unit_columns = dict(unit_columns or {})
        self._locked = locked_first_cell
        self._placeholders = list(placeholders or [])
        self._table = QTableWidget(0, len(columns))
        self._table.setHorizontalHeaderLabels(list(columns))
        self._table.verticalHeader().setVisible(False)
        self._table.verticalHeader().setDefaultSectionSize(38)
        self._table.setAlternatingRowColors(True)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setMinimumHeight(min_height)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.AllEditTriggers)
        header = self._table.horizontalHeader()
        header.setStyleSheet("QHeaderView::section { padding: 7px 4px; }")  # room for five columns
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self._table.viewport().installEventFilter(self)  # refit the columns whenever the width changes
        self._table.itemChanged.connect(lambda _i: self.changed.emit())

        add = QPushButton(" Add row")
        add.setIcon(icon("plus", size=16))
        add.clicked.connect(lambda: self.add_row())
        remove = QPushButton(" Remove selected")
        remove.setIcon(icon("trash", size=16))
        remove.clicked.connect(self.remove_selected)
        bar = QHBoxLayout()
        bar.setSpacing(8)
        bar.addWidget(add)
        bar.addWidget(remove)
        bar.addStretch(1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(self._table)
        layout.addLayout(bar)

    # ------------------------------------------------------------------- columns
    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self._fit_columns()
        return False

    def _fit_columns(self) -> None:
        """Share the width equally, but never make a column narrower than its header or unit list.

        When they do not all fit, the table scrolls sideways instead of cutting the text off.
        """
        table = self._table
        header = table.horizontalHeader()
        header.ensurePolished()  # the widths must include the stylesheet's font and padding
        needed = []
        for col in range(table.columnCount()):
            width = header.sectionSizeHint(col)
            for row in range(table.rowCount()):
                widget = table.cellWidget(row, col)
                if widget is not None:
                    widget.ensurePolished()
                    width = max(width, widget.sizeHint().width())
            needed.append(width)
        # columns wider than an equal share keep their width; the others split what is left
        free = table.viewport().width()
        open_columns = list(range(len(needed)))
        widths = list(needed)
        while open_columns:
            share = free // len(open_columns)
            wide = [c for c in open_columns if needed[c] > share]
            if not wide:
                for c in open_columns:
                    widths[c] = share
                widths[open_columns[-1]] += free - share * len(open_columns)
                break
            for c in wide:
                free = max(free - needed[c], 0)
                open_columns.remove(c)
        for col, width in enumerate(widths):
            table.setColumnWidth(col, width)

    # ------------------------------------------------------------------ editing
    def add_row(self, cells: Optional[Sequence[str]] = None) -> int:
        row = self._table.rowCount()
        self._table.insertRow(row)
        cells = list(cells or [])
        for col in range(self._table.columnCount()):
            text = cells[col] if col < len(cells) else ""
            if col in self._unit_columns:
                combo = UnitCombo(self._state, self._unit_columns[col], compact=True)
                if text:
                    combo.set_symbol(text)
                combo.currentIndexChanged.connect(lambda _i: self.changed.emit())
                self._table.setCellWidget(row, col, combo)
            else:
                item = QTableWidgetItem(text)
                if row == 0 and self._locked and self._locked[0] == col:
                    item.setText(self._locked[1])
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self._table.setItem(row, col, item)
        self._table.setCurrentCell(row, 0)
        self._fit_columns()
        self.changed.emit()
        return row

    def remove_selected(self) -> None:
        rows = sorted({i.row() for i in self._table.selectedIndexes()}, reverse=True) or (
            [self._table.rowCount() - 1] if self._table.rowCount() else []
        )
        for row in rows:
            self._table.removeRow(row)
        if self._locked and self._table.rowCount():
            item = self._table.item(0, self._locked[0])
            if item is not None:
                item.setText(self._locked[1])
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        self.changed.emit()

    def clear(self) -> None:
        self._table.setRowCount(0)
        self.changed.emit()

    def rows(self) -> List[List[str]]:
        out: List[List[str]] = []
        for r in range(self._table.rowCount()):
            row: List[str] = []
            for c in range(self._table.columnCount()):
                widget = self._table.cellWidget(r, c)
                if isinstance(widget, UnitCombo):
                    row.append(widget.symbol())
                else:
                    item = self._table.item(r, c)
                    row.append(item.text().strip() if item else "")
            out.append(row)
        return out

    def set_rows(self, rows: Sequence[Sequence[str]]) -> None:
        self._table.blockSignals(True)
        self._table.setRowCount(0)
        for cells in rows:
            self.add_row(cells)
        self._table.blockSignals(False)
        self.changed.emit()

    def refresh_units(self) -> None:
        """Reload the unit lists (e.g. after a custom unit was defined). Does not emit ``changed``."""
        was_blocked = self.blockSignals(True)
        try:
            for r in range(self._table.rowCount()):
                for c in self._unit_columns:
                    widget = self._table.cellWidget(r, c)
                    if isinstance(widget, UnitCombo):
                        widget.refresh()
        finally:
            self.blockSignals(was_blocked)

    def row_count(self) -> int:
        return self._table.rowCount()
