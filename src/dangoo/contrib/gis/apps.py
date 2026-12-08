from dangoo.apps import AppConfig
from dangoo.core import checks, serializers
from dangoo.utils.translation import gettext_lazy as _

from .checks import check_gdal_39


class GISConfig(AppConfig):
    default_auto_field = "dangoo.db.models.AutoField"
    name = "dangoo.contrib.gis"
    verbose_name = _("GIS")

    def ready(self):
        serializers.BUILTIN_SERIALIZERS.setdefault(
            "geojson", "dangoo.contrib.gis.serializers.geojson"
        )
        checks.register(check_gdal_39, checks.Tags.gis, checks.Tags.security)
