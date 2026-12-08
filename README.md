# Django ORM Standalone

An independently installable Python package extracted from Django 6.1.4. It
includes models, query compilation, transactions, migrations, and database
backends. It installs without the `Django` distribution and uses the `django_orm`
import namespace. This repository builds the `django-orm-standalone` distribution.

## Run a script

Use `uv sync --locked` to create `.venv` and install the project. The development
environment uses Python 3.12 by default.

```bash
uv sync --locked
uv run python - <<'PY'
import django_orm

django_orm.setup(DATABASES={
    "default": {"ENGINE": "django_orm.db.backends.sqlite3", "NAME": ":memory:"},
})

from django_orm.db import connection, models


class Book(models.Model):
    title = models.CharField(max_length=200)

    class Meta:
        app_label = "example"


with connection.schema_editor() as schema:
    schema.create_model(Book)

Book.objects.create(title="Kindred")
print(Book.objects.get().title)
PY
```

For a project with migrations, put `INSTALLED_APPS` and `DATABASES` in a Python
settings module. Put models in each installed app's `models.py` and import them
after `django_orm.setup()`. Use `--settings` on the CLI or set
`DJANGO_ORM_SETTINGS_MODULE` before launching your application.

```bash
uv run django-orm makemigrations books --settings=orm_settings
uv run django-orm migrate --settings=orm_settings
uv run django-orm showmigrations --settings=orm_settings
```

For a long-running worker, call `django_orm.db.close_old_connections()` at job
boundaries and `django_orm.db.connections.close_all()` when its database thread
shuts down. Call cleanup in the context that uses the connection.

`uv sync --locked --extra postgres` installs the PostgreSQL driver and connection
pool. The `mysql` and `oracle` extras install the drivers for MySQL or MariaDB and
Oracle. GeoDjango also requires the relevant system libraries and spatial database
extensions. Enable `django_orm.contrib.contenttypes` for generic relations and
`django_orm.contrib.postgres` when using PostgreSQL-specific model features.

## Bring an existing project

Keep app labels, table names, migration names, and `django_migrations` records.
Create a standalone settings module with the same database configuration. The
backend loader accepts Django's built-in `ENGINE` paths, so they can carry over.
Update any Django paths in `INSTALLED_APPS` and other dotted settings to point to
the equivalents provided by the standalone package.

Review and apply the import changes to your models, migrations, and any custom
ORM modules referenced by them. The converter previews a diff by default and
changes Python imports in the files you pass it. Review custom `RunPython` code,
third-party packages, and paths stored in strings separately.

```bash
uv run python -m django_orm.port books/models.py books/migrations/*.py
uv run python -m django_orm.port --write books/models.py books/migrations/*.py
uv run django-orm makemigrations --check --dry-run --settings=orm_settings
uv run django-orm migrate --plan --settings=orm_settings
```

## Test and reproduce the extraction

```bash
uv run --locked --group upstream python -m unittest discover -s tests -v
uv build
```

The `upstream` dependency group installs Django for the existing-project test and
the differential test suite. The wheel's runtime dependencies exclude it. The
upstream runner overlays the standalone sources in a temporary copy of the Django
test tree so it can use Django's test helpers and fixtures. Wheel tests exercise
the installed package in a separate environment.

```bash
curl -fL https://codeload.github.com/django/django/tar.gz/refs/tags/6.1.4 -o /tmp/django-6.1.4.tar.gz
uv run --locked python scripts/import_upstream.py /tmp/django-6.1.4.tar.gz --check
uv run --locked --group upstream python scripts/test_upstream.py /tmp/django-6.1.4.tar.gz --original
uv run --locked --group upstream python scripts/test_upstream.py /tmp/django-6.1.4.tar.gz
```

For another database, set `DJANGO_ORM_TEST_DATABASES` to a JSON object containing
Django-style `default` and `other` database settings. Use a test server where the
configured user can create and remove test databases. Append `--` and test labels
to select suites, such as `-- postgres_tests backends migrations`.
For a spatial backend, `--spatial` selects tests for spatial models, queries,
schema, migrations, and serializers.

The importer pins the upstream tag, commit, and archive hash, then applies the
changes in `scripts/upstream.patch`. When updating to another Django patch release,
update the pin and archive hash, reapply the local patches, and run the original,
standalone, and wheel tests before releasing. Django's licenses and contributor
notices are included with the distribution. See `LICENSE` for this project's
license and `LICENSE.django` for the upstream Django license.

## Buildkite

Configure the pipeline's initial command as `buildkite-agent pipeline upload`.
Buildkite loads `.buildkite/pipeline.yml` from the checkout. Agents need Bash,
Git, curl, and `uv` on `PATH`, plus access to GitHub and the Python package index.

The pipeline runs the repository's unit and migration tests on Python 3.12 and
3.15, and runs the upstream ORM suite against SQLite in a separate job.
