"""Reproduce the ORM sources from the pinned Django release archive."""

import argparse
import hashlib
import re
import subprocess
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

RELEASE = "6.1.4"
COMMIT = "839abf0081a919cce3b73c11830df1a3482f2443"
ARCHIVE_SHA256 = "6c855bd60b9a28d7d30110ec60331f17e8630a697fe2392a824b7a28f7976c5c"
ARCHIVE_URL = f"https://codeload.github.com/django/django/tar.gz/refs/tags/{RELEASE}"
ROOT = Path(__file__).resolve().parents[1]
LICENSE_FILES = {
    "AUTHORS": "AUTHORS",
    "LICENSE": "LICENSE.django",
    "LICENSE.python": "LICENSE.python",
}
LOCAL_MODULES = {"__init__.py", "__main__.py", "cli.py", "port.py"}

SOURCE_PREFIXES = (
    "apps/",
    "conf/locale/",
    "contrib/contenttypes/",
    "contrib/gis/",
    "contrib/postgres/",
    "core/files/",
    "core/serializers/",
    "db/",
    "dispatch/",
    "forms/",
    "template/",
    "templatetags/",
    "utils/translation/",
)
SOURCE_FILES = {
    "conf/__init__.py",
    "conf/global_settings.py",
    "contrib/__init__.py",
    "core/__init__.py",
    "core/checks/__init__.py",
    "core/checks/database.py",
    "core/checks/files.py",
    "core/checks/messages.py",
    "core/checks/model_checks.py",
    "core/checks/registry.py",
    "core/management/__init__.py",
    "core/management/base.py",
    "core/management/color.py",
    "core/management/sql.py",
    "core/management/utils.py",
    "core/exceptions.py",
    "core/signals.py",
    "core/validators.py",
}
UTILITIES = {
    "__init__",
    "_os",
    "archive",
    "asyncio",
    "choices",
    "connection",
    "copy",
    "crypto",
    "csp",
    "datastructures",
    "dateformat",
    "dateparse",
    "dates",
    "deconstruct",
    "deprecation",
    "duration",
    "encoding",
    "formats",
    "functional",
    "hashable",
    "html",
    "http",
    "ipv6",
    "itercompat",
    "inspect",
    "lorem_ipsum",
    "module_loading",
    "numberformat",
    "regex_helper",
    "safestring",
    "termcolors",
    "text",
    "timesince",
    "timezone",
    "tree",
    "version",
    "xmlutils",
}
COMMANDS = {
    "__init__",
    "check",
    "dbshell",
    "dumpdata",
    "flush",
    "inspectdb",
    "loaddata",
    "makemigrations",
    "migrate",
    "optimizemigration",
    "showmigrations",
    "sqlflush",
    "sqlmigrate",
    "sqlsequencereset",
    "squashmigrations",
}
EXCLUDED_PREFIXES = ("contrib/gis/admin/", "contrib/gis/sitemaps/")
EXCLUDED_FILES = {
    "contrib/contenttypes/admin.py",
    "contrib/contenttypes/views.py",
    "contrib/gis/feeds.py",
    "contrib/gis/geoip2.py",
    "contrib/gis/views.py",
    "core/files/uploadhandler.py",
    "template/autoreload.py",
    "template/backends/utils.py",
    "template/context_processors.py",
    "template/response.py",
    "templatetags/cache.py",
    "utils/translation/reloader.py",
}
MODULE_PATH = re.compile(r"(?<![\w.])django(?=\.[a-zA-Z_])")
ROOT_IMPORT = re.compile(r"(?m)^([ \t]*(?:from|import)[ \t]+)django\b")


def selected(relative: str) -> bool:
    path = PurePosixPath(relative)
    if path.suffix not in {".py", ".mo", ".html", ".txt", ".js", ".css", ".svg"}:
        return False
    if relative in EXCLUDED_FILES or relative.startswith(EXCLUDED_PREFIXES):
        return False
    if path.parent == PurePosixPath("utils"):
        return path.stem in UTILITIES
    if path.parent == PurePosixPath("core/management/commands"):
        return path.stem in COMMANDS
    return relative in SOURCE_FILES or relative.startswith(SOURCE_PREFIXES)


def rename_source(source: str) -> str:
    # Dotted names also occur in settings, migration serialization, and imports
    # assembled at runtime. Template names and the gettext domain stay unchanged.
    source = MODULE_PATH.sub("django_orm", source)
    source = ROOT_IMPORT.sub(r"\g<1>django_orm", source)
    return source.replace(
        "DJANGO_SETTINGS_MODULE", "DJANGO_ORM_SETTINGS_MODULE"
    ).replace("django-admin", "django-orm")


def verify_archive(archive: Path) -> None:
    with archive.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    if digest != ARCHIVE_SHA256:
        raise SystemExit(f"Unexpected SHA-256 for {archive}: {digest}")


def extract(archive: Path, staging: Path) -> list[Path]:
    verify_archive(archive)
    files = []
    with tarfile.open(archive, "r:gz") as source:
        for member in source:
            if not member.isfile():
                continue
            relative = member.name.removeprefix(f"django-{RELEASE}/")
            if relative in LICENSE_FILES:
                destination = Path(LICENSE_FILES[relative])
            elif relative.startswith("django/") and selected(relative[7:]):
                destination = Path("src/django_orm", relative[7:])
            else:
                continue
            with source.extractfile(member) as upstream:
                content = upstream.read()
            if destination.suffix == ".py":
                content = rename_source(content.decode("utf-8")).encode("utf-8")
            target = staging / destination
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            files.append(destination)
    version_module = Path("src/django_orm/_upstream.py")
    version = (*map(int, RELEASE.split(".")), "final", 0)
    (staging / version_module).write_text(f"VERSION = {version!r}\n", encoding="utf-8")
    files.append(version_module)
    return sorted(files)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "archive", type=Path, help=f"release archive from {ARCHIVE_URL}"
    )
    parser.add_argument(
        "--check", action="store_true", help="verify the existing sources"
    )
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="django-orm-upstream-") as staging_name:
        staging = Path(staging_name)
        files = extract(args.archive, staging)
        patch = ROOT / "scripts" / "upstream.patch"
        if patch.is_file():
            subprocess.run(
                ["git", "apply", "--whitespace=nowarn", str(patch)],
                cwd=staging,
                check=True,
            )
        mismatches = []
        for relative in files:
            expected = (staging / relative).read_bytes()
            target = ROOT / relative
            if args.check:
                if not target.is_file() or target.read_bytes() != expected:
                    mismatches.append(str(relative))
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(expected)
        if args.check:
            package = ROOT / "src" / "django_orm"
            expected = {ROOT / path for path in files} | {
                package / name for name in LOCAL_MODULES
            }
            unexpected = sorted(
                path.relative_to(ROOT)
                for path in package.rglob("*")
                if path.is_file()
                and "__pycache__" not in path.parts
                and path not in expected
            )
            mismatches.extend(f"{path} (unexpected)" for path in unexpected)
        if mismatches:
            raise SystemExit("Upstream sources differ:\n" + "\n".join(mismatches))
        print(
            f"Django {RELEASE} ({COMMIT}): {len(files)} files {'verified' if args.check else 'imported'}"
        )


if __name__ == "__main__":
    main()
