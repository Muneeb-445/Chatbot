"""The built React app, served by FastAPI."""

import pytest
from fastapi.testclient import TestClient

from app.api import frontend


@pytest.fixture
def dist(tmp_path, monkeypatch):
    """A small build, so the tests do not need Node.js."""
    folder = tmp_path / "dist"
    (folder / "assets").mkdir(parents=True)
    (folder / "index.html").write_text("<title>Personal Assistant</title>")
    (folder / "favicon.svg").write_text("<svg></svg>")
    (folder / "assets" / "index-abc.js").write_text("run()")
    (tmp_path / "secret.txt").write_text("secret")
    monkeypatch.setattr(frontend, "DIST_DIR", folder)
    return folder


@pytest.fixture
def web(dist, isolated_db):
    from app.main import create_app

    with TestClient(create_app()) as client:
        yield client


@pytest.mark.parametrize("path", ["/", "/chat", "/chat/12", "/notes/new", "/login", "/unknown"])
def test_page_addresses_get_the_app(web: TestClient, path: str):
    response = web.get(path)

    assert response.status_code == 200
    assert "Personal Assistant" in response.text
    assert response.headers["content-type"].startswith("text/html")
    assert response.headers["cache-control"] == "no-cache"


def test_files_of_the_build(web: TestClient):
    script = web.get("/assets/index-abc.js")

    assert script.text == "run()"
    assert script.headers["content-type"].startswith("text/javascript")
    assert "immutable" in script.headers["cache-control"]
    assert web.get("/favicon.svg").headers["content-type"].startswith("image/svg+xml")


@pytest.mark.parametrize(
    "path", ["/assets/old-123.js", "/static/js/main.js", "/robots.txt", "/.env", "/notes/a.txt"]
)
def test_missing_files_are_not_a_page(web: TestClient, path: str):
    response = web.get(path)

    assert response.status_code == 404
    assert "cache-control" not in response.headers


@pytest.mark.parametrize(
    "path",
    [
        "/..%2Fsecret.txt",
        "/..%5Csecret.txt",
        "/%2e%2e/secret.txt",
        "/assets/..%2F..%2Fsecret.txt",
        "/assets/..%5C..%5Csecret.txt",
    ],
)
def test_files_outside_the_build_are_never_sent(web: TestClient, path: str):
    response = web.get(path)

    assert response.status_code == 404
    assert "secret" not in response.text


@pytest.mark.parametrize("method", ["GET", "POST", "PATCH", "DELETE"])
def test_unknown_api_addresses_stay_json(web: TestClient, method: str):
    response = web.request(method, "/api/unknown")

    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_the_api_still_answers(web: TestClient):
    assert web.get("/api/notes").status_code == 401
    assert web.get("/openapi.json").status_code == 200


def test_without_a_build_the_page_says_what_to_do(web: TestClient, dist):
    (dist / "index.html").unlink()

    response = web.get("/chat")

    assert response.status_code == 503
    assert "npm run build" in response.text
    assert web.get("/api/health").status_code == 200
