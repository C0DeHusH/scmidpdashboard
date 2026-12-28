"""Keep a small SQLite account file locally or in the app's private Blob store."""
import sqlite3
import tempfile
from pathlib import Path
from contextlib import contextmanager
from urllib import error, parse, request
from flask import g


class StorageError(Exception):
    pass


class Changed(StorageError):
    pass


class PrivateAccounts:
    def __init__(self, cloud):
        self.cloud = cloud
        self.key = cloud._key("access/accounts.sqlite3")

    def read(self):
        token, store, _ = self.cloud._auth()
        if not token or not store:
            raise StorageError("Connect a private Vercel Blob store to this project and deployment environment.")
        url = f"https://{store}.private.blob.vercel-storage.com/{parse.quote(self.key)}?cache=0"
        req = request.Request(url, headers={"Authorization": "Bearer " + token})
        try:
            with request.urlopen(req, timeout=12) as response:
                etag = response.headers.get("etag")
                body = response.read()
                if not etag:
                    raise StorageError("The Blob response did not contain a file version. Check the private store connection.")
                if not body.startswith(b"SQLite format 3\0"):
                    raise StorageError("The saved account file is invalid. Restore the account file from a private backup.")
                return body, etag
        except error.HTTPError as exc:
            if exc.code == 404:
                return None, None
            raise StorageError(f"Private Blob read failed (HTTP {exc.code}). Check the store type and project connection.") from exc
        except OSError as exc:
            raise StorageError("Could not reach the private Blob store. Retry or check the connection.") from exc

    def write(self, body, etag):
        try:
            headers = self.cloud._api_headers(content_type="application/octet-stream")
        except RuntimeError as exc:
            raise StorageError("Private Blob credentials are unavailable. Check the project connection.") from exc
        headers.update({"x-api-version": "13", "x-vercel-blob-access": "private",
                        "x-add-random-suffix": "0", "x-allow-overwrite": "1" if etag else "0"})
        if etag:
            headers["x-if-match"] = etag
        url = self.cloud.api_url + "/?" + parse.urlencode({"pathname": self.key})
        req = request.Request(url, data=body, headers=headers, method="PUT")
        try:
            with request.urlopen(req, timeout=12) as response:
                response.read()
        except error.HTTPError as exc:
            if exc.code in (409, 412):
                raise Changed() from exc
            raise StorageError(f"Private Blob save failed (HTTP {exc.code}). Check write permission and the store type.") from exc
        except OSError as exc:
            raise StorageError("Could not save to the private Blob store. Retry or check the connection.") from exc


def account_db(app, root, remote):
    def close_accounts():
        conn = g.pop("account_connection", None)
        try:
            if conn is not None:
                conn.close()
        finally:
            directory = g.pop("account_tempdir", None)
            if directory is not None:
                directory.cleanup()

    @app.teardown_request
    def cleanup(_exc):
        close_accounts()

    @contextmanager
    def db():
        # Use a private temporary SQLite file for a fresh Blob snapshot.
        # File-based SQLite works without optional serialize/deserialize APIs.
        if "account_connection" not in g:
            if remote:
                body, g.account_etag = remote.read()
                g.account_tempdir = tempfile.TemporaryDirectory(prefix="scm-accounts-")
                path = Path(g.account_tempdir.name) / "accounts.sqlite3"
                g.account_path = path
                if body is not None:
                    path.write_bytes(body)
            else:
                path = root / "accounts.sqlite3"
            conn = sqlite3.connect(path, timeout=8)
            g.account_connection = conn
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA trusted_schema=OFF")
            if remote:
                conn.execute("PRAGMA journal_mode=DELETE")
        conn = g.account_connection
        before = conn.total_changes
        with conn:
            def sql(statement, *args):
                return conn.execute(statement, args)
            yield sql
        if remote and conn.total_changes != before:
            path = g.account_path
            try:
                # Commit and close before reading the main database file.
                g.pop("account_connection").close()
                remote.write(path.read_bytes(), g.account_etag)
            finally:
                close_accounts()
    return db
