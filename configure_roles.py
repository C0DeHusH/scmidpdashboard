"""Run locally on the server to set or reset all three role passwords."""
from getpass import getpass
import os, json
from pathlib import Path
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

if __name__ == '__main__':
    base=Path(__file__).resolve().parent
    load_dotenv(base/'.env')
    root=Path(os.getenv('SCM_DATA_DIR',str(base/'uploads')))
    root.mkdir(parents=True,exist_ok=True)
    path=root/'.scm_roles.json'
    if path.exists() and input('Reset all three role passwords? Type RESET to continue: ')!='RESET':
        raise SystemExit('Passwords unchanged.')
    hashes={}
    previous=set()
    for role in ('superadmin','admin','warehouse'):
        while True:
            value=getpass(f'New {role.title()} password (6–256 characters): ')
            if not 6<=len(value)<=256 or value in previous or not value.strip():
                print('Use 6–256 characters and a different password for each role.')
                continue
            if value==getpass('Confirm password: '): break
            print('Passwords did not match.')
        hashes[role]=generate_password_hash(value)
        previous.add(value)
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(hashes))
    tmp.chmod(0o600)
    tmp.replace(path)
    overrides=root/'.scm_users.json'
    if overrides.exists():
        saved=json.loads(overrides.read_text())
        for name in hashes:saved.pop(name,None)
        overrides.write_text(json.dumps(saved))
    print('Role passwords saved. Restart the dashboard to end existing sessions.')
