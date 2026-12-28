"""Keep a small SQLite account file locally or in the app's private Blob store."""
import sqlite3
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
            raise StorageError()
        url = f"https://{store}.private.blob.vercel-storage.com/{parse.quote(self.key)}?cache=0"
        req = request.Request(url, headers={"Authorization": "Bearer " + token})
        try:
            with request.urlopen(req, timeout=12) as response:
                etag = response.headers.get("etag")
                body = response.read()
                if not etag or not body.startswith(b"SQLite format 3\0"):
                    raise StorageError()
                return body, etag
        except error.HTTPError as exc:
            if exc.code == 404:
                return None, None
            raise StorageError() from exc
        except OSError as exc:
            raise StorageError() from exc

    def write(self, body, etag):
        headers = self.cloud._api_headers(content_type="application/octet-stream")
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
            raise StorageError() from exc
        except OSError as exc:
            raise StorageError() from exc


def account_db(app, root, remote):
    @app.teardown_request
    def close_accounts(_exc):
        conn = g.pop("account_connection", None)
        if conn is not None:
            conn.close()

    @contextmanager
    def db():
        # Never reuse a snapshot across requests. The authorization check and
        # any subsequent edit in this request share one conditional version.
        if "account_connection" not in g:
            conn = sqlite3.connect(":memory:" if remote else root / "accounts.sqlite3", timeout=8)
            g.account_connection = conn
            conn.row_factory = sqlite3.Row
            if remote:
                body, g.account_etag = remote.read()
                if body is not None:
                    conn.deserialize(body)
                    conn.execute("PRAGMA trusted_schema=OFF")
        conn = g.account_connection
        before = conn.total_changes
        with conn:
            def sql(statement, *args):
                return conn.execute(statement, args)
            yield sql
        if remote and conn.total_changes != before:
            remote.write(conn.serialize(), g.account_etag)
            # The next operation needs a fresh ETag after initialization.
            g.pop("account_connection").close()
    return db
