"""Run the pinned Django ORM tests against upstream or the extracted sources."""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

from import_upstream import RELEASE, ROOT, rename_source, verify_archive

DJANGO_MODULE_COMMAND = re.compile(r"""(["']-m["'],\s*["'])django(["'])""")
ORM_TESTS = (
    "aggregation",
    "async",
    "backends",
    "bulk_create",
    "constraints",
    "contenttypes_tests",
    "expressions",
    "fixtures",
    "indexes",
    "lookup",
    "many_to_many",
    "many_to_one",
    "migrations",
    "model_fields",
    "model_forms",
    "model_inheritance",
    "multiple_database",
    "prefetch_related",
    "queries",
    "schema",
    "select_for_update",
    "select_related",
    "serializers",
    "transactions",
    "validation",
)
SPATIAL_ORM_TESTS = (
    "gis_tests.distapp",
    "gis_tests.geo3d",
    "gis_tests.geoapp.test_expressions",
    "gis_tests.geoapp.test_functions",
    "gis_tests.geoapp.test_indexes",
    "gis_tests.geoapp.test_serializers",
    "gis_tests.geoapp.tests",
    "gis_tests.geogapp",
    "gis_tests.gis_migrations",
    "gis_tests.inspectapp",
    "gis_tests.layermap",
    "gis_tests.rasterapp",
    "gis_tests.relatedapp",
    "gis_tests.test_fields",
    "gis_tests.test_geoforms",
    "gis_tests.test_spatialrefsys",
    "gis_tests.tests",
)


def overlay_standalone(tree):
    upstream = tree / "django"
    target = tree / "django_orm"
    upstream.rename(target)
    for directory in (target, tree / "tests"):
        for path in directory.rglob("*.py"):
            data = path.read_bytes()
            updated = rename_source(data.decode("utf-8"))
            if directory.name == "tests":
                updated = DJANGO_MODULE_COMMAND.sub(r"\g<1>django_orm\2", updated)
            updated = updated.encode("utf-8")
            if data != updated:
                path.write_bytes(updated)
    # The upstream runner and some fixtures import framework modules such as
    # django.test and auth. Those modules are only available in this test tree.
    shutil.copytree(
        ROOT / "src" / "django_orm",
        target,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__"),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="pinned Django source archive")
    parser.add_argument("--original", action="store_true", help="test unchanged Django")
    parser.add_argument(
        "--spatial", action="store_true", help="run the spatial ORM suites"
    )
    args, test_arguments = parser.parse_known_args()
    if test_arguments[:1] == ["--"]:
        test_arguments = test_arguments[1:]
    verify_archive(args.archive)

    with tempfile.TemporaryDirectory(prefix="django-orm-tests-") as directory:
        with tarfile.open(args.archive, "r:gz") as source:
            source.extractall(directory, filter="data")
        tree = Path(directory) / f"django-{RELEASE}"
        namespace = "django" if args.original else "django_orm"
        if not args.original:
            overlay_standalone(tree)

        env = os.environ.copy()
        env.pop("DJANGO_SETTINGS_MODULE", None)
        env.pop("DJANGO_ORM_SETTINGS_MODULE", None)
        env["PYTHONPATH"] = str(tree)
        env["ORM_TEST_NAMESPACE"] = namespace
        test_settings = "test_sqlite"
        if "DJANGO_ORM_TEST_DATABASES" in env:
            shutil.copyfile(
                ROOT / "tests" / "database_settings.py",
                tree / "tests" / "orm_database_settings.py",
            )
            test_settings = "orm_database_settings"
        command = [
            sys.executable,
            "tests/runtests.py",
            f"--settings={test_settings}",
            "--parallel=1",
            "--noinput",
        ]
        default_suites = SPATIAL_ORM_TESTS if args.spatial else ORM_TESTS
        result = subprocess.run(
            command + list(test_arguments or default_suites),
            cwd=tree,
            env=env,
            check=False,
        )
        raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
