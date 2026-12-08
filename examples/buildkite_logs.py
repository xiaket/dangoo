# /// script
# requires-python = ">=3.12"
# dependencies = ["dangoo>=0.1.1"]
# ///

"""Sync Buildkite job logs to a local SQLite database with Dangoo."""

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import dangoo

API = "https://api.buildkite.com/v2/"


def get_json(url, token):
    if not url.startswith(API):
        raise ValueError("Expected a Buildkite REST API URL")
    request = Request(
        url, headers={"Authorization": f"Bearer {token}", "Accept": "application/json"}
    )
    for attempt in range(3):
        try:
            with urlopen(request, timeout=30) as response:
                return json.load(response), response.headers.get("Link", "")
        except HTTPError as error:
            if error.code != 429 or attempt == 2:
                raise
            reset_headers = ("Retry-After", "RateLimit-Reset", "RateLimit-User-Reset")
            resets = [error.headers.get(header, "") for header in reset_headers]
            delay = (
                max((int(value) for value in resets if value.isdecimal()), default=60)
                + 1
            )
            error.close()
            print(
                f"Buildkite rate limit reached, retrying in {delay}s.", file=sys.stderr
            )
            time.sleep(delay)


def list_items(url, token):
    while url:
        page, links = get_json(url, token)
        if isinstance(page, list):
            # The builds endpoint uses HTTP Link headers.
            yield from page
            next_page = re.search(r'<([^>]+)>\s*;\s*rel="next"', links)
            url = next_page.group(1) if next_page else None
        else:
            # The jobs endpoint uses cursors in the JSON body.
            yield from page["items"]
            url = page["links"].get("next")


def setup_database(path, *, create_schema=False):
    dangoo.setup(
        DATABASES={
            "default": {"ENGINE": "dangoo.db.backends.sqlite3", "NAME": path}
        },
        USE_TZ=True,
    )
    from dangoo.db import connection

    if __package__:
        from .buildkite_models import BuildLog
    else:
        from buildkite_models import BuildLog

    if (
        create_schema
        and BuildLog._meta.db_table not in connection.introspection.table_names()
    ):
        with connection.schema_editor() as schema:
            schema.create_model(BuildLog)
    return BuildLog


def sync_logs(BuildLog, token):
    builds = saved = missing = 0
    for build in list_items(f"{API}builds?exclude_jobs=true&per_page=100", token):
        builds += 1
        organization = build["url"].removeprefix(f"{API}organizations/").split("/")[0]
        jobs_url = f"{build['url']}/jobs?per_page=100"
        for job in list_items(jobs_url, token):
            if not job.get("log_url"):
                continue
            try:
                log, _ = get_json(job["log_url"], token)
            except HTTPError as error:
                if error.code != 404:
                    raise
                missing += 1
                continue
            BuildLog.objects.update_or_create(
                job_id=job["id"],
                defaults={
                    "build_id": build["id"],
                    "organization": organization,
                    "pipeline": build["pipeline"]["slug"],
                    "build_number": build["number"],
                    "branch": build.get("branch") or "",
                    "job_name": job.get("name") or "",
                    "job_state": job["state"],
                    "created_at": job["created_at"],
                    "content": log["content"],
                },
            )
            saved += 1
    return builds, saved, missing


def print_matches(BuildLog, query):
    matches = BuildLog.objects.filter(content__icontains=query).order_by("-created_at")
    columns = (
        "organization",
        "pipeline",
        "build_number",
        "job_state",
        "job_name",
        "job_id",
    )
    for organization, pipeline, number, state, name, job_id in matches.values_list(
        *columns
    ).iterator():
        print(f"{organization}/{pipeline} #{number}\t{state}\t{name!r}\t{job_id}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=Path("buildkite-logs.sqlite3"))
    parser.add_argument(
        "--search", metavar="TEXT", help="search SQLite without calling Buildkite"
    )
    args = parser.parse_args()

    if args.search is not None:
        if not args.database.is_file():
            parser.error(f"Database does not exist: {args.database}. Run a sync first.")
        print_matches(setup_database(args.database), args.search)
        return

    token = os.environ.get("BUILDKITE_API_TOKEN", "").strip()
    if not token and Path(".secret").is_file():
        token = Path(".secret").read_text(encoding="utf-8").strip().strip("\"'")
    if not token:
        parser.error("Set BUILDKITE_API_TOKEN or put the token in .secret.")

    args.database.touch(mode=0o600, exist_ok=True)
    BuildLog = setup_database(args.database, create_schema=True)
    try:
        builds, saved, missing = sync_logs(BuildLog, token)
    except URLError as error:
        parser.exit(1, f"Buildkite request failed: {error}. You can rerun the sync.\n")
    print(f"Synced {saved} job logs from {builds} builds to {args.database.resolve()}")
    if missing:
        print(f"Buildkite returned no log for {missing} jobs (HTTP 404).")


if __name__ == "__main__":
    main()
