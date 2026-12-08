#!/usr/bin/env bash
set -euo pipefail

archive=$(mktemp "${TMPDIR:-/tmp}/django-orm-upstream.XXXXXXXX")
trap 'rm -f -- "$archive"' EXIT

uv sync --locked --group upstream
source_url=$(uv run --no-sync python -c 'from scripts.import_upstream import ARCHIVE_URL; print(ARCHIVE_URL)')
curl --fail --silent --show-error --location --retry 3 --output "$archive" "$source_url"

uv run --no-sync python scripts/import_upstream.py "$archive" --check
uv run --no-sync python scripts/test_upstream.py "$archive"
