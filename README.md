# Hierarchical Layer Packager (QGIS Plugin) 📦✨

[![QGIS Version](https://img.shields.io/badge/QGIS-3.22%20--%204.99-success.svg)](https://qgis.org)
[![Qt Compatibility](https://img.shields.io/badge/Qt-Qt5%20%26%20Qt6-blue.svg)](https://www.qt.io)
[![Security Status](https://img.shields.io/badge/Bandit-Passed%20(0%20issues)-brightgreen.svg)](https://bandit.readthedocs.io)
[![Code Quality](https://img.shields.io/badge/Flake8-100%25%20Clean-brightgreen.svg)](https://flake8.pycqa.org)
[![CRS Standard](https://img.shields.io/badge/CRS-EPSG%3A5253-orange.svg)](https://epsg.io/5253)
[![License](https://img.shields.io/badge/License-GPL--2.0--or--later-green.svg)](LICENSE)
[![DOI](https://img.shields.io/badge/DOI-10.3390%2Fijgi8080320-darkblue.svg)](https://doi.org/10.3390/ijgi8080320)

**Hierarchical Layer Packager** is a professional QGIS plugin engineered by **Baran Adsuna** (Dokuz Eylül University, Department of Urban and Regional Planning) that solves the fundamental limitation of standard QGIS layer packaging tools.

While standard tools (such as `Package layers`) flatten layers and lose all group structures upon re-importing, **Hierarchical Layer Packager** packages all selected vector layers into a single `.gpkg` container while embedding the exact **layer tree hierarchy**, **group nesting**, **custom display order**, and **QML symbology**. When the resulting GeoPackage is dragged and dropped into any QGIS window, the plugin's native **Custom Drop Handler (`QgsCustomDropHandler`)** instantly intercepts the drop and reconstructs the full hierarchical tree.

---

## 🌟 What's New in v1.1.1 & v1.1.0

- 🔒 **QGIS Plugin Hub Bandit Security Hardening (v1.1.1)**:
  - Eliminated `B606` process warning by migrating from `os.startfile` to safe Qt cross-platform `QDesktopServices.openUrl()`.
  - Resolved `B110` (`try_except_pass`) in style loader by integrating explicit `QgsMessageLog` diagnostics.
  - 100% clean Bandit security and Flake8 code quality scan results.
- 🌐 **Dynamic 6-Language Multilingual Localization (v1.1.0)**:
  - Live runtime switching between English, Turkish (Türkçe), German (Deutsch), French (Français), Spanish (Español), and Portuguese (Português) — covering the top 5 global QGIS user countries.
- 🛡️ **Active Layer Edit-Lock Safeguard**:
  - Automatically detects uncommitted edits on layers, warns the user with actionable instructions in all 6 languages, and disables export until modifications are safely committed or rolled back.
- 🎨 **Minimalist Aesthetic Branding**:
  - High-aesthetic vector layer icon integrated directly into the header banner.

---

## Key Highlights

1. **Interactive Layer Tree Manager**:
   - Live synchronization with active QGIS project layer tree.
   - Drag-and-drop re-ordering, group creation, and item filtering.
   - Dedicated Move Up (▲) and Move Down (▼) buttons.
   - Support for unlimited nested subgroups and empty planning groups.

2. **Automated Drag-and-Drop Restoration (`QgsCustomDropHandler`)**:
   - Drag any packaged `.gpkg` from Windows Explorer (Desktop, Downloads, local drives) directly into QGIS canvas.
   - Automatically detects embedded hierarchy metadata (`qgis_layer_tree_meta`).
   - Restores all groups, nested subgroups, layer ordering, and visual styles in less than a second!

3. **Full QML Symbology Preservation**:
   - Saves styled rendering definitions into the GeoPackage `layer_styles` SQLite table.
   - Also embeds complete QML documents within the metadata schema for zero-loss fidelity.

4. **Embedded Standalone QGIS Project**:
   - Embeds full project XML into the GeoPackage `qgis_projects` table.
   - Enables native opening via `Project -> Open From -> GeoPackage` on machines without the plugin installed.

5. **Mandatory Planning CRS Standard**:
   - Enforces `EPSG:5253` (TUREF / TM30) by default with flexible reprojection options.

---

## Installation

### Manual Installation
Copy the `src/layer_tree_packager` folder into your QGIS plugins directory:
```powershell
C:\Users\<Username>\AppData\Roaming\QGIS\QGIS3\profiles\default\python\plugins\layer_tree_packager
```
Restart QGIS or reload via `Plugins -> Manage and Install Plugins -> Installed -> Hierarchical Layer Packager`.

---

## Academic References & Methodology

- Lan, T., & Longley, P. (2019). Geo-Referencing and Mapping 1901 Census Addresses for England and Wales. *ISPRS International Journal of Geo-Information*, 8(8), 320. [https://doi.org/10.3390/ijgi8080320](https://doi.org/10.3390/ijgi8080320)
- Wang, Y., Li, S., Zhang, X., Jiang, D., & Hao, M. (2020). Site Selection of Digital Signage in Beijing. *ISPRS International Journal of Geo-Information*, 9(4), 217. [https://doi.org/10.3390/ijgi9040217](https://doi.org/10.3390/ijgi9040217)

---

## License

GPL-2.0-or-later — Copyright (C) 2026 Baran Adsuna.
