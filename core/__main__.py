import sys

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QIcon
from core import get_resource
from ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("YouTube Downloader")
    app.setWindowIcon(QIcon(get_resource("img", "icon.png")))

    with open(get_resource("style.css")) as f:
        app.setStyleSheet(f.read())

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
