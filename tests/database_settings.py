"""Database settings used by the upstream test runner."""

import json
import os

DATABASES = json.loads(os.environ["DJANGO_ORM_TEST_DATABASES"])
namespace = os.environ["ORM_TEST_NAMESPACE"]
for config in DATABASES.values():
    config["ENGINE"] = config["ENGINE"].replace("django.", f"{namespace}.", 1)

SECRET_KEY = "django_orm_tests_secret_key"
PASSWORD_HASHERS = [f"{namespace}.contrib.auth.hashers.MD5PasswordHasher"]
USE_TZ = False
