const input=document.getElementById('ideaInput');
const createBtn=document.getElementById('createBtn');
const projectList=document.getElementById('projectList');
const emptyState=document.getElementById('emptyState');
const projectCount=document.getElementById('projectCount');
const projectTotal=document.getElementById('projectTotal');
const toast=document.getElementById('toast');
const planPanel=document.getElementById('planPanel');
const planContent=document.getElementById('planContent');
const STORAGE_KEY='visionx-project-ideas-v1';
const API_BASE_URL=(window.VISIONX_API_BASE_URL||'').trim().replace(/\/$/,'');
let selectedType='Website';
let activeTaskId=null;
let projects=loadProjects();

function loadProjects(){
  try{
    const saved=JSON.parse(localStorage.getItem(STORAGE_KEY)||'[]');
    return Array.isArray(saved)?saved.filter(p=>p&&typeof p.name==='string'&&typeof p.description==='string'&&typeof p.type==='string'):[];
  }catch(error){console.warn('Could not load saved project ideas:',error);return [];}
}
function saveProjects(){
  try{localStorage.setItem(STORAGE_KEY,JSON.stringify(projects));return true;}
  catch(error){console.warn('Could not save saved project ideas:',error);notify('Browser storage is full or unavailable.');return false;}
}
function notify(message){
  toast.textContent=message;toast.classList.add('show');clearTimeout(notify.timer);
  notify.timer=setTimeout(()=>toast.classList.remove('show'),5000);
}
document.querySelectorAll('.type-pill').forEach(btn=>btn.addEventListener('click',()=>{
  document.querySelectorAll('.type-pill').forEach(x=>x.classList.remove('selected'));
  btn.classList.add('selected');selectedType=btn.dataset.type;
}));
document.querySelectorAll('.example-card').forEach(btn=>btn.addEventListener('click',()=>{
  input.value=btn.dataset.prompt;input.focus();
  document.getElementById('create').scrollIntoView({behavior:'smooth',block:'center'});
}));
function escapeHtml(value){
  return String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
function renderProjects(){
  emptyState.style.display=projects.length?'none':'flex';
  projectCount.textContent=projects.length;
  projectTotal.textContent=projects.length+' project'+(projects.length===1?'':'s');
  projectList.innerHTML=projects.map(p=>'<article class="project-card"><span class="badge">'+escapeHtml(p.type)+'</span><h3>'+escapeHtml(p.name)+'</h3><p>'+escapeHtml(p.description)+'</p><div class="project-meta"><span>'+escapeHtml(p.source||'Saved in this browser')+'</span><span>'+escapeHtml(p.date||'')+'</span></div></article>').join('');
}
function renderPlan(plan){
  const milestones=Array.isArray(plan.milestones)?plan.milestones:[];
  planContent.innerHTML=
    '<h3>'+escapeHtml(plan.summary||'Project plan')+'</h3>'+
    (Array.isArray(plan.assumptions)&&plan.assumptions.length?'<h4>Assumptions</h4><ul>'+plan.assumptions.map(x=>'<li>'+escapeHtml(x)+'</li>').join('')+'</ul>':'')+
    '<h4>Milestones</h4>'+milestones.map((m,i)=>'<div class="plan-milestone"><strong>'+String(i+1).padStart(2,'0')+'. '+escapeHtml(m.name)+'</strong>'+
      (Array.isArray(m.deliverables)?'<ul>'+m.deliverables.map(x=>'<li>'+escapeHtml(x)+'</li>').join('')+'</ul>':'')+
      (Array.isArray(m.acceptance_criteria)?'<p><b>Done when:</b> '+m.acceptance_criteria.map(escapeHtml).join('; ')+'</p>':'')+'</div>').join('')+
    (Array.isArray(plan.risks)&&plan.risks.length?'<h4>Risks</h4><ul>'+plan.risks.map(x=>'<li>'+escapeHtml(x)+'</li>').join('')+'</ul>':'')+
    (Array.isArray(plan.questions)&&plan.questions.length?'<h4>Questions to confirm</h4><ul>'+plan.questions.map(x=>'<li>'+escapeHtml(x)+'</li>').join('')+'</ul>':'')+
    '<div class="build-box"><h4>Next step: Generate starter code</h4><p>VisionX will create an initial set of source files from this plan. The files will be downloadable as a ZIP. They will not be run, tested, or deployed automatically yet.</p><button class="primary-btn" id="generateCodeBtn">Generate starter code <span>→</span></button><div id="codeResult" class="code-result" aria-live="polite"></div></div>';
  document.getElementById('generateCodeBtn').addEventListener('click',generateStarterCode);
  planPanel.hidden=false;planPanel.scrollIntoView({behavior:'smooth',block:'start'});
}
async function generateStarterCode(){
  if(!activeTaskId){notify('Create a project plan first.');return;}
  const button=document.getElementById('generateCodeBtn');
  const result=document.getElementById('codeResult');
  button.disabled=true;button.textContent='Generating source files…';
  result.textContent='The AI developer is preparing your starter project. This can take up to a minute.';
  try{
    const response=await fetch(API_BASE_URL+'/api/v1/tasks/'+encodeURIComponent(activeTaskId)+'/generate',{method:'POST'});
    const data=await response.json().catch(()=>({}));
    if(!response.ok)throw new Error(data.detail||'Could not generate starter code.');
    const fileItems=(data.files||[]).map(file=>'<li><code>'+escapeHtml(file.name)+'</code></li>').join('');
    result.innerHTML='<strong>Starter source package created ('+Number(data.file_count||0)+' files)</strong><ul>'+fileItems+'</ul><a class="download-code" href="'+API_BASE_URL+'/api/v1/tasks/'+encodeURIComponent(activeTaskId)+'/download">Download source code (.zip) ↓</a><p class="code-notice">'+escapeHtml(data.notice||'Generated source code is an initial draft and has not been tested.')+'</p>';
    notify('Starter source files are ready to download.');
    button.textContent='Generate again';
    button.disabled=false;
  }catch(error){
    console.error(error);result.textContent=error.message||'Could not generate starter code.';
    button.disabled=false;button.textContent='Try generating again →';
    notify(error.message||'Could not generate starter code.');
  }
}
async function createProject(){
  const idea=input.value.trim();
  if(!idea){input.focus();notify('Describe your idea first, or choose an example.');return;}
  if(idea.length<10){notify('Please describe your idea in at least 10 characters.');return;}
  const name=idea.split(/[.!?\n]/)[0].slice(0,52)||(selectedType+' project');
  createBtn.disabled=true;createBtn.textContent='Saving project…';
  try{
    if(API_BASE_URL){
      const response=await fetch(API_BASE_URL+'/api/v1/projects',{
        method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({name,project_type:selectedType,description:idea})
      });
      const data=await response.json().catch(()=>({}));
      if(!response.ok)throw new Error(data.detail||'The server could not save this project.');
      activeTaskId=data.task_id;
      projects.unshift({id:data.id,name:data.name,type:data.project_type,description:data.description,date:new Date(data.created_at).toLocaleDateString(),source:'Saved on VisionX server'});
      saveProjects();renderProjects();input.value='';
      notify('Project saved on the server. Creating its AI plan…');
      createBtn.textContent='Generating plan…';
      const planResponse=await fetch(API_BASE_URL+'/api/v1/tasks/'+encodeURIComponent(data.task_id)+'/plan',{method:'POST'});
      const planData=await planResponse.json().catch(()=>({}));
      if(!planResponse.ok)throw new Error(planData.detail||'Project saved, but plan generation failed.');
      renderPlan(planData.plan);
      notify('Your project plan is ready. You can now generate starter code.');
    }else{
      projects.unshift({id:Date.now(),name,type:selectedType,description:idea,date:new Date().toLocaleDateString(),source:'Saved in this browser'});
      projects=projects.slice(0,100);const saved=saveProjects();renderProjects();input.value='';
      notify(saved?'Idea saved on this device. Server connection is not configured yet.':'Idea added temporarily, but could not be saved.');
      document.getElementById('projects').scrollIntoView({behavior:'smooth'});
    }
  }catch(error){
    console.error(error);
    notify(error.message||'Could not connect to VisionX server.');
  }finally{
    createBtn.disabled=false;createBtn.innerHTML='Create project plan <span>→</span>';
  }
}
createBtn.addEventListener('click',createProject);
input.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key==='Enter')createProject();});
document.getElementById('newProjectBtn').addEventListener('click',()=>{input.focus();document.getElementById('create').scrollIntoView({behavior:'smooth'});});
document.getElementById('emptyCreate').addEventListener('click',()=>{input.focus();document.getElementById('create').scrollIntoView({behavior:'smooth'});});
document.getElementById('learnBtn').addEventListener('click',()=>document.getElementById('how').scrollIntoView({behavior:'smooth'}));
document.getElementById('mobileMenu').addEventListener('click',()=>document.getElementById('sidebar').classList.toggle('open'));
renderProjects();
