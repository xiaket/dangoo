"""Show or apply import changes for models and migrations from Django."""

import argparse
import ast
import os
import sys
import tokenize
from difflib import unified_diff
from io import BytesIO
from pathlib import Path
from stat import S_IMODE
from tempfile import NamedTemporaryFile

PACKAGE_ROOT = Path(__file__).resolve().parent
ROOT_EXPORTS = {"setup", "VERSION", "get_version", "__version__"}


def is_orm_path(name):
    path = PACKAGE_ROOT.joinpath(*name.split("."))
    return path.with_suffix(".py").is_file() or (path / "__init__.py").is_file()


def rewrite_imports(content):
    """Convert ORM module paths while preserving literals, comments, and formatting."""
    tokens = list(tokenize.tokenize(BytesIO(content).readline))
    encoding = tokens[0].string
    lines = content.decode(encoding).encode("utf-8").split(b"\n")
    from_modules = {}
    for index, token in enumerate(tokens):
        if token.type == tokenize.NAME and token.string == "from":
            module = tokens[index + 1]
            if module.string == "django":
                byte_column = len(token.line[: token.start[1]].encode("utf-8"))
                start = len(module.line[: module.start[1]].encode("utf-8"))
                from_modules[token.start[0], byte_column] = (module.start[0], start)

    edits = []
    for node in ast.walk(ast.parse(content)):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "django":
                    replacement = (
                        b"dangoo" if alias.asname else b"dangoo as django"
                    )
                elif alias.name.startswith("django.") and is_orm_path(alias.name[7:]):
                    replacement = b"dangoo"
                    if alias.asname is None:
                        # Preserve the binding used by references such as
                        # django.db.models.deletion.CASCADE in old migrations.
                        edits.append(
                            (
                                alias.end_lineno,
                                alias.end_col_offset,
                                0,
                                b", dangoo as django",
                            )
                        )
                else:
                    continue
                edits.append(
                    (alias.lineno, alias.col_offset, len("django"), replacement)
                )
        elif isinstance(node, ast.ImportFrom) and not node.level:
            position = from_modules.get((node.lineno, node.col_offset))
            if position is None:
                continue
            module = node.module.removeprefix("django").lstrip(".")
            if not module:
                supported = all(
                    name.name in ROOT_EXPORTS or is_orm_path(name.name)
                    for name in node.names
                )
            elif module in {"contrib", "core", "utils"}:
                supported = all(
                    is_orm_path(f"{module}.{name.name}") for name in node.names
                )
            else:
                supported = is_orm_path(module)
            if supported:
                edits.append((*position, len("django"), b"dangoo"))

    for line, start, length, replacement in sorted(edits, reverse=True):
        original = lines[line - 1]
        lines[line - 1] = original[:start] + replacement + original[start + length :]
    return b"\n".join(lines).decode("utf-8").encode(encoding)


def save(path, content):
    path = path.resolve(strict=True)
    original = path.stat()
    with NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        staged = Path(temporary.name)
        try:
            temporary.write(content)
            temporary.close()
            staged.chmod(S_IMODE(original.st_mode))
            replacement = staged.stat()
            ns_per_second = 1_000_000_000
            original_second = original.st_mtime_ns // ns_per_second
            # Same-size edits must change the whole-second timestamp used by .pyc files.
            if replacement.st_mtime_ns // ns_per_second <= original_second:
                os.utime(
                    staged,
                    ns=(replacement.st_atime_ns, (original_second + 1) * ns_per_second),
                )
            os.replace(staged, path)
        finally:
            staged.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path, nargs="+", metavar="FILE")
    parser.add_argument(
        "--write", action="store_true", help="apply changes to the listed files"
    )
    args = parser.parse_args()

    changes = []
    for path in args.files:
        original = path.read_bytes()
        # Report syntax errors before changing any file.
        compile(original, str(path), "exec")
        updated = rewrite_imports(original)
        compile(updated, str(path), "exec")
        if original != updated:
            changes.append((path, original, updated))

    for path, original, updated in changes:
        if args.write:
            save(path, updated)
        else:
            encoding, _ = tokenize.detect_encoding(BytesIO(original).readline)
            sys.stdout.writelines(
                unified_diff(
                    original.decode(encoding).splitlines(keepends=True),
                    updated.decode(encoding).splitlines(keepends=True),
                    fromfile=str(path),
                    tofile=str(path),
                )
            )


if __name__ == "__main__":
    main()
