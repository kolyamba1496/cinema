import logging
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QGridLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from cinema.errors import DatabaseError


def button(text, callback):
    result = QPushButton(text)
    if text in ("Добавить", "Сохранить", "Войти", "Оформить билет", "Сформировать"):
        result.setProperty("primary", True)
    if text == "Удалить":
        result.setProperty("danger", True)
    result.clicked.connect(callback)
    return result


def heading(text):
    label = QLabel(text)
    label.setProperty("heading", True)
    return label


def input_text(value="", placeholder=""):
    result = QLineEdit(str(value))
    result.setPlaceholderText(placeholder)
    return result


def combo(items, current=None):
    result = QComboBox()
    for title, value in items:
        result.addItem(str(title), value)
    if current is not None:
        result.setCurrentIndex(result.findData(current))
    return result


def table(headers):
    result = QTableWidget(0, len(headers))
    result.setHorizontalHeaderLabels(headers)
    result.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    result.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    result.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    result.verticalHeader().hide()
    result.verticalHeader().setDefaultSectionSize(46)
    result.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    result.setAlternatingRowColors(True)
    result.setShowGrid(False)
    result.setWordWrap(False)
    return result


def fill_table(widget, rows):
    widget.setRowCount(len(rows))
    for row_index, row in enumerate(rows):
        for col_index, value in enumerate(row):
            item = QTableWidgetItem(str(value))
            item.setToolTip(str(value))
            widget.setItem(row_index, col_index, item)
    widget.clearSelection()
    widget.setCurrentCell(-1, -1)


def error(parent, text):
    if isinstance(text, DatabaseError):

        logging.error("Ошибка БД: %s", text.__cause__ or text)
        return
    QMessageBox.warning(parent, "Проверка данных", str(text))


class SeatMap(QScrollArea):
    seat_clicked = pyqtSignal(int)

    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setMinimumSize(340, 320)
        self.buttons = {}

    def show_seats(self, rows, columns, seats=None, picked=None, preview=False):
        self.buttons = {}
        picked = picked or set()
        content = QWidget()
        content.setObjectName("seatContent")
        outer = QVBoxLayout(content)
        outer.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        outer.addWidget(QLabel("Схема зала:"))
        screen = QLabel("Э К Р А Н")
        screen.setAlignment(Qt.AlignmentFlag.AlignCenter)
        screen.setStyleSheet("border-top: 3px solid #bcc9d8; color: #64748b; padding: 8px;")
        outer.addWidget(screen)
        grid = QGridLayout()
        grid.setSpacing(6)
        for col in range(1, columns + 1):
            label = QLabel(str(col))
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            grid.addWidget(label, 0, col)
        for row in range(1, rows + 1):
            label = QLabel(str(row))
            label.setFixedWidth(26)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            grid.addWidget(label, row, 0)
        if preview:
            seats = []
            for row in range(1, rows + 1):
                for column in range(1, columns + 1):
                    seats.append({"id": row * 100 + column,
                                  "row_number": row, "seat_number": column, "occupied": False})
        for seat in seats or []:
            seat_id = seat["id"]
            cell = QPushButton(str(seat["seat_number"]))
            cell.setFixedSize(32, 32)
            cell.setToolTip(f"Ряд {seat['row_number']}, место {seat['seat_number']}")
            state = (
                "occupied" if seat["occupied"] else ("picked" if seat_id in picked else "free")
            )
            cell.setProperty("seat", state)
            cell.setEnabled(not preview and not seat["occupied"])
            cell.clicked.connect(
                lambda checked=False, sid=seat_id: self.seat_clicked.emit(sid)
            )
            grid.addWidget(cell, seat["row_number"], seat["seat_number"])
            self.buttons[seat_id] = cell
        outer.addLayout(grid)
        outer.addStretch()
        self.setWidget(content)

    def mark(self, picked):
        for seat_id, cell in self.buttons.items():
            if cell.property("seat") == "occupied":
                continue
            cell.setProperty("seat", "picked" if seat_id in picked else "free")
            cell.style().unpolish(cell)
            cell.style().polish(cell)
