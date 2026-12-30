"""Supabase password sign-in for the hosted SAMAVESH application."""

import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID

from flask import abort, current_app, redirect, render_template, request, session, url_for


PUBLIC_ENDPOINTS = {"landing", "team", "static", "sign_in"}
LOCAL_PRINT_ENDPOINTS = {"request_print_otp", "professor_approve", "verify_print_otp", "mock_mailbox"}


class NoAuthRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def authenticate(email, password):
    config = current_app.config
    credentials = json.dumps({"email": email, "password": password}).encode()
    call = Request(
        config["SUPABASE_URL"] + "/auth/v1/token?grant_type=password",
        data=credentials,
        headers={"apikey": config["SUPABASE_PUBLISHABLE_KEY"], "Content-Type": "application/json"},
    )
    try:
        with build_opener(NoAuthRedirect()).open(call, timeout=8) as response:
            result = json.load(response)
        user_id = str(UUID(result["user"]["id"]))
        expires_in = int(result["expires_in"])
        if expires_in <= 0:
            raise ValueError("Expired sign-in response")
        return user_id, int(time.time()) + min(expires_in, 3600)
    except HTTPError as error:
        error.close()
        if error.code in (400, 401, 403, 422):
            return None
        if error.code == 429:
            abort(429, "Too many sign-in attempts. Try again later.")
        abort(503, "Sign-in is temporarily unavailable.")
    except (URLError, TimeoutError, ValueError, TypeError, KeyError):
        abort(503, "Sign-in is temporarily unavailable.")


def account_id():
    if current_app.config["SUPABASE_URL"]:
        return session.get("account_id")
    return None


def is_admin():
    user = account_id()
    return user is not None and user == current_app.config["SAMAVESH_ADMIN_USER_ID"]


def register_auth(app, csrf):
    names = ("SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY", "SAMAVESH_POSTGRES_DSN", "SAMAVESH_ADMIN_USER_ID")
    app.config.update({name: os.getenv(name, "").strip() for name in names})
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
        admin = app.config["SAMAVESH_ADMIN_USER_ID"]
        if admin:
            try:
                app.config["SAMAVESH_ADMIN_USER_ID"] = str(UUID(admin))
            except ValueError:
                raise RuntimeError("SAMAVESH_ADMIN_USER_ID must be the Supabase Auth user UUID.") from None
        app.config.update(SESSION_COOKIE_SECURE=True, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")

    @app.before_request
    def hosted_access():
        if not app.config["SUPABASE_URL"] or request.endpoint is None:
            return None
        if request.endpoint in LOCAL_PRINT_ENDPOINTS:
            abort(404)
        if account_id() and session.get("account_expires", 0) <= time.time():
            session.clear()
        if request.endpoint not in PUBLIC_ENDPOINTS and not account_id():
            return redirect(url_for("sign_in"), code=303)

    @app.after_request
    def private_hosted_pages(response):
        if app.config["SUPABASE_URL"] and request.endpoint not in {"landing", "team", "static"}:
            response.headers["Cache-Control"] = "private, no-store"
        return response

    @app.context_processor
    def hosted_template_context():
        return {"hosted_auth": bool(app.config["SUPABASE_URL"]), "hosted_admin": is_admin()}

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
        identity = authenticate(email, password) if 0 < len(email) <= 320 and 0 < len(password) <= 1024 else None
        if identity is None:
            return render_template("sign_in.html", error="Email or password could not be verified."), 401
        session.clear()
        session["account_id"], session["account_expires"] = identity
        return redirect(url_for("plant_specs"), code=303)

    @app.post("/sign-out")
    def sign_out():
        if not app.config["SUPABASE_URL"]:
            abort(404)
        csrf()
        session.clear()
        return redirect(url_for("landing"), code=303)
