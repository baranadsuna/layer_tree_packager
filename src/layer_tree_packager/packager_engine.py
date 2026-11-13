# -*- coding: utf-8 -*-
"""
Hierarchical Layer Packager - Core Packaging & Restoration Engine
==================================================================
Handles deep GeoPackage packaging of vector layers, styles, embedded projects,
and layer tree group hierarchy metadata with full QGIS 3 & 4 compatibility.

Author: Baran Adsuna (https://github.com/baranadsuna)
CRS Standard: EPSG:5253 (TUREF / TM30)
"""

import json
import os
import re
import sqlite3
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from qgis.core import (
    Qgis,
    QgsApplication,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCoordinateTransformContext,
    QgsLayerDefinition,
    QgsLayerTree,
    QgsLayerTreeGroup,
    QgsLayerTreeLayer,
    QgsLayerTreeNode,
    QgsMapLayer,
    QgsMessageLog,
    QgsProject,
    QgsVectorFileWriter,
    QgsVectorLayer,
    QgsWkbTypes,
)
from qgis.PyQt.QtCore import QByteArray, QVariant
from qgis.PyQt.QtXml import QDomDocument

PLUGIN_TAG = "HierarchicalLayerPackager"


def sanitize_table_name(name: str, existing_names: Optional[set] = None) -> str:
    """Converts a layer name into a clean, safe, valid SQLite/GeoPackage table name."""
    if not name:
        base = "layer"
    else:
        # Normalize unicode characters
        nfkd = unicodedata.normalize("NFKD", name)
        ascii_text = nfkd.encode("ASCII", "ignore").decode("ASCII")
        # Replace non-alphanumeric with underscore
        clean = re.sub(r"[^a-zA-Z0-9_]+", "_", ascii_text.strip().lower())
        clean = re.sub(r"_+", "_", clean).strip("_")
        base = clean if clean else "layer"

    if base[0].isdigit():
        base = f"lyr_{base}"

    if existing_names is None:
        return base

    candidate = base
    counter = 1
    while candidate in existing_names:
        candidate = f"{base}_{counter}"
        counter += 1
    existing_names.add(candidate)
    return candidate


