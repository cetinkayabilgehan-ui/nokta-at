# Nokta At

![Nokta At](icon.png)

**Drop points by typing coordinates, one after another, with a location note for each point.**

## Features

- **Consecutive entry:** after each point the panel is ready for the next one, and the point number increases automatically.
- **Location notes:** write a note about the place; it is shown on the map and stored in the attribute table.
- **Any CRS:** choose the system of the typed coordinates; points are transformed to the layer CRS.
- **Clipboard:** paste `Y X`, `No Y X Z`, or `latitude, longitude` (geographic CRS).
- **Permanent layer:** points are stored in `nokta_at.gpkg` next to the project, or in the QGIS profile folder if the project has not been saved.

## Usage

1. Open **Vector › Nokta At**, the toolbar button, or press `Ctrl+Alt+N`.
2. Type Y (easting) and X (northing); `Enter` moves to the next field.
3. Add a note and press `Enter` (or `Ctrl+Enter` from any field).

Requires QGIS 3.34 or later (Qt5 and Qt6 / QGIS 4). The user interface is currently in Turkish.

## License

GNU General Public License v2 or later. See [LICENSE](LICENSE).

© Bilgehan Çetinkaya
