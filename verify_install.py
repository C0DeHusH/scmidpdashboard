"""Print configuration sources without displaying credentials or changing data."""
from pathlib import Path
import json,os
from dotenv import load_dotenv

base=Path(__file__).resolve().parent
load_dotenv(base/'.env')
root=Path(os.environ.get('SCM_DATA_DIR',base/'uploads'))
def read(filename):
    path=root/filename
    return json.loads(path.read_text(encoding='utf8')) if path.exists() else {}

users=read('.scm_users.json')
roles=read('.scm_roles.json')
print('Private data folder',root)
print('Folder exists and writable',root.is_dir() and os.access(root,os.W_OK))
for role in ('superadmin','admin','warehouse'):
    name='SCM_'+role.upper()
    pwd=os.getenv(name+'_PASSWORD')
    record=users.get(role,{}) if role!='superadmin' else {}
    if pwd is not None:
        source='host password' if pwd.strip() and 6<=len(pwd)<=256 else 'INVALID host password length or blank'
    elif os.getenv(name+'_HASH'):
        source='host hash' if os.environ[name+'_HASH'].count('$')==2 else 'INVALID hash format, use the PASSWORD setting for a password'
    elif record.get('hash'):
        source='saved user'
    elif roles.get(role):
        source='local setup'
    else:
        source='not configured'
    print(role,source,'disabled' if not record.get('enabled',True) else '', 'role changed' if record.get('role',role)!=role else '')

if os.getenv('VERCEL') or os.getenv('VERCEL_ENV'):
    for key in ('SCM_SESSION_SECRET','SCM_SECRET_KEY'):
        value=os.getenv(key,'')
        if len(value.strip())>=32 and all(value!=os.getenv('SCM_'+name.upper()+'_PASSWORD') for name in ('admin','warehouse','superadmin')):
            print('Session signing configured via',key)
            break
    else:
        print('Session key missing or invalid. Add SCM_SECRET_KEY in Vercel Environment Variables and redeploy.')
