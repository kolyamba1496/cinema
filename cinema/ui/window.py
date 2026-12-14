from decimal import Decimal
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)
from cinema.models import ADMIN
from cinema.validation import money
from cinema.errors import CinemaError, DatabaseError
from .widgets import button, error, fill_table, heading
from .forms import EditDialog
from . import screens

class MainWindow(QMainWindow):
    def __init__(self, db, user):
        super().__init__()
        self.db, self.user = db, user
        self.relogin = False
        self.kind = None
        self.records = []
        self.picked = set()
        self.session = None
        self.setWindowTitle("Информационная система для кинотеатра")
        self.resize(1440, 900)
        self.setMinimumSize(1100, 720)
        root = QWidget()
        root.setObjectName("centralRoot")
        self.setCentralWidget(root)
        horizontal = QHBoxLayout(root)
        horizontal.setContentsMargins(0, 0, 0, 0)
        horizontal.setSpacing(0)
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(220)
        menu = QVBoxLayout(sidebar)
        menu.setContentsMargins(12, 30, 12, 16)
        menu.setSpacing(6)
        self.nav = {}
        for kind, text in [
            ("фильмы", "Фильмы"),
            ("залы", "Залы"),
            ("сеансы", "Сеансы"),
            ("билеты", "Билеты"),
            ("reports", "Отчёты"),
        ]:
            nav = button(text, lambda checked=False, k=kind: self.open_page(k))
            nav.setProperty("nav", True)
            nav.setEnabled(user["role"] == ADMIN or kind in ("сеансы", "билеты"))
            self.nav[kind] = nav
            menu.addWidget(nav)
        menu.addStretch()
        user_label = QLabel(user["login"] + "\n" + user["role"])
        user_label.setContentsMargins(18, 10, 10, 12)
        menu.addWidget(user_label)
        menu.addWidget(button("Выйти", self.logout))
        horizontal.addWidget(sidebar)
        self.stack = QStackedWidget()
        self.content = None
        horizontal.addWidget(self.stack, 1)
        self.statusBar().showMessage("")
        self.open_page("фильмы" if user["role"] == ADMIN else "сеансы")

    def open_page(self, kind, session_id=None):
        if self.user["role"] != ADMIN and kind not in ("сеансы", "билеты"):
            error(self, "Недостаточно прав для открытия раздела.")
            return
        if self.content is not None:
            self.stack.removeWidget(self.content)
            self.content.deleteLater()
        self.kind = kind
        self.picked = set()
        self.session = None
        self.content = QWidget()
        self.content.setObjectName("pageContent")
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(38, 32, 38, 30)
        self.content_layout.setSpacing(16)
        self.stack.addWidget(self.content)
        self.stack.setCurrentWidget(self.content)
        for key, nav in self.nav.items():
            nav.setProperty("active", key == kind)
            nav.style().unpolish(nav)
            nav.style().polish(nav)
        titles = {
            "фильмы": "Фильмы",
            "залы": "Кинозалы",
            "сеансы": "Сеансы",
            "билеты": "Продажа билета",
            "reports": "Отчёты по продажам",
        }
        self.title_row = QHBoxLayout()
        self.title_row.addWidget(heading(titles[kind]))
        self.title_row.addStretch()
        self.content_layout.addLayout(self.title_row)
        try:
            if kind in ("фильмы", "залы", "сеансы"):
                screens.catalog_page(self)
            elif kind == "билеты":
                screens.ticket_page(self, session_id)
            else:
                screens.report_page(self)
        except CinemaError as exc:
            error(self, exc)

    def load_catalog(self):
        if self.kind not in ("фильмы", "залы", "сеансы"):
            return
        try:
            if self.kind == "фильмы":
                records = self.db.films(self.search.text())
                rows = [
                    (f["id"], f["title"], f["genre"], f"{f['duration_minutes']} мин", f["age_rating"])
                    for f in records
                ]
            elif self.kind == "залы":
                records = self.db.halls()
                rows = [(h["id"], h["number"], h["row_count"], h["capacity"]) for h in records]
            else:
                records = self.db.sessions(self.hall_filter.currentData())
                rows = [
                    (
                        s["id"],
                        s["start_time"].strftime("%d.%m.%Y %H:%M"),
                        f"{s['title']} ({s['age_rating']})",
                        s["hall_number"],
                        money(s["price"]),
                    )
                    for s in records
                ]
            self.records = records
            fill_table(self.catalog, rows)
            self.statusBar().showMessage(f"Записей: {len(rows)}")
        except CinemaError as exc:
            self.records = []
            fill_table(self.catalog, [])
            error(self, exc)

    def selected_record(self):
        index = self.catalog.currentRow()
        if index < 0 or index >= len(self.records):
            raise CinemaError("Выберите строку таблицы.")
        return self.records[index]

    def edit_record(self, existing):
        try:
            record = self.selected_record() if existing else None
            dialog = EditDialog(self.db, self.kind, record, self)
            if dialog.exec():
                self.load_catalog()
        except CinemaError as exc:
            error(self, exc)

    def delete_record(self):
        try:
            record = self.selected_record()
            answer = QMessageBox.question(
                self,
                "Удаление",
                f"Удалить запись №{record['id']}?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer == QMessageBox.StandardButton.Yes:
                self.db.delete(self.kind, record["id"])
                self.load_catalog()
        except CinemaError as exc:
            error(self, exc)

    def load_seats(self):
        self.picked.clear()
        self.session = None
        self.seats = []
        session_id = self.session_combo.currentData()
        try:
            if session_id is not None:
                self.session, self.seats = self.db.seat_state(session_id)
            self.draw_seats()
        except CinemaError as exc:
            self.draw_seats()
            error(self, exc)

    def draw_seats(self):
        if self.session:
            self.map.show_seats(
                self.session["row_count"],
                self.session["seats_per_row"],
                self.seats,
                self.picked,
            )
        else:
            self.map.show_seats(0, 0)
        self.update_picked()

    def toggle_seat(self, seat_id):
        if seat_id in self.picked:
            self.picked.remove(seat_id)
        else:
            self.picked.add(seat_id)
        self.map.mark(self.picked)
        self.update_picked()

    def update_picked(self):
        self.picked_order = [s for s in self.seats if s["id"] in self.picked]
        price = self.session["price"] if self.session else Decimal("0")
        fill_table(
            self.chosen,
            [
                (s["row_number"], s["seat_number"], money(price))
                for s in self.picked_order
            ],
        )
        self.total.setText(money(price * len(self.picked_order)))
        self.sell_button.setEnabled(
            bool(self.picked_order) and self.session is not None
        )

    def remove_picked(self):
        index = self.chosen.currentRow()
        if index < 0:
            error(self, "Выберите строку в таблице выбранных мест.")
            return
        self.toggle_seat(self.picked_order[index]["id"])

    def cancel_sale(self):
        self.picked.clear()
        self.map.mark(self.picked)
        self.update_picked()

    def sell(self):
        if not self.session or not self.picked:
            return
        seat_text = "\n".join(
            f"Ряд {s['row_number']}, место {s['seat_number']}"
            for s in self.picked_order
        )
        total = self.session["price"] * len(self.picked)
        answer = QMessageBox.question(
            self,
            "Подтверждение продажи",
            f"{self.session['title']} ({self.session['age_rating']})\n"
            f"{self.session['start_time']:%d.%m.%Y %H:%M}, зал {self.session['hall_number']}\n"
            f"{seat_text}\nИтого: {money(total)}\nОформить продажу?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.sell_button.setEnabled(False)
        try:
            sale_id, tickets, total = self.db.sell(
                self.session["id"],
                list(self.picked),
                self.session["price"],
                self.session["version"],
            )
            self.load_seats()
            QMessageBox.information(
                self,
                "Продажа оформлена",
                f"Продажа №{sale_id}\nБилеты: {', '.join(map(str, tickets))}\n"
                f"{seat_text}\nИтого: {money(total)}",
            )
        except CinemaError as exc:
            self.load_seats()
            error(self, exc)

    def clear_report(self):
        fill_table(self.report_table, [])
        self.report_total.setText("Период изменён. Нажмите «Сформировать».")

    def make_report(self):
        try:
            rows = self.db.report(self.report_from.text(), self.report_to.text())
            fill_table(
                self.report_table,
                [
                    (
                        r["date"].strftime("%d.%m.%Y"),
                        r["title"],
                        r["quantity"],
                        money(r["revenue"]),
                    )
                    for r in rows
                ],
            )
            count = sum(r["quantity"] for r in rows)
            total = sum((r["revenue"] for r in rows), Decimal("0"))
            self.report_total.setText(f"Итого: {count} билетов, выручка {money(total)}")
        except CinemaError as exc:
            fill_table(self.report_table, [])
            self.report_total.setText("" if isinstance(exc, DatabaseError) else "Отчёт не сформирован.")
            error(self, exc)

    def logout(self):
        self.relogin = True
        self.close()

    def closeEvent(self, event):
        try:
            self.db.logout()
        except CinemaError as exc:
            error(self, exc)
        super().closeEvent(event)
