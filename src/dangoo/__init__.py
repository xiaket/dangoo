from importlib.metadata import version

from dangoo._upstream import VERSION
from dangoo.utils.version import get_version

UPSTREAM_VERSION = get_version(VERSION)
__version__ = version("dangoo")


def setup(**options):
    """Configure the standalone ORM and populate its model registry.

    With no arguments, read the configuration from DANGOO_SETTINGS_MODULE.
    Otherwise configure settings from the supplied keyword arguments.
    """
    from dangoo.apps import apps
    from dangoo.conf import settings
    from dangoo.utils.module_loading import import_string

    if options:
        settings.configure(**options)
    if settings.LOGGING_CONFIG and settings.LOGGING:
        import_string(settings.LOGGING_CONFIG)(settings.LOGGING)
    apps.populate(settings.INSTALLED_APPS)
