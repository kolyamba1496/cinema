from datetime import date, timedelta
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
)
from cinema.models import ADMIN
from .widgets import SeatMap, button, combo, input_text, table


def catalog_page(window):
    toolbar = QHBoxLayout()
    if window.user["role"] == ADMIN:
        toolbar.addWidget(button("Добавить", lambda: window.edit_record(False)))
        window.edit_button = button("Изменить", lambda: window.edit_record(True))
        window.delete_button = button("Удалить", window.delete_record)
        window.edit_button.setEnabled(False)
        window.delete_button.setEnabled(False)
        toolbar.addWidget(window.edit_button)
        toolbar.addWidget(window.delete_button)
    toolbar.addStretch()
    window.search = None
    window.hall_filter = None
    if window.kind == "фильмы":
        window.search = input_text(placeholder="Поиск")
        window.search.setMaximumWidth(300)
        window.search.textChanged.connect(window.load_catalog)
        toolbar.addWidget(window.search)
    elif window.kind == "сеансы":
        window.title_row.addWidget(QLabel("Номер зала:"))
        halls = window.db.halls()
        window.hall_filter = combo(
            [("Все залы", None)] + [(str(h["number"]), h["id"]) for h in halls]
        )
        window.title_row.addWidget(window.hall_filter)
        window.hall_filter.currentIndexChanged.connect(window.load_catalog)
    window.content_layout.addLayout(toolbar)
    headers = {
        "фильмы": [
            "ID",
            "Название",
            "Жанр",
            "Длительность",
            "Возрастное ограничение",
        ],
        "залы": ["ID", "Номер зала", "Количество рядов", "Количество мест"],
        "сеансы": ["ID", "Время", "Фильм", "Номер зала", "Стоимость"],
    }
    window.catalog = table(headers[window.kind])
    window.content_layout.addWidget(window.catalog, 1)
    if window.user["role"] == ADMIN:

        def selection_changed():
            selected = bool(window.catalog.selectedItems())
            window.edit_button.setEnabled(selected)
            window.delete_button.setEnabled(selected)

        window.catalog.itemSelectionChanged.connect(selection_changed)
    window.load_catalog()


def ticket_page(window, session_id):
    top = QHBoxLayout()
    top.addWidget(QLabel("Сеанс:"))
    sessions = window.db.sessions(future=True)
    items = [
        (
            f"{s['title']} ({s['age_rating']}) — {s['start_time']:%d.%m.%Y %H:%M}, зал {s['hall_number']}",
            s["id"],
        )
        for s in sessions
    ]
    window.session_combo = combo(items, session_id)
    top.addWidget(window.session_combo, 1)
    horizontal = QHBoxLayout()
    left = QVBoxLayout()
    left.addLayout(top)
    left.addWidget(QLabel("Выбранные места:"))
    window.chosen = table(["Ряд", "Место", "Стоимость"])
    left.addWidget(window.chosen, 1)
    left.addWidget(button("Удалить", window.remove_picked))
    horizontal.addLayout(left, 1)
    window.map = SeatMap()
    window.map.seat_clicked.connect(window.toggle_seat)
    horizontal.addWidget(window.map, 1)
    window.content_layout.addLayout(horizontal, 1)
    window.legend = QLabel("□ Свободно     ■ Занято     ▣ Выбрано")
    window.content_layout.addWidget(
        window.legend, alignment=Qt.AlignmentFlag.AlignRight
    )
    footer = QHBoxLayout()
    footer.addWidget(QLabel("Итого:"))
    window.total = QLineEdit("0,00 ₽")
    window.total.setReadOnly(True)
    window.total.setMaximumWidth(170)
    footer.addWidget(window.total)
    footer.addStretch()
    window.sell_button = button("Оформить билет", window.sell)
    footer.addWidget(window.sell_button)
    footer.addWidget(button("Отмена", window.cancel_sale))
    window.content_layout.addLayout(footer)
    window.session_combo.currentIndexChanged.connect(window.load_seats)
    window.load_seats()
    if not sessions:
        window.statusBar().showMessage(
            "Нет будущих сеансов. Администратор должен добавить сеанс."
        )


def report_page(window):
    controls = QHBoxLayout()
    window.report_from = input_text(
        (date.today() - timedelta(days=7)).strftime("%d.%m.%Y"), "ДД.ММ.ГГГГ"
    )
    window.report_to = input_text(date.today().strftime("%d.%m.%Y"), "ДД.ММ.ГГГГ")
    controls.addWidget(QLabel("Период с:"))
    controls.addWidget(window.report_from)
    controls.addWidget(QLabel("по:"))
    controls.addWidget(window.report_to)
    controls.addWidget(button("Сформировать", window.make_report))
    window.content_layout.addLayout(controls)
    window.report_table = table(["Дата", "Фильм", "Количество билетов", "Выручка"])
    window.content_layout.addWidget(window.report_table, 1)
    window.report_total = QLabel("Укажите период и нажмите «Сформировать».")
    window.report_total.setAlignment(Qt.AlignmentFlag.AlignRight)
    window.content_layout.addWidget(window.report_total)
    window.report_from.textChanged.connect(window.clear_report)
    window.report_to.textChanged.connect(window.clear_report)
