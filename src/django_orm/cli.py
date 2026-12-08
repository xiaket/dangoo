import os
import sys

from django_orm.core.management import execute_from_command_line


def main():
    # Make settings and models in the current project importable from the
    # installed console script, as they would be from a local manage.py.
    sys.path.insert(0, os.getcwd())
    execute_from_command_line()
