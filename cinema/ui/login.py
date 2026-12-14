from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QFormLayout,
    QLineEdit,
    QVBoxLayout,
)
from cinema.models import ADMIN, CASHIER
from .widgets import button, combo, error, heading, input_text
from cinema.errors import CinemaError

class LoginDialog(QDialog):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.user = None
        self.setWindowTitle("Вход в систему")
        self.setMinimumWidth(580)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(55, 40, 55, 35)
        layout.setSpacing(18)
        title = heading("Вход в систему")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        self.login_field = input_text()
        self.password = input_text()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.role = combo([(ADMIN, ADMIN), (CASHIER, CASHIER)])
        form = QFormLayout()
        form.setSpacing(14)
        form.addRow("Логин:", self.login_field)
        form.addRow("Пароль:", self.password)
        form.addRow("Роль:", self.role)
        layout.addLayout(form)
        enter = button("Войти", self.enter)
        enter.setDefault(True)
        layout.addWidget(enter, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.login_field.setFocus()

    def enter(self):
        try:
            self.user = self.db.login(
                self.login_field.text(), self.password.text(), self.role.currentData()
            )
            self.accept()
        except CinemaError as exc:
            self.password.clear()
            error(self, exc)
