# -*- coding: utf-8 -*-
"""
Hierarchical Layer Packager - Interactive Layer Tree Packaging Dialog
=====================================================================
Provides an intuitive GUI to visually inspect, re-order, group, and select layers,
then export them into a single GeoPackage with full QML styles and group hierarchy.

Features:
- Dynamic Multilingual Localization (English, Turkish, German, French, Spanish, Portuguese)
- Sleek Aesthetic Logo & Modern Header UI
- Interactive Drag-and-Drop Tree Organizer
- EPSG:5253 Planning Standard Enforcement

Author: Baran Adsuna (https://github.com/baranadsuna)
"""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from qgis.core import (
    Qgis,
    QgsApplication,
    QgsCoordinateReferenceSystem,
    QgsLayerTreeGroup,
    QgsLayerTreeLayer,
    QgsLayerTreeNode,
    QgsMapLayer,
    QgsProject,
    QgsSettings,
    QgsVectorLayer,
    QgsWkbTypes,
)
from qgis.gui import QgisInterface
from qgis.PyQt import QtCore, QtGui, QtWidgets
from qgis.PyQt.QtCore import Qt, QSize
from qgis.PyQt.QtGui import QColor, QFont, QIcon, QPixmap
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSplitter,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from .i18n import DEFAULT_LANG, LANGUAGES, get_text
from .packager_engine import PLUGIN_TAG, PackagerEngine


