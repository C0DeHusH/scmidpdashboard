"""Role-wide navigation and matching read permissions."""
import json
from flask import g,request,jsonify

TABS = {
    'dashboard':'Executive Dashboard',
    'management':'Management Order Plan',
    'simulator':'Branch Request Simulator',
    'aging':'Motorcycle Aging',
    'allocation':'Allocation',
}
READ = {
    'dashboard':('api_bootstrap','api_area','api_branch','api_status_summary'),
    'management':('api_management',),
    'simulator':('api_sim_branches','api_branch_models','api_model'),
    'aging':('aging.dashboard','aging.dashboard_partial','aging.unit_trace_partial','aging.units'),
    'allocation':('api_allocation',),
}
ROLES=('guest','warehouse')

def register(app,root,lock):
    path=root/'.scm_workspaces.json'
    def read():
        if not path.exists():
            return {role:['allocation'] for role in ROLES}
        return json.loads(path.read_text(encoding='utf8'))

    def visible(role):
        if role=='admin':return tuple(TABS)
        with lock:
            return tuple(read().get(role,[]))

    @app.route('/access/workspaces',methods=['GET','POST'])
    def workspace_access():
        if g.scm_role!='admin':return jsonify(error='Admin access required.'),403
        with lock:
            current=read()
            if request.method=='GET':return jsonify(roles=current,tabs=TABS)
            body=request.get_json(silent=True)
            roles=body.get('roles') if isinstance(body,dict) else None
            if not isinstance(roles,dict) or set(roles)!=set(ROLES):
                return jsonify(error='Choose workspaces for both roles.'),400
            for tabs in roles.values():
                if (not isinstance(tabs,list) or any(not isinstance(t,str) or t not in TABS for t in tabs)
                        or len(set(tabs))!=len(tabs)):
                    return jsonify(error='Invalid workspace selection.'),400
            if body.get('previous')!=current:
                return jsonify(error='Settings changed. Reopen User Access and review the latest choices.'),409
            tmp=path.with_suffix('.tmp')
            tmp.write_text(json.dumps(roles),encoding='utf8')
            tmp.replace(path)
            return jsonify(roles=roles,tabs=TABS)
    return visible
