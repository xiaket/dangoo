from importlib.metadata import version

from django_orm._upstream import VERSION
from django_orm.utils.version import get_version

UPSTREAM_VERSION = get_version(VERSION)
__version__ = version("django-orm-standalone")


def setup(**options):
    """Configure the standalone ORM and populate its model registry.

    With no arguments, read the configuration from DJANGO_ORM_SETTINGS_MODULE.
    Otherwise configure settings from the supplied keyword arguments.
    """
    from django_orm.apps import apps
    from django_orm.conf import settings
    from django_orm.utils.module_loading import import_string

    if options:
        settings.configure(**options)
    if settings.LOGGING_CONFIG and settings.LOGGING:
        import_string(settings.LOGGING_CONFIG)(settings.LOGGING)
    apps.populate(settings.INSTALLED_APPS)
