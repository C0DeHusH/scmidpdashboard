(()=>{
 const by=id=>document.getElementById(id), dialog=by('roleDialog');
 document.body.append(dialog);
 const choice=by('roleChoice');
 function updateChoice(){
  const named=!choice.value;
  by('customAccount').hidden=!named;
  by('roleName').disabled=!named;
  by('roleName').required=named;
  by('rolePassword').value='';
  by('roleError').textContent='';
  by('accessHint').textContent=choice.selectedOptions[0].dataset.missing==='1'
   ? 'No host password configured for this account. Set SCM_'+choice.value.toUpperCase()+'_PASSWORD in Vercel and redeploy.'
   : '';
 }
 choice.onchange=()=>{updateChoice();by(choice.value?'rolePassword':'roleName').focus()};
 updateChoice();
 if(new URLSearchParams(location.search).get('signin')==='admin' && by('roleAction').dataset.signed==='0'){
  history.replaceState({},'',location.pathname);
  dialog.showModal();
 }
 async function change(enter){
  if(enter){by('roleError').textContent='';by('submitAccess').disabled=true;by('submitAccess').textContent='Signing in…'}
  try{
   const response=await fetch('/access/'+(enter?'enter':'leave'),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(enter?{username:choice.value||by('roleName').value,password:by('rolePassword').value}:{})});
   const data=await response.json();
   if(!response.ok)throw Error(data.error);
   if(location.pathname.startsWith('/aging/'))location.replace('/');else location.reload();
  }catch(e){if(enter)by('roleError').textContent=e.message;else alert(e.message)}finally{if(enter){by('submitAccess').disabled=false;by('submitAccess').textContent='Sign in'}}
 }
 by('roleAction').onclick=()=>by('roleAction').dataset.signed==='0'?dialog.showModal():change(false);
 by('roleCancel').onclick=()=>dialog.close();
 by('roleForm').onsubmit=e=>{e.preventDefault();change(true)};
 function showPassword(show){
  by('rolePassword').type=show?'text':'password';
  by('showSecret').textContent=show?'Hide':'Show';
  by('showSecret').setAttribute('aria-label',show?'Hide password':'Show password');
 }
 by('showSecret').onclick=()=>showPassword(by('rolePassword').type==='password');
 dialog.onclose=()=>{showPassword(false);by('rolePassword').value='';by('roleError').textContent=''};
 if(document.body.dataset.role!=='admin'){
  document.querySelectorAll('#requestQty,#simulatorTab textarea,#simulatorTab input:not(#simModel)').forEach(i=>i.disabled=true);
 }
 window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()});
})();
(()=>{
 const id=x=>document.getElementById(x),dialog=id('usersDialog');
 if(!dialog)return;
 document.body.append(dialog);
 const choice=by('roleChoice');
 function updateChoice(){
  const named=!choice.value;
  by('customAccount').hidden=!named;
  by('roleName').disabled=!named;
  by('roleName').required=named;
  by('rolePassword').value='';
  by('roleError').textContent='';
  by('accessHint').textContent=choice.selectedOptions[0].dataset.missing==='1'
   ? 'No host password configured for this account. Set SCM_'+choice.value.toUpperCase()+'_PASSWORD in Vercel and redeploy.'
   : '';
 }
 choice.onchange=()=>{updateChoice();by(choice.value?'rolePassword':'roleName').focus()};
 updateChoice();
 if(new URLSearchParams(location.search).get('signin')==='admin' && by('roleAction').dataset.signed==='0'){
  history.replaceState({},'',location.pathname);
  dialog.showModal();
 }
 const list=id('accountList'),name=id('accountName'),role=id('accountRole'),status=id('accountStatus'),pw=id('accountPassword'),msg=id('accountMsg');
 let directory=[];
 function choose(){
  const r=directory.find(x=>x.name===list.value);
  name.value=r?.name||'';name.readOnly=!!r;role.value=r?.role||'guest';status.value=r&&!r.enabled?'no':'yes';
  pw.value='';pw.disabled=!!r?.managed;pw.required=!r;msg.textContent='';
  id('accountHint').textContent=r?.managed?'Password managed by your hosting provider. Change the matching environment secret and restart.':r?'Leave blank to keep the password. Saving signs this user out on other sessions.':'Use 6–256 characters. Give each person a separate account.';
  id('userSave').textContent=r?'Update access':'Create user';
 }
 async function sync(body){
  id('userSave').disabled=true;
  try{
   const response=await fetch('/access/users',body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{cache:'no-store'});
   const data=await response.json();if(!response.ok)throw Error(data.error);
   directory=data.users;list.replaceChildren(new Option('＋ Create new user',''));
   directory.forEach(x=>list.add(new Option(x.name+' · '+x.role+(x.enabled?'':' · disabled'),x.name)));
   list.value=body?.name.toLowerCase().trim()||'';choose();if(body)msg.textContent='Access saved.';
  }catch(e){msg.textContent=e.message}finally{id('userSave').disabled=false}
 }
 function switchPanel(visibility){
  id('accountsPanel').hidden=visibility;
  id('visibilityPanel').hidden=!visibility;
  id('accountTab').setAttribute('aria-pressed',String(!visibility));
  id('visibilityTab').setAttribute('aria-pressed',String(visibility));
 }
 const grid=id('visibilityGrid'),notice=id('visibilityMsg'),save=id('saveVisibility');
 const roleNames=['guest','warehouse'];
 let previous=null;
 async function visibility(body){
  save.disabled=true;
  grid.inert=true;
  notice.textContent=body?'Saving…':'Loading…';
  try{
   const response=await fetch('/access/workspaces',body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{cache:'no-store'});
   const data=await response.json();
   if(!response.ok)throw Error(data.error||'Unable to load settings.');
   previous=data.roles;
   grid.innerHTML='<strong>Workspace</strong><strong>Guest</strong><strong>Warehouse</strong>';
   for(const key of ['dashboard','management','simulator','aging','allocation']){
    const name=document.createElement('span');
    name.textContent=data.tabs[key];grid.append(name);
    for(const role of roleNames){
     const menu=document.createElement('select');
     menu.setAttribute('aria-label',role+' · '+name.textContent);
     menu.dataset.role=role;menu.dataset.tab=key;
     menu.add(new Option('Show','show'));menu.add(new Option('Hide','hide'));
     menu.value=previous[role].includes(key)?'show':'hide';
     grid.append(menu);
    }
   }
   notice.textContent=body?'Saved. Refresh open pages to update the sidebar.':'Admin always has access to all five tabs.';
  }catch(e){notice.textContent=e.message}
  finally{save.disabled=!previous;grid.inert=false}
 }
 id('visibilityForm').onsubmit=e=>{
  e.preventDefault();
  const roles={guest:[],warehouse:[]};
  for(const menu of grid.querySelectorAll('select')){
   if(menu.value==='show')roles[menu.dataset.role].push(menu.dataset.tab);
  }
  visibility({roles,previous});
 };
 id('accountTab').onclick=()=>switchPanel(false);
 id('visibilityTab').onclick=()=>switchPanel(true);
 id('manageUsers').onclick=()=>{switchPanel(false);dialog.showModal();sync();previous=null;grid.replaceChildren();visibility()};
 id('usersClose').onclick=()=>dialog.close();dialog.onclose=()=>pw.value='';
 dialog.querySelectorAll('[data-restore]').forEach(button=>button.onclick=()=>{
  const account=button.dataset.restore;
  list.value=directory.some(x=>x.name===account)?account:'';
  choose();name.value=account;name.readOnly=true;role.value=account;status.value='yes';
  if(!pw.disabled){pw.required=true;pw.focus();id('accountHint').textContent='Enter a new password of 6–256 characters. Saving enables this account.';}
 });
 list.onchange=choose;
 id('userForm').onsubmit=e=>{e.preventDefault();sync({create:!list.value,name:name.value,role:role.value,enabled:status.value==='yes',password:pw.value})};
})();
