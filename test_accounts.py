from fastapi.testclient import TestClient
from app import create_app


def test_signup_creates_account(tmp_path):
    with TestClient(create_app(tmp_path / "test.db")) as client:
        response = client.post("/create_user", data={
            "username": "bikeclub", "password": "demo-only", "confirm": "demo-only"
        }, follow_redirects=False)
        assert response.status_code == 303
        response = client.post("/login", data={
            "username": "bikeclub", "password": "demo-only"
        }, follow_redirects=False)
        assert response.status_code == 303
        assert response.headers["location"] == "/"
        assert 'href="/logout"' in client.get("/").text


def test_signup_explains_mismatched_passwords(tmp_path):
    with TestClient(create_app(tmp_path / "test.db")) as client:
        response = client.post("/create_user", data={
            "username": "bikeclub", "password": "first", "confirm": "second"
        })
        assert response.status_code == 400
        assert "Passwords do not match" in response.text


def test_signup_explains_taken_username(tmp_path):
    with TestClient(create_app(tmp_path / "test.db")) as client:
        response = client.post("/create_user", data={
            "username": "quail", "password": "demo-only", "confirm": "demo-only"
        })
        assert response.status_code == 400
        assert "Username is already taken" in response.text


def test_wrong_password_leaves_visitor_logged_out(tmp_path):
    with TestClient(create_app(tmp_path / "test.db")) as client:
        response = client.post("/login", data={"username": "quail", "password": "wrong"})
        assert response.status_code == 400
        assert "Incorrect username or password" in response.text
        assert 'href="/logout"' not in client.get("/").text


def test_logout_switches_menu_back(tmp_path):
    with TestClient(create_app(tmp_path / "test.db")) as client:
        client.post("/login", data={"username": "quail", "password": "acorn"})
        assert 'href="/logout"' in client.get("/").text
        response = client.get("/logout", follow_redirects=False)
        assert response.status_code == 303
        page = client.get("/").text
        assert 'href="/login"' in page
        assert 'href="/logout"' not in page


def test_render_sets_secure_session_cookie(tmp_path, monkeypatch):
    monkeypatch.setenv("RENDER", "true")
    with TestClient(create_app(tmp_path / "test.db")) as client:
        response = client.post("/login", data={"username": "quail", "password": "acorn"},
                               follow_redirects=False)
        assert "; secure" in response.headers["set-cookie"].lower()
        response = client.get("/logout", follow_redirects=False)
        assert "; secure" in response.headers["set-cookie"].lower()
