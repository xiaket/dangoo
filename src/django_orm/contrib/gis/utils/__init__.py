"""
This module contains useful utilities for GeoDjango.
"""

from django_orm.contrib.gis.utils.layermapping import LayerMapError, LayerMapping
from django_orm.contrib.gis.utils.ogrinfo import ogrinfo
from django_orm.contrib.gis.utils.ogrinspect import mapping, ogrinspect
from django_orm.contrib.gis.utils.srs import add_srs_entry

__all__ = [
    "add_srs_entry",
    "mapping",
    "ogrinfo",
    "ogrinspect",
    "LayerMapError",
    "LayerMapping",
]
