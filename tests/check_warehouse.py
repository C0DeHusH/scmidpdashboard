"""Run via python tests/check_warehouse.py. Uses an isolated local data directory."""
if __name__ != "__main__":
    raise RuntimeError("Run this test in a separate process.")
import os
import sys
import secrets
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as root:
    password = secrets.token_urlsafe(20)
    os.environ.update(SCM_DATA_DIR=root, SCM_ADMIN_PASSWORD=password, SCM_PUBLIC_GUEST="1")
    for key in ("VERCEL","VERCEL_ENV","BLOB_READ_WRITE_TOKEN","BLOB_STORE_ID","VERCEL_OIDC_TOKEN"):
        os.environ[key] = ""
    from app import app, branch_allocation, ALLOCATION_PLAN
    assert ALLOCATION_PLAN.parent.resolve() == Path(root).resolve()
    app.testing = True
    rows = branch_allocation.normalize_rows([dict(model="Demo",branch="Test",quantity=5)],{})
    rows[0]["branch_comment"] = "Original"
    branch_allocation.save_plan(ALLOCATION_PLAN,dict(week_start="2026-12-28", rows=rows, history=[]))
    client = app.test_client()
    def post(path, **fields):
        return client.post(path, data=fields, headers={"Origin":"http://localhost"})

    def limited(code):
        for path in ("/", "/aging/", "/api/allocation"):
            assert client.get(path).status_code == 200
        for path in ("/api/bootstrap", "/api/management", "/api/simulator/branches",
                     "/api/allocation/workbook","/api/allocation/template"):
            assert client.get(path).status_code == code, path
        for path in ("/accounts","/aging/export.xlsx","/aging/export.csv"):
            assert client.get(path).status_code in (303,403)
        for path in ("/api/clear-data","/api/import","/admin/import","/admin/clear-data",
                     "/api/allocation/save","/api/allocation/initial","/api/allocation/import",
                     "/api/allocation/close","/api/management/allocations","/api/allocation/export"):
            assert client.post(path,json={}).status_code == code, path

    limited(401)
    endpoint = "/api/allocation/delivery"
    assert client.post(endpoint,json={}).status_code == 401
    assert post("/login",username="admin",password=password).status_code == 303
    assert client.get("/api/bootstrap").status_code == 200
    assert client.get("/accounts").status_code == 200
    assert post("/accounts",action="create",username="warehouse",password=password,
                role="warehouse",enabled="on",modules="dashboard").status_code == 303
    assert post("/login",username="warehouse",password=password).status_code == 303
    limited(403)
    def payload():
        return client.get("/api/allocation").get_json()
    current = payload()
    change = dict(key=current["rows"][0]["key"],delivered=3,sts="STS123",delivery_date="2026-12-28")
    for field in ("branch_comment","quantity","allocation_date","source","remarks"):
        assert client.post(endpoint,json=dict(revision=current["revision"],
                           changes=[{**change,field:"Modified"}])).status_code == 403
    for qty, status in [(3,"Partial"),(5,"Delivered")]:
        change["delivered"] = qty
        response = client.post(endpoint,json=dict(revision=payload()["revision"], changes=[change]))
        assert response.status_code == 200, response.data
        row = payload()["rows"][0]
        assert row["quantity"] == 5 and row["branch_comment"] == "Original"
        assert row["status"] == status and row["updates"][-1]["role"] == "warehouse"
    assert post("/logout").location == "/"
    limited(401)
    os.environ["SCM_PUBLIC_GUEST"] = "0"
    assert client.get("/").location == "/login"
    assert client.get("/api/allocation").status_code == 401
    print("Public access, administrator, warehouse, delivery updates and restrictions passed.")
    # All requests below use the same temporary sample plan.
    os.environ["SCM_PUBLIC_GUEST"] = "1"
    assert post("/login", username="admin", password=password).status_code == 303
    short = secrets.token_hex(2)
    args = dict(username="dispatch", role="staff", modules=["allocation","management"], enabled="on",action="create")
    assert post("/accounts", **args, password=short[:3]).status_code == 400
    assert post("/accounts", **args, password=short).status_code == 303
    assert post("/login", username="dispatch", password=short).status_code == 303
    assert client.get("/api/management").status_code == 200
    delete = "/api/allocation/remove"
    for path in (delete,"/api/allocation/save","/api/allocation/close","/api/allocation/import",
                 "/api/allocation/initial","/api/management/allocations","/admin/management/allocations"):
        assert client.post(path,json={}).status_code == 403
    def deliver(**extra):
        return client.post(endpoint,json=dict(revision=payload()["revision"],changes=[{**change,**extra}]))
    assert deliver(quantity=45).status_code == 403
    assert deliver(branch_comment="overwrite").status_code == 403
    assert deliver(delivered=4,delivery_note="Sample correction").status_code == 200
    assert payload()["rows"][0]["updates"][-1]["role"] == "staff"
    assert post("/login",username="admin",password=password).status_code == 303
    current = payload()
    assert client.post("/api/allocation/close",json=dict(revision=current["revision"],confirm_week=current["week_start"])).status_code == 200
    current = payload()
    week = current["history"][0]["week_start"]
    def remove(**args):
        return client.post(delete,json=args)
    target = dict(action="archive",week=week,confirmation="DELETE "+week)
    assert remove(**target,revision="old").status_code == 409
    assert remove(**target,revision=current["revision"]).status_code == 200
    assert payload()["history"] == [] and payload()["rows"] == current["rows"]
    current = payload()
    assert client.post("/api/allocation/close",json=dict(revision=current["revision"],confirm_week=current["week_start"])).status_code == 200
    assert remove(action="all",confirmation="bad",revision=payload()["revision"]).status_code == 400
    assert len(payload()["history"]) == 1
    assert remove(action="all",confirmation="CLEAR ALL",revision=payload()["revision"]).status_code == 200
    assert not payload()["rows"] and not payload()["history"]
    assert client.get("/accounts").status_code == 200
    print("Password boundary, Staff, archive delete and allocation reset passed.")
