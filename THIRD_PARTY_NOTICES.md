# Third-Party Notices & Clean-Room IP Compliance

Hierarchical Layer Packager is developed in a 100% clean-room engineering environment by Baran Adsuna.
It incorporates zero copied lines of code from third-party QGIS plugins, relying solely on official, publicly documented PyQGIS and Qt APIs (`qgis.core`, `qgis.gui`, `qgis.PyQt`).

## Attributions & Upstream Technologies
1. **QGIS (Quantum GIS)**:
   - License: GNU General Public License v2 (GPL-2.0).
   - Website: https://qgis.org
   - Used for core geospatial geometry, layer tree data structures (`QgsLayerTreeGroup`, `QgsLayerTreeLayer`), vector file writing (`QgsVectorFileWriter`), and custom drop handling (`QgsCustomDropHandler`).

2. **Qt Framework (via PyQt / qgis.PyQt)**:
   - License: LGPLv3 / GPLv2 / Commercial.
   - Website: https://www.qt.io
   - Used for `QTreeWidget`, `QDialog`, `QSplitter`, and drag-and-drop event pipelines.

3. **OGC GeoPackage Standard**:
   - Specification: Open Geospatial Consortium (OGC) Standard 12-128r14.
   - Website: https://www.geopackage.org
   - SQLite-based container format for open spatial data interchange.
