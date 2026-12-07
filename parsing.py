# -*- coding: utf-8 -*-
"""Sayı ve pano metni çözümleme (QGIS'ten bağımsız)."""
import re

_NUMBER = re.compile(r"^[-+]?(\d+(\.\d*)?|\.\d+)$")


def parse_number(text):
    """'485123,45', '485.123,45', '485123.45' -> float; sayı değilse None."""
    s = (text or "").strip().replace(" ", "").replace(" ", "")
    if "," in s and "." in s:
        # Sonda olan ayraç ondalık, diğeri binlik ayracıdır.
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    else:
        s = s.replace(",", ".")
    return float(s) if _NUMBER.match(s) else None


def _tokens(text):
    result = []
    for token in re.split(r"[\s;|]+", text.strip()):
        token = token.strip(",")
        if not token:
            continue
        parts = token.split(",")
        values = [parse_number(p) for p in parts]
        # "485123.4,4085123.7" gibi virgülle birleşik koordinatlar
        if len(parts) > 1 and None not in values and (
                token.count(".") >= 2
                or all(len(p.split(".")[0]) >= 6 for p in parts)):
            result.extend(parts)
        else:
            result.append(token)
    return result


def parse_clipboard(text, geographic=False):
    """Metinden {'name', 'y', 'x', 'z'} çıkarır; bulunamazsa None.

    y = sağa değer / boylam, x = yukarı değer / enlem.
    Coğrafi sistemde sıra "enlem, boylam" kabul edilir (Google Haritalar).
    """
    tokens = _tokens(text or "")
    numbers = [(i, parse_number(t), t) for i, t in enumerate(tokens)]
    numbers = [n for n in numbers if n[1] is not None]
    if len(numbers) < 2:
        return None

    first = second = None
    if not geographic:
        east = next((n for n in numbers if 1e5 <= abs(n[1]) < 1e6), None)
        north = next((n for n in numbers if 1e6 <= abs(n[1]) < 1e7), None)
        if east and north:
            first, second = east, north
    if first is None:
        # "P1 y x [z]" biçiminde baştaki tam sayı nokta numarasıdır.
        skip = 1 if (len(numbers) >= 4 and numbers[0][0] == 0
                     and numbers[0][2].isdigit()) else 0
        first, second = numbers[skip], numbers[skip + 1]
        if geographic:
            first, second = second, first

    start = min(first[0], second[0])
    end = max(first[0], second[0])
    z = next((n for n in numbers if n[0] == end + 1), None)
    return {
        "name": tokens[0] if start == 1 else "",
        "y": first[2],
        "x": second[2],
        "z": z[2] if z else "",
    }


def next_name(name):
    """'1' -> '2', 'P-009' -> 'P-010', 'Kuyu' -> 'Kuyu-2'."""
    match = re.match(r"^(.*?)(\d+)$", name)
    if match:
        head, digits = match.groups()
        return head + str(int(digits) + 1).zfill(len(digits))
    return (name + "-2") if name else "1"
