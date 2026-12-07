# -*- coding: utf-8 -*-
"""
Nokta At - QGIS hızlı koordinatla nokta atma eklentisi
Copyright (C) 2026 Bilgehan Çetinkaya

This program is free software; you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation; either version 2 of the License, or
(at your option) any later version.
"""


def classFactory(iface):
    from .plugin import NoktaAtPlugin
    return NoktaAtPlugin(iface)
