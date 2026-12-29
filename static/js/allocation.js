/* Independent branch allocation workspace. Existing dashboard state is read-only here. */
(() => {
  const el = id => document.getElementById(id);
  const h = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const num = v => v == null || !Number.isFinite(Number(v)) ? '—' : Number(v).toLocaleString('en-PH', {maximumFractionDigits: 3});
  let saved=new Map(),signatures=new Set(),virtual=new Map();
  const customValue='__new_branch__';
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
  const controls = ['newAllocation','duplicateMode','allocationImportMode','allocationSave','allocationExport','allocationReload','allocationFile','allocationWeek','allocationUseSuggested','allocationReset',...filterIds];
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
  function serializedRows() { return [...edits.values()].filter(r=>r.quantity>0).map(r=>({priority:!!r.priority,area:r.area||'',branch:r.branch,model:r.model,brand:r.brand,class:r.class||'',quantity:r.quantity,remarks:r.remarks||'',source:r.source||'',allocation_date:r.allocation_date||'',line_id:r.line_id||''})); }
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
    const candidates=allRows();
    virtual=new Map();
    // Build missing combinations only for the selected branch. Never copy another branch's metrics.
    if(branch && view==='all'){
      const areas=new Set(),models=new Map(),present=new Set();
      for(const r of candidates){
        const id=JSON.stringify([r.model.toUpperCase(),(r.brand||'').toUpperCase()]);
        models.set(id,r);
        if(r.branch===branch){present.add(id);if(r.area)areas.add(r.area);}
      }
      for(const [id,r] of models){
        if(present.has(id))continue;
        const key=JSON.stringify([branch.toUpperCase(),...JSON.parse(id)]);
        const item={key,branch,model:r.model,brand:r.brand||'',area:areas.size===1?[...areas][0]:'',class:'',matched:false};
        candidates.push(item);virtual.set(key,item);
      }
    }
    return candidates.filter(r=>
      (!area || r.area===area) && (!branch || r.branch===branch) && (!brand || r.brand===brand) &&
      (!cls || r.class===cls) && (!status || r.stock_status===status) &&
      (!query || [r.model,r.branch,r.brand,r.area].some(v=>String(v||'').toLowerCase().includes(query))) &&
      (view==='all' || (view==='priority' && r.priority && r.quantity>0) || (view==='allocated' && r.quantity>0) ||
       (view==='unmatched' && !r.matched && r.quantity>0) || (view==='suggested' && (r.quantity>0 || r.suggested_transfer>0)))
    ).sort((a,b)=>Number(!!b.priority)-Number(!!a.priority)||(Number(!b.matched)-Number(!a.matched)) ||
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
    const stats=[['Allocated units',rows.reduce((s,r)=>s+r.quantity,0)],['Branches',new Set(rows.map(r=>r.branch)).size],['Model lines',rows.length],['Without model history',rows.filter(r=>!r.matched).length]];
    el('allocationCards').innerHTML=stats.map(([label,v])=>'<div class="allocation-card"><span>'+label+'</span><strong>'+num(v)+'</strong></div>').join('');
  }
  function summarize(rows=selectedRows()) {
    cards();
    el('allocationScope').textContent= num(rows.length)+' filtered lines · '+num(rows.reduce((s,r)=>s+Number(r.quantity||0),0))+' allocated units';
  }
  const branchAreas=new Map(),rawModels=new Map();
  const norm=v=>String(v||'').trim().toUpperCase();
  function buildLookups(){
    branchAreas.clear();rawModels.clear();
    for(const r of refs.values()){
      const branch=norm(r.branch),model=norm(r.model);
      if(!branchAreas.has(branch))branchAreas.set(branch,new Set());
      if(r.area)branchAreas.get(branch).add(norm(r.area));
      if(!rawModels.has(model))rawModels.set(model,new Set());
      rawModels.get(model).add(norm(r.brand));
    }
  }
  function badge(kind,label,tip=''){
    return '<span class="lookup '+kind+'" title="'+h(tip||label)+'">'+h(label)+'</span>';
  }
  function areaBadge(r){
    if(!refs.size)return badge('check','No Raw data');
    const areas=branchAreas.get(norm(r.branch));
    if(!areas)return badge('new','New branch');
    if(areas.has(norm(r.area)))return badge('ok','Matched','Branch and area match Raw');
    return badge('check','Check area',areas.size?'Raw area: '+[...areas].join(', '):'Area missing in Raw');
  }
  function modelBadge(r){
    if(!refs.size)return badge('check','No Raw data');
    if(r.matched)return badge('ok','Matched','Model, brand and branch match Raw');
    const brands=rawModels.get(norm(r.model));
    if(!brands)return badge('new','New model');
    if(!brands.has(norm(r.brand)))return badge('check','Check brand','Raw brand: '+[...brands].join(', '));
    return badge('new','New to branch');
  }
  function render() {
    const rows=selectedRows(), count=Math.max(1,Math.ceil(rows.length/pageSize));
    page=Math.min(page,count-1);
    const visible=rows.slice(page*pageSize,(page+1)*pageSize);
    el('allocationRows').innerHTML=visible.map(r=>'<tr data-priority="'+!!r.priority+'" data-key="'+h(r.key)+'" data-allocated="'+Boolean(r.quantity>0)+'" data-unmatched="'+!r.matched+'">'+
      '<td class="line-tools">'+lineActions(r)+'</td>'+
      '<td>'+h(r.area||'—')+areaBadge(r)+'</td><td><strong>'+h(r.branch)+'</strong></td>'+
      '<td>'+(r.priority?'<mark class="rushFlag">★ Priority Allocation</mark> ':'')+'<strong>'+h(r.model)+'</strong>'+modelBadge(r)+'</td><td>'+h(r.brand||'—')+'</td>'+
      '<td>'+h(r.class||'—')+'</td><td>'+h(r.stock_status||'—')+'</td><td>'+num(r.sales_3m)+'</td><td>'+num(r.inventory)+'</td><td>'+num(r.doi)+'</td><td>'+num(r.suggested_transfer)+'</td>'+
      '<td>'+sourceSelect(r)+'</td><td><input type="date" aria-label="Allocation date" data-field="allocation_date" '+(r.carried&&r.allocation_date?'readonly':'')+' value="'+h(r.allocation_date)+'"></td>'+
      '<td><input type="number" min="0" max="1000000" step="1" aria-label="Allocation quantity for '+h(r.branch+' '+r.model)+'" data-field="quantity" value="'+(r.quantity||0)+'"></td>'+
      '<td data-projected>'+projected(r)+'</td><td><input type="text" maxlength="1000" aria-label="Remarks for '+h(r.branch+' '+r.model)+'" data-field="remarks" value="'+h(r.remarks||'')+'"></td></tr>').join('')||
      '<tr><td colspan="16" style="text-align:center;padding:2rem">No matching allocation lines. Import the SCM workbook or change the filters.</td></tr>';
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
    signatures=new Set(data.import_signatures||[]);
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
      locations=data.source_locations;refs=new Map(data.catalog.map(r=>[r.key,r]));buildLookups();revision=data.revision;
      apply(data);
      message(data.rows.length?'Saved plan loaded.':'No saved allocation yet. Enter quantities or import a file.');
      return true;
    } catch(err){window.Weekly.info(err.message,true);message(err.message,true);return false;}
    finally {setBusy(false);if(loaded)render();}
  }
  el('allocationRows').addEventListener('input',e=>{
    const input=e.target.closest('[data-field]');
    if(!input || busy)return;
    const tr=input.closest('tr'),k=tr.dataset.key,ref=refs.get(k)||virtual.get(k),old=edits.get(k);
    if(!old&&!ref)return;
    const row={...(old||{...ref,quantity:0,remarks:''})};
    if(input.dataset.field==='quantity'){
      const qty=input.value===''?0:Number(input.value);
      if(!Number.isInteger(qty)||qty<0||qty>1000000){input.setCustomValidity('Enter a whole quantity between 0 and 1,000,000.');input.reportValidity();return;}
      input.setCustomValidity('');row.quantity=qty;
    } else row[input.dataset.field]=input.value;
    edits.set(k,row);tr.querySelector('.line-tools').innerHTML=lineActions(row);tr.dataset.allocated=String(row.quantity>0);tr.querySelector('[data-projected]').textContent=projected({...ref,...row,matched:!!ref?.matched||!!row.matched});markDirty();summarize();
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
  el('allocationReset').onclick=()=>{filterIds.forEach(id=>el(id).value=id==='allocationView'?'all':'');refreshOptions();page=0;render();};
  el('allocationPrev').onclick=()=>{page--;render();};el('allocationNext').onclick=()=>{page++;render();};
  el('allocationReload').onclick=()=>load(true);
  el('allocationUseSuggested').onclick=()=>{
    const eligible=selectedRows().filter(r=>r.matched && !(r.quantity>0) && r.suggested_transfer>0);
    if(!eligible.length){message('No unallocated positive suggested quantities in the current filters.');return;}
    if(!confirm('Fill '+eligible.length+' unallocated filtered lines using Suggested Transfer (rounded up to a whole unit)? Existing positive quantities will remain unchanged. Check warehouse availability separately.'))return;
    eligible.forEach(r=>edits.set(r.key,{...r,quantity:Math.ceil(r.suggested_transfer),remarks:r.remarks||''}));
    markDirty();render();
  };
  function previewImport(rows,add,distribution=false,manual=false,forceMerge=false){
    const merge=forceMerge||el('duplicateMode').value==='merge';
    const result=add?new Map(edits):new Map();
    const base=r=>r.line_id?r.key.slice(0,-21):r.key;
    const identity=r=>JSON.stringify([base(r),r.source||'',r.allocation_date||'',!!r.priority]);
    const index=new Map();
    const existing=new Set([...result.values()].filter(r=>r.quantity).map(identity));
    let combined=0,overlap=0;
    if(!add && [...saved.values()].some(protectedLine))
      throw Error('Use Add new units for this week. Carried and delivery-tracked lines must be retained.');
    for(const r of result.values()){
      if(!r.quantity || protectedLine(r)||protectedLine(saved.get(r.key)))continue;
      const id=identity(r);
      index.set(id,index.has(id)?null:r.key);
    }
    for(const row of rows){
      const id=identity(row),prior=result.get(index.get(id));
      if(existing.has(id))overlap++;
      if(merge && prior && (!row.area||!prior.area||row.area===prior.area) &&
        (!row.class||!prior.class||row.class===prior.class)){
        const remarks=[...new Set([prior.remarks,row.remarks].filter(Boolean))].join(' | ');
        const quantity=prior.quantity+row.quantity;
        if(quantity>1000000||remarks.length>1000)throw Error('Merged quantity or remarks exceed the line limit. Choose Keep separate.');
        result.set(prior.key,{...prior,area:prior.area||row.area,class:prior.class||row.class,quantity,remarks});
        combined++;
        continue;
      }
      const root=base(row);
      const split=result.has(root)||add&&saved.has(root);
      const line_id=split?(row.line_id||Array.from(crypto.getRandomValues(new Uint8Array(10)),n=>n.toString(16).padStart(2,'0')).join('')):'';
      const key=split?root+':'+line_id:root;
      result.set(key,{...row,key,line_id});
      if(!index.has(id))index.set(id,key);
    }
    if(result.size>20000)throw Error('The plan exceeds the 20,000 line limit.');
    const units=rows.reduce((n,r)=>n+r.quantity,0);
    const summary=rows.length+' incoming rows · '+units+' units · '+combined+' merged · '+rows.filter(r=>!r.matched).length+' without a Raw match.';
    const warning=overlap?'\n'+overlap+' matching existing allocations. Adding again can double-count units.':'';
    if((!manual||overlap)&&!confirm((add?'Add units to this draft?':'Replace the entire draft?')+'\n'+summary+warning+(distribution?'\nOnly planned units will be imported. Record deliveries separately.':'')+'\nReview before saving.')){
      message('Import cancelled.');return false;
    }
    filterIds.forEach(id=>el(id).value=id==='allocationView'?'all':'');
    setDraft([...result.values()]);
    if(manual){el('allocationBranch').value=rows[0].branch;el('allocationSearch').value=rows[0].model;}
    markDirty();render();message(summary+' Review and Save Plan.');
    return true;
  }
  function duplicateChoice(file,rows,inBatch,replace){
    const dialog=el('duplicateFile');
    dialog.returnValue='cancel';
    el('duplicateName').textContent=file.name;
    const units=rows.reduce((n,r)=>n+r.quantity,0);
    el('duplicateDetails').textContent=rows.length+' rows · '+num(units)+' units match '+(inBatch?'another file in this selection.':'an earlier upload for this week.')+
      (replace&&!inBatch?' Merge will switch this batch to Add. Keeping one will use this file once in the replacement.':'');
    return new Promise(resolve=>{
      dialog.onclose=()=>resolve(dialog.returnValue||'cancel');
      dialog.showModal();
    });
  }
  el('allocationFile').addEventListener('change',async e=>{
    const files=Array.from(e.target.files);e.target.value='';if(!files.length||busy)return;
    setBusy(true);
    try{
      let add=el('allocationImportMode').value==='add',distribution=false,forceMerge=false,skipped=0;
      const batch=new Set(),rows=[],replacementOnly=new Set();
      for(const file of files){
        message('Validating '+file.name+'…');
        const form=new FormData();form.append('file',file);
        const data=await json('/api/allocation/import',{method:'POST',body:form});
        const inBatch=data.signatures.some(id=>batch.has(id));
        const previous=data.signatures.some(id=>signatures.has(id));
        if(inBatch||previous){
          const choice=await duplicateChoice(file,data.rows,inBatch,!add);
          if(choice==='cancel'){message('Import cancelled. Draft unchanged.');return;}
          if(choice==='one'&&(inBatch||add)){skipped++;continue;}
          if(choice==='one'&&previous&&!add)data.rows.forEach(r=>replacementOnly.add(r));
          if(choice==='merge'){
            if(previous&&!inBatch){
              add=true;
              // Earlier files chosen once in Replace mode are already in the retained draft.
              for(let i=rows.length-1;i>=0;i--)if(replacementOnly.has(rows[i]))rows.splice(i,1);
            }
            forceMerge=true;
          }
        }
        data.signatures.forEach(id=>batch.add(id));
        distribution ||= data.distribution;
        rows.push(...data.rows);
        if(rows.length>20000)throw Error('Select up to 20,000 allocation rows per batch.');
      }
      if(!rows.length){message('Duplicate file skipped. One copy retained. Quantities unchanged.');return;}
      if(previewImport(rows,add,distribution,false,forceMerge)){
        signatures=new Set([...(add?signatures:[]),...batch]);
        if(skipped)message(skipped+' duplicate file(s) skipped. Review the draft and Save Plan.');
      }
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
      const data=await json('/api/allocation/save',post({rows,import_signatures:[...signatures],week_start:el('allocationWeek').value,revision,edit_revision:editRevision}));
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
  document.body.append(el('duplicateFile'));
  const editor=el('lineEditor');
  document.body.append(editor);
  let target=null, removing=false, committing=false;
  function protectedLine(row){return !!(row?.delivered || row?.carried || row?.updates?.length)}
  function lineActions(r){
    const prior=saved.get(r.key);
    const disabled=protectedLine(prior);
    return '<button type="button" data-action="edit">'+(prior||r.quantity?'Update':'Add')+'</button>'+
      (prior||r.quantity?'<button type="button" data-action="delete" '+(disabled?'disabled title="Carried or delivery-tracked allocations are protected"':'')+'>Delete</button>':'');
  }
  el('allocationRows').addEventListener('click',e=>{
    const button=e.target.closest('[data-action]');
    if(busy||!button)return;
    editLine(button.closest('tr').dataset.key,button.dataset.action);
  });
  function branchChoice(){
    const custom=!el('newBranch').disabled && el('newBranch').value===customValue;
    el('customBranchLabel').hidden=!custom;
    el('customBranch').disabled=!custom;
  }
  el('newBranch').onchange=branchChoice;
  el('newAllocation').onclick=()=>editLine(null,'new');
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
    const creating=action==='new';
    target=creating?{branch:'',model:''}:edits.get(key)||prior||refs.get(key)||virtual.get(key);
    el('newFields').hidden=!creating;
    el('newBranch').disabled=el('newModel').disabled=!creating;
    if(creating){
      const branches=[...new Set(allRows().map(r=>r.branch).filter(Boolean))].sort();
      el('newBranch').replaceChildren(new Option('Select branch',''),...branches.map(v=>new Option(v,v)),new Option('+ Enter new branch',customValue));
      el('customBranch').value='';
      for(const [field,list] of [['model','rawModels'],['brand','rawBrands']]){
        const values=[...new Set([...refs.values()].map(r=>r[field]).filter(Boolean))].sort();
        el(list).replaceChildren(...values.map(v=>new Option(v,v)));
      }
      el('newBranch').value=branches.length?el('allocationBranch').value:customValue;
      el('newModel').value=el('newBrand').value=el('newArea').value='';
    }
    branchChoice();
    if(!target)return;
    removing=action==='delete';
    if(removing&&protectedLine(prior)){message('This line has carryover or delivery activity. Use Update to revise it.',true);return;}
    const title=creating?'Add New Model':removing?'Delete allocation?':prior||target.quantity?'Update allocation':'Add allocation';
    el('lineTitle').textContent=title;
    el('lineIdentity').textContent=creating?'Select from Raw or type a new branch or model. Blank brand and area are inferred when unique.':target.branch+' · '+target.model;
    el('lineInputs').hidden=removing;
    el('lineSource').replaceChildren(new Option('Select source',''));
    for(const source of new Set([...locations,target.source].filter(Boolean)))el('lineSource').add(new Option(source,source));
    el('lineSource').value=target.source||'';
    el('lineDate').value=target.allocation_date||'';
    el('lineDate').readOnly=!!(prior?.carried&&prior?.allocation_date);
    el('lineQty').min=Math.max(1,prior?.delivered||0);
    el('lineQty').value=target.quantity||1;
    el('linePriority').value=target.priority?'priority':'normal';
    el('lineRemarks').value=target.remarks||'';
    const preview=()=>{
      const done=prior?.delivered||0, remaining=Number(el('lineQty').value)-done;
      el('lineInfo').textContent=creating?'No transaction history required. Review the draft before saving.':removing?'Remove '+(prior?.quantity||target.quantity)+' units from '+(prior?'the saved week':'this draft')+'?':
        (remaining<0?'Already delivered '+done+' units. Enter at least '+done+'.':
        done+' delivered · '+remaining+' pending after save. '+
        (prior?.carried?'Original allocation date retained. ':'')+'Only this line will be saved.');
    };
    el('lineQty').oninput=preview;
    preview();
    el('lineAccept').textContent=creating?'Add to draft':removing?'Confirm delete':target.quantity||saved.has(target.key)?'Update':'Add';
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
    const fields={priority:el('linePriority').value==='priority',quantity:Number(el('lineQty').value),source:el('lineSource').value,allocation_date:el('lineDate').value,remarks:el('lineRemarks').value};
    const next=new Map(saved);
    const localOnly=removing&&!saved.has(key);
    if(removing)next.delete(key);
    else next.set(key,{...target,...fields});
    committing=true;
    el('lineAccept').disabled=el('lineCancel').disabled=true;
    try{
      if(!key){
        const data=await json('/api/allocation/import',post({...fields,branch:el('newBranch').value===customValue?el('customBranch').value:el('newBranch').value,model:el('newModel').value,brand:el('newBrand').value,area:el('newArea').value}));
        if(previewImport(data.rows,true,false,true))editor.close();
        return;
      }
      if(!localOnly){
        const rows=[...next.values()].map(({model,branch,brand,area,priority,quantity,remarks,source,allocation_date,line_id,class:cls})=>({model,branch,brand,area,priority,quantity,remarks,source,allocation_date,line_id,class:cls}));
        const data=await json('/api/allocation/save',post({rows,week_start:el('allocationWeek').value,revision,edit_revision:editRevision}));
        saved=new Map(data.rows.map(r=>[r.key,r]));
        revision=data.revision;editRevision=data.edit_revision;locked=data.locked;
        el('allocationWeek').disabled=locked;
        el('allocationWeek').value=data.week_start;
        window.Weekly.accept(data);
      }
      if(removing)edits.delete(key);else edits.set(key,{...saved.get(key)});
      const values=r=>JSON.stringify([!!r.priority,r.quantity,r.source||'',r.allocation_date||'',r.remarks||'',r.class||'']);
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
