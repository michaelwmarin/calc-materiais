"""Routes behind a URL prefix, whether the proxy removes it (as the Hub does) or keeps it."""

from collections.abc import Generator
import os
import subprocess
import sys

from fastapi import Request
from fastapi.exceptions import FastAPIDeprecationWarning
from fastapi.testclient import TestClient
import pytest

from app.core.config import get_settings
from app.core.database import get_db
from app.main import create_app
from app.models.user import User


@pytest.fixture()
def prefixed(
    client: TestClient, admin_user: User, monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest
) -> Generator[TestClient, None, None]:
    """An application created with the BASE_PATH of the parameter, on the database of `client`."""
    monkeypatch.setenv("BASE_PATH", request.param)
    get_settings.cache_clear()
    try:
        app = create_app()

        @app.get("/api/_scope")
        def scope(request: Request) -> dict[str, str]:
            return {"root_path": request.scope["root_path"]}

        app.dependency_overrides[get_db] = client.app.dependency_overrides[get_db]
        with TestClient(app) as test_client:
            yield test_client
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def _login(client: TestClient, prefix: str) -> str:
    response = client.post(
        f"{prefix}/api/auth/login", json={"email": "admin@calcmateriais.com", "password": "AdminPass123!"}
    )
    assert response.status_code == 200
    return response.headers["set-cookie"]


@pytest.mark.parametrize("prefixed", [""], indirect=True)
def test_without_a_prefix(prefixed: TestClient) -> None:
    assert prefixed.get("/api/health").status_code == 200
    assert prefixed.get("/api/projects").status_code == 401
    assert prefixed.get("/materiais/api/health").status_code == 404
    assert prefixed.get("/api/openapi.json").status_code == 404
    assert prefixed.get("/api/_scope").json() == {"root_path": ""}
    assert "path=/;" in f"{_login(prefixed, '').lower()};"


@pytest.mark.parametrize("prefixed", ["/materiais", "materiais/"], indirect=True)
@pytest.mark.parametrize("prefix", ["", "/materiais"], ids=["removido", "mantido"])
def test_with_a_prefix(prefixed: TestClient, prefix: str) -> None:
    assert prefixed.get("/health").status_code == 200  # the container's own check
    assert prefixed.get(f"{prefix}/api/health").status_code == 200
    assert prefixed.get(f"{prefix}/api/projects").status_code == 401
    assert prefixed.get(f"{prefix}/api/openapi.json").status_code == 404
    assert prefixed.get(f"{prefix}/api/_scope").json() == {"root_path": "/materiais"}
    redirect = prefixed.get(f"{prefix}/api/projects/", follow_redirects=False)
    assert (redirect.status_code, redirect.headers["location"]) == (307, f"http://testserver{prefix}/api/projects")
    assert "path=/materiais;" in f"{_login(prefixed, prefix).lower()};"


@pytest.mark.parametrize("prefixed", ["/materiais"], indirect=True)
@pytest.mark.parametrize("prefix", ["", "/materiais"], ids=["removido", "mantido"])
def test_the_protections_stay_the_same_behind_a_prefix(prefixed: TestClient, prefix: str) -> None:
    _login(prefixed, prefix)
    url, body = f"{prefix}/api/projects", {"name": "Obra", "usage_type": "REFORMA"}
    # The cookie only goes along with the prefix in the path, as the browser sees it
    assert prefixed.get(url).status_code == (200 if prefix else 401)
    blocked = prefixed.post(url, json=body, headers={"Origin": "https://origem-estranha.example"})
    assert blocked.status_code == 403
    health = prefixed.get(f"{prefix}/api/health")
    assert health.headers["x-content-type-options"] == "nosniff" and health.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("prefix", ["", "/materiais"], ids=["removido", "mantido"])
def test_the_docs_use_the_prefix_when_turned_on(monkeypatch: pytest.MonkeyPatch, prefix: str) -> None:
    monkeypatch.setenv("BASE_PATH", "/materiais")
    monkeypatch.setenv("ENABLE_API_DOCS", "true")
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())  # without `with`: no start or stop of the application
        assert client.get(f"{prefix}/api/openapi.json").json()["servers"] == [{"url": "/materiais"}]
        assert "/materiais/api/openapi.json" in client.get(f"{prefix}/api/docs").text
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


@pytest.mark.parametrize("base_path", ["", "/materiais"])
def test_the_application_starts_without_the_deprecation_warning(base_path: str) -> None:
    """In a new process, since the module creates the application when it is imported."""
    name = FastAPIDeprecationWarning.__name__
    code = (
        "import warnings\n"
        f"from fastapi.exceptions import {name}\n"
        f"warnings.simplefilter('error', {name})\n"
        "import app.main\n"
    )
    env = {**os.environ, "BASE_PATH": base_path}
    result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
