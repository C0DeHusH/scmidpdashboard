(()=>{
 const el=id=>document.getElementById(id);
 const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const format=n=>Number(n).toLocaleString('en-PH');
 let locations=[],page=0;
 const pageSize=50;
 function branchChoices(){
  const area=el('weekArea').value;
  options('weekBranch',view.rows.filter(r=>!area||r.area===area).map(r=>r.branch),'All branches');
 }
 function topOfRows(){
  el('weekBody').closest('.allocation-table-scroll').scrollTop=0;
 }
 for(const [id,step] of [['weekPrev',-1],['weekNext',1]]){
  el(id).onclick=()=>{page+=step;render();topOfRows()};
 }
 let active,view,archive=false,busy=false,changes=new Map(),draft=false;
 function info(msg,error=false){el('weekMessage').textContent=msg;el('weekMessage').dataset.error=String(error)}
 const period=new Intl.DateTimeFormat('en-US',{month:'short',day:'numeric',year:'numeric',timeZone:'UTC'});
 function range(iso){
  const d=new Date(iso+'T00:00:00Z');d.setUTCDate(d.getUTCDate()+5);
  const start=new Date(iso+'T00:00:00Z');
  return period.formatRange?period.formatRange(start,d):period.format(start)+' – '+period.format(d);
 }
 function options(id,values,label){
  const node=el(id),old=node.value;
  node.replaceChildren(new Option(label,''));
  [...new Set(values.filter(Boolean))].sort().forEach(v=>node.add(new Option(v,v)));
  if(values.includes(old))node.value=old;
 }
 function filtered(){
  const area=el('weekArea').value,branch=el('weekBranch').value,status=el('weekStatus').value,q=el('weekSearch').value.trim().toLowerCase();
  return view.rows.filter(r=>(!el("weekSource").value||el("weekSource").value===(r.source||"Unassigned"))&&(!area||r.area===area)&&(!branch||r.branch===branch)&&(!status||(status==='priority'?r.priority:status==='open'?r.pending>0:r.status===status))&&[r.model,r.brand,r.branch,r.area,r.sts].some(v=>String(v||'').toLowerCase().includes(q))).sort((a,b)=>Number(!!b.priority)-Number(!!a.priority));
 }
 function cards(rows){
  const total=k=>rows.reduce((n,r)=>n+r[k],0),qty=total('quantity'),done=total('delivered'),carry=total('carried');
  const meter=el('deliveryMeter');
  meter.hidden=!qty;
  meter.firstElementChild.style.width=(qty?100*done/qty:0)+'%';
  meter.setAttribute('aria-label',format(done)+' delivered, '+format(qty-done)+' remaining');
  el('weekCards').innerHTML=[['Carried in',format(carry)],['New units',format(qty-carry)],['Allocated',format(qty)],['Delivered',format(done)],['Pending',format(qty-done)],['Fulfillment',qty?(100*done/qty).toFixed(1)+'%':'—']].map(([k,v])=>'<div class="allocation-card"><span>'+k+'</span><strong>'+v+'</strong></div>').join('');
 }
 function render(){
  if(!view)return;
  const editable=!window.scmGuest&&!archive,planner=editable&&!window.scmWarehouse,rows=filtered();
  cards(rows);
  if(el('planShortcut'))el('planShortcut').hidden=!planner;
  if(!planner&&el('allocationTab').classList.contains('show-plan'))el('currentShortcut').click();
  el('currentShortcut').textContent=archive?'Allocation History':'Current Allocations';
  page=Math.max(0,Math.min(page,Math.ceil(rows.length/pageSize)-1));
  const start=page*pageSize;
  el('weekPager').hidden=rows.length<=pageSize;
  el('weekPrev').disabled=page===0;
  el('weekNext').disabled=start+pageSize>=rows.length;
  el('weekCount').textContent=format(start+1)+'–'+format(Math.min(start+pageSize,rows.length))+' of '+format(rows.length);
  if(el('removeAll')){
    el('removeAll').hidden=archive||(!active.rows.length&&!active.history.length);
    el('archiveControls').hidden=!active.history.length;
    el('archiveHint').textContent=archive?'Archived week · '+range(view.week_start):'Select an archived week to review or delete it.';
    el('removeArchive').hidden=!archive;
  }
  const groups=new Map();
  rows.forEach(r=>{
    const name=r.source||'Unassigned';
    const totals=groups.get(name)||[0,0];
    totals[0]+=r.delivered;totals[1]+=r.quantity;groups.set(name,totals);
  });
  el('sourceSummary').innerHTML=[...groups].map(([name,[done,qty]])=>
   `<div class="source-progress"><div><b>${esc(name)}</b><span>${format(done)} of ${format(qty)} delivered</span></div><progress max="${qty}" value="${done}" aria-label="${esc(name)} delivery progress"></progress></div>`).join('');

  el('weekTitle').textContent=(archive?'Allocation History · ':'Current Allocations · ')+range(view.week_start);
  el('weekHelp').textContent=window.scmGuest?'Guest access · Read only':archive?'Read-only record closed on '+new Date(view.closed_at).toLocaleString()+'.':window.scmWarehouse?(window.scmRole==='staff'?'Staff':'Warehouse')+' · Enter cumulative delivered quantity, STS No. and delivery date. Save to update status.':'Track deliveries and outstanding units by branch and warehouse.';
  el('weekInitial').hidden=!planner||active.rows.length>0||active.history.length>0;
  el('weekDelivery').hidden=!editable;el('weekClose').hidden=!planner;el('weeklyPanel').classList.toggle('readonly-week',!planner);
  el('allocationPlanner').hidden=!planner;
  el('weekDelivery').disabled=!changes.size||busy;
  el('weekClose').disabled=busy||draft||changes.size>0||(!active.locked&&!active.rows.length);
  el('weekBody').innerHTML=rows.slice(start,start+pageSize).map(r=>{
   const v=changes.get(r.key)||r;
   const history=(r.updates||[]).slice().reverse().map(x=>'<p>'+esc(new Date(x.at).toLocaleString())+' · '+esc(x.user||'Warehouse')+' · '+x.previous+' → '+x.delivered+' '+esc(x.note)+'</p>').join('');
   const field=(k,label,kind='text')=>editable&&(!window.scmWarehouse||k!=='branch_comment')?`<input type="${kind}" data-field="${k}" aria-label="${label}" maxlength="${k==='sts'?200:500}" value="${esc(v[k])}">`:esc(r[k]||'—');
   const delta=r.delivery_date&&r.allocation_date?(Date.parse(r.delivery_date)-Date.parse(r.allocation_date))/86400000:null;
   return `<tr data-priority="${!!r.priority}" data-key="${esc(r.key)}"><td>${r.priority?'<mark class="rushFlag">★ Priority Allocation</mark> ':''}<strong>${esc(r.model)}</strong>${r.carried?'<small>'+esc(r.carried)+' carried</small>':''}</td><td><strong>${esc(r.branch)}</strong></td>
   <td>${esc(r.area||'—')}</td><td>${r.quantity}</td>
   <td>${editable?'<input aria-label="Actual transfer '+esc(r.branch+' '+r.model)+'" type="number" min="0" step="1" max="'+r.quantity+'" value="'+esc(v.delivered)+'">':r.delivered}</td>
   <td>${r.pending}</td><td>${esc(r.inventory??'—')}</td><td>${esc(r.doi??'—')}</td><td>${esc(r.stock_status||'—')}</td><td><span class="warehouse-tag" data-location="${esc(r.source)}">${esc(r.source||'Unassigned')}</span></td><td>${esc(r.brand||'—')}</td><td>${esc(r.class||'—')}</td><td>${esc(r.remarks)}</td>
   <td>${field('sts','STS No.')}</td><td>${esc(r.allocation_date||'—')}</td><td>${field('delivery_date','Delivery date','date')}</td>
   <td>${delta===null?'—':delta<0?'Check dates':delta}</td><td><span class="week-status ${r.status}">${r.status}</span></td>
   <td>${field('branch_comment','Branch comment')}</td><td>${field('delivery_note','Delivery note')}${history?'<details><summary>Update history</summary>'+history+'</details>':''}</td>${planner?'<td class="weekly-actions"><button type="button" class="edit-week-line">Update</button></td>':''}</tr>`
  }).join('')||'<tr><td colspan="21">No saved lines match this view.</td></tr>';
  const labels=Array.from(el('weekBody').closest('table').tHead.rows[0].cells,c=>c.textContent);
  for(const tr of el('weekBody').rows)Array.from(tr.cells).forEach((cell,i)=>cell.dataset.label=labels[i]);
  info(archive?rows.length+' archived lines in view':changes.size?changes.size+' unsaved delivery updates. Totals show the last saved quantities.':draft?'Unsaved plan changes. Save the worksheet before closing the week.':rows.length+' saved lines in view');
 }
 function show(data,isArchive){
  view=data;archive=isArchive;
  options('weekSource',[...locations,...data.rows.map(r=>r.source),...(data.rows.some(r=>!r.source)?['Unassigned']:[])],'All sources');
  options('weekArea',data.rows.map(r=>r.area),'All areas');
  branchChoices();page=0;topOfRows();
  render();
 }
 function accept(data){
  if(data.source_locations)locations=data.source_locations;
  active=data;changes.clear();draft=false;
  el('weekSelect').replaceChildren(new Option('Current · '+range(data.week_start),''));
  for(const h of data.history)el('weekSelect').add(new Option('Archive · '+range(h.week_start),h.week_start));
  show(data,false);
 }
 async function api(url,payload){
  const response=await fetch('/api/allocation'+url,payload?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)}:{cache:'no-store'});
  const data=await response.json();if(!response.ok)throw Error(data.error||'Unable to load week.');return data;
 }
 async function run(fn){
  if(busy)return;
  busy=true;el('weeklyPanel').inert=true;el('allocationPlanner').inert=true;
  try{await fn()}catch(e){info(e.message,true);el('weekSelect').value=archive?view.week_start:''}
  finally{busy=false;el('weeklyPanel').inert=false;el('allocationPlanner').inert=false;el('weekDelivery').disabled=!changes.size;el('weekClose').disabled=draft||changes.size>0||(!active?.locked&&!active?.rows.length)}
 }
 el('weekSelect').onchange=()=>run(async()=>{
  const choice=el('weekSelect').value;
  if(choice)show(await api('?archive='+encodeURIComponent(choice)),true);
  else show(active,false);
 });
 el('weekInitial').onclick=()=>el('weekFile').click();
 el('weekFile').onchange=()=>run(async()=>{
  const file=el('weekFile').files[0];el('weekFile').value='';
  if(!file)return;
  if(draft)throw Error('Reload the empty plan before initializing a distribution file.');
  if(!confirm('Initialize the saved week from '+file.name+' including existing actual transfers? The active sheet date label sets the week when recognized.'))return;
  const form=new FormData();form.append('file',file);form.append('revision',active.revision);form.append('week_start',active.week_start);
  const res=await fetch('/api/allocation/initial',{method:'POST',body:form});
  const data=await res.json();if(!res.ok)throw Error(data.error);
  window.AllocationWorkspace.apply(data);info('Loaded '+data.rows.length+' saved distribution lines.');
 });
 el('weekRefresh').onclick=()=>{
  window.AllocationWorkspace.load(true);
 };

 el('weekBody').onclick=e=>{
  if(!archive&&!busy&&e.target.closest('.edit-week-line'))
    window.AllocationWorkspace.editLine(e.target.closest('tr').dataset.key);
 };
 el('weekBody').oninput=e=>{
  if(archive)return;
  const tr=e.target.closest('tr'),key=tr.dataset.key,input=tr.querySelector('input[type=number]');
  changes.set(key,{key,delivered:input.value===''?null:Number(input.value),...Object.fromEntries([...tr.querySelectorAll('[data-field]')].map(x=>[x.dataset.field,x.value]))});
  const sts=tr.querySelector('[data-field=sts]');
  sts.required=true;
  sts.setCustomValidity(sts.value.trim()?'':'Enter the STS No.');
  sts.setAttribute('aria-invalid',String(!sts.value.trim()));
  const date=tr.querySelector('[data-field=delivery_date]');
  date.required=true;
  date.setAttribute('aria-invalid',String(!date.value));
  el('weekDelivery').disabled=false;el('weekClose').disabled=true;info(changes.size+' unsaved changes. Totals and status update after saving.');
 };
 el('weekDelivery').onclick=()=>run(async()=>{
  for(const c of changes.values()){
   const row=active.rows.find(r=>r.key===c.key);
   const missing=!c.sts?.trim()?'sts':!c.delivery_date?'delivery_date':null;
   if(missing){
    let tr=[...el('weekBody').rows].find(x=>x.dataset.key===c.key);
    if(!tr){
      for(const id of ['weekArea','weekBranch','weekStatus','weekSource','weekSearch'])el(id).value='';
      branchChoices();page=Math.floor(filtered().findIndex(r=>r.key===c.key)/pageSize);render();
      tr=[...el('weekBody').rows].find(x=>x.dataset.key===c.key);
    }
    const field=tr.querySelector('[data-field='+missing+']');
    field.dispatchEvent(new Event('reveal-column',{bubbles:true}));
    if(missing==='sts')field.setCustomValidity('Enter the STS No.');
    field.required=true;
    field.setAttribute('aria-invalid','true');
    requestAnimationFrame(()=>{
      field.scrollIntoView({block:'center',inline:'center'});
      field.focus({preventScroll:true});field.reportValidity();
    });
    throw Error(row.branch+' / '+row.model+' — '+(missing==='sts'?'STS No.':'Delivery Date')+' is required. No updates were saved.');
   }
   if(!Number.isInteger(c.delivered)||c.delivered<0||c.delivered>row.quantity)throw Error(row.branch+' / '+row.model+' requires 0 to '+row.quantity+' whole delivered units.');
  }
  const data=await api('/delivery',{revision:active.revision,changes:[...changes.values()]});
  accept(data);window.AllocationWorkspace.syncDelivery(data);info('Delivery updates saved.'+(draft?' Allocation draft still has unsaved changes.':''));
 });
 el('weekClose').onclick=()=>run(async()=>{
  if(draft||changes.size)throw Error('Save the allocation draft and delivery updates first.');
  const pending=active.rows.reduce((s,r)=>s+r.pending,0);
  if(!confirm('Archive the entire week starting '+active.week_start+'? This locks all lines, including hidden ones, and forwards '+pending+' pending units into the next week. This cannot be undone.'))return;
  const data=await api('/close',{revision:active.revision,confirm_week:active.week_start});
  window.AllocationWorkspace.apply(data);info('Week archived. '+pending+' units carried into '+data.week_start+'.');
 });
 for(const id of ['weekArea','weekBranch','weekStatus','weekSource','weekSearch'])el(id).addEventListener(id==='weekSearch'?'input':'change',()=>{
   if(!view)return;
   if(id==='weekArea')branchChoices();
   page=0;render();topOfRows();
 });
 el('weekReset').onclick=()=>{for(const id of ['weekArea','weekBranch','weekStatus','weekSource','weekSearch'])el(id).value='';if(view){branchChoices();page=0;render();topOfRows()}};
 if(el('allocationConfirm')){
  const dialog=el('allocationConfirm'),input=el('removalInput'),submit=el('confirmRemoval');
  let pending;
  function ask(all){
   if(!active||busy||draft||changes.size)return info('Save or discard unsaved changes before deleting.',true);
   if(!all&&!archive)return;
   const code=all?'CLEAR ALL':'DELETE '+view.week_start;
   pending={action:all?'all':'archive',revision:active.revision,week:all?'':view.week_start};
   el('removalTitle').textContent=all?'Clear all allocations?':'Delete '+range(view.week_start)+'?';
   el('removalScope').textContent=all?'This permanently removes all '+active.rows.length+' current lines and '+active.history.length+' archived weeks, including delivery logs. Inventory and Aging remain unchanged.':'This permanently deletes the entire archived week and its delivery log, including filtered rows. Current allocations and carryovers remain unchanged.';
   el('removalCode').textContent=code;
   input.value='';submit.disabled=true;
   input.oninput=()=>submit.disabled=input.value!==code;
   dialog.showModal();input.focus();
  }
  el('removeArchive').onclick=()=>ask(false);
  el('removeAll').onclick=()=>ask(true);
  el('cancelRemoval').onclick=()=>dialog.close();
  el('removalForm').onsubmit=e=>{
   e.preventDefault();if(submit.disabled)return;
   const request={...pending,confirmation:input.value};
   dialog.close();
   run(async()=>{
    const data=await api('/remove',request);
    window.AllocationWorkspace.apply(data);
    info(request.action==='all'?'All allocations and archives cleared.':'Archived week deleted.');
   });
  };
 }
 window.addEventListener('beforeunload',e=>{if(changes.size){e.preventDefault();e.returnValue=''}});
 window.Weekly={accept,hasChanges:()=>changes.size>0,dirty(){draft=true;el('weekClose').disabled=true;info('Save the allocation draft before archiving.');},info};
})();
