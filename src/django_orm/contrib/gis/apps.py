from django_orm.apps import AppConfig
from django_orm.core import checks, serializers
from django_orm.utils.translation import gettext_lazy as _

from .checks import check_gdal_39


class GISConfig(AppConfig):
    default_auto_field = "django_orm.db.models.AutoField"
    name = "django_orm.contrib.gis"
    verbose_name = _("GIS")

    def ready(self):
        serializers.BUILTIN_SERIALIZERS.setdefault(
            "geojson", "django_orm.contrib.gis.serializers.geojson"
        )
        checks.register(check_gdal_39, checks.Tags.gis, checks.Tags.security)
