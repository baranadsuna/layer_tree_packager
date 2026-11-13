# -*- coding: utf-8 -*-
"""
Hierarchical Layer Packager - Custom Drop Handler
==================================================
Intercepts drag-and-drop actions in QGIS. When a GeoPackage created by
Hierarchical Layer Packager is dropped into QGIS canvas or layer tree,
it automatically reconstructs the full group tree, layer order, and QML styles.

Author: Baran Adsuna (https://github.com/baranadsuna)
"""

import os
from typing import Optional

from qgis.core import Qgis, QgsMessageLog, QgsProject
from qgis.gui import QgisInterface, QgsCustomDropHandler
from qgis.PyQt.QtCore import QMimeData

from .packager_engine import PLUGIN_TAG, PackagerEngine


class HierarchicalPackageDropHandler(QgsCustomDropHandler):
    """Intercepts dropped .gpkg files and automatically restores layer hierarchy and styles."""

    def __init__(self, iface: Optional[QgisInterface] = None):
        super().__init__()
        self.iface = iface

    def canHandleMimeData(self, mime_data: QMimeData) -> bool:
        """Quickly checks if mime data contains a hierarchical .gpkg file."""
        if not mime_data.hasUrls():
            return False
        for url in mime_data.urls():
            local_path = url.toLocalFile()
            if local_path and local_path.lower().endswith(".gpkg"):
                # Fast check for hierarchy table
                meta = PackagerEngine.inspect_gpkg_hierarchy(local_path)
                if meta:
                    return True
        return False

    def handleFileDrop(self, file_path: str) -> bool:
        """Handles dropped file on QGIS canvas or layer tree.
        
        Returns True if the file was handled as a hierarchical package,
        or False to let default QGIS handlers process it.
        """
        if not file_path or not file_path.lower().endswith(".gpkg"):
            return False

        if not os.path.exists(file_path):
            return False

        # Check if the GeoPackage contains our layer tree hierarchy table
        meta = PackagerEngine.inspect_gpkg_hierarchy(file_path)
        if not meta:
            # Regular GeoPackage without hierarchy metadata; let QGIS handle it natively
            return False

        try:
            filename = os.path.basename(file_path)
            QgsMessageLog.logMessage(
                f"Hierarchical GeoPackage detected: '{filename}'. Reconstructing layer tree...",
                PLUGIN_TAG,
                Qgis.MessageLevel.Info,
            )

            res = PackagerEngine.import_hierarchy_from_gpkg(
                gpkg_path=file_path,
                project=QgsProject.instance(),
            )

            if self.iface and hasattr(self.iface, "messageBar"):
                layer_cnt = res.get("layer_count", 0)
                grp_cnt = res.get("group_count", 0)
                crs_auth = res.get("crs", "EPSG:5253")
                msg = (
                    f"Successfully restored <b>{layer_cnt}</b> layers across <b>{grp_cnt}</b> groups "
                    f"from <i>{filename}</i> with exact hierarchy, styling, and order ({crs_auth})."
                )
                self.iface.messageBar().pushSuccess("Hierarchical Layer Packager", msg)

            return True

        except Exception as exc:
            QgsMessageLog.logMessage(
                f"Error restoring hierarchical GeoPackage drop: {exc}",
                PLUGIN_TAG,
                Qgis.MessageLevel.Critical,
            )
            if self.iface and hasattr(self.iface, "messageBar"):
                self.iface.messageBar().pushCritical(
                    "Hierarchical Layer Packager Error",
                    f"Failed to restore hierarchy from {os.path.basename(file_path)}: {exc}",
                )
            return False
