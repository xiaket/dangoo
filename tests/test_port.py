from unittest import TestCase

from django_orm.port import rewrite_imports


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
            b"from django import (", b"from django_orm import ("
        ).replace(
            b"import django.db.models.deletion\r\n",
            b"import django_orm.db.models.deletion, django_orm as django\r\n",
        )
        self.assertEqual(rewrite_imports(original), expected)
        self.assertEqual(rewrite_imports(expected), expected)