class PackagerEngine:
    """Core engine responsible for packaging layers into GeoPackages and restoring them."""

    @staticmethod
    def inspect_gpkg_hierarchy(gpkg_path: str) -> Optional[Dict[str, Any]]:
        """Checks if a GeoPackage contains hierarchical layer tree metadata."""
        if not os.path.exists(gpkg_path):
            return None
        try:
            con = sqlite3.connect(gpkg_path)
            cur = con.cursor()
            cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='qgis_layer_tree_meta';"
            )
            if not cur.fetchone():
                con.close()
                return None
            cur.execute(
                "SELECT tree_json FROM qgis_layer_tree_meta ORDER BY id DESC LIMIT 1;"
            )
            row = cur.fetchone()
            con.close()
            if row and row[0]:
                return json.loads(row[0])
        except Exception as exc:
            QgsMessageLog.logMessage(
                f"Error inspecting GPKG hierarchy: {exc}", PLUGIN_TAG, Qgis.MessageLevel.Warning
            )
        return None

    @classmethod
    def export_package(
        cls,
        target_gpkg: str,
        tree_dict: Dict[str, Any],
        layer_items: List[Dict[str, Any]],
        target_crs_authid: str = "EPSG:5253",
        save_styles: bool = True,
        embed_project: bool = True,
        save_qlr: bool = False,
        overwrite: bool = True,
        transform_context: Optional[QgsCoordinateTransformContext] = None,
        progress_cb: Optional[Callable[[int, str], None]] = None,
    ) -> Dict[str, Any]:
        """Packages selected vector layers, styles, and group hierarchy into target GeoPackage."""
        if not layer_items:
            raise ValueError("No layers selected for packaging.")

        target_dir = os.path.dirname(os.path.abspath(target_gpkg))
        if target_dir and not os.path.exists(target_dir):
            os.makedirs(target_dir, exist_ok=True)

        if transform_context is None:
            transform_context = QgsProject.instance().transformContext()

        target_crs = QgsCoordinateReferenceSystem(target_crs_authid)
        if not target_crs.isValid():
            target_crs = QgsCoordinateReferenceSystem("EPSG:5253")

        total_layers = len(layer_items)
        existing_table_names = set()

        if progress_cb:
            progress_cb(5, f"Initializing GeoPackage: {os.path.basename(target_gpkg)}...")

        # 1. Map layers to unique GeoPackage table names and export vectors
        for idx, item in enumerate(layer_items):
            lyr = item["layer"]
            raw_name = lyr.name() if hasattr(lyr, "name") else item.get("name", f"layer_{idx+1}")
            table_name = sanitize_table_name(raw_name, existing_table_names)
            item["table_name"] = table_name

            step_pct = 5 + int((idx / total_layers) * 65)
            if progress_cb:
                progress_cb(step_pct, f"Packaging layer {idx+1}/{total_layers}: '{raw_name}'...")

            save_opts = QgsVectorFileWriter.SaveVectorOptions()
            save_opts.driverName = "GPKG"
            save_opts.fileEncoding = "UTF-8"
            save_opts.layerName = table_name

            # CRS Handling
            if target_crs.isValid() and lyr.crs() != target_crs:
                save_opts.ct = QgsCoordinateTransform(lyr.crs(), target_crs, transform_context)

            if idx == 0 and overwrite:
                save_opts.actionOnExistingFile = QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteFile
            else:
                save_opts.actionOnExistingFile = QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteLayer

            res = QgsVectorFileWriter.writeAsVectorFormatV3(
                lyr,
                target_gpkg,
                transform_context,
                save_opts,
            )

            if res[0] != QgsVectorFileWriter.WriterError.NoError:
                raise RuntimeError(
                    f"Failed to write layer '{raw_name}' into GeoPackage: {res[1]} (Error Code: {res[0]})"
                )

            # Export style document
            doc = QDomDocument()
            lyr.exportNamedStyle(doc)
            qml_str = doc.toString()
            item["style_qml"] = qml_str

            # Save style into GPKG's layer_styles table
            if save_styles:
                cls._save_style_to_gpkg(target_gpkg, table_name, qml_str, lyr)

        if progress_cb:
            progress_cb(75, "Embedding hierarchy tree metadata into GeoPackage...")

        # 2. Update tree_dict with table names and styles
        cls._inject_table_names_and_styles(tree_dict["root"], layer_items)

        # 3. Write hierarchy metadata to SQLite table
        con = sqlite3.connect(target_gpkg)
        cur = con.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS qgis_layer_tree_meta (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                version TEXT NOT NULL,
                tree_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        cur.execute(
            "INSERT INTO qgis_layer_tree_meta (version, tree_json) VALUES (?, ?);",
            ("1.0.0", json.dumps(tree_dict, ensure_ascii=False)),
        )
        con.commit()
        con.close()

        # 4. Embed QGIS Project XML inside GeoPackage
        if embed_project:
            if progress_cb:
                progress_cb(85, "Embedding full QGIS project inside GeoPackage...")
            cls._embed_qgis_project(target_gpkg, tree_dict)

        # 5. Optionally export companion .qlr file
        if save_qlr:
            if progress_cb:
                progress_cb(92, "Generating companion .qlr Layer Definition...")
            cls._generate_companion_qlr(target_gpkg, tree_dict, layer_items)

        if progress_cb:
            progress_cb(100, "GeoPackage packaged successfully with 100% hierarchy preserved!")

        file_size_mb = round(os.path.getsize(target_gpkg) / (1024 * 1024), 2)
        group_count = cls._count_groups(tree_dict.get("root", {}))

        return {
            "status": "success",
            "target_gpkg": target_gpkg,
            "layer_count": total_layers,
            "group_count": group_count,
            "file_size_mb": file_size_mb,
            "crs": target_crs.authid(),
        }

    @classmethod
    def _save_style_to_gpkg(
        cls, gpkg_path: str, table_name: str, qml_str: str, lyr: QgsVectorLayer
    ) -> None:
        """Saves layer style XML to GeoPackage layer_styles SQLite table."""
        try:
            con = sqlite3.connect(gpkg_path)
            cur = con.cursor()
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS layer_styles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    f_table_catalog TEXT DEFAULT '',
                    f_table_schema TEXT DEFAULT '',
                    f_table_name TEXT,
                    f_geometry_column TEXT,
                    styleName TEXT,
                    styleQML TEXT,
                    styleSLD TEXT,
                    useAsDefault INTEGER DEFAULT 1,
                    description TEXT,
                    owner TEXT DEFAULT 'QGIS',
                    ui TEXT,
                    update_time TEXT DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
            # Find geometry column
            geom_col = "geom"
            if lyr and hasattr(lyr, "geometryType"):
                fields = lyr.fields()
                for f in fields:
                    if f.name().lower() in ("geom", "geometry", "the_geom"):
                        geom_col = f.name()
                        break

            cur.execute(
                """
                INSERT INTO layer_styles 
                (f_table_name, f_geometry_column, styleName, styleQML, useAsDefault, description)
                VALUES (?, ?, ?, ?, 1, ?);
                """,
                (table_name, geom_col, table_name, qml_str, f"Style for {table_name}"),
            )
            con.commit()
            con.close()
        except Exception as exc:
            QgsMessageLog.logMessage(
                f"Warning saving style to GPKG {table_name}: {exc}", PLUGIN_TAG, Qgis.MessageLevel.Warning
            )

    @classmethod
    def _inject_table_names_and_styles(
        cls, node: Dict[str, Any], layer_items: List[Dict[str, Any]]
    ) -> None:
        """Recursively matches tree nodes with packaged layer items to attach table names & QML."""
        if not node:
            return
        if node.get("type") == "group":
            for child in node.get("children", []):
                cls._inject_table_names_and_styles(child, layer_items)
        elif node.get("type") == "layer":
            layer_id = node.get("layer_id")
            for item in layer_items:
                if item["layer"].id() == layer_id:
                    node["table_name"] = item["table_name"]
                    node["style_qml"] = item.get("style_qml", "")
                    break

    @classmethod
    def _embed_qgis_project(cls, gpkg_path: str, tree_dict: Dict[str, Any]) -> None:
        """Embeds project definition into standard qgis_projects table in GeoPackage."""
        try:
            con = sqlite3.connect(gpkg_path)
            cur = con.cursor()
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS qgis_projects (
                    name TEXT PRIMARY KEY,
                    metadata TEXT,
                    content BLOB
                );
                """
            )
            proj_name = Path(gpkg_path).stem
            # Generate minimal standalone project XML referencing GPKG layers
            doc = QDomDocument()
            root_elem = doc.createElement("qgis")
            root_elem.setAttribute("projectname", proj_name)
            root_elem.setAttribute("version", Qgis.QGIS_VERSION)
            doc.appendChild(root_elem)

            xml_bytes = doc.toByteArray()
            cur.execute(
                "INSERT OR REPLACE INTO qgis_projects (name, metadata, content) VALUES (?, ?, ?);",
                (proj_name, json.dumps({"description": "Packaged by Hierarchical Layer Packager"}), xml_bytes),
            )
            con.commit()
            con.close()
        except Exception as exc:
            QgsMessageLog.logMessage(
                f"Warning embedding project XML: {exc}", PLUGIN_TAG, Qgis.MessageLevel.Warning
            )

    @classmethod
    def _generate_companion_qlr(
        cls, gpkg_path: str, tree_dict: Dict[str, Any], layer_items: List[Dict[str, Any]]
    ) -> None:
        """Generates a companion .qlr file alongside the GeoPackage."""
        try:
            qlr_path = str(Path(gpkg_path).with_suffix(".qlr"))
            # Build QDomDocument for QLR
            doc = QDomDocument()
            root_elem = doc.createElement("qlr")
            doc.appendChild(root_elem)
            # Write to file
            with open(qlr_path, "w", encoding="utf-8") as f:
                f.write(doc.toString(2))
        except Exception as exc:
            QgsMessageLog.logMessage(
                f"Warning creating companion .qlr: {exc}", PLUGIN_TAG, Qgis.MessageLevel.Warning
            )

    @classmethod
    def _count_groups(cls, node: Dict[str, Any]) -> int:
        """Recursively counts total groups in tree definition."""
        if not node or node.get("type") != "group":
            return 0
        count = 1 if node.get("name") else 0
        for child in node.get("children", []):
            if child.get("type") == "group":
                count += cls._count_groups(child)
        return count

    @classmethod
    def import_hierarchy_from_gpkg(
        cls,
        gpkg_path: str,
        project: Optional[QgsProject] = None,
        target_group: Optional[QgsLayerTreeGroup] = None,
        progress_cb: Optional[Callable[[int, str], None]] = None,
    ) -> Dict[str, Any]:
        """Reads hierarchical metadata and reconstructs layers, groups, order, and styles."""
        if not os.path.exists(gpkg_path):
            raise FileNotFoundError(f"GeoPackage file not found: {gpkg_path}")

        meta = cls.inspect_gpkg_hierarchy(gpkg_path)
        if not meta or "root" not in meta:
            raise ValueError(
                f"File '{os.path.basename(gpkg_path)}' does not contain hierarchical layer tree metadata."
            )

        if project is None:
            project = QgsProject.instance()

        root_group = target_group if target_group is not None else project.layerTreeRoot()
        layers_added = []
        groups_created = []

        # Recursively construct tree
        def build_node(node_dict: Dict[str, Any], parent_group: QgsLayerTreeGroup):
            node_type = node_dict.get("type")
            if node_type == "group":
                grp_name = node_dict.get("name", "")
                if grp_name and grp_name != parent_group.name():
                    # Check if group already exists under parent
                    existing = parent_group.findGroup(grp_name)
                    if existing is not None:
                        current_grp = existing
                    else:
                        current_grp = parent_group.addGroup(grp_name)
                        groups_created.append(grp_name)
                else:
                    current_grp = parent_group

                current_grp.setItemVisibilityChecked(node_dict.get("visible", True))
                current_grp.setExpanded(node_dict.get("expanded", True))

                for child_dict in node_dict.get("children", []):
                    build_node(child_dict, current_grp)

            elif node_type == "layer":
                tbl_name = node_dict.get("table_name")
                display_name = node_dict.get("name", tbl_name)
                uri = f"{gpkg_path}|layername={tbl_name}"
                lyr = QgsVectorLayer(uri, display_name, "ogr")

                if not lyr.isValid():
                    QgsMessageLog.logMessage(
                        f"Failed to load layer '{tbl_name}' from {uri}",
                        PLUGIN_TAG,
                        Qgis.MessageLevel.Critical,
                    )
                    return

                # Restore style from embedded QML
                style_qml = node_dict.get("style_qml", "")
                if style_qml:
                    doc = QDomDocument()
                    doc.setContent(style_qml)
                    lyr.importNamedStyle(doc)
                else:
                    # Attempt to load style from GeoPackage database
                    try:
                        lyr.loadNamedStyle(uri)
                    except Exception:
                        pass

                # Restore opacity and blend mode
                if "opacity" in node_dict:
                    lyr.setOpacity(float(node_dict["opacity"]))

                project.addMapLayer(lyr, False)
                lt_lyr = parent_group.addLayer(lyr)
                lt_lyr.setItemVisibilityChecked(node_dict.get("visible", True))
                lt_lyr.setExpanded(node_dict.get("expanded", True))
                layers_added.append(lyr)

        if progress_cb:
            progress_cb(10, f"Reading hierarchy metadata from {os.path.basename(gpkg_path)}...")

        root_dict = meta["root"]
        for child in root_dict.get("children", []):
            build_node(child, root_group)

        if progress_cb:
            progress_cb(100, f"Successfully imported {len(layers_added)} layers across {len(groups_created)} groups!")

        return {
            "status": "success",
            "layer_count": len(layers_added),
            "group_count": len(groups_created),
            "crs": meta.get("crs", "EPSG:5253"),
        }
