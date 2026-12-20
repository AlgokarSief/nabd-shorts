#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""نبض شورتس | Nabd Shorts — برنامج يصنع شورتس من فيديو أو سكريبت."""
from __future__ import annotations

import os
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

from nabd import config


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(config.APP_NAME_EN)
    app.setApplicationDisplayName(config.APP_NAME)
    app.setLayoutDirection(Qt.RightToLeft)

    fdir = config.fonts_dir()
    for name in os.listdir(fdir) if os.path.isdir(fdir) else []:
        if name.lower().endswith((".ttf", ".otf")):
            QFontDatabase.addApplicationFont(os.path.join(fdir, name))
    families = QFontDatabase.families()
    family = "IBM Plex Sans Arabic" if "IBM Plex Sans Arabic" in families else app.font().family()
    app.setFont(QFont(family, 11))

    icon = os.path.join(config.res_dir(), "app.ico")
    if os.path.exists(icon):
        app.setWindowIcon(QApplication.style().standardIcon(QApplication.style().SP_ComputerIcon))

    from nabd.ui import MainWindow

    win = MainWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
