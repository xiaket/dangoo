"""
This module contains useful utilities for GeoDjango.
"""

from dangoo.contrib.gis.utils.layermapping import LayerMapError, LayerMapping
from dangoo.contrib.gis.utils.ogrinfo import ogrinfo
from dangoo.contrib.gis.utils.ogrinspect import mapping, ogrinspect
from dangoo.contrib.gis.utils.srs import add_srs_entry

__all__ = [
    "add_srs_entry",
    "mapping",
    "ogrinfo",
    "ogrinspect",
    "LayerMapError",
    "LayerMapping",
]
