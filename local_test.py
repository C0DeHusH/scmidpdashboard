"""Run a disposable SCM sandbox on this computer, never on Vercel."""
import os
import secrets
import tempfile
from datetime import date, timedelta


def start():
    from waitress import serve
    with tempfile.TemporaryDirectory(prefix="scm-demo-") as folder:
        password = secrets.token_hex(4)
        for key in ("VERCEL", "VERCEL_ENV", "BLOB_STORE_ID", "BLOB_READ_WRITE_TOKEN", "VERCEL_OIDC_TOKEN"):
            os.environ[key] = ""
        os.environ.update(SCM_DATA_DIR=folder, SCM_ADMIN_PASSWORD=password, SCM_PUBLIC_GUEST="1",
                          SCM_COOKIE_SECURE="0", SCM_HOST="127.0.0.1", SCM_LOCAL_TEST="1")
        import app as scm
        scm.app.config["LOCAL_TEST"] = True
        from pathlib import Path
        if scm.cloud_state.enabled or scm.STATE_ROOT.resolve() != Path(folder).resolve():
            raise RuntimeError("Could not isolate local test data.")
        monday = date.today() - timedelta(days=date.today().weekday())
        samples = [('Tupi','Model A','GREATWALL',12,9),('Banga','Model B','GENSAN',10,10),
                   ('Koronadal','Model C','GREATWALL',8,0),('Surallah','Model D','GENSAN',6,4)]
        rows = scm.branch_allocation.normalize_rows([
            dict(branch=b,model=m,area="Demo North" if s=="GREATWALL" else "Demo South",source=s,quantity=q,allocation_date=monday.isoformat(),brand='Demo')
            for b,m,s,q,d in samples],{})
        for i, row in enumerate(rows):
            row.update(delivered=samples[i][-1],updates=[],carried=0)
            if row["delivered"]:
                row.update(sts=f"TEST-{i+1}", delivery_date=monday.isoformat())
        old = (monday-timedelta(days=7)).isoformat()
        plan = dict(rows=rows,week_start=monday.isoformat(),history=[dict(week_start=old,
            closed_at=monday.isoformat(), rows=[scm.weekly.status(dict(r,allocation_date=old,
            delivery_date=old if r["delivered"] else "")) for r in rows])])
        scm.branch_allocation.save_plan(scm.ALLOCATION_PLAN,plan)
        client = scm.app.test_client()
        def post(url, **data):
            if client.post(url,data=data,headers={"Origin":"http://localhost"}).status_code != 303:
                raise RuntimeError("Could not prepare local test accounts.")
        post('/login',username='admin',password=password)
        for role in ('staff','warehouse'):
            post('/accounts', username=role, role=role, action='create', enabled='on',
                 modules=['allocation','aging'],password=password)
        post('/logout')
        host = '127.0.0.1'
        port = scm._pick_port(host)
        url = f'http://{host}:{port}'
        print(f"\nSCM LOCAL TEST    {url}\nUsers: admin, staff, warehouse\nOne-time test password for all three: {password}\nSample data only. Press Ctrl+C to stop and discard changes.\n",flush=True)
        scm._open_browser(url)
        serve(scm.app,host=host,port=port,threads=6)


if __name__ == '__main__':
    start()
