/* Independent branch allocation workspace. Existing dashboard state is read-only here. */
(() => {
  const el = id => document.getElementById(id);
  const h = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const num = v => v == null || !Number.isFinite(Number(v)) ? '—' : Number(v).toLocaleString('en-PH', {maximumFractionDigits: 3});
  let saved=new Map();
  let locked=false;
  let locations=[];
  function sourceSelect(r){
    const values=[...new Set([...locations,r.source].filter(Boolean))];
    return '<select class="source-choice" data-field="source" aria-label="Source Location for '+h(r.branch+' '+r.model)+'"><option value="">Select source</option>'+
      values.map(name=>'<option value="'+h(name)+'"'+(r.source===name?' selected':'')+'>'+h(name)+'</option>').join('')+'</select>';
  }
  const pageSize = 50;
  let refs = new Map(), edits = new Map(), revision = '', editRevision = '', page = 0, loaded = false, busy = false, dirty = false;
  const filterIds = ['allocationArea','allocationBranch','allocationBrand','allocationClass','allocationStatus','allocationView','allocationSearch'];
  const controls = ['allocationImportMode','allocationSave','allocationExport','allocationReload','allocationFile','allocationWeek','allocationUseSuggested','allocationReset',...filterIds];
  function message(text, error=false) { const node=el('allocationMessage'); node.textContent=text; node.dataset.error=String(error); }
  function setBusy(next) {
    busy=next;
    el('weeklyPanel').inert=next;
    controls.forEach(id=>{el(id).disabled=next || (!loaded && id!=='allocationReload')});
    el('allocationWeek').disabled=locked||next;
    document.querySelectorAll('#allocationRows input, #allocationRows select').forEach(input=>input.disabled=next);
    document.querySelector('.allocation-import-label').setAttribute('aria-disabled', String(next || !loaded));
    el('allocationTab').setAttribute('aria-busy',String(next));
    if(next){el('allocationPrev').disabled=true; el('allocationNext').disabled=true;}
  }
  async function request(url, options={}) {
    const response=await fetch(url,{cache:'no-store',...options});
    if(!response.ok) {
      let label='Request failed ('+response.status+').';
      try { label=(await response.json()).error || label; } catch {}
      throw Error(label);
    }
    return response;
  }
  async function json(url, options) { return (await request(url,options)).json(); }
  const post = data => ({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  // Use exactly the server-provided key (including Unicode) instead of constructing it again.
  function serializedRows() { return [...edits.values()].filter(r=>r.quantity>0).map(r=>({area:r.area||'',branch:r.branch,model:r.model,brand:r.brand,class:r.class||'',quantity:r.quantity,remarks:r.remarks||'',source:r.source||'',allocation_date:r.allocation_date||'',line_id:r.line_id||''})); }
  function allRows() {
    const rows=new Map(refs);
    for(const [k,r] of edits){
      const baseKey=r.line_id?k.slice(0,-21):k;
      if(r.line_id&&!edits.has(baseKey))rows.delete(baseKey);
      const ref=refs.get(baseKey);
      rows.set(k, {...(ref||{area:'',matched:false,inventory:null,doi:null,suggested_transfer:null,ads:null}),...r,
         ...(ref?{area:r.area||ref.area,inventory:ref.inventory,doi:ref.doi,suggested_transfer:ref.suggested_transfer,ads:ref.ads,stock_status:ref.stock_status,sales_3m:ref.sales_3m,matched:true}:{}),
         class:r.class||ref?.class||''});
    }
    return [...rows.values()];
  }
  function selectedRows() {
    const [area,branch,brand,cls,status,view,search]=filterIds.map(id=>el(id).value);
    const query=search.trim().toLowerCase();
    return allRows().filter(r=>
      (!area || r.area===area) && (!branch || r.branch===branch) && (!brand || r.brand===brand) &&
      (!cls || r.class===cls) && (!status || r.stock_status===status) &&
      (!query || [r.model,r.branch,r.brand,r.area].some(v=>String(v||'').toLowerCase().includes(query))) &&
      (view==='all' || (view==='allocated' && r.quantity>0) ||
       (view==='unmatched' && !r.matched && r.quantity>0) || (view==='suggested' && (r.quantity>0 || r.suggested_transfer>0)))
    ).sort((a,b)=>(Number(!b.matched)-Number(!a.matched)) ||
      ({A:0,B:1,C:2}[a.class]??3)-({A:0,B:1,C:2}[b.class]??3) ||
      (Number(b.suggested_transfer||0)-Number(a.suggested_transfer||0)) ||
      a.branch.localeCompare(b.branch)||a.model.localeCompare(b.model));
  }
  function options(id, label, values) {
    const node=el(id), old=node.value;
    node.innerHTML='<option value="">'+label+'</option>'+[...new Set(values.filter(Boolean))].sort().map(v=>'<option value="'+h(v)+'">'+h(v)+'</option>').join('');
    if([...node.options].some(o=>o.value===old)) node.value=old;
  }
  function refreshOptions() {
    const rows=allRows(), area=el('allocationArea').value;
    options('allocationArea','All Areas',rows.map(r=>r.area));
    options('allocationBranch','All Branches',rows.filter(r=>!area||r.area===area).map(r=>r.branch));
    options('allocationBrand','All Brands',rows.map(r=>r.brand));
    options('allocationStatus','All Statuses',rows.map(r=>r.stock_status));
  }
  function projected(r) {
    if(!r.matched || !(r.ads>0) || r.inventory==null) return '—';
    const days=Math.max(0, Number(r.inventory)+Number(r.quantity||0))/r.ads;
    if(!Number.isFinite(days))return '—';
    return num(Math.abs(days-Math.round(days))<=1e-9?Math.round(days):Math.ceil(days));
  }
  function cards() {
    const rows=allRows().filter(r=>r.quantity>0);
    const stats=[['Allocated units',rows.reduce((s,r)=>s+r.quantity,0)],['Branches',new Set(rows.map(r=>r.branch)).size],['Model lines',rows.length],['Unmatched lines',rows.filter(r=>!r.matched).length]];
    el('allocationCards').innerHTML=stats.map(([label,v])=>'<div class="allocation-card"><span>'+label+'</span><strong>'+num(v)+'</strong></div>').join('');
  }
  function summarize(rows=selectedRows()) {
    cards();
    el('allocationScope').textContent= num(rows.length)+' filtered lines · '+num(rows.reduce((s,r)=>s+Number(r.quantity||0),0))+' allocated units';
  }
  function render() {
    const rows=selectedRows(), count=Math.max(1,Math.ceil(rows.length/pageSize));
    page=Math.min(page,count-1);
    const visible=rows.slice(page*pageSize,(page+1)*pageSize);
    el('allocationRows').innerHTML=visible.map(r=>'<tr data-key="'+h(r.key)+'" data-allocated="'+Boolean(r.quantity>0)+'" data-unmatched="'+!r.matched+'">'+
      '<td><small>'+h(r.area||(r.matched?'Unassigned':'Not in SCM workbook'))+'</small><strong>'+h(r.branch)+'</strong></td>'+
      '<td><strong>'+h(r.model)+'</strong></td><td>'+h(r.brand||'—')+'</td>'+
      '<td>'+h(r.class||'—')+'</td><td>'+h(r.stock_status||'—')+'</td><td>'+num(r.sales_3m)+'</td><td>'+num(r.inventory)+'</td><td>'+num(r.doi)+'</td><td>'+num(r.suggested_transfer)+'</td>'+
      '<td>'+sourceSelect(r)+'</td><td><input type="date" aria-label="Allocation date" data-field="allocation_date" '+(r.carried&&r.allocation_date?'readonly':'')+' value="'+h(r.allocation_date)+'"></td>'+
      '<td><input type="number" min="0" max="1000000" step="1" aria-label="Allocation quantity for '+h(r.branch+' '+r.model)+'" data-field="quantity" value="'+(r.quantity||0)+'"></td>'+
      '<td data-projected>'+projected(r)+'</td><td><input type="text" maxlength="1000" aria-label="Remarks for '+h(r.branch+' '+r.model)+'" data-field="remarks" value="'+h(r.remarks||'')+'"></td><td class="line-tools">'+lineActions(r)+'</td></tr>').join('')||
      '<tr><td colspan="15" style="text-align:center;padding:2rem">No matching allocation lines. Import the SCM workbook or change the filters.</td></tr>';
    for(const tr of el('allocationRows').querySelectorAll('tr[data-key]')){
      if(saved.has(tr.dataset.key))tr.querySelectorAll('[data-field]').forEach(n=>n.disabled=true);
    }
    el('allocationPage').textContent='Page '+(page+1)+' of '+count;
    el('allocationPrev').disabled=busy||page===0; el('allocationNext').disabled=busy||page>=count-1;
    if(busy)document.querySelectorAll('#allocationRows input, #allocationRows select').forEach(input=>input.disabled=true);
    summarize(rows);
  }
  function markDirty() { window.Weekly.dirty();dirty=true; message('Unsaved changes · Save Plan to persist your allocation.'); }
  function setDraft(rows) { edits=new Map(rows.map(r=>[r.key,{...r}])); refreshOptions(); page=0; }
  function apply(data){
    saved=new Map(data.rows.map(r=>[r.key,r]));
    revision=data.revision;editRevision=data.edit_revision;locked=data.locked;dirty=false;loaded=true;
    el('allocationWeek').value=data.week_start;el('allocationWeek').disabled=locked;
    window.Weekly.accept(data);
    setDraft(data.rows);render();message('Current Allocations · '+data.week_start);
  }
  async function load(force=false) {
    if(busy || (loaded && !force))return false;
    if(force && (dirty||window.Weekly.hasChanges()) && !confirm('Discard unsaved allocation and delivery changes and reload the saved plan?'))return false;
    setBusy(true);message('Loading allocation data…');
    try {
      const data=await json('/api/allocation');
      locations=data.source_locations;refs=new Map(data.catalog.map(r=>[r.key,r]));revision=data.revision;
      apply(data);
      message(data.rows.length?'Saved plan loaded.':'No saved allocation yet. Enter quantities or import a file.');
      return true;
    } catch(err){window.Weekly.info(err.message,true);message(err.message,true);return false;}
    finally {setBusy(false);if(loaded)render();}
  }
  el('allocationRows').addEventListener('input',e=>{
    const input=e.target.closest('[data-field]');
    if(!input || busy)return;
    const tr=input.closest('tr'),k=tr.dataset.key,ref=refs.get(k),old=edits.get(k);
    if(!old&&!ref)return;
    const row={...(old||{key:k,branch:ref.branch,model:ref.model,brand:ref.brand,class:ref.class,quantity:0,remarks:''})};
    if(input.dataset.field==='quantity'){
      const qty=input.value===''?0:Number(input.value);
      if(!Number.isInteger(qty)||qty<0||qty>1000000){input.setCustomValidity('Enter a whole quantity between 0 and 1,000,000.');input.reportValidity();return;}
      input.setCustomValidity('');row.quantity=qty;
    } else row[input.dataset.field]=input.value;
    edits.set(k,row);tr.querySelector('.line-tools').innerHTML=lineActions(row);tr.dataset.allocated=String(row.quantity>0);tr.querySelector('[data-projected]').textContent=projected({...ref,...row,matched:!!ref||!!row.matched});markDirty();summarize();
  });
  el('allocationRows').addEventListener('change',e=>{
    if(e.target.dataset.field==='quantity' && !e.target.checkValidity()){
      const row=edits.get(e.target.closest('tr').dataset.key);e.target.value=row?.quantity||0;e.target.setCustomValidity('');
    }
  });
  el('allocationRows').addEventListener('focusout',e=>{
    if(e.target.dataset.field==='quantity' && !e.target.checkValidity()){
      const row=edits.get(e.target.closest('tr').dataset.key);e.target.value=row?.quantity||0;e.target.setCustomValidity('');
    }
  });
  el('allocationWeek').addEventListener('change',markDirty);
  filterIds.forEach(id=>el(id).addEventListener(id==='allocationSearch'?'input':'change',()=>{if(id==='allocationArea')refreshOptions();page=0;render();}));
  el('allocationReset').onclick=()=>{filterIds.forEach(id=>el(id).value=id==='allocationView'?'suggested':'');refreshOptions();page=0;render();};
  el('allocationPrev').onclick=()=>{page--;render();};el('allocationNext').onclick=()=>{page++;render();};
  el('allocationReload').onclick=()=>load(true);
  el('allocationUseSuggested').onclick=()=>{
    const eligible=selectedRows().filter(r=>r.matched && !(r.quantity>0) && r.suggested_transfer>0);
    if(!eligible.length){message('No unallocated positive suggested quantities in the current filters.');return;}
    if(!confirm('Fill '+eligible.length+' unallocated filtered lines using Suggested Transfer (rounded up to a whole unit)? Existing positive quantities will remain unchanged. Check warehouse availability separately.'))return;
    eligible.forEach(r=>edits.set(r.key,{...r,quantity:Math.ceil(r.suggested_transfer),remarks:r.remarks||''}));
    markDirty();render();
  };
  el('allocationFile').addEventListener('change',async e=>{
    const file=e.target.files[0];e.target.value='';if(!file||busy)return;
    setBusy(true);message('Validating import…');
    try{
      const form=new FormData();form.append('file',file);
      const data=await json('/api/allocation/import',{method:'POST',body:form});
      const unmatched=data.rows.filter(r=>!r.matched).length;
      const add=el('allocationImportMode').value==='add';
      if(data.distribution&&!add&&[...edits.values()].some(r=>r.carried||r.delivered||r.updates?.length))throw Error('Use Add new units for new distribution lines. Keep carried and delivered lines in place.');
      const prompt=data.distribution?(add?'Append these distribution lines as new allocations? Enter actual transfers separately in Current Allocations.':'Replace the draft with these distribution lines? Only planned quantities will be loaded.'):add?'Add these quantities to the draft, including any existing or carried quantities for the same model and branch?':'Replace the entire draft with imported totals? Include all carried and delivered lines in the file.';
      if(!confirm(prompt+' '+data.rows.length+' lines, '+unmatched+' unmatched. Review and save to commit.')){message('Import cancelled.');return;}
      if(add){
        const merged=new Map(edits);
        for(const row of data.rows){
          const prior=merged.get(row.key);
          if(prior?.quantity&&((row.allocation_date&&prior.allocation_date&&prior.allocation_date!==row.allocation_date)||(row.source||'')!==(prior.source||''))){
            const line_id=Array.from(crypto.getRandomValues(new Uint8Array(10)),n=>n.toString(16).padStart(2,'0')).join('');
            const key=row.key+':'+line_id;
            merged.set(key,{...row,line_id,key});
            continue;
          }
          merged.set(row.key,{...row,area:row.area||prior?.area||'',allocation_date:row.allocation_date||prior?.allocation_date||'',source:row.source||prior?.source||'',quantity:row.quantity+(prior?.quantity||0),remarks:row.remarks||prior?.remarks||''});
        }
        setDraft([...merged.values()]);
      }else setDraft(data.rows);
      el('allocationView').value='allocated';['allocationArea','allocationBranch','allocationBrand','allocationClass','allocationStatus','allocationSearch'].forEach(id=>el(id).value='');refreshOptions();markDirty();
      message('Imported '+data.rows.length+' draft lines. '+unmatched+' not matched to the SCM workbook. Review, then Save Plan.');
    }catch(err){message(err.message,true);}
    finally{setBusy(false);render();}
  });
  function validInputs(){const bad=[...el('allocationRows').querySelectorAll('input')].find(i=>!i.checkValidity());if(bad){bad.reportValidity();return false;}return true;}
  el('allocationSave').onclick=async()=>{
    if(!validInputs()||busy)return;
    if(window.Weekly.hasChanges()){message('Save delivery updates in Current Allocations before saving the allocation plan.',true);return;}
    const rows=serializedRows();
    if(!rows.length && !confirm('Save an empty allocation plan? This removes all previously saved allocation lines.'))return;
    setBusy(true);message('Saving allocation plan…');
    try{
      const data=await json('/api/allocation/save',post({rows,week_start:el('allocationWeek').value,revision,edit_revision:editRevision}));
      apply(data);message('Saved '+data.rows.length+' allocation lines.');
    }catch(err){message(err.message,true);}
    finally{setBusy(false);render();}
  };
  el('allocationExport').onclick=async()=>{
    if(!validInputs()||busy)return;
    setBusy(true);
    try{
      const response=await request('/api/allocation/export',post({rows:serializedRows(),week_start:el('allocationWeek').value}));
      const url=URL.createObjectURL(await response.blob()),a=document.createElement('a');
      a.href=url;a.download='Branch_Allocation_Plan.xlsx';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
      message(dirty?'Excel exported from your draft. Unsaved changes remain.':'Allocation Excel exported.');
    }catch(err){message(err.message,true);}
    finally{setBusy(false);render();}
  };
  window.addEventListener('beforeunload',e=>{if(dirty){e.preventDefault();e.returnValue='';}});
  const editor=el('lineEditor');
  document.body.append(editor);
  let target=null, removing=false, committing=false;
  function protectedLine(row){return !!(row?.delivered || row?.carried || row?.updates?.length)}
  function lineActions(r){
    const prior=saved.get(r.key);
    const disabled=protectedLine(prior);
    return '<button type="button" data-action="edit">'+(prior||r.quantity?'Edit':'Add')+'</button>'+
      (prior||r.quantity?'<button type="button" data-action="delete" '+(disabled?'disabled title="Carried or delivery-tracked allocations are protected"':'')+'>Delete</button>':'');
  }
  el('allocationRows').addEventListener('click',e=>{
    const button=e.target.closest('[data-action]');
    if(busy||!button)return;
    editLine(button.closest('tr').dataset.key,button.dataset.action);
  });
  async function editLine(key,action='edit'){
    if(busy||committing||editor.open)return;
    if(window.Weekly.hasChanges()){const msg='Save delivery updates before editing an allocation line.';message(msg,true);window.Weekly.info(msg,true);return;}
    if(saved.has(key)){
      busy=true;
      el('allocationPlanner').inert=el('weeklyPanel').inert=true;
      try{
        const latest=await json('/api/allocation?progress=1');
        if(latest.edit_revision!==editRevision)throw Error('Allocations changed. Reload Saved Plan before editing.');
        if(latest.revision!==revision){
          saved=new Map(latest.rows.map(r=>[r.key,r]));
          revision=latest.revision;
          window.Weekly.accept(latest);
          if(dirty)window.Weekly.dirty();
        }
      }catch(err){
        message(err.message,true);window.Weekly.info(err.message,true);return;
      }finally{
        busy=false;
        el('allocationPlanner').inert=el('weeklyPanel').inert=false;
      }
    }
    const prior=saved.get(key);
    target=edits.get(key)||prior||refs.get(key);
    if(!target)return;
    removing=action==='delete';
    if(removing&&protectedLine(prior)){message('This line has carryover or delivery activity. Use Edit to revise it.',true);return;}
    const title=removing?'Delete allocation?':prior||target.quantity?'Edit allocation':'Add allocation';
    el('lineTitle').textContent=title;
    el('lineIdentity').textContent=target.branch+' · '+target.model;
    el('lineInputs').hidden=removing;
    el('lineSource').replaceChildren(new Option('Select source',''));
    for(const source of new Set([...locations,target.source].filter(Boolean)))el('lineSource').add(new Option(source,source));
    el('lineSource').value=target.source||'';
    el('lineDate').value=target.allocation_date||'';
    el('lineDate').readOnly=!!(prior?.carried&&prior?.allocation_date);
    el('lineQty').min=Math.max(1,prior?.delivered||0);
    el('lineQty').value=target.quantity||1;
    el('lineRemarks').value=target.remarks||'';
    const preview=()=>{
      const done=prior?.delivered||0, remaining=Number(el('lineQty').value)-done;
      el('lineInfo').textContent=removing?'Remove '+(prior?.quantity||target.quantity)+' units from '+(prior?'the saved week':'this draft')+'?':
        (remaining<0?'Already delivered '+done+' units. Enter at least '+done+'.':
        done+' delivered · '+remaining+' pending after save. '+
        (prior?.carried?'Original allocation date retained. ':'')+'Only this line will be saved.');
    };
    el('lineQty').oninput=preview;
    preview();
    el('lineAccept').textContent=removing?'Confirm delete':'Accept changes';
    el('lineAccept').classList.toggle('danger',removing);
    el('lineForm').noValidate=removing;
    el('lineError').textContent='';
    editor.showModal();
  }
  editor.oncancel=e=>{if(committing)e.preventDefault()};
  el('lineCancel').onclick=()=>editor.close();
  el('lineForm').onsubmit=async e=>{
    e.preventDefault();
    if(!target||committing)return;
    const key=target.key;
    const next=new Map(saved);
    const localOnly=removing&&!saved.has(key);
    if(removing)next.delete(key);
    else next.set(key,{...target,quantity:Number(el('lineQty').value),source:el('lineSource').value,allocation_date:el('lineDate').value,remarks:el('lineRemarks').value});
    committing=true;
    el('lineAccept').disabled=el('lineCancel').disabled=true;
    try{
      if(!localOnly){
        const rows=[...next.values()].map(({model,branch,brand,area,quantity,remarks,source,allocation_date,line_id,class:cls})=>({model,branch,brand,area,quantity,remarks,source,allocation_date,line_id,class:cls}));
        const data=await json('/api/allocation/save',post({rows,week_start:el('allocationWeek').value,revision,edit_revision:editRevision}));
        saved=new Map(data.rows.map(r=>[r.key,r]));
        revision=data.revision;editRevision=data.edit_revision;locked=data.locked;
        el('allocationWeek').disabled=locked;
        el('allocationWeek').value=data.week_start;
        window.Weekly.accept(data);
      }
      if(removing)edits.delete(key);else edits.set(key,{...saved.get(key)});
      const values=r=>JSON.stringify([r.quantity,r.source||'',r.allocation_date||'',r.remarks||'',r.class||'']);
      dirty=[...edits].some(([k,r])=>r.quantity>0&&(!saved.has(k)||values(r)!==values(saved.get(k))))||[...saved.keys()].some(k=>!edits.get(k)?.quantity);
      if(dirty)window.Weekly.dirty();
      refreshOptions();render();
      message((removing?'Allocation removed.':'Allocation saved.')+(dirty?' Other draft changes remain unsaved.':''));
      if(!dirty)window.Weekly.info(removing?'Allocation removed.':'Allocation saved. Delivery totals updated.');
      editor.close();
    }catch(err){el('lineError').textContent=err.message}
    finally{committing=false;el('lineAccept').disabled=el('lineCancel').disabled=false}
  };

  function syncDelivery(data){
    saved=new Map(data.rows.map(r=>[r.key,r]));
    revision=data.revision;editRevision=data.edit_revision;locked=data.locked;
    el('allocationWeek').disabled=locked;
    // Preserve local plan values, while updating delivery metadata and line protections.
    for(const [key,row] of edits){
      const latest=saved.get(key);
      if(latest)edits.set(key,{...latest,...row,delivered:latest.delivered,updates:latest.updates,sts:latest.sts,delivery_date:latest.delivery_date,delivery_note:latest.delivery_note,branch_comment:latest.branch_comment});
    }
    if(dirty)window.Weekly.dirty();
    else {setDraft(data.rows);message('Delivery updates saved.');}
    render();
  }
  window.AllocationWorkspace={load,apply,editLine,syncDelivery};
  setBusy(false);
})();
