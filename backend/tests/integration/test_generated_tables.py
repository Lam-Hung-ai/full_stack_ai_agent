"""generated_tables.py must be what `db generate` makes of the committed schema:
a stale file compiles and passes type checks, then fails at run time."""

import subprocess
import sys

from app.tools.database import BACKEND_DIR

COMMITTED = BACKEND_DIR / "src/app/infrastructure/database/generated_tables.py"


def test_generated_tables_match_the_schema(pg, tmp_path):
    fresh = tmp_path / "generated_tables.py"
    # A process of its own: sqlacodegen leaves its connection open. DATABASE_URL
    # is the one the `pg` fixture has set.
    command = [sys.executable, "-m", "app.tools.database", "generate"]
    subprocess.run([*command, "--output", str(fresh)], check=True, capture_output=True)
    assert fresh.read_text("utf-8") == COMMITTED.read_text("utf-8")
