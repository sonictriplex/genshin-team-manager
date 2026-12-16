"""Startpunkt der Anwendung: python main.py"""
import os
import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from main_window import MainWindow
from models import IMAGES_DIR
from styles import APP_QSS


def main():
    app = QApplication(sys.argv)
    # Eigene Fensterklasse (Wayland app_id), damit generische KWin-Regeln für "python" nicht greifen.
    # Der Desktop-Dateiname muss dem Namen des Starters entsprechen (genshin-manager.desktop), sonst kann
    # die Taskleiste das Fenster nicht dem Starter und seinem Icon zuordnen.
    app.setApplicationName("genshin-team-manager")
    app.setDesktopFileName("genshin-manager")
    app.setWindowIcon(QIcon(os.path.join(IMAGES_DIR, "characters", "lan_yan.png")))
    app.setStyleSheet(APP_QSS)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
