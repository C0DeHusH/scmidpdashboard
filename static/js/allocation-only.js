// Navigation for the allocation-only workspace.
(()=>{
 const by=id=>document.getElementById(id),body=document.body;
 function sidebar(collapsed){
  body.classList.toggle('sidebar-collapsed',collapsed);
  body.classList.toggle('sidebar-expanded',!collapsed);
  by('sidebarToggle').setAttribute('aria-expanded',String(!collapsed));
 }
 sidebar(localStorage.getItem('scm-sidebar-collapsed')==='1');
 const dismiss=()=>body.classList.remove('sidebar-mobile-open');
 by('sidebarToggle').onclick=()=>{
  if(innerWidth<1024)return dismiss();
  const next=!body.classList.contains('sidebar-collapsed');
  localStorage.setItem('scm-sidebar-collapsed',next?'1':'0');
  sidebar(next);
 };
 by('mobileSidebarBtn').onclick=()=>body.classList.add('sidebar-mobile-open');
 by('sidebarBackdrop').onclick=dismiss;
 const allocation=document.querySelector('[data-tab="allocation"]');
 if(allocation)allocation.onclick=()=>{dismiss();scrollTo(0,0)};
 window.addEventListener('resize',()=>{if(innerWidth>=1024)dismiss()});
 const root=document.documentElement;
 function label(){by('themeLabel').textContent=root.dataset.theme==='dark'?'Light Mode':'Dark Mode'}
 by('themeBtn').onclick=()=>{
  root.dataset.theme=root.dataset.theme==='dark'?'light':'dark';
  localStorage.setItem('scm-theme',root.dataset.theme);
  label();
 };
 label();
})();
