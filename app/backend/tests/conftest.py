import os
import sys
import tempfile
from pathlib import Path

import pytest

# Tests never use the demo's database (app/state): every app a test creates without its own state folder writes to
# this throwaway folder, and nothing is seeded unless a test asks for it. Set before beta_demo.config is imported.
os.environ["BETA_STATE_DIR"] = tempfile.mkdtemp(prefix="beta_pytest_state_")
os.environ["BETA_SEED_DEMO"] = "0"

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from beta_demo.repository import LocalFileRepository  # noqa: E402


@pytest.fixture(scope="session")
def repo():
    return LocalFileRepository()


@pytest.fixture()
def client(tmp_path, repo):
    from fastapi.testclient import TestClient
    from beta_demo.api import create_app

    app = create_app(repo=repo, state_dir=tmp_path)
    with TestClient(app) as c:
        yield c


def as_user(client, role):
    """Headers for the demo user holding `role`."""
    users = client.get("/api/users").json()
    u = next(u for u in users if u["role"] == role)
    return {"X-Demo-User": u["id"]}
