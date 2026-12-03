const input=document.getElementById('ideaInput');
const createBtn=document.getElementById('createBtn');
const projectList=document.getElementById('projectList');
const emptyState=document.getElementById('emptyState');
const projectCount=document.getElementById('projectCount');
const projectTotal=document.getElementById('projectTotal');
const toast=document.getElementById('toast');
let selectedType='Website';
let projects=[];
function notify(message){toast.textContent=message;toast.classList.add('show');setTimeout(()=>toast.classList.remove('show'),3200)}
document.querySelectorAll('.type-pill').forEach(btn=>btn.addEventListener('click',()=>{document.querySelectorAll('.type-pill').forEach(x=>x.classList.remove('selected'));btn.classList.add('selected');selectedType=btn.dataset.type}));
document.querySelectorAll('.example-card').forEach(btn=>btn.addEventListener('click',()=>{input.value=btn.dataset.prompt;input.focus();document.getElementById('create').scrollIntoView({behavior:'smooth',block:'center'})}));
function renderProjects(){emptyState.style.display=projects.length?'none':'flex';projectCount.textContent=projects.length;projectTotal.textContent=projects.length+' project'+(projects.length===1?'':'s');projectList.innerHTML=projects.map(p=>'<article class="project-card"><span class="badge">'+escapeHtml(p.type)+'</span><h3>'+escapeHtml(p.name)+'</h3><p>'+escapeHtml(p.description)+'</p><div class="project-meta"><span>Idea saved locally</span><span>'+p.date+'</span></div></article>').join('')}
function escapeHtml(s){return s.replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function createProject(){const idea=input.value.trim();if(!idea){input.focus();notify('Describe your idea first, or choose an example.');return}const name=idea.split(/[.!?\n]/)[0].slice(0,52)||(selectedType+' project');projects.unshift({name,type:selectedType,description:idea,date:new Date().toLocaleDateString()});renderProjects();input.value='';notify('Project idea saved in this browser. AI building is not connected yet.');document.getElementById('projects').scrollIntoView({behavior:'smooth'})}
createBtn.addEventListener('click',createProject);
input.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key==='Enter')createProject()});
document.getElementById('newProjectBtn').addEventListener('click',()=>{input.focus();document.getElementById('create').scrollIntoView({behavior:'smooth'})});
document.getElementById('emptyCreate').addEventListener('click',()=>{input.focus();document.getElementById('create').scrollIntoView({behavior:'smooth'})});
document.getElementById('learnBtn').addEventListener('click',()=>document.getElementById('how').scrollIntoView({behavior:'smooth'}));
document.getElementById('mobileMenu').addEventListener('click',()=>document.getElementById('sidebar').classList.toggle('open'));
renderProjects();