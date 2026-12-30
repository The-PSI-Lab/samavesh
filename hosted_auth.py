"""Supabase registration and authentication for hosted SAMAVESH."""

from dataclasses import dataclass
import json
import os
import re
import time
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID

from flask import abort, current_app, flash, g, redirect, render_template, request, session, url_for

import auth_sessions


PUBLIC_ENDPOINTS = {"landing", "team", "static", "sign_in", "sign_up"}
LOCAL_PRINT_ENDPOINTS = {"request_print_otp", "professor_approve", "verify_print_otp", "mock_mailbox"}
EMAIL = re.compile(r"[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+\Z")


@dataclass(frozen=True)
class Identity:
    user_id: str
    access_token: str
    expires_at: int


class AuthError(Exception):
    def __init__(self, status, code=""):
        self.status = status
        self.code = code


class NoAuthRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def auth_request(path, *, credentials=None, access_token=None):
    config = current_app.config
    headers = {"apikey": config["SUPABASE_PUBLISHABLE_KEY"], "Content-Type": "application/json"}
    if access_token:
        headers["Authorization"] = "Bearer " + access_token
    call = Request(
        config["SUPABASE_URL"] + "/auth/v1/" + path,
        data=json.dumps(credentials).encode() if credentials else None,
        headers=headers,
        method="POST",
    )
    try:
        with build_opener(NoAuthRedirect()).open(call, timeout=8) as response:
            body = response.read()
            return json.loads(body) if body else {}
    except HTTPError as error:
        with error:
            try:
                payload = json.loads(error.read(16384))
                code = payload.get("error_code") or payload.get("code") or ""
            except (ValueError, AttributeError, OSError):
                code = ""
        raise AuthError(error.code, code) from None
    except (OSError, ValueError):
        raise AuthError(503) from None


def identity(result):
    try:
        user_id = str(UUID(result["user"]["id"]))
        access_token = result["access_token"]
        expires_in = int(result["expires_in"])
        if expires_in <= 0 or not isinstance(access_token, str) or not access_token:
            raise ValueError
        return Identity(user_id, access_token, int(time.time()) + min(expires_in, 3600))
    except (ValueError, TypeError, AttributeError, KeyError):
        raise AuthError(503) from None


def authenticate(email, password):
    return identity(auth_request("token?grant_type=password", credentials={"email": email, "password": password}))


def register_user(email, password):
    path = "signup"
    public_url = current_app.config["SAMAVESH_PUBLIC_URL"]
    if public_url:
        path += "?" + urlencode({"redirect_to": public_url + url_for("sign_in")})
    result = auth_request(path, credentials={"email": email, "password": password})
    if not isinstance(result, dict):
        raise AuthError(503)
    if result.get("access_token"):
        return identity(result)
    if not (result.get("id") or isinstance(result.get("user"), dict)):
        raise AuthError(503)
    return None


def begin_session(user):
    login_id = auth_sessions.start(user.user_id, user.access_token, user.expires_at)
    session.clear()
    session["auth_session"] = login_id


def account_id():
    return g.get("auth_account")


def is_admin():
    user = account_id()
    return user is not None and user == current_app.config["SAMAVESH_ADMIN_USER_ID"]


