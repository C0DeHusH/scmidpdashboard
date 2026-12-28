"""Offline test of cross-instance account changes and stale writes."""
import io
import os
from pathlib import Path
import secrets
import sys
from unittest.mock import patch
from urllib.error import HTTPError
from flask import Flask
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from dashboard.accounts import install, COOKIE
from dashboard.cloud_state import VercelBlobState


class Store:
    body = None
    number = 0
    conflict = False

    def open(self, req, timeout):
        headers = {k.lower(): v for k, v in req.header_items()}
        assert headers["authorization"] == "Bearer example"
        tag = f'"v{self.number}"'
        if req.get_method() == "GET":
            assert req.full_url.endswith("/access/accounts.sqlite3?cache=0")
            if not self.body:
                raise HTTPError(req.full_url, 404, "", {}, None)
            result = io.BytesIO(self.body)
            result.headers = {"etag": tag}
            return result
        assert headers["x-vercel-blob-access"] == "private"
        if self.body:
            assert headers["x-if-match"] == tag
        else:
            assert headers["x-allow-overwrite"] == "0"
        if self.conflict:
            raise HTTPError(req.full_url, 412, "", {}, None)
        self.body = req.data
        self.number += 1
        return io.BytesIO(b"{}")


def instance():
    app = Flask(__name__, template_folder=str(root / "templates"))
    app.testing = True
    install(app, None, True, VercelBlobState())
    app.add_url_rule("/api/bootstrap", "api_bootstrap", lambda: "OK")
    return app.test_client()


def call(client, path, data=None):
    return client.open(path, method="GET" if data is None else "POST",
                       base_url="https://localhost", data=data,
                       headers={"Origin":"https://localhost","x-vercel-oidc-token":"example"}).status_code


if __name__ == "__main__":
    store = Store()
    password = secrets.token_hex(16)
    with patch.dict(os.environ, {"BLOB_STORE_ID": "test","SCM_ADMIN_PASSWORD": password}, clear=True), \
         patch("urllib.request.urlopen", store.open):
        admin = instance()
        assert call(admin, "/login", dict(username="admin",password=password)) == 303
        assert password.encode() not in store.body
        del os.environ["SCM_ADMIN_PASSWORD"]
        settings = dict(username="guest1",role="guest",modules="dashboard")
        assert call(admin, "/accounts", dict(settings, password=password, enabled="on",action="create")) == 303
        guest = instance()
        assert call(guest,"/login",dict(username="guest1",password=password)) == 303
        assert call(guest,"/api/bootstrap") == 200
        assert call(guest,"/accounts") == 403
        store.conflict = True
        assert call(admin,"/accounts",dict(settings,revision="1")) == 409
        assert call(guest,"/api/bootstrap") == 200
        store.conflict = False
        assert call(admin,"/accounts",dict(settings,revision="1")) == 303
        assert call(guest,"/api/bootstrap") == 401
        assert call(instance(),"/login",dict(username="guest1",password=password)) == 401
        print("Private Blob simulation passed")
    # First setup errors should identify the missing requirement.
    store = Store()
    with patch.dict(os.environ, {}, clear=True):
        client = instance()
        result = client.get("/login", base_url="https://localhost")
        assert result.status_code == 503
        assert b"Connect a private Vercel Blob store" in result.data
    with patch.dict(os.environ, {"BLOB_STORE_ID": "test"}, clear=True), \
         patch("urllib.request.urlopen", store.open):
        client = instance()
        result = client.get("/login", base_url="https://localhost", headers={"x-vercel-oidc-token":"example"})
        assert result.status_code == 503
        assert b"SCM_ADMIN_PASSWORD (12" in result.data
    def forbidden(req, timeout):
        raise HTTPError(req.full_url, 403, "", {}, None)
    with patch.dict(os.environ, {"BLOB_STORE_ID": "test"}, clear=True), \
         patch("urllib.request.urlopen", forbidden):
        client = instance()
        result = client.get("/login", base_url="https://localhost", headers={"x-vercel-oidc-token":"example"})
        assert result.status_code == 503
        assert b"Private Blob read failed (HTTP 403)" in result.data
    print("Account setup diagnostics passed")
