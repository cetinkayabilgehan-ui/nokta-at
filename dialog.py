# -*- coding: utf-8 -*-
"""Koordinat giriş paneli: Netcad'deki gibi art arda nokta girişi."""
import os

from qgis.PyQt.QtCore import QEvent, QSettings, Qt
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import (
    QApplication, QCheckBox, QDialog, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout,
)
from qgis.core import (
    QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsGeometry,
    QgsProject,
)
from qgis.gui import QgsProjectionSelectionWidget

from . import layer as store
from .parsing import next_name, parse_clipboard, parse_number

STYLE = """
QDialog { background: #f5f7fb; }
QLabel { color: #14213d; }
QFrame#header { background: #14213d; border-radius: 8px; }
QLabel#title { color: #ffffff; font-size: 17px; font-weight: bold; }
QLabel#subtitle { color: #b8c4e0; }
QLabel#field { font-weight: bold; }
QLabel#status { color: #1b7f4b; }
QLineEdit, QPlainTextEdit {
    background: #ffffff; color: #14213d; border: 1px solid #c5cde0;
    border-radius: 6px; padding: 5px;
}
QLineEdit#coord { font-size: 15px; }
QLineEdit:focus, QPlainTextEdit:focus { border: 2px solid #2563eb; }
QCheckBox { color: #14213d; }
QPushButton {
    background: #ffffff; color: #14213d; border: 1px solid #c5cde0;
    border-radius: 6px; padding: 6px 10px;
}
QPushButton:hover { border-color: #2563eb; }
QPushButton:disabled { color: #9aa3b8; }
QPushButton#primary {
    background: #e5383b; color: #ffffff; border: none; font-weight: bold;
    font-size: 14px; padding: 9px 18px;
}
QPushButton#primary:hover { background: #c92a2d; }
"""