def register_auth(app, csrf):
    names = ("SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY", "SAMAVESH_POSTGRES_DSN", "SAMAVESH_ADMIN_USER_ID")
    app.config.update({name: os.getenv(name, "").strip() for name in names})
    app.config["SAMAVESH_PUBLIC_URL"] = (os.getenv("SAMAVESH_PUBLIC_URL") or os.getenv("RENDER_EXTERNAL_URL") or "").rstrip("/")
    if any(app.config[name] for name in names) or os.getenv("RENDER") == "true":
        if not all(app.config[name] for name in names[:3]) or len(os.getenv("SAMAVESH_SECRET_KEY", "")) < 32:
            raise RuntimeError("Configure Supabase URL, publishable key, Postgres DSN and a persistent SAMAVESH_SECRET_KEY.")
        origin = urlsplit(app.config["SUPABASE_URL"])
        if origin.scheme != "https" or not origin.hostname or origin.username or origin.path not in ("", "/") or origin.query or origin.fragment:
            raise RuntimeError("SUPABASE_URL must be the HTTPS Supabase project origin.")
        app.config["SUPABASE_URL"] = app.config["SUPABASE_URL"].rstrip("/")
        from psycopg import ProgrammingError
        from psycopg.conninfo import conninfo_to_dict

        try:
            connection = conninfo_to_dict(app.config["SAMAVESH_POSTGRES_DSN"])
        except ProgrammingError:
            raise RuntimeError("SAMAVESH_POSTGRES_DSN must be a valid Postgres connection string.") from None
        if connection.get("sslmode") != "verify-full":
            raise RuntimeError("Set sslmode=verify-full in SAMAVESH_POSTGRES_DSN.")
        public_url = app.config["SAMAVESH_PUBLIC_URL"]
        if public_url:
            origin = urlsplit(public_url)
            allow_http = origin.scheme == "http" and origin.hostname in {"localhost", "127.0.0.1"}
            if (
                (origin.scheme != "https" and not allow_http) or not origin.hostname
                or origin.username or origin.path or origin.query or origin.fragment
            ):
                raise RuntimeError("SAMAVESH_PUBLIC_URL must be your application origin.")
        admin = app.config["SAMAVESH_ADMIN_USER_ID"]
        if admin:
            try:
                app.config["SAMAVESH_ADMIN_USER_ID"] = str(UUID(admin))
            except ValueError:
                raise RuntimeError("SAMAVESH_ADMIN_USER_ID must be the Supabase Auth user UUID.") from None
        app.config.update(SESSION_COOKIE_SECURE=True, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")

    @app.before_request
    def hosted_access():
        if not app.config["SUPABASE_URL"] or request.endpoint in {None, "static"}:
            return None
        if request.endpoint in LOCAL_PRINT_ENDPOINTS:
            abort(404)
        login_id = session.get("auth_session")
        if login_id:
            g.auth_account = auth_sessions.account(login_id)
        if (login_id and not account_id()) or "account_id" in session:
            session.clear()
        if request.endpoint not in PUBLIC_ENDPOINTS and not account_id():
            return redirect(url_for("sign_in"), code=303)

    @app.after_request
    def private_hosted_pages(response):
        if app.config["SUPABASE_URL"] and request.endpoint != "static":
            response.headers["Cache-Control"] = "private, no-store"
        return response

    @app.context_processor
    def hosted_template_context():
        return {
            "hosted_auth": bool(app.config["SUPABASE_URL"]),
            "hosted_admin": is_admin(),
            "signed_in": account_id() is not None,
        }

    @app.route("/sign-in", methods=["GET", "POST"])
    def sign_in():
        if not app.config["SUPABASE_URL"]:
            abort(404)
        if account_id():
            return redirect(url_for("plant_specs"))
        if request.method == "GET":
            return render_template("sign_in.html")
        csrf()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        if not 0 < len(email) <= 320 or not 0 < len(password) <= 1024:
            return render_template("sign_in.html", email=email[:320], error="Enter your email and password."), 400
        try:
            user = authenticate(email, password)
        except AuthError as error:
            if error.code == "email_not_confirmed":
                message, status = "Confirm your email before signing in.", 401
            elif error.status == 429:
                message, status = "Too many sign-in attempts. Try again later.", 429
            elif error.status in (400, 401, 403, 422):
                message, status = "Email or password could not be verified.", 401
            else:
                message, status = "Sign-in is temporarily unavailable.", 503
            return render_template("sign_in.html", email=email, error=message), status
        begin_session(user)
        return redirect(url_for("plant_specs"), code=303)

    @app.route("/sign-up", methods=["GET", "POST"])
    def sign_up():
        if not app.config["SUPABASE_URL"]:
            abort(404)
        if account_id():
            return redirect(url_for("plant_specs"))
        if request.method == "GET":
            return render_template("sign_up.html")
        csrf()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        confirmation = request.form.get("password_confirmation", "")
        if len(email) > 320 or not EMAIL.fullmatch(email):
            return render_template("sign_up.html", email=email[:320], error="Enter a valid email address."), 400
        if len(password) < 8 or len(password.encode()) > 72:
            return render_template("sign_up.html", email=email, error="Use at least 8 characters and at most 72 bytes."), 400
        if password != confirmation:
            return render_template("sign_up.html", email=email, error="The passwords do not match."), 400
        try:
            user = register_user(email, password)
        except AuthError as error:
            if error.code in {"user_already_exists", "email_exists"}:
                user = None
            else:
                if error.code in {"signup_disabled", "email_provider_disabled"}:
                    message, status = "Account registration is currently closed.", 403
                elif error.status == 429:
                    message, status = "Too many registration attempts. Try again later.", 429
                elif error.code == "weak_password":
                    message, status = "This password does not meet the security requirements. Choose a stronger password.", 400
                elif error.code in {"email_address_invalid", "validation_failed"}:
                    message, status = "Check your email address and password and try again.", 400
                else:
                    message, status = "Registration is temporarily unavailable.", 503
                return render_template("sign_up.html", email=email, error=message), status
        if user:
            begin_session(user)
            return redirect(url_for("plant_specs"), code=303)
        flash("If this address can be registered, you’ll receive a confirmation link. After confirming, sign in. If you already have an account, sign in now.", "status")
        return redirect(url_for("sign_in"), code=303)

    @app.post("/sign-out")
    def sign_out():
        if not app.config["SUPABASE_URL"]:
            abort(404)
        csrf()
        access_token = auth_sessions.end(session["auth_session"])
        session.clear()
        if access_token:
            try:
                auth_request("logout?scope=local", access_token=access_token)
            except AuthError as error:
                if error.status not in (401, 403, 404):
                    current_app.logger.warning("Supabase could not confirm sign-out for a discarded local session.")
        return redirect(url_for("sign_in"), code=303)
