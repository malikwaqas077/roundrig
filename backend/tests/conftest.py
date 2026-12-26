import pytest
from fastapi.testclient import TestClient

from roundrig import config


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    from roundrig import api
    monkeypatch.setattr(config, "VAR", tmp_path)
    api.HISTORY.clear()
    api.RECENT.clear()


@pytest.fixture
def client():
    from roundrig.api import app
    with TestClient(app) as c:
        yield c
