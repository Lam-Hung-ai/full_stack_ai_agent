"""Register shared fixtures for the complete test suite."""

import os

# Settings need these two. Tests without a database would otherwise pass only
# after one that has set them; the `pg` fixture replaces both.
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://x:x@127.0.0.1:1/x")
os.environ.setdefault("JWT_SECRET", "test-only-signing-key-at-least-32-bytes-long")

pytest_plugins = (
    "tests.fixtures.ai",
    "tests.fixtures.auth",
    "tests.fixtures.client",
    "tests.fixtures.database",
    "tests.fixtures.mail",
    "tests.fixtures.storage",
)