class NoktaAtDialog(QDialog):
    def __init__(self, iface):
        super().__init__(iface.mainWindow())
        self.iface = iface
        self.history = []  # (katman kimliği, nesne kimliği)
        self.count = 0
        self.setWindowTitle("Nokta At")
        self.setWindowIcon(
            QIcon(os.path.join(os.path.dirname(__file__), "icon.svg")))
        self.setStyleSheet(STYLE)
        self.setMinimumWidth(390)
        self._build()
        self._restore()
        self._update_labels()
        QgsProject.instance().cleared.connect(self._reset_session)

    # ---- arayüz -----------------------------------------------------
    def _build(self):
        root = QVBoxLayout(self)

        header = QFrame()
        header.setObjectName("header")
        head = QVBoxLayout(header)
        self.lbl_title = QLabel("1. noktayı girin")
        self.lbl_title.setObjectName("title")
        subtitle = QLabel("Enter: sonraki alan  •  Ctrl+Enter: nokta at  "
                          "•  Esc: kapat")
        subtitle.setObjectName("subtitle")
        head.addWidget(self.lbl_title)
        head.addWidget(subtitle)
        root.addWidget(header)

        grid = QGridLayout()
        grid.setColumnStretch(1, 1)
        self.txt_name = QLineEdit("1")
        self.txt_y = QLineEdit()
        self.txt_x = QLineEdit()
        self.txt_z = QLineEdit()
        self.txt_z.setPlaceholderText("isteğe bağlı")
        self.txt_y.setObjectName("coord")
        self.txt_x.setObjectName("coord")
        self.lbl_y, self.lbl_x = QLabel(), QLabel()
        rows = [(QLabel("Nokta No"), self.txt_name), (self.lbl_y, self.txt_y),
                (self.lbl_x, self.txt_x), (QLabel("Z (kot)"), self.txt_z)]
        for row, (label, edit) in enumerate(rows):
            label.setObjectName("field")
            grid.addWidget(label, row, 0)
            grid.addWidget(edit, row, 1)
        root.addLayout(grid)

        note_label = QLabel("Açıklama / konum notu")
        note_label.setObjectName("field")
        root.addWidget(note_label)
        self.txt_note = QPlainTextEdit()
        self.txt_note.setPlaceholderText(
            "Bu yerle ilgili not: vana, arıza, kuyu durumu, erişim yolu…\n"
            "(Shift+Enter: alt satır)")
        self.txt_note.setTabChangesFocus(True)
        self.txt_note.setFixedHeight(80)
        root.addWidget(self.txt_note)

        crs_label = QLabel("Girilen koordinatların sistemi")
        crs_label.setObjectName("field")
        root.addWidget(crs_label)
        self.crs_widget = QgsProjectionSelectionWidget()
        root.addWidget(self.crs_widget)

        self.chk_center = QCheckBox("Haritayı atılan noktaya götür")
        self.chk_keep_note = QCheckBox("Açıklamayı sonraki noktada koru")
        root.addWidget(self.chk_center)
        root.addWidget(self.chk_keep_note)

        buttons = QHBoxLayout()
        self.btn_paste = QPushButton("Panodan yapıştır")
        self.btn_paste.setToolTip(
            "\"Y X\" veya \"No Y X Z\"; coğrafi sistemde \"enlem, boylam\"")
        self.btn_undo = QPushButton("Geri al")
        self.btn_undo.setToolTip("Bu oturumda atılan son noktayı sil")
        self.btn_undo.setEnabled(False)
        self.btn_table = QPushButton("Tablo")
        self.btn_add = QPushButton("NOKTA AT")
        self.btn_add.setObjectName("primary")
        buttons.addWidget(self.btn_paste)
        buttons.addWidget(self.btn_undo)
        buttons.addWidget(self.btn_table)
        buttons.addStretch()
        buttons.addWidget(self.btn_add)
        root.addLayout(buttons)

        self.lbl_status = QLabel()
        self.lbl_status.setObjectName("status")
        self.lbl_status.setWordWrap(True)
        root.addWidget(self.lbl_status)

        # Enter tuşu bir düğmeyi kendiliğinden tetiklemesin.
        for button in (self.btn_paste, self.btn_undo, self.btn_table,
                       self.btn_add):
            button.setAutoDefault(False)
            button.setDefault(False)

        self.btn_add.clicked.connect(self.add_point)
        self.btn_paste.clicked.connect(self.paste)
        self.btn_undo.clicked.connect(self.undo)
        self.btn_table.clicked.connect(self.open_table)
        self.crs_widget.crsChanged.connect(self._update_labels)
        for widget in (self.txt_name, self.txt_y, self.txt_x, self.txt_z,
                       self.txt_note):
            widget.installEventFilter(self)

    # ---- klavye ------------------------------------------------------
    def eventFilter(self, widget, event):
        if (event.type() == QEvent.Type.KeyPress
                and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)):
            modifiers = event.modifiers()
            if modifiers & Qt.KeyboardModifier.ControlModifier:
                self.add_point()
                return True
            if widget is self.txt_note:
                if modifiers & Qt.KeyboardModifier.ShiftModifier:
                    return False
                self.add_point()
                return True
            following = {
                self.txt_name: self.txt_y, self.txt_y: self.txt_x,
                self.txt_x: self.txt_z, self.txt_z: self.txt_note,
            }
            following[widget].setFocus()
            return True
        return super().eventFilter(widget, event)

    # ---- ayarlar -----------------------------------------------------
    def _restore(self):
        settings = QSettings()
        crs = QgsCoordinateReferenceSystem(
            settings.value("nokta_at/crs", "", type=str))
        if not crs.isValid():
            crs = QgsProject.instance().crs()
        self.crs_widget.setCrs(crs)
        self.chk_center.setChecked(
            settings.value("nokta_at/center", True, type=bool))
        self.chk_keep_note.setChecked(
            settings.value("nokta_at/keep_note", False, type=bool))

    def _save(self):
        settings = QSettings()
        settings.setValue("nokta_at/crs", self.crs_widget.crs().authid())
        settings.setValue("nokta_at/center", self.chk_center.isChecked())
        settings.setValue("nokta_at/keep_note", self.chk_keep_note.isChecked())

    def _update_labels(self, *args):
        if self.crs_widget.crs().isGeographic():
            self.lbl_y.setText("Boylam (D)")
            self.lbl_x.setText("Enlem (K)")
        else:
            self.lbl_y.setText("Y (sağa)")
            self.lbl_x.setText("X (yukarı)")

    def _reset_session(self):
        self.history = []
        self.count = 0
        self.btn_undo.setEnabled(False)
        self.lbl_title.setText("1. noktayı girin")
        self.lbl_status.clear()
        self.txt_name.setText("1")

    def showEvent(self, event):
        # Proje yeniden açıldığında numara kaldığı yerden devam eder.
        if self.count == 0:
            last = store.last_name()
            if last is not None:
                self.txt_name.setText(next_name(last))
        super().showEvent(event)

    # ---- işlemler ----------------------------------------------------
    def _warn(self, message, widget=None):
        QMessageBox.warning(self, "Nokta At", message)
        if widget is not None:
            widget.setFocus()
            widget.selectAll()

    def _read_coordinates(self, crs):
        y = parse_number(self.txt_y.text())
        x = parse_number(self.txt_x.text())
        if y is None:
            self._warn("%s değeri sayı olmalı." % self.lbl_y.text(),
                       self.txt_y)
            return None
        if x is None:
            self._warn("%s değeri sayı olmalı." % self.lbl_x.text(),
                       self.txt_x)
            return None
        if crs.isGeographic():
            if abs(y) > 180 or abs(x) > 90:
                self._warn("Boylam ±180, enlem ±90 derece içinde olmalı.",
                           self.txt_y)
                return None
        elif y >= 1e6 > x >= 1e5:
            answer = QMessageBox.question(
                self, "Nokta At",
                "Y ve X yer değiştirmiş görünüyor. Düzelterek atılsın mı?")
            if answer != QMessageBox.StandardButton.Yes:
                return None
            y, x = x, y
        return y, x

    def add_point(self):
        crs = self.crs_widget.crs()
        if not crs.isValid():
            self._warn("Önce koordinat sistemini seçin.")
            return
        coordinates = self._read_coordinates(crs)
        if coordinates is None:
            return
        z = None
        if self.txt_z.text().strip():
            z = parse_number(self.txt_z.text())
            if z is None:
                self._warn("Z değeri sayı olmalı.", self.txt_z)
                return
        name = self.txt_name.text().strip()
        note = self.txt_note.toPlainText().strip()
        try:
            layer = store.get_layer(crs)
            fid, point = store.add_point(
                layer, crs, name, coordinates[0], coordinates[1], z, note)
        except Exception as error:  # kullanıcıya nedeni gösterilir
            self._warn("Nokta atılamadı.\n%s" % error)
            return

        self._save()
        self.history.append((layer.id(), fid))
        self.btn_undo.setEnabled(True)
        self._show_on_map(layer, point)

        # Panel bir sonraki nokta için hazırlanır.
        self.count += 1
        self.lbl_status.setText("✔ %s numaralı nokta atıldı." % (name or "-"))
        self.lbl_title.setText("%d. noktayı girin" % (self.count + 1))
        self.txt_name.setText(next_name(name))
        for edit in (self.txt_y, self.txt_x, self.txt_z):
            edit.clear()
        if not self.chk_keep_note.isChecked():
            self.txt_note.clear()
        self.activateWindow()
        self.txt_y.setFocus()

    def _show_on_map(self, layer, point):
        canvas = self.iface.mapCanvas()
        transform = QgsCoordinateTransform(
            layer.crs(), canvas.mapSettings().destinationCrs(),
            QgsProject.instance())
        try:
            target = transform.transform(point)
        except Exception:
            return
        if self.chk_center.isChecked():
            canvas.setCenter(target)
        canvas.refresh()
        canvas.flashGeometries([QgsGeometry.fromPointXY(target)])

    def undo(self):
        if not self.history:
            return
        layer_id, fid = self.history.pop()
        layer = QgsProject.instance().mapLayer(layer_id)
        if layer is not None and store.delete_point(layer, fid):
            self.count -= 1
            self.lbl_title.setText("%d. noktayı girin" % (self.count + 1))
            self.lbl_status.setText("Son nokta silindi.")
        else:
            self.lbl_status.setText("Son nokta silinemedi.")
        self.btn_undo.setEnabled(bool(self.history))
        self.txt_y.setFocus()

    def paste(self):
        data = parse_clipboard(QApplication.clipboard().text(),
                               self.crs_widget.crs().isGeographic())
        if data is None:
            self.lbl_status.setText("Panoda iki koordinat bulunamadı.")
            return
        if data["name"]:
            self.txt_name.setText(data["name"])
        self.txt_y.setText(data["y"])
        self.txt_x.setText(data["x"])
        self.txt_z.setText(data["z"])
        self.lbl_status.setText("Koordinat yapıştırıldı; kontrol edin.")
        self.txt_note.setFocus()

    def open_table(self):
        layer = store.find_layer()
        if layer is None:
            self.lbl_status.setText("Henüz nokta atılmadı.")
            return
        self.iface.showAttributeTable(layer)