class HierarchicalPackagerDialog(QDialog):
    """Main dialog for organizing layer hierarchy and packaging into GeoPackage."""

    def __init__(self, iface: Optional[QgisInterface] = None, parent=None):
        super().__init__(parent)
        self.iface = iface
        self.project = QgsProject.instance()

        # Load saved language preference or default
        settings = QgsSettings()
        saved_lang = settings.value("layer_tree_packager/language", DEFAULT_LANG)
        if saved_lang not in LANGUAGES:
            saved_lang = DEFAULT_LANG
        self.current_lang = saved_lang

        self.resize(1040, 700)
        self.setMinimumSize(880, 580)

        self._init_ui()
        self._apply_language(self.current_lang)
        self._populate_tree_from_project()
        self._update_summary()

    def t(self, key: str, *args) -> str:
        """Helper to get translated text in current language."""
        return get_text(key, self.current_lang, *args)

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(10)

        # -------------------------------------------------------------
        # Header Title Banner with Aesthetic Logo and Language Switcher
        # -------------------------------------------------------------
        header_frame = QFrame()
        header_frame.setFrameShape(QFrame.Shape.StyledPanel)
        header_frame.setStyleSheet(
            """
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0b1329, stop:0.5 #0f2647, stop:1 #1e3a8a);
                border-radius: 8px;
                padding: 10px;
            }
            QLabel {
                color: #ffffff;
            }
            """
        )
        header_layout = QHBoxLayout(header_frame)
        header_layout.setContentsMargins(12, 8, 12, 8)
        header_layout.setSpacing(14)

        # 1. Logo Display
        self.logo_lbl = QLabel()
        self.logo_lbl.setFixedSize(58, 58)
        self.logo_lbl.setStyleSheet("background: transparent;")
        
        icon_path = os.path.join(os.path.dirname(__file__), "icon.png")
        if os.path.exists(icon_path):
            pix = QPixmap(icon_path).scaled(58, 58, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            self.logo_lbl.setPixmap(pix)
        header_layout.addWidget(self.logo_lbl)

        # 2. Title & Description
        title_vbox = QVBoxLayout()
        title_vbox.setSpacing(3)
        self.title_lbl = QLabel()
        title_lbl_font = QFont("Segoe UI", 13)
        title_lbl_font.setBold(True)
        self.title_lbl.setFont(title_lbl_font)
        self.title_lbl.setStyleSheet("color: #38bdf8;")

        self.desc_lbl = QLabel()
        self.desc_lbl.setStyleSheet("color: #cbd5e1; font-size: 11px;")
        self.desc_lbl.setWordWrap(True)

        title_vbox.addWidget(self.title_lbl)
        title_vbox.addWidget(self.desc_lbl)
        header_layout.addLayout(title_vbox, stretch=1)

        # 3. Language Selector
        lang_vbox = QVBoxLayout()
        lang_vbox.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        lang_vbox.setSpacing(4)

        self.lang_title_lbl = QLabel("Language / Dil:")
        self.lang_title_lbl.setStyleSheet("color: #94a3b8; font-size: 11px; font-weight: bold;")
        self.lang_combo = QComboBox()
        self.lang_combo.setFixedWidth(135)
        self.lang_combo.setStyleSheet(
            """
            QComboBox {
                background-color: #1e293b;
                color: #f8fafc;
                border: 1px solid #38bdf8;
                border-radius: 4px;
                padding: 4px 8px;
                font-weight: 600;
            }
            QComboBox QAbstractItemView {
                background-color: #0f172a;
                color: #f8fafc;
                selection-background-color: #0284c7;
            }
            """
        )

        for code, info in LANGUAGES.items():
            self.lang_combo.addItem(f"{info['flag']} {info['native']}", code)

        # Set active language index
        idx = self.lang_combo.findData(self.current_lang)
        if idx >= 0:
            self.lang_combo.setCurrentIndex(idx)
        self.lang_combo.currentIndexChanged.connect(self._on_language_changed)

        lang_vbox.addWidget(self.lang_title_lbl)
        lang_vbox.addWidget(self.lang_combo)
        header_layout.addLayout(lang_vbox)

        main_layout.addWidget(header_frame)

        # -------------------------------------------------------------
        # Splitter: Left (Tree Organizer) vs Right (Settings & Export)
        # -------------------------------------------------------------
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left Panel: Tree Organizer
        left_widget = QFrame()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(6)

        tree_header_layout = QHBoxLayout()
        self.tree_title = QLabel()
        tree_title_font = QFont("Segoe UI", 10)
        tree_title_font.setBold(True)
        self.tree_title.setFont(tree_title_font)
        tree_header_layout.addWidget(self.tree_title)
        tree_header_layout.addStretch()

        left_layout.addLayout(tree_header_layout)

        # Tree Action Toolbar
        tb_layout = QHBoxLayout()
        tb_layout.setSpacing(4)

        self.btn_move_up = QPushButton()
        self.btn_move_up.clicked.connect(self._move_item_up)

        self.btn_move_down = QPushButton()
        self.btn_move_down.clicked.connect(self._move_item_down)

        self.btn_add_group = QPushButton()
        self.btn_add_group.clicked.connect(self._add_new_group)

        self.btn_remove = QPushButton()
        self.btn_remove.clicked.connect(self._remove_selected_item)

        self.btn_select_all = QPushButton()
        self.btn_select_all.clicked.connect(lambda: self._set_all_checked(True))

        self.btn_deselect_all = QPushButton()
        self.btn_deselect_all.clicked.connect(lambda: self._set_all_checked(False))

        self.btn_reload = QPushButton()
        self.btn_reload.clicked.connect(self._populate_tree_from_project)

        tb_layout.addWidget(self.btn_move_up)
        tb_layout.addWidget(self.btn_move_down)
        tb_layout.addWidget(self.btn_add_group)
        tb_layout.addWidget(self.btn_remove)
        tb_layout.addWidget(self.btn_select_all)
        tb_layout.addWidget(self.btn_deselect_all)
        tb_layout.addWidget(self.btn_reload)

        left_layout.addLayout(tb_layout)

        # Tree Widget
        self.tree_widget = QTreeWidget()
        self.tree_widget.setColumnWidth(0, 310)
        self.tree_widget.setColumnWidth(1, 95)
        self.tree_widget.setColumnWidth(2, 70)
        self.tree_widget.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.tree_widget.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.tree_widget.setDragEnabled(True)
        self.tree_widget.setAcceptDrops(True)
        self.tree_widget.setDropIndicatorShown(True)
        self.tree_widget.itemChanged.connect(self._on_tree_item_changed)

        left_layout.addWidget(self.tree_widget)
        splitter.addWidget(left_widget)

        # Right Panel: Export Settings & Execution
        right_widget = QFrame()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(6, 0, 0, 0)
        right_layout.setSpacing(10)

        # Destination GeoPackage GroupBox
        self.dest_gb = QGroupBox()
        dest_layout = QVBoxLayout(self.dest_gb)
        dest_layout.setSpacing(6)

        dest_file_layout = QHBoxLayout()
        self.path_edit = QLineEdit()
        default_path = self._get_default_gpkg_path()
        self.path_edit.setText(default_path)

        self.btn_browse = QPushButton()
        self.btn_browse.clicked.connect(self._browse_destination)
        dest_file_layout.addWidget(self.path_edit)
        dest_file_layout.addWidget(self.btn_browse)
        dest_layout.addLayout(dest_file_layout)

        self.cb_overwrite = QCheckBox()
        self.cb_overwrite.setChecked(True)
        dest_layout.addWidget(self.cb_overwrite)

        right_layout.addWidget(self.dest_gb)

        # Packaging Options GroupBox
        self.opts_gb = QGroupBox()
        opts_layout = QVBoxLayout(self.opts_gb)
        opts_layout.setSpacing(6)

        # CRS Combobox
        crs_layout = QHBoxLayout()
        self.crs_lbl = QLabel()
        self.combo_crs = QComboBox()
        crs_layout.addWidget(self.crs_lbl)
        crs_layout.addWidget(self.combo_crs)
        opts_layout.addLayout(crs_layout)

        self.cb_save_styles = QCheckBox()
        self.cb_save_styles.setChecked(True)
        opts_layout.addWidget(self.cb_save_styles)

        self.cb_embed_project = QCheckBox()
        self.cb_embed_project.setChecked(True)
        opts_layout.addWidget(self.cb_embed_project)

        self.cb_preserve_states = QCheckBox()
        self.cb_preserve_states.setChecked(True)
        opts_layout.addWidget(self.cb_preserve_states)

        self.cb_save_qlr = QCheckBox()
        self.cb_save_qlr.setChecked(False)
        opts_layout.addWidget(self.cb_save_qlr)

        right_layout.addWidget(self.opts_gb)

        # Live Summary Card
        self.summary_gb = QGroupBox()
        summary_layout = QVBoxLayout(self.summary_gb)
        summary_layout.setSpacing(4)

        self.lbl_summary_layers = QLabel()
        self.lbl_summary_groups = QLabel()
        self.lbl_summary_status = QLabel()
        self.lbl_summary_status.setStyleSheet("color: #0284c7; font-weight: bold;")

        summary_layout.addWidget(self.lbl_summary_layers)
        summary_layout.addWidget(self.lbl_summary_groups)
        summary_layout.addWidget(self.lbl_summary_status)
        right_layout.addWidget(self.summary_gb)

        # Edit Mode Warning Callout Card
        self.edit_warning_frame = QFrame()
        self.edit_warning_frame.setFrameShape(QFrame.Shape.StyledPanel)
        self.edit_warning_frame.setStyleSheet(
            """
            QFrame {
                background-color: rgba(239, 68, 68, 0.16);
                border: 1px solid #ef4444;
                border-radius: 6px;
                padding: 6px 10px;
            }
            QLabel {
                color: #fca5a5;
                font-size: 11px;
                font-weight: 600;
            }
            """
        )
        warning_layout = QHBoxLayout(self.edit_warning_frame)
        warning_layout.setContentsMargins(6, 4, 6, 4)
        warning_layout.setSpacing(8)
        self.edit_warning_icon = QLabel("⚠️")
        self.edit_warning_icon.setStyleSheet("font-size: 15px;")
        self.edit_warning_lbl = QLabel()
        self.edit_warning_lbl.setWordWrap(True)
        warning_layout.addWidget(self.edit_warning_icon)
        warning_layout.addWidget(self.edit_warning_lbl, stretch=1)
        right_layout.addWidget(self.edit_warning_frame)
        self.edit_warning_frame.hide()

        # Progress Bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setStyleSheet(
            """
            QProgressBar {
                border: 1px solid #94a3b8;
                border-radius: 4px;
                text-align: center;
                height: 20px;
            }
            QProgressBar::chunk {
                background-color: #0284c7;
                border-radius: 3px;
            }
            """
        )
        right_layout.addWidget(self.progress_bar)

        right_layout.addStretch()

        # Action Buttons
        btn_action_layout = QHBoxLayout()
        btn_action_layout.setSpacing(8)

        self.btn_import_manual = QPushButton()
        self.btn_import_manual.clicked.connect(self._import_packaged_gpkg_dialog)

        self.btn_export = QPushButton()
        self.btn_export.setFixedHeight(38)
        btn_font = QFont("Segoe UI", 10)
        btn_font.setBold(True)
        self.btn_export.setFont(btn_font)
        self.btn_export.setStyleSheet(
            """
            QPushButton {
                background-color: #0284c7;
                color: #ffffff;
                border-radius: 6px;
                padding: 6px 16px;
            }
            QPushButton:hover {
                background-color: #0369a1;
            }
            QPushButton:pressed {
                background-color: #075985;
            }
            QPushButton:disabled {
                background-color: #94a3b8;
            }
            """
        )
        self.btn_export.clicked.connect(self._execute_export)

        self.btn_close = QPushButton()
        self.btn_close.clicked.connect(self.reject)

        btn_action_layout.addWidget(self.btn_import_manual)
        btn_action_layout.addStretch()
        btn_action_layout.addWidget(self.btn_export)
        btn_action_layout.addWidget(self.btn_close)

        right_layout.addLayout(btn_action_layout)
        splitter.addWidget(right_widget)

        # Splitter proportions
        splitter.setStretchFactor(0, 6)
        splitter.setStretchFactor(1, 5)
        main_layout.addWidget(splitter)

    def _apply_language(self, lang: str):
        """Applies translations to all widgets dynamically."""
        self.current_lang = lang

        # Save preference
        QgsSettings().setValue("layer_tree_packager/language", lang)

        # Window & Header
        self.setWindowTitle(self.t("dialog_title"))
        self.title_lbl.setText(self.t("header_title"))
        self.desc_lbl.setText(self.t("header_desc"))
        self.lang_title_lbl.setText(self.t("lang_label"))

        # Left Panel
        self.tree_title.setText(self.t("tree_title"))
        self.btn_move_up.setText(self.t("btn_move_up"))
        self.btn_move_up.setToolTip(self.t("btn_move_up_tip"))
        self.btn_move_down.setText(self.t("btn_move_down"))
        self.btn_move_down.setToolTip(self.t("btn_move_down_tip"))
        self.btn_add_group.setText(self.t("btn_add_group"))
        self.btn_add_group.setToolTip(self.t("btn_add_group_tip"))
        self.btn_remove.setText(self.t("btn_remove"))
        self.btn_remove.setToolTip(self.t("btn_remove_tip"))
        self.btn_select_all.setText(self.t("btn_select_all"))
        self.btn_select_all.setToolTip(self.t("btn_select_all_tip"))
        self.btn_deselect_all.setText(self.t("btn_deselect_all"))
        self.btn_deselect_all.setToolTip(self.t("btn_deselect_all_tip"))
        self.btn_reload.setText(self.t("btn_reload"))
        self.btn_reload.setToolTip(self.t("btn_reload_tip"))

        # Tree headers
        self.tree_widget.setHeaderLabels([
            self.t("col_name"),
            self.t("col_type"),
            self.t("col_features")
        ])

        # Right Panel: Destination
        self.dest_gb.setTitle(self.t("dest_group"))
        self.path_edit.setPlaceholderText(self.t("dest_placeholder"))
        self.btn_browse.setText(self.t("btn_browse"))
        self.cb_overwrite.setText(self.t("cb_overwrite"))

        # Right Panel: Options
        self.opts_gb.setTitle(self.t("opts_group"))
        self.crs_lbl.setText(self.t("target_crs"))

        # Update CRS combo items while preserving current selection
        curr_crs_data = self.combo_crs.currentData() if self.combo_crs.count() > 0 else "EPSG:5253"
        self.combo_crs.blockSignals(True)
        self.combo_crs.clear()
        self.combo_crs.addItem(self.t("crs_standard"), "EPSG:5253")
        proj_crs = self.project.crs().authid()
        if proj_crs != "EPSG:5253":
            self.combo_crs.addItem(self.t("crs_project", proj_crs), proj_crs)
        self.combo_crs.addItem(self.t("crs_native"), "NATIVE")
        idx = self.combo_crs.findData(curr_crs_data)
        if idx >= 0:
            self.combo_crs.setCurrentIndex(idx)
        self.combo_crs.blockSignals(False)

        self.cb_save_styles.setText(self.t("cb_save_styles"))
        self.cb_embed_project.setText(self.t("cb_embed_project"))
        self.cb_preserve_states.setText(self.t("cb_preserve_states"))
        self.cb_save_qlr.setText(self.t("cb_save_qlr"))

        # Summary & Actions
        self.summary_gb.setTitle(self.t("summary_group"))
        self.edit_warning_lbl.setText(self.t("editing_warning_banner"))
        self.btn_import_manual.setText(self.t("btn_import_manual"))
        self.btn_import_manual.setToolTip(self.t("btn_import_manual_tip"))
        self.btn_export.setText(self.t("btn_export"))
        self.btn_close.setText(self.t("btn_close"))

        self._update_summary()

    def _on_language_changed(self, index: int):
        code = self.lang_combo.itemData(index)
        if code and code in LANGUAGES:
            self._apply_language(code)

    def _get_default_gpkg_path(self) -> str:
        desktop_dir = os.path.join(os.path.expanduser("~"), "Desktop")
        proj_file = self.project.fileName()
        if proj_file:
            proj_name = Path(proj_file).stem
            proj_dir = os.path.dirname(proj_file)
            return os.path.join(proj_dir, f"{proj_name}_packaged.gpkg")
        elif os.path.exists(desktop_dir):
            return os.path.join(desktop_dir, "qgis_packaged_layers.gpkg")
        return os.path.join(os.path.expanduser("~"), "qgis_packaged_layers.gpkg")

    def _browse_destination(self):
        curr = self.path_edit.text().strip()
        init_dir = os.path.dirname(curr) if curr else os.path.expanduser("~")
        path, _ = QFileDialog.getSaveFileName(
            self,
            self.t("dest_group"),
            init_dir,
            "GeoPackage Files (*.gpkg *.GPKG);;All Files (*.*)",
        )
        if path:
            if not path.lower().endswith(".gpkg"):
                path += ".gpkg"
            self.path_edit.setText(path)

    def _populate_tree_from_project(self):
        self.tree_widget.blockSignals(True)
        self.tree_widget.clear()

        root = self.project.layerTreeRoot()

        def add_node(qgs_node: QgsLayerTreeNode, parent_item: Optional[QTreeWidgetItem]):
            if isinstance(qgs_node, QgsLayerTreeGroup):
                item = QTreeWidgetItem(parent_item if parent_item else self.tree_widget)
                item.setText(0, qgs_node.name())
                item.setText(1, self.t("type_group"))
                item.setText(2, "")
                item.setIcon(0, QgsApplication.getThemeIcon("mIconFolder.svg"))
                item.setFlags(
                    item.flags()
                    | Qt.ItemFlag.ItemIsUserCheckable
                    | Qt.ItemFlag.ItemIsDragEnabled
                    | Qt.ItemFlag.ItemIsDropEnabled
                )
                item.setCheckState(0, Qt.CheckState.Checked if qgs_node.itemVisibilityChecked() else Qt.CheckState.Unchecked)
                item.setData(0, Qt.ItemDataRole.UserRole, {"type": "group", "name": qgs_node.name()})
                item.setExpanded(qgs_node.isExpanded())

                for child in qgs_node.children():
                    add_node(child, item)

            elif isinstance(qgs_node, QgsLayerTreeLayer):
                lyr = qgs_node.layer()
                if lyr is None:
                    return

                item = QTreeWidgetItem(parent_item if parent_item else self.tree_widget)
                item.setText(0, qgs_node.name())

                icon = QIcon()
                geom_type_key = "type_table"
                feat_count_str = ""

                if isinstance(lyr, QgsVectorLayer):
                    gtype = lyr.geometryType()
                    if gtype == QgsWkbTypes.GeometryType.PolygonGeometry:
                        geom_type_key = "type_polygon"
                        icon = QgsApplication.getThemeIcon("mIconPolygonLayer.svg")
                    elif gtype == QgsWkbTypes.GeometryType.LineGeometry:
                        geom_type_key = "type_line"
                        icon = QgsApplication.getThemeIcon("mIconLineLayer.svg")
                    elif gtype == QgsWkbTypes.GeometryType.PointGeometry:
                        geom_type_key = "type_point"
                        icon = QgsApplication.getThemeIcon("mIconPointLayer.svg")
                    else:
                        geom_type_key = "type_table"
                        icon = QgsApplication.getThemeIcon("mIconTableLayer.svg")
                    feat_count_str = str(lyr.featureCount())
                else:
                    geom_type_key = "type_raster"
                    icon = QgsApplication.getThemeIcon("mIconRaster.svg")

                item.setText(1, self.t(geom_type_key))
                item.setText(2, feat_count_str)
                item.setIcon(0, icon)

                # Check if layer is currently in edit mode
                if hasattr(lyr, "isEditable") and lyr.isEditable():
                    item.setText(1, f"{self.t(geom_type_key)} ✏️")
                    item.setToolTip(0, self.t("editing_warning_banner"))
                    item.setToolTip(1, self.t("editing_warning_banner"))
                    item.setForeground(0, QtGui.QBrush(QColor("#f87171")))
                    item.setForeground(1, QtGui.QBrush(QColor("#f87171")))

                item.setFlags(
                    item.flags()
                    | Qt.ItemFlag.ItemIsUserCheckable
                    | Qt.ItemFlag.ItemIsDragEnabled
                )
                item.setCheckState(0, Qt.CheckState.Checked if qgs_node.itemVisibilityChecked() else Qt.CheckState.Unchecked)
                item.setData(
                    0,
                    Qt.ItemDataRole.UserRole,
                    {
                        "type": "layer",
                        "layer_id": lyr.id(),
                        "name": qgs_node.name(),
                        "geom_type": geom_type_key,
                    },
                )

        for child_node in root.children():
            add_node(child_node, None)

        self.tree_widget.blockSignals(False)
        self._update_summary()

    def _on_tree_item_changed(self, item: QTreeWidgetItem, column: int):
        if column == 0:
            state = item.checkState(0)
            self.tree_widget.blockSignals(True)
            self._set_children_check_state(item, state)
            self.tree_widget.blockSignals(False)
            self._update_summary()

    def _set_children_check_state(self, parent_item: QTreeWidgetItem, state: Qt.CheckState):
        for i in range(parent_item.childCount()):
            child = parent_item.child(i)
            child.setCheckState(0, state)
            self._set_children_check_state(child, state)

    def _set_all_checked(self, checked: bool):
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        self.tree_widget.blockSignals(True)
        root = self.tree_widget.invisibleRootItem()
        for i in range(root.childCount()):
            item = root.child(i)
            item.setCheckState(0, state)
            self._set_children_check_state(item, state)
        self.tree_widget.blockSignals(False)
        self._update_summary()

    def _move_item_up(self):
        item = self.tree_widget.currentItem()
        if not item:
            return
        parent = item.parent()
        target = parent if parent else self.tree_widget.invisibleRootItem()
        idx = target.indexOfChild(item)
        if idx > 0:
            target.takeChild(idx)
            target.insertChild(idx - 1, item)
            self.tree_widget.setCurrentItem(item)

    def _move_item_down(self):
        item = self.tree_widget.currentItem()
        if not item:
            return
        parent = item.parent()
        target = parent if parent else self.tree_widget.invisibleRootItem()
        idx = target.indexOfChild(item)
        if idx < target.childCount() - 1:
            target.takeChild(idx)
            target.insertChild(idx + 1, item)
            self.tree_widget.setCurrentItem(item)

    def _add_new_group(self):
        text, ok = QtWidgets.QInputDialog.getText(
            self, self.t("new_group_title"), self.t("new_group_prompt"), QLineEdit.EchoMode.Normal, "New Group"
        )
        if ok and text.strip():
            selected = self.tree_widget.currentItem()
            parent = selected if (selected and selected.text(1) == self.t("type_group")) else (selected.parent() if selected else None)
            target = parent if parent else self.tree_widget.invisibleRootItem()

            item = QTreeWidgetItem(target)
            item.setText(0, text.strip())
            item.setText(1, self.t("type_group"))
            item.setIcon(0, QgsApplication.getThemeIcon("mIconFolder.svg"))
            item.setFlags(
                item.flags()
                | Qt.ItemFlag.ItemIsUserCheckable
                | Qt.ItemFlag.ItemIsDragEnabled
                | Qt.ItemFlag.ItemIsDropEnabled
            )
            item.setCheckState(0, Qt.CheckState.Checked)
            item.setData(0, Qt.ItemDataRole.UserRole, {"type": "group", "name": text.strip()})
            item.setExpanded(True)
            self._update_summary()

    def _remove_selected_item(self):
        item = self.tree_widget.currentItem()
        if not item:
            return
        parent = item.parent()
        target = parent if parent else self.tree_widget.invisibleRootItem()
        idx = target.indexOfChild(item)
        target.takeChild(idx)
        self._update_summary()

    def _get_selected_items_and_tree(self) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        layer_items = []

        def parse_item(item: QTreeWidgetItem) -> Optional[Dict[str, Any]]:
            if item.checkState(0) == Qt.CheckState.Unchecked:
                return None

            data = item.data(0, Qt.ItemDataRole.UserRole)
            if not data:
                return None

            item_type = data.get("type")
            if item_type == "group":
                children = []
                for i in range(item.childCount()):
                    ch = parse_item(item.child(i))
                    if ch:
                        children.append(ch)
                return {
                    "type": "group",
                    "name": item.text(0),
                    "expanded": item.isExpanded(),
                    "visible": True,
                    "children": children,
                }

            elif item_type == "layer":
                lyr_id = data.get("layer_id")
                lyr = self.project.mapLayer(lyr_id)
                if lyr and isinstance(lyr, QgsVectorLayer):
                    layer_items.append({
                        "layer": lyr,
                        "name": item.text(0),
                        "layer_id": lyr_id,
                        "geom_type": data.get("geom_type"),
                    })
                    return {
                        "type": "layer",
                        "layer_id": lyr_id,
                        "name": item.text(0),
                        "geom_type": data.get("geom_type"),
                        "visible": True,
                        "expanded": item.isExpanded(),
                        "opacity": lyr.opacity() if hasattr(lyr, "opacity") else 1.0,
                    }
            return None

        root_children = []
        root = self.tree_widget.invisibleRootItem()
        for i in range(root.childCount()):
            node = parse_item(root.child(i))
            if node:
                root_children.append(node)

        tree_dict = {
            "version": "1.0.0",
            "crs": self.combo_crs.currentData(),
            "root": {
                "type": "group",
                "name": "",
                "expanded": True,
                "visible": True,
                "children": root_children,
            },
        }

        return layer_items, tree_dict

    def _update_summary(self):
        layer_items, tree_dict = self._get_selected_items_and_tree()
        grp_cnt = PackagerEngine._count_groups(tree_dict.get("root", {}))
        self.lbl_summary_layers.setText(self.t("summary_layers", len(layer_items)))
        self.lbl_summary_groups.setText(self.t("summary_groups", grp_cnt))

        # Check for any selected layer in edit mode
        editable_layers = [
            item["name"]
            for item in layer_items
            if hasattr(item["layer"], "isEditable") and item["layer"].isEditable()
        ]

        if editable_layers:
            self.edit_warning_frame.show()
            self.edit_warning_lbl.setText(self.t("editing_warning_banner"))
            self.lbl_summary_status.setText(f"{self.t('editing_active_title')}: {', '.join(editable_layers)}")
            self.lbl_summary_status.setStyleSheet("color: #ef4444; font-weight: bold;")
            self.btn_export.setEnabled(False)
        else:
            self.edit_warning_frame.hide()
            if not layer_items:
                self.lbl_summary_status.setText(self.t("status_select_one"))
                self.lbl_summary_status.setStyleSheet("color: #ef4444; font-weight: bold;")
                self.btn_export.setEnabled(False)
            else:
                self.lbl_summary_status.setText(self.t("status_ready"))
                self.lbl_summary_status.setStyleSheet("color: #10b981; font-weight: bold;")
                self.btn_export.setEnabled(True)

    def _execute_export(self):
        target_path = self.path_edit.text().strip()
        if not target_path:
            QMessageBox.warning(self, self.t("invalid_path_title"), self.t("invalid_path_msg"))
            return

        if not target_path.lower().endswith(".gpkg"):
            target_path += ".gpkg"
            self.path_edit.setText(target_path)

        layer_items, tree_dict = self._get_selected_items_and_tree()
        if not layer_items:
            QMessageBox.warning(self, self.t("no_layers_title"), self.t("no_layers_msg"))
            return

        # Safeguard: Block packaging if any selected layer is actively in edit mode
        editable_layers = [
            item["name"]
            for item in layer_items
            if hasattr(item["layer"], "isEditable") and item["layer"].isEditable()
        ]
        if editable_layers:
            list_str = "\n".join([f"• {name}" for name in editable_layers])
            QMessageBox.warning(
                self,
                self.t("editing_active_title"),
                self.t("editing_active_msg", list_str),
            )
            return

        if os.path.exists(target_path) and not self.cb_overwrite.isChecked():
            res = QMessageBox.question(
                self,
                self.t("file_exists_title"),
                self.t("file_exists_msg", os.path.basename(target_path)),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if res != QMessageBox.StandardButton.Yes:
                return

        target_crs = self.combo_crs.currentData()
        save_styles = self.cb_save_styles.isChecked()
        embed_proj = self.cb_embed_project.isChecked()
        save_qlr = self.cb_save_qlr.isChecked()
        overwrite = self.cb_overwrite.isChecked()

        self.btn_export.setEnabled(False)
        self.progress_bar.setValue(0)
        self.lbl_summary_status.setText(self.t("status_in_progress"))
        self.lbl_summary_status.setStyleSheet("color: #0284c7; font-weight: bold;")

        def update_prog(pct: int, msg: str):
            self.progress_bar.setValue(pct)
            self.lbl_summary_status.setText(msg)
            QgsApplication.processEvents()

        try:
            res = PackagerEngine.export_package(
                target_gpkg=target_path,
                tree_dict=tree_dict,
                layer_items=layer_items,
                target_crs_authid=target_crs,
                save_styles=save_styles,
                embed_project=embed_proj,
                save_qlr=save_qlr,
                overwrite=overwrite,
                transform_context=self.project.transformContext(),
                progress_cb=update_prog,
            )

            success_msg = (
                f"<h3>{self.t('success_heading')}</h3>"
                f"<p><b>{self.t('success_file')}</b> {target_path}</p>"
                f"<p><b>{self.t('success_layers')}</b> {res['layer_count']}<br>"
                f"<b>{self.t('success_groups')}</b> {res['group_count']}<br>"
                f"<b>{self.t('success_size')}</b> {res['file_size_mb']} MB<br>"
                f"<b>{self.t('success_crs')}</b> {res['crs']}</p>"
                f"<p><i>{self.t('success_drop_hint')}</i></p>"
            )

            box = QMessageBox(self)
            box.setWindowTitle(self.t("success_title"))
            box.setText(success_msg)
            box.setIcon(QMessageBox.Icon.Information)
            btn_folder = box.addButton(self.t("btn_open_folder"), QMessageBox.ButtonRole.ActionRole)
            btn_ok = box.addButton(QMessageBox.StandardButton.Ok)

            box.exec()
            if box.clickedButton() == btn_folder:
                folder = os.path.dirname(os.path.abspath(target_path))
                if os.path.exists(folder):
                    os.startfile(folder)

            if self.iface and hasattr(self.iface, "messageBar"):
                self.iface.messageBar().pushSuccess(
                    "Hierarchical Layer Packager",
                    f"Successfully created '{os.path.basename(target_path)}' with {res['layer_count']} layers and {res['group_count']} groups.",
                )

        except Exception as exc:
            QMessageBox.critical(self, "Packaging Error", f"An error occurred during packaging:\n\n{exc}")
            self.lbl_summary_status.setText(f"Error: {exc}")
            self.lbl_summary_status.setStyleSheet("color: #ef4444; font-weight: bold;")

        finally:
            self.btn_export.setEnabled(True)
            self.progress_bar.setValue(100)

    def _import_packaged_gpkg_dialog(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            self.t("btn_import_manual"),
            os.path.expanduser("~"),
            "GeoPackage Files (*.gpkg *.GPKG);;All Files (*.*)",
        )
        if not path:
            return

        try:
            res = PackagerEngine.import_hierarchy_from_gpkg(path, self.project)
            QMessageBox.information(
                self,
                self.t("import_success_title"),
                self.t("import_success_msg", res['layer_count'], res['group_count'], os.path.basename(path)),
            )
            self.accept()
        except Exception as exc:
            QMessageBox.critical(self, self.t("import_error_title"), self.t("import_error_msg", exc))
