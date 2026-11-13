# -*- coding: utf-8 -*-
"""
Hierarchical Layer Packager - Plugin Main Class
================================================
Manages QGIS GUI integration, menu actions, toolbar buttons,
and registers the Custom Drop Handler for instant drag-and-drop hierarchy restoration.

Author: Baran Adsuna (https://github.com/baranadsuna)
"""

import os
from typing import Optional

from qgis.core import Qgis, QgsMessageLog, QgsProject
from qgis.gui import QgisInterface
from qgis.PyQt.QtCore import QCoreApplication
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction, QFileDialog, QMessageBox

from .dialog import HierarchicalPackagerDialog
from .drop_handler import HierarchicalPackageDropHandler
from .packager_engine import PLUGIN_TAG, PackagerEngine


class HierarchicalLayerPackagerPlugin:
    """Main QGIS plugin class implementing GUI actions and drag-and-drop lifecycle."""

    def __init__(self, iface: QgisInterface):
        self.iface = iface
        self.plugin_dir = os.path.dirname(__file__)
        self.actions = []
        self.menu = "&Hierarchical Layer Packager"
        self.dialog: Optional[HierarchicalPackagerDialog] = None
        self.drop_handler = HierarchicalPackageDropHandler(self.iface)

    def tr(self, message: str) -> str:
        return QCoreApplication.translate("HierarchicalLayerPackager", message)

    def initGui(self):
        """Initializes plugin toolbar actions, menu items, and registers drop handler."""
        # 1. Register custom drop handler for drag-and-drop .gpkg files
        if hasattr(self.iface, "registerCustomDropHandler"):
            self.iface.registerCustomDropHandler(self.drop_handler)
            QgsMessageLog.logMessage(
                "HierarchicalPackageDropHandler registered successfully.",
                PLUGIN_TAG,
                Qgis.MessageLevel.Info,
            )

        # 2. Main Icon
        icon_path = os.path.join(self.plugin_dir, "icon.png")
        icon = QIcon(icon_path) if os.path.exists(icon_path) else QIcon()

        # 3. Primary Action: Open Packaging Dialog
        self.action_package = QAction(icon, self.tr("Hierarchical Layer Packager..."), self.iface.mainWindow())
        self.action_package.setToolTip(
            self.tr("Package layers into a GeoPackage with full group hierarchy, ordering, and styles")
        )
        self.action_package.triggered.connect(self.run_dialog)
        self.iface.addToolBarIcon(self.action_package)
        self.iface.addPluginToVectorMenu(self.menu, self.action_package)
        self.actions.append((self.action_package, "vector"))

        # 4. Secondary Action: Quick Import GeoPackage
        import_icon = QIcon(icon_path)
        self.action_import = QAction(import_icon, self.tr("Import Hierarchical GeoPackage..."), self.iface.mainWindow())
        self.action_import.setToolTip(self.tr("Import and restore a packaged GeoPackage with exact group tree and styles"))
        self.action_import.triggered.connect(self.run_quick_import)
        self.iface.addPluginToVectorMenu(self.menu, self.action_import)
        self.actions.append((self.action_import, "vector"))

    def unload(self):
        """Cleans up GUI actions, menu entries, and unregisters drop handler."""
        # 1. Unregister custom drop handler
        if hasattr(self.iface, "unregisterCustomDropHandler"):
            self.iface.unregisterCustomDropHandler(self.drop_handler)
            QgsMessageLog.logMessage(
                "HierarchicalPackageDropHandler unregistered cleanly.",
                PLUGIN_TAG,
                Qgis.MessageLevel.Info,
            )

        # 2. Remove actions and menu items
        for action, menu_type in self.actions:
            self.iface.removePluginVectorMenu(self.menu, action)
            self.iface.removeToolBarIcon(action)
        self.actions.clear()

        # 3. Clean up dialog
        if self.dialog:
            self.dialog.close()
            self.dialog = None

    def run_dialog(self):
        """Opens the Hierarchical Packager Dialog."""
        if not self.dialog:
            self.dialog = HierarchicalPackagerDialog(self.iface, self.iface.mainWindow())
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()

    def run_quick_import(self):
        """Allows direct selection and import of a hierarchical GeoPackage."""
        path, _ = QFileDialog.getOpenFileName(
            self.iface.mainWindow(),
            self.tr("Select Hierarchical GeoPackage to Import"),
            os.path.expanduser("~"),
            self.tr("GeoPackage Files (*.gpkg *.GPKG);;All Files (*.*)"),
        )
        if not path:
            return

        try:
            res = PackagerEngine.import_hierarchy_from_gpkg(path, QgsProject.instance())
            msg = (
                f"Successfully restored <b>{res['layer_count']}</b> layers across <b>{res['group_count']}</b> groups "
                f"from <i>{os.path.basename(path)}</i> with exact hierarchy, styling, and order!"
            )
            if hasattr(self.iface, "messageBar"):
                self.iface.messageBar().pushSuccess("Hierarchical Layer Packager", msg)
            else:
                QMessageBox.information(self.iface.mainWindow(), "Import Successful", msg)
        except Exception as exc:
            if hasattr(self.iface, "messageBar"):
                self.iface.messageBar().pushCritical(
                    "Hierarchical Layer Packager Error",
                    f"Failed to import hierarchical GeoPackage: {exc}",
                )
            else:
                QMessageBox.critical(self.iface.mainWindow(), "Import Error", str(exc))
