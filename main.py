import sys
import logging
from PyQt6.QtCore import QLocale,QTranslator,QLibraryInfo
from PyQt6.QtWidgets import QApplication,QDialog,QMessageBox
from cinema.config import Config,ROOT
from cinema.services import CinemaService
from cinema.ui.login import LoginDialog
from cinema.ui.window import MainWindow

def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    QLocale.setDefault(QLocale(QLocale.Language.Russian, QLocale.Country.Russia))
    translator = QTranslator()
    translator.load(
        "qtbase_ru", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    )
    app.installTranslator(translator)
    app.setStyleSheet((ROOT / "cinema/ui/style.qss").read_text(encoding="utf-8"))
    try:
        service = CinemaService(Config.load())
        service.check_connection()
    except ValueError as exc:
        logging.error("Подключение при запуске: %s", exc.__cause__ or exc)
        QMessageBox.critical(
            None, "Подключение к БД",
            "Не удалось подключиться к базе данных.\n"
            "Проверьте запуск PostgreSQL и параметры в файле .env.",
        )
        return 1
    while True:
        login = LoginDialog(service)
        if login.exec() != QDialog.DialogCode.Accepted:
            break
        window = MainWindow(service, login.user)
        window.showMaximized()
        app.exec()
        if not window.relogin:
            break
    return 0

if __name__ == "__main__":
    main()