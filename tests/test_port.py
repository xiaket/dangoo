import os
from importlib.machinery import SourceFileLoader
from pathlib import Path
from py_compile import PycInvalidationMode, compile as compile_bytecode
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from dangoo.port import rewrite_imports, save


class PortTests(TestCase):
    def test_port_preserves_bindings_encoding_and_non_import_text(self):
        original = (
            b"# coding: latin-1\r\n"
            b"from django import (\r\n"
            b"    forms as app_forms,\r\n"
            b")\r\n"
            b"import django.db.models.deletion\r\n"
            b"from django.contrib import admin\r\n"
            b"from .django import db\r\n"
            b"message = 'caf\xe9 django.db.models.deletion'\r\n"
            b"on_delete = django.db.models.deletion.CASCADE\r\n"
        )
        expected = original.replace(
            b"from django import (", b"from dangoo import ("
        ).replace(
            b"import django.db.models.deletion\r\n",
            b"import dangoo.db.models.deletion, dangoo as django\r\n",
        )
        self.assertEqual(rewrite_imports(original), expected)
        self.assertEqual(rewrite_imports(expected), expected)

    def test_port_invalidates_same_second_bytecode(self):
        original = b"from django.db import models\n"
        timestamp = 1_700_000_000_000_000_000
        chmod = Path.chmod

        def chmod_with_same_timestamp(path, mode):
            chmod(path, mode)
            os.utime(path, ns=(timestamp, timestamp))

        with TemporaryDirectory() as directory:
            source = Path(directory) / "models.py"
            source.write_bytes(original)
            os.utime(source, ns=(timestamp, timestamp))
            compile_bytecode(
                str(source), doraise=True, invalidation_mode=PycInvalidationMode.TIMESTAMP
            )
            with patch.object(Path, "chmod", chmod_with_same_timestamp):
                save(source, rewrite_imports(original))

            loader = SourceFileLoader("models", str(source))
            self.assertIn("dangoo.db", loader.get_code("models").co_names)
