const input=document.getElementById('ideaInput');
const createBtn=document.getElementById('createBtn');
const projectList=document.getElementById('projectList');
const emptyState=document.getElementById('emptyState');
const projectCount=document.getElementById('projectCount');
const projectTotal=document.getElementById('projectTotal');
const toast=document.getElementById('toast');
const STORAGE_KEY='visionx-project-ideas-v1';
let selectedType='Website';
let projects=loadProjects();

function loadProjects(){
  try{
    const saved=JSON.parse(localStorage.getItem(STORAGE_KEY)||'[]');
    return Array.isArray(saved)?saved.filter(p=>p&&typeof p.name==='string'&&typeof p.description==='string'&&typeof p.type==='string'):[];
  }catch(error){
    console.warn('Could not load saved project ideas:',error);
    return [];
  }
}
function saveProjects(){
  try{
    localStorage.setItem(STORAGE_KEY,JSON.stringify(projects));
    return true;
  }catch(error){
    console.warn('Could not save project ideas:',error);
    notify('Browser storage is full or unavailable. Your idea may not be saved.');
    return false;
  }
}
function notify(message){
  toast.textContent=message;
  toast.classList.add('show');
  clearTimeout(notify.timer);
  notify.timer=setTimeout(()=>toast.classList.remove('show'),3200);
}
document.querySelectorAll('.type-pill').forEach(btn=>btn.addEventListener('click',()=>{
  document.querySelectorAll('.type-pill').forEach(x=>x.classList.remove('selected'));
  btn.classList.add('selected');
  selectedType=btn.dataset.type;
}));
document.querySelectorAll('.example-card').forEach(btn=>btn.addEventListener('click',()=>{
  input.value=btn.dataset.prompt;
  input.focus();
  document.getElementById('create').scrollIntoView({behavior:'smooth',block:'center'});
}));
function escapeHtml(value){
  return String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
function renderProjects(){
  emptyState.style.display=projects.length?'none':'flex';
  projectCount.textContent=projects.length;
  projectTotal.textContent=projects.length+' project'+(projects.length===1?'':'s');
  projectList.innerHTML=projects.map(p=>'<article class="project-card"><span class="badge">'+escapeHtml(p.type)+'</span><h3>'+escapeHtml(p.name)+'</h3><p>'+escapeHtml(p.description)+'</p><div class="project-meta"><span>Saved in this browser</span><span>'+escapeHtml(p.date||'')+'</span></div></article>').join('');
}
function createProject(){
  const idea=input.value.trim();
  if(!idea){input.focus();notify('Describe your idea first, or choose an example.');return;}
  const name=idea.split(/[.!?\n]/)[0].slice(0,52)||(selectedType+' project');
  projects.unshift({id:Date.now(),name,type:selectedType,description:idea,date:new Date().toLocaleDateString()});
  projects=projects.slice(0,100);
  const saved=saveProjects();
  renderProjects();
  input.value='';
  notify(saved?'Idea saved on this device. AI building is not connected yet.':'Idea added temporarily, but could not be saved.');
  document.getElementById('projects').scrollIntoView({behavior:'smooth'});
}
createBtn.addEventListener('click',createProject);
input.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key==='Enter')createProject();});
document.getElementById('newProjectBtn').addEventListener('click',()=>{
  input.focus();
  document.getElementById('create').scrollIntoView({behavior:'smooth'});
});
document.getElementById('emptyCreate').addEventListener('click',()=>{
  input.focus();
  document.getElementById('create').scrollIntoView({behavior:'smooth'});
});
document.getElementById('learnBtn').addEventListener('click',()=>document.getElementById('how').scrollIntoView({behavior:'smooth'}));
document.getElementById('mobileMenu').addEventListener('click',()=>document.getElementById('sidebar').classList.toggle('open'));
renderProjects();
