(()=>{
  const by=id=>document.getElementById(id);
  const modal=document.createElement('dialog');
  modal.id='tableView';
  modal.innerHTML='<div class="view-bar"><strong id="viewTitle"></strong><button type="button" id="viewFilters" aria-expanded="false">Show filters</button><button type="button" id="viewSave" hidden>Save plan</button><button type="button" id="viewExit">Restore table</button></div>';
  modal.setAttribute('aria-labelledby','viewTitle');
  document.body.append(modal);
  let current=null;
  function toggle(show){
    modal.classList.toggle('with-filters',show);
    by('viewFilters').textContent=show?'Hide filters':'Show filters';
    by('viewFilters').setAttribute('aria-expanded',String(show));
  }
  function maximize(id,button){
    if(current)return;
    const panel=by(id), anchor=document.createComment('Table location');
    const scroller=panel.querySelector('.allocation-table-scroll');
    current={panel,anchor,button,scroller,oldOverflow:document.body.style.overflow};
    panel.before(anchor);
    modal.append(panel);
    by('viewSave').hidden=id!=='worksheetPanel';
    by('viewTitle').textContent=id==='weeklyPanel'?by('weekTitle').textContent:'Allocation worksheet';
    toggle(false);
    document.body.style.overflow='hidden';
    modal.showModal();
    by('viewExit').focus({preventScroll:true});
  }
  function restore(){
    if(!current)return;
    const {panel,anchor,button,oldOverflow}=current;
    current=null;
    anchor.replaceWith(panel);
    document.body.style.overflow=oldOverflow;
    button.focus({preventScroll:true});
  }
  modal.addEventListener('close',restore);
  by('viewExit').onclick=()=>modal.close();
  by('viewFilters').onclick=()=>toggle(!modal.classList.contains('with-filters'));
  by('viewSave').onclick=()=>by('allocationSave').click();
  for(const [button,panel] of [['weeklyMax','weeklyPanel'],['worksheetMax','worksheetPanel']]){
    if(!by(button))continue;
    by(button).onclick=()=>maximize(panel,by(button));
  }
  new MutationObserver(()=>{
    if(current?.panel.id==='weeklyPanel')by('viewTitle').textContent=by('weekTitle').textContent;
  }).observe(by('weekTitle'),{childList:true,subtree:true,characterData:true});
  if(by('allocationMessage'))new MutationObserver(()=>{
    if(current?.panel.id==='worksheetPanel')by('viewTitle').textContent='Allocation worksheet · '+by('allocationMessage').textContent;
  }).observe(by('allocationMessage'),{childList:true,subtree:true,characterData:true});
})();

// Derive each menu from its table. CSS keeps drafts intact across filters and page changes.
for(const panel of document.querySelectorAll('#weeklyPanel,#worksheetPanel')){
  const table=panel.querySelector('.allocation-table');
  const names=Array.from(table.tHead.rows[0].cells,cell=>cell.textContent.trim());
  const key='scm-columns-'+panel.id;
  const legacy=(localStorage.getItem('scm-allocation-columns')||'').split(',');
  const previous=localStorage.getItem(key);
  if(panel.id==='weeklyPanel' && previous?.split('|').includes('To (Destination Location)')){
    localStorage.setItem(key,previous.replace('To (Destination Location)','Branch'));
  }
  const hidden=new Set(previous===null?names.filter(name=>{
    const field={'Class':'class','Stock Status':'stock','Stock Status (Branch)':'stock',
      'Current DoI':'doi','DoI (Branch)':'doi'}[name];
    return field && legacy.includes(field);
  }):localStorage.getItem(key).split('|').filter(name=>names.includes(name)));
  const rules=document.createElement('style');
  document.head.append(rules);
  const trigger=document.createElement('button');
  trigger.type='button';
  trigger.className='column-trigger';
  const menu=document.createElement('div');
  menu.id=panel.id+'Columns';
  menu.className='column-picker';
  menu.popover='auto';
  menu.setAttribute('role','group');
  menu.setAttribute('aria-label','Visible columns');
  trigger.popoverTargetElement=menu;
  trigger.setAttribute('aria-controls',menu.id);
  trigger.setAttribute('aria-expanded','false');
  const toolbar=panel.querySelector('.allocation-actions');
  toolbar.prepend(trigger,menu);
  const empty=document.createElement('p');
  empty.textContent='All columns are hidden. Open Columns to select fields.';
  table.parentElement.before(empty);
  function checkbox(title){
    const label=document.createElement('label'), box=document.createElement('input');
    box.type='checkbox';
    label.append(box,title);
    menu.append(label);
    return box;
  }
  const all=checkbox('Select all');
  const boxes=names.map(name=>{
    const box=checkbox(name);
    box.onchange=()=>{
      if(box.checked)hidden.delete(name);else hidden.add(name);
      sync();
    };
    return box;
  });
  all.onchange=()=>{
    hidden.clear();
    if(!all.checked)names.forEach(name=>hidden.add(name));
    sync();
  };
  function sync(){
    const count=names.length-hidden.size;
    trigger.textContent='Columns · '+count+'/'+names.length;
    all.checked=hidden.size===0;
    all.indeterminate=count>0 && hidden.size>0;
    empty.hidden=count!==0;
    table.hidden=count===0;
    panel.style.setProperty('--columns-hidden',hidden.size);
    rules.textContent=names.map((name,i)=>{
      boxes[i].checked=!hidden.has(name);
      return boxes[i].checked?'':'#'+panel.id+' .allocation-table tr > :nth-child('+(i+1)+'):not([colspan]){display:none!important}';
    }).join('\n');
    localStorage.setItem(key,[...hidden].join('|'));
  }
  panel.addEventListener('reveal-column',event=>{
    const cell=event.target.closest('td');
    if(cell && hidden.delete(names[cell.cellIndex]))sync();
  });
  function position(){
    if(!menu.matches(':popover-open'))return;
    const rect=trigger.getBoundingClientRect();
    const below=innerHeight-rect.bottom-14,above=rect.top-14;
    const up=below<Math.min(510,menu.scrollHeight) && above>below;
    menu.style.maxHeight=Math.max(100,Math.min(510,up?above:below))+'px';
    menu.style.left=Math.max(8,Math.min(rect.left,innerWidth-menu.offsetWidth-8))+'px';
    menu.style.top=(up?rect.top-menu.offsetHeight-6:rect.bottom+6)+'px';
  }
  menu.addEventListener('toggle',e=>{
    trigger.setAttribute('aria-expanded',String(e.newState==='open'));
    position();
  });
  window.addEventListener('resize',position);
  document.addEventListener('scroll',e=>{
    if(e.target!==menu && menu.matches(':popover-open'))position();
  },true);
  sync();
}
