import json
import re
from secrets import token_urlsafe
import time

import pytest

from app import app
from hosted_auth import AuthError


NEW_USER = "9a000000-0000-4000-a000-000000000001"
ADMIN = "9a000000-0000-4000-a000-000000000002"
EMAIL = "new@example.invalid"
PASSWORD = token_urlsafe(20)
TEST_ACCESS_TOKEN = token_urlsafe(24)
ORIGIN = {"Origin": "http://localhost"}


@pytest.fixture
def hosted(monkeypatch):
    monkeypatch.setitem(app.config, "SUPABASE_URL", "https://example.invalid")
    monkeypatch.setitem(app.config, "SUPABASE_PUBLISHABLE_KEY", "example-publishable-key")
    monkeypatch.setitem(app.config, "SAMAVESH_PUBLIC_URL", "https://samavesh.example.invalid")
    monkeypatch.setitem(app.config, "SAMAVESH_ADMIN_USER_ID", ADMIN)
    sessions = {}

    def start(user_id, token, expires):
        login_id = f"session-{len(sessions)}"
        sessions[login_id] = (user_id, token, expires)
        return login_id

    def account(login_id):
        entry = sessions.get(login_id)
        return entry[0] if entry and entry[2] > time.time() else None

    def end(login_id):
        entry = sessions.pop(login_id, None)
        return entry[1] if entry else None

    monkeypatch.setattr("auth_sessions.start", start)
    monkeypatch.setattr("auth_sessions.account", account)
    monkeypatch.setattr("auth_sessions.end", end)
    return app.test_client()


def token(client, path):
    page = client.get(path)
    assert page.status_code == 200
    match = re.search(rb'name="project_token" value="([^"]+)"', page.data)
    assert match
    return match[1].decode()


def provider_response():
    return {"user": {"id": NEW_USER, "user_metadata": {"role": "admin"}},
            "access_token": TEST_ACCESS_TOKEN, "expires_in": 3600}


def test_signup_verification_then_login_and_signout(hosted, monkeypatch):
    calls = []
    confirmed = False

    def auth(path, **kwargs):
        calls.append((path, kwargs))
        if path.startswith("signup?"):
            return {"id": NEW_USER}
        if path.startswith("token?") and not confirmed:
            raise AuthError(400, "email_not_confirmed")
        if path.startswith("token?"):
            return provider_response()
        return {}

    monkeypatch.setattr("hosted_auth.auth_request", auth)
    assert b"Sign Up" in hosted.get("/sign-in").data
    csrf = token(hosted, "/sign-up")
    signup = {"email": EMAIL, "password": PASSWORD, "password_confirmation": PASSWORD, "project_token": csrf}
    assert hosted.post("/sign-up", data=signup | {"project_token": "bad"}).status_code == 400
    assert hosted.post("/sign-up", data=signup | {"email": "bad"}).status_code == 400
    assert hosted.post("/sign-up", data=signup | {"password_confirmation": "different"}).status_code == 400
    assert hosted.post("/sign-up", data=signup | {"password": "short", "password_confirmation": "short"}).status_code == 400
    assert calls == []
    response = hosted.post("/sign-up", data=signup, follow_redirects=True)
    assert b"confirmation link" in response.data
    assert calls == [
        ("signup?redirect_to=https%3A%2F%2Fsamavesh.example.invalid%2Fsign-in",
         {"credentials": {"email": EMAIL, "password": PASSWORD}}),
    ]
    sign_in = {"email": EMAIL, "password": PASSWORD, "project_token": token(hosted, "/sign-in")}
    response = hosted.post("/sign-in", data=sign_in, headers=ORIGIN)
    assert response.status_code == 401 and b"Confirm your email" in response.data

    confirmed = True
    response = hosted.post("/sign-in", data=sign_in, headers=ORIGIN)
    assert response.location == "/plant-specs"
    assert TEST_ACCESS_TOKEN.encode() not in response.data
    assert TEST_ACCESS_TOKEN not in response.headers.get("Set-Cookie", "")
    for path in ("/", "/team"):
        page = hosted.get(path)
        assert b"Sign Out" in page.data
        assert page.headers["Cache-Control"] == "private, no-store"
    assert hosted.get("/admin/projects").status_code == 403
    assert hosted.post("/sign-out", data={"project_token": "bad"}).status_code == 400

    valid = token(hosted, "/")
    response = hosted.post("/sign-out", headers=ORIGIN, data={"project_token": valid})
    assert response.location == "/sign-in"
    assert calls[-1] == ("logout?scope=local", {"access_token": TEST_ACCESS_TOKEN})
    assert hosted.get("/admin/projects").location == "/sign-in"
    assert hosted.get("/equipment").location == "/sign-in"


def test_signup_with_confirmation_disabled_and_provider_failure(hosted, monkeypatch):
    result = AuthError(422, "weak_password")

    def auth(path, **kwargs):
        if path == "logout?scope=local":
            raise AuthError(503)
        if isinstance(result, AuthError):
            raise result
        return result

    monkeypatch.setattr("hosted_auth.auth_request", auth)
    signup = {"email": EMAIL, "password": PASSWORD, "password_confirmation": PASSWORD,
              "project_token": token(hosted, "/sign-up")}
    for code, status in (("weak_password", 400), ("signup_disabled", 403), ("rate_limit", 429),
                         ("registration_error", 503)):
        result = AuthError(status, code)
        assert hosted.post("/sign-up", data=signup).status_code == status
    result = AuthError(422, "user_already_exists")
    response = hosted.post("/sign-up", data=signup, follow_redirects=True)
    assert b"confirmation link" in response.data
    result = provider_response()
    assert hosted.post("/sign-up", data=signup).location == "/plant-specs"
    assert hosted.get("/admin/projects").status_code == 403
    csrf = token(hosted, "/")
    assert hosted.post("/sign-out", data={"project_token": csrf}).location == "/sign-in"
    assert hosted.get("/equipment").location == "/sign-in"


def test_signout_request_uses_user_access_token(hosted, monkeypatch):
    def open_request(request, timeout):
        assert request.full_url == "https://example.invalid/auth/v1/logout?scope=local"
        assert request.method == "POST"
        assert request.get_header("Authorization") == f"Bearer {TEST_ACCESS_TOKEN}"
        assert request.get_header("Apikey") == "example-publishable-key"
        assert timeout > 0 and request.data is None

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return None

            def read(self):
                return b""

        return Response()

    from types import SimpleNamespace
    from hosted_auth import auth_request
    monkeypatch.setattr("hosted_auth.build_opener", lambda _: SimpleNamespace(open=open_request))
    with app.app_context():
        assert auth_request("logout?scope=local", access_token=TEST_ACCESS_TOKEN) == {}
