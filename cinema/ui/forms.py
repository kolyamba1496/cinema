from datetime import date, datetime, timedelta
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
)
from .widgets import SeatMap, combo, error, heading, input_text
from cinema.errors import CinemaError

class EditDialog(QDialog):
    def __init__(self, db, kind, record=None, parent=None):
        super().__init__(parent)
        self.db, self.kind = db, kind
        self.record = record or {}
        self.setWindowTitle(
            {"фильмы": "Фильм", "залы": "Зал", "сеансы": "Сеанс"}[kind]
        )
        self.setMinimumWidth(650 if kind != "залы" else 1000)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 25, 30, 25)
        layout.addWidget(heading(self.windowTitle()))
        self.form = QFormLayout()
        self.form.setSpacing(14)
        if kind == "фильмы":
            self.title = input_text(self.record.get("title", ""))
            self.title.setMaxLength(200)
            genres, ages = self.db.film_options()
            self.genre = combo([(x, x) for x in genres], self.record.get("genre"))
            self.duration = input_text(self.record.get("duration_minutes", 90))
            self.age = combo([(x, x) for x in ages], self.record.get("age_rating", "0+"))
            self.description = QTextEdit(self.record.get("description", ""))
            self.description.setMaximumHeight(150)
            self.form.addRow("Название:", self.title)
            self.form.addRow("Жанр:", self.genre)
            self.form.addRow("Длительность (мин):", self.duration)
            self.form.addRow("Возрастное ограничение:", self.age)
            self.form.addRow("Описание:", self.description)
            layout.addLayout(self.form)
        elif kind == "залы":
            self.number = input_text(self.record.get("number", 1))
            self.rows = QSpinBox()
            self.columns = QSpinBox()
            for widget, value in [
                (self.rows, self.record.get("row_count", 8)),
                (self.columns, self.record.get("seats_per_row", 10)),
            ]:
                widget.setRange(1, 50)
                widget.setValue(value)
            self.form.addRow("Номер зала:", self.number)
            self.form.addRow("Количество рядов:", self.rows)
            self.form.addRow("Количество мест в ряду:", self.columns)
            horizontal = QHBoxLayout()
            horizontal.addLayout(self.form, 1)
            self.map = SeatMap()
            horizontal.addWidget(self.map, 2)
            layout.addLayout(horizontal)
            self.rows.valueChanged.connect(self.preview)
            self.columns.valueChanged.connect(self.preview)
            self.preview()
        else:
            films = db.films()
            halls = db.halls()
            self.film = combo(
                [(f"{f['title']} ({f['age_rating']}), Код {f['id']}", f["id"]) for f in films],
                self.record.get("film_id"),
            )
            self.hall = combo(
                [(f"Зал {h['number']}", h["id"]) for h in halls],
                self.record.get("hall_id"),
            )
            starts = self.record.get(
                "start_time",
                datetime.combine(
                    date.today() + timedelta(days=1), datetime.min.time()
                ).replace(hour=12),
            )
            self.date = input_text(starts.strftime("%d.%m.%Y"), "ДД.ММ.ГГГГ")
            self.time = input_text(starts.strftime("%H:%M"), "ЧЧ:ММ")
            self.price = input_text(
                str(self.record.get("price", "350.00")).replace(".", ",")
            )
            self.form.addRow("Фильм:", self.film)
            self.form.addRow("Номер зала:", self.hall)
            self.form.addRow("Дата:", self.date)
            self.form.addRow("Время:", self.time)
            self.form.addRow("Стоимость билета:", self.price)
            layout.addLayout(self.form)
        actions = QDialogButtonBox()
        save = actions.addButton("Сохранить", QDialogButtonBox.ButtonRole.AcceptRole)
        save.setDefault(True)
        actions.addButton("Отмена", QDialogButtonBox.ButtonRole.RejectRole)
        actions.accepted.connect(self.save)
        actions.rejected.connect(self.reject)
        layout.addWidget(actions)

    def preview(self):
        self.map.show_seats(self.rows.value(), self.columns.value(), preview=True)

    def save(self):
        record_id = self.record.get("id")
        try:
            if self.kind == "фильмы":
                self.db.save_film(
                    record_id,
                    self.title.text(),
                    self.genre.currentData(),
                    self.duration.text(),
                    self.age.currentData(),
                    self.description.toPlainText(),
                )
            elif self.kind == "залы":
                self.db.save_hall(
                    record_id,
                    self.number.text(),
                    self.rows.value(),
                    self.columns.value(),
                )
            else:
                self.db.save_session(
                    record_id,
                    self.film.currentData(),
                    self.hall.currentData(),
                    self.date.text(),
                    self.time.text(),
                    self.price.text(),
                )

            self.accept()
        except CinemaError as exc:
            error(self, exc)