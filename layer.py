# -*- coding: utf-8 -*-
""""Nokta At" katmanı: kalıcı GeoPackage, sembol ve etiket."""
import os

from qgis.PyQt.QtCore import QDateTime
from qgis.PyQt.QtGui import QColor, QFont
from qgis.core import (
    QgsApplication, QgsCoordinateTransform, QgsFeature, QgsGeometry,
    QgsMarkerSymbol, QgsPalLayerSettings, QgsPointXY, QgsProject,
    QgsSimpleMarkerSymbolLayer, QgsSingleSymbolRenderer, QgsTextBufferSettings,
    QgsTextFormat, QgsVectorFileWriter, QgsVectorLayer,
    QgsVectorLayerSimpleLabeling,
)

LAYER_NAME = "Nokta At"
TABLE = "nokta_at"
MARK = "nokta_at/layer"


def storage_path():
    """Proje kayıtlıysa proje klasörü, değilse QGIS profil klasörü."""
    folder = QgsProject.instance().absolutePath()
    if not folder or not os.path.isdir(folder):
        folder = os.path.join(QgsApplication.qgisSettingsDirPath(), "nokta_at")
        os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "nokta_at.gpkg")


def find_layer():
    for layer in QgsProject.instance().mapLayers().values():
        if layer.customProperty(MARK) and layer.isValid():
            return layer
    return None


def last_name():
    """Katmana en son eklenen noktanın numarası; yoksa None."""
    layer = find_layer()
    if layer is None:
        return None
    saved = [f for f in layer.getFeatures() if f.id() >= 0]
    if not saved:
        return None
    return str(max(saved, key=lambda f: f.id())["no"] or "")


def _create_table(path, crs):
    template = QgsVectorLayer(
        "Point?field=no:string(50)&field=y:double&field=x:double"
        "&field=z:double&field=krs:string(30)&field=aciklama:string"
        "&field=tarih:datetime", TABLE, "memory")
    template.setCrs(crs)
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    options.layerName = TABLE
    if os.path.exists(path):  # dosyadaki diğer tablolara dokunma
        options.actionOnExistingFile = (
            QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteLayer)
    result = QgsVectorFileWriter.writeAsVectorFormatV3(
        template, path, QgsProject.instance().transformContext(), options)
    if result[0] != QgsVectorFileWriter.WriterError.NoError:
        raise RuntimeError("Katman dosyası oluşturulamadı: %s" % result[1])


def get_layer(crs):
    """Projedeki katmanı döndürür; yoksa açar ya da oluşturur."""
    layer = find_layer()
    if layer is not None:
        return layer
    path = storage_path()
    source = "%s|layername=%s" % (path, TABLE)
    if not (os.path.exists(path)
            and QgsVectorLayer(source, LAYER_NAME, "ogr").isValid()):
        _create_table(path, crs)
    layer = QgsVectorLayer(source, LAYER_NAME, "ogr")
    if not layer.isValid():
        raise RuntimeError("Katman açılamadı: %s" % path)
    layer.setCustomProperty(MARK, True)
    apply_style(layer)
    QgsProject.instance().addMapLayer(layer, False)
    QgsProject.instance().layerTreeRoot().insertLayer(0, layer)
    return layer


def _marker(shape, size, fill, stroke, width):
    marker = QgsSimpleMarkerSymbolLayer()
    marker.setShape(shape)
    marker.setSize(size)
    marker.setColor(QColor(fill))
    marker.setStrokeColor(QColor(stroke))
    marker.setStrokeWidth(width)
    return marker


def apply_style(layer):
    """Nişangâh sembolü: beyaz hale, kırmızı halka, artı ve merkez noktası."""
    shapes = QgsSimpleMarkerSymbolLayer
    circle = shapes.decodeShape("circle")[0]
    cross = shapes.decodeShape("cross")[0]
    symbol = QgsMarkerSymbol()
    symbol.changeSymbolLayer(
        0, _marker(circle, 5.2, "#b4ffffff", "#ffffff", 1.2))
    symbol.appendSymbolLayer(
        _marker(circle, 4.4, "#00ffffff", "#e5383b", 0.6))
    symbol.appendSymbolLayer(
        _marker(cross, 6.8, "#e5383b", "#e5383b", 0.35))
    symbol.appendSymbolLayer(
        _marker(circle, 1.2, "#14213d", "#ffffff", 0.2))
    layer.setRenderer(QgsSingleSymbolRenderer(symbol))

    text = QgsTextFormat()
    font = QFont()
    font.setBold(True)
    text.setFont(font)
    text.setSize(9)
    text.setColor(QColor("#14213d"))
    buffer = QgsTextBufferSettings()
    buffer.setEnabled(True)
    buffer.setSize(1.0)
    buffer.setColor(QColor("#ffffff"))
    text.setBuffer(buffer)
    settings = QgsPalLayerSettings()
    settings.fieldName = (
        "coalesce(\"no\", '') || "
        "coalesce('\\n' || nullif(left(\"aciklama\", 40), ''), '')")
    settings.isExpression = True
    settings.dist = 2.5
    settings.setFormat(text)
    layer.setLabeling(QgsVectorLayerSimpleLabeling(settings))
    layer.setLabelsEnabled(True)


def add_point(layer, source_crs, name, y, x, z, note):
    """Noktayı katmana yazar; (nesne kimliği, katman KRS noktası) döndürür."""
    transform = QgsCoordinateTransform(
        source_crs, layer.crs(), QgsProject.instance())
    point = transform.transform(QgsPointXY(y, x))

    feature = QgsFeature(layer.fields())
    feature.setGeometry(QgsGeometry.fromPointXY(point))
    values = {
        "no": name, "y": y, "x": x, "z": z,
        "krs": source_crs.authid(), "aciklama": note,
        "tarih": QDateTime.currentDateTime(),
    }
    for field, value in values.items():
        index = layer.fields().indexOf(field)
        if index >= 0 and value is not None:
            feature.setAttribute(index, value)

    if layer.isEditable():  # kullanıcı düzenliyorsa kaydetme ona kalır
        if not layer.addFeature(feature):
            raise RuntimeError("Nokta katmana eklenemedi.")
        fid = feature.id()
    else:
        ok, added = layer.dataProvider().addFeatures([feature])
        if not ok:
            raise RuntimeError(
                "Nokta kaydedilemedi: %s" % layer.dataProvider().lastError())
        fid = added[0].id()
    layer.updateExtents()
    layer.triggerRepaint()
    return fid, point


def delete_point(layer, fid):
    if layer.isEditable():
        ok = layer.deleteFeature(fid)
    else:
        ok = layer.dataProvider().deleteFeatures([fid])
    layer.updateExtents()
    layer.triggerRepaint()
    return ok
