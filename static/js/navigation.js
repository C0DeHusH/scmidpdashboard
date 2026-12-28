(()=>{
 const by=id=>document.getElementById(id), dialog=by('jumpDialog'),list=by('jumpList'),query=by('jumpQuery');
 const entries=[];
 function add(label,action,keywords=''){
  const b=document.createElement('button');b.type='button';b.textContent=label;
  b.onclick=()=>{dialog.close();document.body.classList.remove('sidebar-mobile-open');action()};
  list.append(b);entries.push({b,words:(label+' '+keywords).toLowerCase()});
 }
 for(const link of document.querySelectorAll('#scmSidebar nav .sidebar-nav-item')){
  add(link.title.replace('Motorcycle Aging Dashboard','Motorcycle Aging'),()=>link.click());
 }
 const allocation=document.querySelector('.mainTab[data-tab=allocation]');
 if(allocation){
  add('Find a delivery',()=>{allocation.click();by('weekSearch').focus();by('weekSearch').scrollIntoView({block:'center'})},'allocation branch model STS search');
  add('Allocation history',()=>{allocation.click();by('weekSelect').focus();by('weekSelect').scrollIntoView({block:'center'})},'archive period');
 }
 const account=document.querySelector('#scmSidebar a[href="/accounts"]');
 if(account){
  add('Accounts',()=>account.click(),'users staff password');
  add('Download allocation template',()=>location.assign('/api/allocation/template'),'Excel import area');
  const imp=document.querySelector('[data-open-unified-import]');
  if(imp)add('Import SCM and Aging data',()=>imp.click(),'workbook upload');
 }
 add('Switch light / dark mode',()=>by('themeBtn').click(),'theme');
 const visible=()=>entries.filter(x=>!x.b.hidden).map(x=>x.b);
 function filter(){
  const term=query.value.trim().toLowerCase();
  entries.forEach(x=>x.b.hidden=!x.words.includes(term));by('jumpEmpty').hidden=!!visible().length;
 }
 function open(){
  if(document.querySelector('dialog[open]'))return;
  query.value='';filter();dialog.showModal();query.focus();
 }
 document.querySelectorAll('[data-jump]').forEach(el=>el.onclick=open);
 by('jumpClose').onclick=()=>dialog.close();
 query.oninput=filter;
 dialog.addEventListener('keydown',e=>{
  const items=visible();if(!items.length)return;
  if(e.key==='Enter'&&e.target===query){e.preventDefault();items[0].click()}
  if(!['ArrowUp','ArrowDown'].includes(e.key))return;
  e.preventDefault();const all=[query,...items],i=all.indexOf(e.target);
  all[(i+(e.key==='ArrowDown'?1:-1)+all.length)%all.length].focus();
 });
 document.addEventListener('keydown',e=>{
  if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){
   e.preventDefault();if(dialog.open)dialog.close();else open();
  }
 });
 if(!allocation)return;
 const nav=by('weekNav'),links=[...nav.querySelectorAll('[data-section]')];
 const scrollTarget=b=>by(b.dataset.section);
 function mark(b){
  links.forEach(item=>{if(item===b)item.setAttribute('aria-current','location');else item.removeAttribute('aria-current')});
 }
 for(const b of links)b.onclick=()=>{
   mark(b);scrollTarget(b).scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});
 };
 let waiting=false;
 window.addEventListener('scroll',()=>{
  if(waiting||!nav.offsetWidth)return;
  waiting=true;requestAnimationFrame(()=>{
   const threshold=nav.getBoundingClientRect().bottom+30;
   const reached=links.filter(b=>!b.hidden&&scrollTarget(b).getBoundingClientRect().top<=threshold);
   mark(reached.at(-1)||links[0]);waiting=false;
  });
 },{passive:true});
})();
