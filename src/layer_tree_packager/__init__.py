# -*- coding: utf-8 -*-
"""
Hierarchical Layer Packager - Plugin Initializer
=================================================
Author: Baran Adsuna (https://github.com/baranadsuna)
"""


def classFactory(iface):
    """Factory function loaded by QGIS plugin manager."""
    from .plugin import HierarchicalLayerPackagerPlugin
    return HierarchicalLayerPackagerPlugin(iface)
