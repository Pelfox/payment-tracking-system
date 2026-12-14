import subprocess
import sys
from pathlib import Path


def test_existing_auth_users_permissions_and_payment_history_survive_upgrade(tmp_path):
    project_dir = Path(__file__).resolve().parents[1]
    script = project_dir / "tests" / "support" / "pr14_migration_fixture.py"
    for phase in ("legacy", "upgraded"):
        result = subprocess.run(
            [sys.executable, str(script), phase, str(tmp_path / "legacy.sqlite3")],
            cwd=project_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
