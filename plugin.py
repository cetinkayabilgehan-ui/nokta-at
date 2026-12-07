# -*- coding: utf-8 -*-
"""Menü, araç çubuğu ve panelin açılması."""
import os

from qgis.PyQt.QtGui import QIcon

try:  # Qt6 (QGIS 4)
    from qgis.PyQt.QtGui import QAction
except ImportError:  # Qt5 (QGIS 3)
    from qgis.PyQt.QtWidgets import QAction

from .dialog import NoktaAtDialog

MENU = "Nokta At"


class NoktaAtPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.dialog = None

    def initGui(self):
        icon = QIcon(os.path.join(os.path.dirname(__file__), "icon.svg"))
        self.action = QAction(icon, "Nokta At", self.iface.mainWindow())
        self.action.setToolTip("Koordinat girerek nokta at (Ctrl+Alt+N)")
        self.action.triggered.connect(self.run)
        self.iface.addPluginToVectorMenu(MENU, self.action)
        self.iface.addToolBarIcon(self.action)
        self.iface.registerMainWindowAction(self.action, "Ctrl+Alt+N")

    def unload(self):
        if self.dialog is not None:
            self.dialog.close()
            self.dialog.deleteLater()
            self.dialog = None
        if self.action is not None:
            self.iface.unregisterMainWindowAction(self.action)
            self.iface.removePluginVectorMenu(MENU, self.action)
            self.iface.removeToolBarIcon(self.action)
            self.action = None

    def run(self):
        # Tek panel: açıksa öne getirilir, yazılanlar korunur.
        if self.dialog is None:
            self.dialog = NoktaAtDialog(self.iface)
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()
        self.dialog.txt_y.setFocus()
