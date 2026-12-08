import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import dedent
from unittest import TestCase, skipUnless


class ProjectTests(TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.write("books/__init__.py", "")

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dedent(content).lstrip(), encoding="utf-8")
        return path

    def python(self, *args, database="books.sqlite3"):
        env = os.environ.copy()
        env["DJANGO_SETTINGS_MODULE"] = "settings"
        env["DJANGO_ORM_SETTINGS_MODULE"] = "settings"
        env["ORM_TEST_DATABASE"] = database
        result = subprocess.run(
            [sys.executable, *args],
            cwd=self.root,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def settings(self, namespace, *, contenttypes=False):
        apps = ["books"]
        if contenttypes:
            apps.append(f"{namespace}.contrib.contenttypes")
        self.write(
            "settings.py",
            f"""
            import os

            INSTALLED_APPS = {apps!r}
            DATABASES = {{"default": {{
                "ENGINE": "{namespace}.db.backends.sqlite3",
                "NAME": os.environ["ORM_TEST_DATABASE"],
            }}}}
        """,
        )

    def test_new_project_migrates_and_queries(self):
        self.settings("django_orm", contenttypes=True)
        self.write(
            "books/models.py",
            """
            from django_orm.contrib.contenttypes.fields import GenericForeignKey
            from django_orm.contrib.contenttypes.models import ContentType
            from django_orm.db import models

            class Author(models.Model):
                name = models.CharField(max_length=80)

            class Book(models.Model):
                author = models.ForeignKey(Author, on_delete=models.CASCADE)
                title = models.CharField(max_length=80)

            class Annotation(models.Model):
                content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
                object_id = models.PositiveBigIntegerField()
                content_object = GenericForeignKey()
        """,
        )
        self.python("-m", "django_orm", "makemigrations", "books", "--noinput")
        migration = (self.root / "books/migrations/0001_initial.py").read_text()
        self.assertIn("from django_orm.db import migrations, models", migration)
        self.python("-m", "django_orm", "migrate", "--noinput")
        self.python("-m", "django_orm", "makemigrations", "--check", "--dry-run")
        self.python(
            "-c",
            dedent("""
            import asyncio

            import django_orm
            django_orm.setup()

            from books.models import Annotation, Author, Book
            from django_orm.db import close_old_connections, connection, connections, transaction

            try:
                with transaction.atomic():
                    Author.objects.create(name='Discarded')
                    raise ValueError('trigger rollback')
            except ValueError:
                pass
            assert not Author.objects.exists()

            author = Author.objects.create(name='Octavia Butler')
            book = Book.objects.create(author=author, title='Kindred')
            annotation = Annotation.objects.create(content_object=book)
            assert Annotation.objects.get(pk=annotation.pk).content_object == book

            async def title():
                result = await Book.objects.select_related('author').aget(pk=book.pk)
                return (result.title, result.author.name)

            assert asyncio.run(title()) == ('Kindred', 'Octavia Butler')
            close_old_connections()
            assert connection.connection is None
            connections.close_all()
        """),
        )

    @skipUnless(find_spec("django"), "requires uv run --group upstream")
    def test_existing_project_retains_schema_data_and_migration_history(self):
        self.settings("django")
        models = """
            from django.db import models
            from django.utils import timezone

            class Author(models.Model):
                name = models.CharField(max_length=80)

            class Book(models.Model):
                author = models.ForeignKey(Author, on_delete=models.CASCADE)
                title = models.CharField(max_length=80)
                created = models.DateTimeField(default=timezone.now)
        """
        self.write("books/models.py", models)
        self.python("-m", "django", "makemigrations", "books", "--noinput")
        self.write(
            "books/migrations/0002_seed.py",
            """
            from datetime import UTC, datetime

            from django.db import migrations

            def seed(apps, schema_editor):
                Author = apps.get_model('books', 'Author')
                Book = apps.get_model('books', 'Book')
                author = Author.objects.create(name='Octavia Butler')
                Book.objects.create(
                    author=author, title='Kindred', created=datetime(2026, 1, 1, tzinfo=UTC)
                )

            class Migration(migrations.Migration):
                dependencies = [('books', '0001_initial')]
                operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
        """,
        )
        self.python("-m", "django", "migrate", "--noinput")
        original = self.snapshot("books.sqlite3")

        files = [
            "books/models.py",
            "books/migrations/0001_initial.py",
            "books/migrations/0002_seed.py",
        ]
        proposal = self.python("-m", "django_orm.port", *files)
        self.assertIn("+from django_orm.db import migrations", proposal)
        self.assertIn(
            "from django.db import models", (self.root / files[0]).read_text()
        )
        self.python("-m", "django_orm.port", "--write", *files)
        self.assertEqual(self.python("-m", "django_orm.port", *files), "")
        self.python("-m", "django_orm", "makemigrations", "--check", "--dry-run")
        plan = self.python("-m", "django_orm", "migrate", "--plan")
        self.assertIn("No planned migration operations", plan)
        self.assertEqual(self.snapshot("books.sqlite3"), original)

        model_file = self.root / "books/models.py"
        with model_file.open("a") as handle:
            handle.write("    pages = models.PositiveIntegerField(default=0)\n")
        self.python("-m", "django_orm", "makemigrations", "books", "--noinput")
        self.python("-m", "django_orm", "migrate", "--noinput")
        self.python(
            "-m", "django_orm", "migrate", "--noinput", database="replay.sqlite3"
        )
        upgraded = self.snapshot("books.sqlite3")
        self.assertEqual(upgraded, self.snapshot("replay.sqlite3"))
        self.assertEqual(upgraded[1][:2], original[1])
        self.assertEqual(upgraded[2][0][:-1], original[2][0])
        self.assertEqual(upgraded[2][0][-1], 0)

        self.python("-m", "django_orm", "migrate", "books", "0002", "--noinput")
        reverted = self.snapshot("books.sqlite3")
        self.assertEqual(reverted[1:], original[1:])
        self.assertNotIn("pages", dict(reverted[0])["books_book"])

    def snapshot(self, database):
        with closing(sqlite3.connect(self.root / database)) as connection:
            schema = connection.execute(
                "SELECT name, sql FROM sqlite_master WHERE name LIKE 'books_%' ORDER BY name"
            ).fetchall()
            migration_history = connection.execute(
                "SELECT app, name FROM django_migrations ORDER BY id"
            ).fetchall()
            columns = "id, title, author_id, created"
            field_names = {
                row[1] for row in connection.execute("PRAGMA table_info(books_book)")
            }
            if "pages" in field_names:
                columns += ", pages"
            books = connection.execute(
                f"SELECT {columns} FROM books_book ORDER BY id"
            ).fetchall()
        return schema, migration_history, books
