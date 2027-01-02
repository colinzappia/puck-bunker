const SUPABASE_URL = "https://bwexpvzstgkllkjaitzy.supabase.co";
const SUPABASE_KEY = "sb_publishable_AqjW7wYPhZ6OTpM1W-jVew_1L18nkZE";
const sb = window.supabase.createClient(SUPABASE_URL, SUPABASE_KEY);
const hashedFiles=new WeakMap();
async function sourceKey(file) {
  const blocks = [];
  const size = 4*1024*1024;
  for (let offset=0; offset<file.size; offset+=size) {
    const buffer = await file.slice(offset,offset+size).arrayBuffer();
    blocks.push(...new Uint8Array(await crypto.subtle.digest('SHA-256',buffer)));
  }
  const hash = await crypto.subtle.digest('SHA-256',new Uint8Array(blocks));
  const key=Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,'0')).join('');
  hashedFiles.set(file,key);
  return key;
}

const $=id=>document.getElementById(id), video=$('video');
const tell=text=>$('status').textContent=text;
const clock=t=>Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0');
let preparing, fileError, checkingArchive=false;
let access, online=false, job, timer, file, digest, archive, clips=[], selected, active, version=0;
// The signed job reference is checked against the caller again by the API.
// Store no video, file name, draft, token or consent to spend.
let sessionOwner;
function pendingKey(hash){
  return sessionOwner&&hash?'studio.pending.v1.'+JSON.stringify(
    [sessionOwner,hash,colour(),$('number').value]):null;
}
function pendingJob(hash){
  const key=pendingKey(hash);
  if(!key)return null;
  try{
    const entry=JSON.parse(sessionStorage.getItem(key));
    const remaining=entry?.until-Date.now();
    if(remaining>0&&remaining<=600000&&typeof entry.job==='string'&&entry.job.length<=256)
      return entry.job;
    sessionStorage.removeItem(key);
  }catch{}
  return null;
}
function rememberJob(hash,job){
  const key=pendingKey(hash);
  if(!key||!job)return;
  try{sessionStorage.setItem(key,JSON.stringify({job,until:Date.now()+600000}));}catch{}
}
function forgetJob(hash,job){
  if(job&&pendingJob(hash)===job){
    try{sessionStorage.removeItem(pendingKey(hash));}catch{}
  }
}
async function request(path,options={}) {
  const {data}=await sb.auth.getSession();
  if (!data.session) throw Error('Sign in through Admin to continue.');
  sessionOwner=data.session.user?.id;
  // Never take a bearer-token destination from a query string or job response.
  if(path.startsWith('/engine/jobs') && access?.dedicatedWorker===true)
    path='https://engine.puckbunker.com'+path.slice('/engine'.length);
  const response=await fetch(path,{...options,redirect:'error',cache:'no-store',
    headers:{...options.headers,Authorization:'Bearer '+data.session.access_token}});
  if(!response.ok && response.status===502 && path==='/api/studio-analyze'){
    const info=await response.json().catch(()=>null);
    if(info?.code==='draft_failed' && typeof info.error==='string' && info.error.length<=300)
      throw Object.assign(Error(info.error),{status:response.status});
  }
  if(!response.ok) throw Object.assign(Error(response.status===413?'This video exceeds the upload limit.':
    response.status===507?'The private video processor is low on storage. Once space is available, select the same files and options to resume.':
    [401,403].includes(response.status)?'Admin access required. Sign in through Admin.':
    'Request failed ('+response.status+'). Try again.'),{status:response.status});
  return response;
}
function button(label,run){
  const b=document.createElement('button');
  b.textContent=label;b.type='button';b.onclick=run;return b;
}
const colour=()=>$('colour').value.trim().toLowerCase();
// White, black and maroon have their own checked readers. Any other colour is reviewed by hand (nothing is uploaded).
const kind=()=>{const c=colour();return c==='white'||c==='black'||c==='maroon'?c:'other';};
function addColour(name){
  const list=$('colourList');
  if(!Array.from(list.options).some(o=>o.value.toLowerCase()===name.toLowerCase()))list.append(new Option(name,name));
}
const savedMatch=()=>colour()===(archive?.colour||'white') && archive?.number===$('number').value;
function installDraftChoice(){
  if(!access.serverless)return;
  const panel=document.createElement('section');
  panel.id='draftChoice';
  panel.style.cssText='margin:0 0 16px;padding:14px;border:1px solid var(--gold);border-radius:6px;background:#24221c';
  const heading=document.createElement('strong');
  heading.style.cssText='display:block;color:var(--gold);margin-bottom:8px';
  heading.textContent='AI scouting draft';
  const detail=document.createElement('small');
  detail.style.cssText='display:block;line-height:1.5;margin-top:8px;color:#eee';
  panel.append(heading);
  if(access.drafts===true){
    const label=document.createElement('label');
    const toggle=document.createElement('input');
    toggle.type='checkbox';
    toggle.id='includeDraft';
    toggle.autocomplete='off';
    label.append(toggle,' Write observations for me');
    panel.append(label);
    detail.textContent='Studio picks plays with repeated jersey reads and links each draft to video. No play description needed. Claude charges apply after confirmation.';
    toggle.onchange=()=>{
      heading.textContent=toggle.checked?'Tracking + AI scouting draft':'AI scouting draft';
    };
  }else{
    detail.textContent='Writing is unavailable. You can still track the player and review the video.';
  }
  panel.append(detail);
  $('explain').after(panel);
}

async function init(){
  try{
    access=await (await request('/api/studio-analyze',{method:'POST',headers:{'Content-Type':'application/json'},body:'{"mode":"engine_access"}'})).json();
    if(access.admin!==true) throw Error('Admin access required.');

    $('tools').hidden=false;

  }catch(e){
    $('notice').textContent=e.message+' You can also sign in to use Editing Tools.';
    $('tools').hidden=false;
    return;
  }
  try{
    const history=access.serverless ? {enabled:true,jobs:[]} : await (await request('/engine/jobs')).json();
    online=history.enabled===true;
    $('file').multiple=!!access.serverless;
    $('whiteRate').textContent=String(whiteRate());
    const maroon=access.serverless ? access.maroon===true : history.maroon===true;
    if (maroon || history.jobs.some(row=>row.colour==='maroon')) {
      addColour('Maroon');
      $('colourHint').textContent=maroon?'Maroon pilot · 30 fps only · #0, #6, #8, #9 or any two digits.':'Maroon is available for past jobs only.';
    }
    access.maroon=maroon;
    access.blackGold=access.serverless ? access.blackGold===true : history.blackGold===true;
    if(access.blackGold || history.jobs.some(row=>row.colour==='black')){
      addColour('Black');
      $('colourHint').textContent+=(access.blackGold?' Black and gold · two digits, 16:9, 30 fps.':' Black is available for past jobs only.');
    }
    if(online && history.blockBytes===16777216 && Number.isSafeInteger(history.maxBytes)){
      access.blockBytes=history.blockBytes;
      $('file').multiple=true;
      $('uploadTerms').textContent='Each original MP4 uploads privately to the video processor. Processing may incur compute charges. Keep this tab open.';
      access.maxBytes=history.maxBytes;
      $('meta').textContent='MP4 · Resumable up to '+(history.maxBytes/2**30).toFixed(1)+' GiB';
    }
    for(const row of history.jobs){
      if(!/^[a-f0-9]{32}$/.test(row.id))continue;
      $('history').hidden=false;
      $('jobs').append(button((row.colour==='black'?'Black':row.colour==='maroon'?'Maroon':'White')+' #'+row.number+' · '+row.state+' · '+row.id.slice(0,6)+jobUsage(row),()=>{
        if(active)return;
        job=row.id;$('colour').value=row.colour==='black'?'Black':row.colour==='maroon'?'Maroon':'White';$('number').value=row.number;poll();
      }));
    }
  }catch{online=false;}
  $('option').hidden=!online;
  if(access.serverless)$('meta').textContent='Select or drop one or more MP4 clips · 30 seconds each';
  if(!online){

    for(const team of ['Black','Maroon','Red','Blue','Green','Yellow','Other']){
      addColour(team);
    }
    $('meta').textContent='Video stays on your device';
    $('options').hidden=true;
  }
  $('library').hidden=!access.archive&&!access.oshawa;
  $('ottawa').hidden=!access.archive;
  $('oshawa').hidden=!access.oshawa;
  $('notice').textContent=access.serverless?'Choose multiple MP4s up to 30 seconds each, or one longer video to trim. Studio compresses larger clips on this device. New analyses use prepaid Runpod credit. Saved reviews are free.':
    access.blockBytes?'Select several original MP4s up to 30 seconds each or one full game. Studio sends the original files without recompression.':
    'Choose a video and identify the player by jersey number and colour.';
  $('scouting').classList.toggle('paused',!online);
  installDraftChoice();
  $('workspace').hidden=false;
  ready();
}
function whiteRate(){
  return access?.whiteSampleRate===10?10:5;
}
function sampleWhite(){
  return colour()==='white'&&$('sampleWhite').checked;
}
function ready(){
  progressControls();
  if($('draftChoice'))$('draftChoice').hidden=!online||savedMatch()||kind()==='other';
  if($('includeDraft'))$('includeDraft').disabled=!!active;
  $('aboutLabel').hidden=batch.length>0;
  $('sampleOption').hidden=!access?.serverless||colour()!=='white'||!(batch.some(i=>i.original.size>3000000)||needsCopy());
  if(batch.length&&kind()==='other'){
    $('start').textContent='Review clip manually →';$('start').disabled=true;
    $('explain').textContent='Several clips need a colour with a tracking reader. For other colours, choose one clip at a time.';
    return tell('Choose one clip at a time for '+(colour()||'this colour')+', or change the colour.');
  }
  if(batch.length){
    $('options').hidden=$('option').hidden=false;
    $('availability').textContent='AI tracking available';
    $('explain').textContent='Review each clip separately. A missed match does not stop the queue.';
    $('prepare').hidden=true;
    $('start').textContent='Analyze '+batch.length+' clips →';
    $('start').disabled=!!active||batch.some(item=>item.status!=='Waiting');
    if(!active)tell('Same player for every MP4 · Up to 30 seconds each. '+
      (access.blockBytes?'Original files are preserved.':'Larger clips are compressed locally.'));
    return;
  }
  if(kind()==='other'&&!savedMatch()){
    $('options').hidden=$('option').hidden=true;$('prepare').hidden=true;
    $('availability').textContent='Manual review · no tracking for this colour';
    $('availability').classList.remove('available');
    $('explain').textContent='Tracking is only built for white, black with gold and maroon jerseys. For '+(colour()||'other colours')+', Studio opens the clip so you can tap him on the frames that matter and have Claude write them up. Nothing is uploaded and no GPU credit is used.';
    $('colourHint').textContent='Any colour name works. Tracking for it is not available yet.';
    $('start').textContent='Review clip manually →';
    $('start').disabled=!!active||!file||!colour();
    if(active)return;
    if(!file)return tell('Choose a video to begin.');
    if(!colour())return tell('Type the jersey colour.');
    return tell('Ready for manual review. The clip stays on this device.');
  }
  const match=savedMatch();
  const state=$('availability');
  state.textContent=match?'Saved review available':online?'AI tracking available':'AI tracking paused';
  state.classList.toggle('available',match||online);
  $('explain').textContent=match?'Open the tracked sequences and review the observations. No upload needed.':
    online?'Track this player, review highlighted sequences and approve notes for your report.':
    'New clips can’t be analyzed until the video processor is enabled. You can still open saved reviews or use Editing Tools.';
  $('options').hidden=!online||match;
  $('option').hidden=!online||match;
  $('colourHint').textContent=!online?'Use the colour worn in this game.':colour()==='black'?'Black with gold numbers · Two digits, 16:9, 30 fps.':colour()==='maroon'?'Maroon · #0, #6, #8, #9 or any two digits at 30 fps.':'Use the number shown on the jersey.';

  $('start').textContent=match?'Review '+$('colour').value+' #'+archive.number+' →':'Analyze Player →';
  $('start').disabled=!!active;
  $('prepare').hidden=!needsCopy();
  if(!$('prepare').hidden){
    $('start').textContent=preparing?'Preparing clip…':$('number').validity.valid?'Prepare and continue →':'Prepare clip →';
    showRange();
  }
  if(active)return;
  if(!file)return tell(online?'Choose a video to begin.':'');
  if(fileError)return tell(fileError);
  if(needsCopy())return tell('Prepare a silent copy on this device. Review it before sending it for analysis.');
  if(!digest)return;
  if(!$('resumeReview').hidden)return tell('Saved progress is available in this tab. Resume it without submitting a new analysis.');
  if(!online)return tell(match?'Saved review found. Your video stays on this device.':'No saved review for this player. Use Editing Tools to track and clip the video.');
  if(access.serverless&&!match&&pendingJob(digest)){
    $('start').textContent='Check existing job →';
    return tell('A recent job matches this clip and jersey. Check it without uploading again.');
  }
  if(online&&!$('number').validity.valid)return tell('Enter the jersey number to continue.');
  if(!match && colour()==='black' && (!access.blackGold || !/^[0-9]{2}$/.test($('number').value))){
    return tell('Black and gold tracking requires a supported worker and two jersey digits.');
  }
  if(colour()==='maroon' && (!access.maroon || !/^([0689]|[0-9]{2})$/.test($('number').value))){
    return tell('Maroon tracking supports #0, #6, #8, #9 and any two-digit number.');
  }
  if(access.serverless && !match && (file.size>3000000||video.duration>30)){
    return tell('Select an MP4 up to 30 seconds and 3 MB for new analysis.');
  }
  tell(match?'Saved analysis found. No upload needed.':online?'Ready for private upload.':'No saved analysis for this file and player. New processing is offline.');
}
async function choose(next,requestedReview=false){
  if(active||!next)return;
  $('autoStatus').textContent='';
  batch=[];viewing=null;$('queueList').replaceChildren();
  $('file').value='';
  tell('');
  const generation=++version;
  file=digest=archive=fileError=null;
  checkingArchive=false;
  video.pause();URL.revokeObjectURL(video.src);video.removeAttribute('src');video.load();
  $('drop').classList.remove('ready');video.hidden=true;
  $('filename').textContent=next.name;$('meta').textContent='Choose another video';ready();
  if(!next.size||!(/^video\//.test(next.type)||/\.(mp4|webm|mov|m4v|mkv)$/i.test(next.name)))return tell('Choose a video file.');
  file=next;
  ready();
  if(!/\.mp4$/i.test(next.name)||(!access.serverless && next.size>(access.maxBytes||2**31))){
    fileError='Choose an MP4 within the upload limit or use Editing Tools.';return tell(fileError);
  }
  const saved=[access.archive,access.oshawa].find(a=>a?.bytes===next.size);
  checkingArchive=!!saved;

  video.onloadedmetadata=()=>{
    if(generation!==version)return;
    if(needsCopy())$('length').value=Math.max(1,Math.min(30,Math.ceil(video.duration)));
    ready();
    $('meta').textContent=clock(video.duration)+' · '+(next.size/1048576).toFixed(1)+' MB · Change video';
  };
  video.onerror=()=>{if(generation===version){version++;file=digest=null;ready();tell('This browser cannot play the video. Choose another MP4.');}};
  video.src=URL.createObjectURL(next);video.hidden=false;$('drop').classList.add('ready');
  if(access.serverless && !saved && next.size>3000000)
    return tell('This video exceeds 3 MB. Reading clip length…');
  if(!online && !saved)return tell('No saved review matches this file.');
  tell('Checking for a saved analysis on this device…');
  try{
    const key=await sourceKey(next);
    if(generation!==version)return;
    if(saved){
      const data=Uint8Array.from(atob(saved.sealed),c=>c.charCodeAt(0));
      const raw=Uint8Array.from(key.match(/../g),h=>parseInt(h,16));
      const aes=await crypto.subtle.importKey('raw',raw,'AES-GCM',false,['decrypt']);
      const bytes=await crypto.subtle.decrypt({name:'AES-GCM',iv:data.slice(0,12)},aes,data.slice(12)).catch(()=>null);
      if(generation!==version)return;
      if(bytes){
        archive=JSON.parse(new TextDecoder().decode(bytes));
        const team=archive.colour==='black'?'Black':'White';
        if(team==='Black')addColour('Black');
        if(!online||!$('number').value||requestedReview){
          $('number').value=archive.number;
          $('colour').value=team;
        }
      }
    }
    checkingArchive=false;
    if(requestedReview && !archive){
      fileError='This file does not match the saved game. Choose the original MP4.';return tell(fileError);
    }
    digest=key;ready();
    if(requestedReview && savedMatch())$('start').focus();
  }catch{if(generation===version){fileError='Could not read this file. Select it again.';tell(fileError);}}
}
let batch=[], viewing, stopBatch=false, running=false;
function chooseFiles(files){
  if(active||!files.length)return;
  const list=Array.from(files);
  $('autoStatus').textContent='';
  batch=[];viewing=null;
  $('queueList').replaceChildren();
  if(list.length===1)return choose(list[0]);
  if(!online||(!access.serverless&&!access.blockBytes))return explain('Choose one video for saved reviews or full games.');
  ++version;
  file=digest=archive=fileError=null;
  video.pause();URL.revokeObjectURL(video.src);video.removeAttribute('src');video.load();video.hidden=true;
  $('file').value='';
  // Report prompts retain only the first 100 characters of each clip name.
  const distinguish=new Set(list.map(f=>f.name.trim().slice(0,100).toLowerCase())).size<list.length;
  batch=list.map((original,index)=>({original,status:'Waiting',
    sourceName:distinguish?'Clip '+(index+1)+' · '+original.name:original.name}));
  $('filename').textContent=batch.length+' clips selected';
  $('meta').textContent='Choose a different set';
  drawBatch();ready();
}
function jobUsage(row){
  if(!Number.isFinite(row?.seconds)||!row.attempt)return '';
  const partial=row.state==='running'||row.started!=null||!Number.isFinite(row.cost);
  const usd=partial?row.recorded_cost:row.cost;
  const estimate=Number.isFinite(usd)?
    (partial?'partial estimate ':'estimate ')+(usd>0&&usd<.0001?'under US$0.0001':'US$'+usd.toFixed(4)):
    'cost unavailable';
  return ' · '+row.seconds.toFixed(1)+'s recorded · '+estimate+
    (row.attempt>1?' across '+row.attempt+' attempts':'');
}
function drawBatch(){
  $('queueList').replaceChildren(...batch.map(item=>{
    const row=document.createElement('p');
    row.textContent=item.sourceName+' · '+item.status+(item.usage||'')+' ';
    if(item.similarTo)row.append('Possible repeat of '+item.similarTo.sourceName+'. ');
    if(!running){
      const box=document.createElement('input');
      box.maxLength=300;box.placeholder='What happens in this clip? (optional)';box.value=item.about||'';
      box.setAttribute('aria-label','What happens in '+item.sourceName);
      box.oninput=()=>{item.about=box.value;};
      row.append(box,' ');
    }
    if(!running&&item.retryable)
      row.append(button('Retry this clip',()=>retryPrivateClip(item)));
    if(!running&&item.ticket)
      row.append(button('Check existing job',()=>recoverSubmission(item)));
    if(!running&&item.analysis&&item!==viewing)
      row.append(button('Open review',()=>openItem(item)));
    return row;
  }));
}
function openItem(item){
  if(drafting||active)return;
  if(viewing){
    viewing.notes=clips;
    viewing.index=clips.indexOf(selected);
  }
  revision++;viewing=item;
  $('batchStatus').textContent='';
  file=item.copy;digest=item.key;gpuReel=item.reel;
  video.pause();URL.revokeObjectURL(video.src);
  video.onloadedmetadata=video.onerror=null;
  video.src=URL.createObjectURL(file);video.hidden=false;
  job=item.privateJob||null;
  review(item.analysis,!!gpuReel||!!item.privateReel);
  $('title').textContent+=' · '+item.sourceName;
  if(item.index>0)select(item.index,false);
  drawBatch();
}
// WebCodecs can produce different bytes on a second encode. Retain only
// short prepared copies in this page so a retry can match its signed job.
const preparedCopies=new Map();
const preparationKeys=new WeakMap();
const trimOrigins=new WeakMap();
async function prepareOnce(original,start,duration,progress,signal,white,rate,knownKey){
  const owner=sessionOwner;
  const hash=owner&&(knownKey||(original.size<=128*1024*1024&&await sourceKey(original)));
  if(signal.aborted)throw Error('Preparation cancelled. Nothing uploaded.');
  const key=hash&&JSON.stringify([owner,hash,start,duration,white,white?rate:30]);
  const cached=key&&preparedCopies.get(key);
  if(cached&&cached.until>Date.now()){
    progress(100);
    return cached.copy;
  }
  const {prepareClip}=await import('./studio-clip.js');
  const copy=await prepareClip(original,start,duration,progress,signal,white,rate);
  if(key&&!signal.aborted&&owner===sessionOwner){
    const entry={copy,until:Date.now()+600000};
    preparationKeys.set(copy,key);
    preparedCopies.set(key,entry);
    while(preparedCopies.size>6)preparedCopies.delete(preparedCopies.keys().next().value);
    setTimeout(()=>{
      if(preparedCopies.get(key)?.until<=Date.now())preparedCopies.delete(key);
    },600000);
  }
  return copy;
}
// Compare a small time series locally. Similar clips need a decision, never a silent skip.
async function visualSamples(probe){
  if(!probe.videoWidth||probe.duration<2)return null;
  const canvas=document.createElement('canvas');
  canvas.width=48;canvas.height=27;
  const samples=[],deadline=performance.now()+12000;
  try{
    const ctx=canvas.getContext('2d',{willReadFrequently:true});
    probe.muted=true;
    ctx.imageSmoothingQuality='high';
    for(const part of [.1,.25,.4,.55,.7,.85]){
      const time=probe.duration*part;
      await new Promise((resolve,reject)=>{
        const timer=setTimeout(reject,Math.max(1,deadline-performance.now()));
        probe.onseeked=()=>{clearTimeout(timer);resolve();};
        probe.onerror=()=>{clearTimeout(timer);reject();};
        probe.currentTime=time;
      });
      if(probe.readyState<2||Math.abs(probe.currentTime-time)>.05)return null;
      ctx.drawImage(probe,0,0,48,27);
      const rgba=ctx.getImageData(0,0,48,27).data;
      samples.push(Uint8Array.from({length:48*27},(_,j)=>
        (rgba[j*4]+2*rgba[j*4+1]+rgba[j*4+2])/4));
    }
    return {duration:probe.duration,samples};
  }catch{return null;}
  finally{probe.onseeked=probe.onerror=null;}
}
function similarFootage(a,b){
  if(!a||!b||Math.abs(a.duration-b.duration)>.13)return false;
  let changes=0;
  for(let i=0;i<a.samples.length;i++){
    const x=a.samples[i],y=b.samples[i];
    let error=0,movement=0,otherMovement=0;
    for(let j=0;j<x.length;j++){
      error+=Math.abs(x[j]-y[j]);
      if(i){
        movement+=Math.abs(x[j]-a.samples[i-1][j]);
        otherMovement+=Math.abs(y[j]-b.samples[i-1][j]);
      }
    }
    if(error>5*x.length)return false;
    if(Math.min(movement,otherMovement)>10*x.length)changes++;
  }
  return changes>=3;
}
async function prepareItem(original,originalKey,item){
  if(!/\.mp4$/i.test(original.name))throw Error('Choose an MP4');
  const probe=document.createElement('video');
  const url=URL.createObjectURL(original);
  try{
    await new Promise((resolve,reject)=>{
      const fail=()=>reject(Error('Cannot read MP4'));
      const timeout=setTimeout(fail,15000);
      probe.onloadedmetadata=()=>{clearTimeout(timeout);resolve();};
      probe.onerror=()=>{clearTimeout(timeout);fail();};
      probe.src=url;
    });
    if(!(probe.duration>0&&probe.duration<=30))throw Error('Trim to 30 seconds or less first');
    if(access.blockBytes&&original.size>access.maxBytes)throw Error('Original exceeds private upload limit.');
    if(item&&batch.length>1)item.visual=await visualSamples(probe);
    if(access.blockBytes)return original;
    if(original.size<=3000000)return original;
    return await prepareOnce(original,0,probe.duration,()=>{},new AbortController().signal,sampleWhite(),whiteRate(),originalKey);
  }finally{URL.revokeObjectURL(url);}
}
function noMatch(){
  return 'No confirmed matches for '+$('colour').value+' #'+$('number').value+
    '. The tracker could not verify identity. No report generated. Try a shorter section with a clear back view or use Editing Tools.';
}
function finishSubmission(item,row){
  if(!running)forgetJob(item.key,item.ticket);
  item.ticket=null;
  item.retryable=!!item.privateJob&&['failed','cancelled'].includes(row.status);
  if(row.status!=='COMPLETED'){item.status='Processing ended · '+row.status;return;}
  const r=row.analysis;
  if(r?.source_key!==item.key||r.size!==item.copy.size||r.number!==$('number').value||
     (r.colour??'white')!==colour()||!Array.isArray(r.points)||!Number.isFinite(r.fps)||r.fps<=0||
     !r.points.every((p,j)=>Number.isInteger(p.frame)&&p.frame>=0&&p.frame<r.frames&&
       (!j||p.frame>r.points[j-1].frame)&&[p.x,p.y].every(x=>Number.isFinite(x)&&x>=0&&x<=1)))
    throw Error('Invalid tracking result');
  if(!r.points.length){item.status=noMatch();return;}
  if(row.reel)item.reel=decodeReel(row.reel);
  item.notes=buildClips(r);
  if(!item.notes)throw Error('Invalid tracking result');
  item.analysis=r;item.status='Ready';
}
async function checkBatchJob(item,current,notify){
  if(!item.privateJob)return pollSubmission(item.ticket,current,notify);
  const path='/engine/jobs/'+item.privateJob;
  const row=await (await request(path)).json();
  item.usage=jobUsage(row);
  if(row.state==='running'||row.state==='queued'){
    notify(row.state+' · '+row.progress+'%');
    return {status:'IN_PROGRESS'};
  }
  if(row.state!=='done')return {status:row.state};
  const analysis=await (await request(path+'/studio.json')).json();
  item.privateReel=row.reel_available===true;
  return {status:'COMPLETED',analysis};
}
function schedulePrivateCheck(item){
  clearTimeout(item.checkTimer);
  item.checkTimer=setTimeout(()=>{
    if(!batch.includes(item)||!item.ticket)return;
    if(active||drafting)return schedulePrivateCheck(item);
    recoverSubmission(item);
  },5000);
}
async function retryPrivateClip(item){
  if(active||drafting||!batch.includes(item)||!item.retryable||!item.privateJob)return;
  if(item.target.number!==$('number').value||item.target.colour!==colour()){
    item.status='Restore '+item.target.colour+' #'+item.target.number+' to retry this job.';
    drawBatch();return;
  }
  if(!confirm('Retry '+item.sourceName+' on the private worker? Processing charges may apply. Other clips will stay unchanged.'))return;
  item.retryable=false;
  item.ticket=item.privateJob;
  item.status='Requesting retry';busy(true);drawBatch();
  try{
    await request('/engine/jobs/'+item.privateJob+'/retry',{method:'POST'});
  }catch{
    // The server may have accepted the retry. Only read status from here.
    item.status='Retry status unknown. Checking existing job.';
  }finally{busy(false);}
  await recoverSubmission(item);
}
async function recoverSubmission(item){
  if(active||drafting||!batch.includes(item)||!item.ticket)return;
  if(item.target.number!==$('number').value||item.target.colour!==colour()){
    item.status='Restore '+item.target.colour+' #'+item.target.number+' to check this job.';
    drawBatch();return;
  }
  busy(true);
  try{
    const row=await checkBatchJob(item,()=>batch.includes(item),message=>{
      item.status=message;drawBatch();
    });
    if(!row)return;
    if(['IN_QUEUE','IN_PROGRESS'].includes(row.status)){
      item.status=item.privateJob?'Processing · checking automatically':'Still processing. Check again shortly.';
      if(item.privateJob)schedulePrivateCheck(item);
    }
    else finishSubmission(item,row);
  }catch(e){item.status=e.message;}
  finally{
    busy(false);
    drawBatch();
    if(!viewing&&item.analysis)openItem(item);
    else if(viewing&&item.analysis)drawOverview();
  }
}
async function runBatch(){
  const seen=new Set(), originals=new Set(), submitted=[];
  running=true;stopBatch=false;busy(true);
  $('cancel').hidden=false;$('cancel').textContent='Stop after current clip';
  $('progress').max=batch.length;$('progress').value=0;
  try{
    for(const [i,item] of batch.entries()){
      if(stopBatch){item.status='Skipped';continue;}
      tell('Clip '+(i+1)+' of '+batch.length+' · Keep this tab open.');
      item.status='Preparing';drawBatch();
      let sent=false;
      try{
        const originalKey=await sourceKey(item.original);
        if(originals.has(originalKey)){item.status='Duplicate skipped';continue;}
        originals.add(originalKey);
        item.copy=await prepareItem(item.original,originalKey,item);
        item.key=item.copy===item.original?originalKey:await sourceKey(item.copy);
        if(seen.has(item.key)){item.status='Duplicate skipped';continue;}
        seen.add(item.key);
        let job=access.serverless?pendingJob(item.key):null;
        const prior=submitted.find(other=>similarFootage(other.visual,item.visual));
        if(prior){
          item.similarTo=prior.similarTo||prior;
          if(!job&&!confirm('Six sampled frames in '+item.sourceName+' closely match '+prior.sourceName+
              '. This may be the same play. Process this copy too? Additional charges may apply.')){
            item.status='Similar clip skipped';
            continue;
          }
        }
        if(access.blockBytes){
          item.status='Uploading original';drawBatch();sent=true;
          const data=await transferBlocks(undefined,item.original,item.key);
          if(!/^[a-f0-9]{32}$/.test(data.id))throw Error('Invalid private job reference.');
          job=item.privateJob=data.id;
        }else if(!job){
          const encoded=await encodeClip(item.copy);
          item.status='Processing';drawBatch();sent=true;
          job=await startOnce(item.copy,item.key,encoded);
        }else{
          item.status='Checking existing job';drawBatch();sent=true;
        }
        item.submission=job;
        submitted.push(item);
        item.ticket=job;
        item.target={number:$('number').value,colour:colour()};
        let row;
        do{
          row=await checkBatchJob(item,()=>running,message=>{
            item.status=message;drawBatch();
          });
          if(!item.privateJob){item.status='Processing';drawBatch();}
          if(!['IN_QUEUE','IN_PROGRESS'].includes(row.status))break;
          await new Promise(resolve=>setTimeout(resolve,5000));
        }while(true);
        sent=false;
        finishSubmission(item,row);
      }catch(e){
        item.status=e.message;
        if(e.status===507){stopBatch=true;continue;}
        if(sent){stopBatch=true;item.status+=item.ticket?' Status unavailable. Check this job again.':access.blockBytes?' Check recent analyses before retrying.':'';}
      }finally{$('progress').value=i+1;drawBatch();}
    }
  }finally{
    for(const item of batch){
      delete item.visual;
      if(!item.ticket)forgetJob(item.key,item.submission);
    }
    running=false;$('cancel').hidden=true;$('cancel').textContent='Cancel';
    $('progress').max=100;busy(false);
    const first=batch.find(x=>x.analysis);
    if(first){openItem(first);if(!stopBatch)await writeFirstPass();}
    else{drawBatch();tell(batch.some(i=>i.ticket)?'Check the existing job above before starting another analysis.':'No reviews available. Check the results above and select new clips.');$('start').disabled=true;}
  }
}
function encodeClip(input){
  return new Promise((resolve,reject)=>{
    const reader=new FileReader();
    reader.onload=()=>resolve(reader.result.split(',')[1]);
    reader.onerror=()=>reject(Error('Cannot read clip.'));
    reader.readAsDataURL(input);
  });
}
function decodeReel(data){
  return new Blob([Uint8Array.from(atob(data),c=>c.charCodeAt(0))],{type:'video/mp4'});
}
$('file').onchange=e=>chooseFiles(e.target.files);
for(const id of ['ottawa','oshawa']){
  $(id).onclick=()=>{
    if(active)return;
    const picker=document.createElement('input');
    picker.type='file';picker.accept='.mp4,video/mp4';
    picker.onchange=()=>{
      const chosen=picker.files[0];
      if(!chosen)return;
      const expected=id==='ottawa'?access.archive:access.oshawa;
      if(chosen.size!==expected.bytes){
        tell('Choose the original MP4 for '+$(id).querySelector('strong').textContent+'.');
        $('status').scrollIntoView({block:'nearest'});
        return;
      }
      choose(chosen,true);
    };
    picker.click();
  };
}
$('drop').ondragover=e=>e.preventDefault();
$('drop').ondrop=e=>{e.preventDefault();chooseFiles(e.dataTransfer.files);};
$('colour').onchange=$('colour').oninput=$('number').oninput=ready;
function syncEvidenceControls(){
  $('offlineReport').disabled=active||drafting||exporting||!approvedAll().length;
  for(const b of document.querySelectorAll('.saveMeasurements'))b.disabled=!!active||drafting||exporting;
  for(const b of document.querySelectorAll('.jerseyEvidence button'))b.disabled=!!active||drafting;
}
function busy(value){
  active=value;
  syncEvidenceControls();
  $('length').disabled=value;
  $('ottawa').disabled=$('oshawa').disabled=value;
  for(const id of ['number','colour','player','file','reel','sampleWhite'])$(id).disabled=value;
  $('progress').hidden=!value;
  ready();
}
// Never retry job creation. A lost response could mean a paid job has started.
async function pollSubmission(ticket,current,notify){
  if(typeof ticket!=='string'||!ticket.trim())throw Error('Missing job reference.');
  for(let attempt=0;attempt<4;attempt++){
    if(!current())return;
    try{
      return await queue('queue_status',{job:ticket},AbortSignal.timeout?.(30000));
    }catch(error){
      const temporary=error instanceof TypeError||error.name==='TimeoutError'||
        [408,429,500,502,503,504].includes(error.status);
      if(!temporary||attempt===3)throw error;
      if(!current())return;
      notify('Reconnecting to the same job · '+(attempt+1)+' of 3');
      await new Promise(resolve=>setTimeout(resolve,1000*2**attempt));
    }
  }
}
async function queue(mode, fields, signal){
  return (await request('/api/studio-analyze',{method:'POST',headers:{'Content-Type':'application/json'},
    signal,body:JSON.stringify({mode,...fields})})).json();
}
// Runpod can accept a POST even when its response never reaches Studio.
// Keep a short-lived warning separate from signed tickets. It cannot authorize a poll.
const uncertainStarts=new Map();
async function startOnce(copy,hash,video){
  const pending=pendingJob(hash);
  if(pending)return pending;
  const number=$('number').value,team=colour();
  const keys=[hash,preparationKeys.get(copy)].filter(Boolean).map(id=>
    'studio.sending.v1.'+JSON.stringify([sessionOwner,id,team,number]));
  function expiry(key){
    let until=uncertainStarts.get(key)||0;
    try{until=Math.max(until,Number(sessionStorage.getItem(key))||0);}catch{}
    return until;
  }
  function clear(key){
    uncertainStarts.delete(key);
    try{sessionStorage.removeItem(key);}catch{}
  }
  let uncertain=false;
  for(const key of keys){
    const remaining=expiry(key)-Date.now();
    if(remaining>0&&remaining<=600000)uncertain=true;
    else clear(key);
  }
  if(uncertain&&!confirm('A previous upload of this clip for '+team+' #'+number+
      ' may already be processing. Check Runpod first. Start another job and risk a second charge?'))
    throw Error('No additional job sent. Check the earlier submission in Runpod.');
  const until=Date.now()+600000;
  for(const key of keys){
    uncertainStarts.set(key,until);
    try{sessionStorage.setItem(key,String(until));}catch{}
  }
  try{
    const data=await queue('queue_start',{video,colour:team,number,reel:$('reel').checked},AbortSignal.timeout?.(35000));
    if(typeof data?.job!=='string'||!data.job.trim()||data.job.length>256)throw Error('Missing job reference.');
    rememberJob(hash,data.job);
    if(pendingJob(hash)===data.job)keys.forEach(clear);
    return data.job;
  }catch(e){
    if([400,401,403,413].includes(e.status)){
      if(!uncertain)keys.forEach(clear);
      throw e;
    }
    throw Error('No job receipt arrived. The clip may already be processing. Check Runpod before sending it again.');
  }
}
let gpuJob, gpuReel, autoConsent=false, pollGeneration=0;
async function submitClip(){
  if(!batch.length&&(!file||file.size>3000000||!Number.isFinite(video.duration)||video.duration>30)){
    tell('On-demand pilot accepts playable MP4 clips up to 30 seconds and 3 MB.');
    return;
  }
  const existing=!batch.length&&pendingJob(digest);
  if(existing){
    autoConsent=false;
    busy(true);
    gpuJob=existing;
    $('cancel').hidden=false;
    tell('Checking existing job…');
    return checkClip(existing);
  }
  const dialog=$('confirmAnalysis');
  if(dialog.open)return;
  $('confirmTarget').textContent=$('colour').value+' #'+$('number').value+' · '+(batch.length?'Up to '+batch.length+' paid jobs, one per clip':file.name)+((sampleWhite()&&batch.some(i=>i.original.size>3000000))||file?.sampledWhite?' · Locally compressed white-jersey clips use '+whiteRate()+' fps.':'');
  $('autoOption').hidden=!access.drafts;
  $('autoWrite').checked=access.drafts===true&&!!$('includeDraft')?.checked;
  $('autoCost').textContent=access.drafts?'Optional writing sends up to six marked frames per play to Claude. Up to '+(3*(batch.length||1))+' paid requests, at most three per clip. No play descriptions needed.':'Tracking only. Claude writing is unavailable.';
  dialog.returnValue='cancel';
  dialog.showModal();
  await new Promise(resolve=>dialog.addEventListener('close',resolve,{once:true}));
  if(dialog.returnValue!=='send')return explain('Analysis cancelled. No credit used.');
  autoConsent=access.drafts===true&&$('autoWrite').checked;
  if($('includeDraft')){
    $('includeDraft').checked=false;
    $('includeDraft').onchange();
  }
  if(batch.length)return runBatch();
  busy(true);
  $('progress').removeAttribute('value');
  tell('Sending your clip privately…');
  try{
    const encoded=await encodeClip(file);
    gpuJob=await startOnce(file,digest,encoded);
    $('cancel').hidden=false;
    await checkClip(gpuJob);
  }catch(e){busy(false);tell(e.message);}
}
async function checkClip(ticket){
  const generation=++pollGeneration;
  const current=()=>ticket===gpuJob&&generation===pollGeneration;
  try{
    const row=await pollSubmission(ticket,current,tell);
    if(!current())return;
    if(['IN_QUEUE','IN_PROGRESS'].includes(row.status)){
      tell(row.status==='IN_QUEUE'?'Starting the video processor. This can take a few minutes. Keep this tab open.':'Tracking players and reading jerseys…');
      timer=setTimeout(()=>{if(current())checkClip(ticket);},5000);
      return;
    }
    forgetJob(digest,ticket);
    gpuJob=null;
    $('cancel').hidden=true;
    busy(false);
    if(row.status!=='COMPLETED')return tell('Processing ended without results ('+row.status+').');
    if(row.reel)gpuReel=decodeReel(row.reel);
    review(row.analysis,!!row.reel);
    if(selected&&lastR===row.analysis)await writeFirstPass();
  }catch(e){
    if(!current())return;
    tell(e.message+' Check the job again before submitting a new clip.');
    $('retry').hidden=false;
  }
}

let transfer;
async function uploadGame(){
  transfer=new AbortController();
  $('cancel').textContent='Pause upload';
  $('cancel').hidden=false;
  try{return await transferBlocks(transfer.signal);}
  finally{
    transfer=null;
    $('cancel').hidden=true;
    $('cancel').textContent='Cancel';
  }
}
async function transferBlocks(signal,source=file,hash=digest){
  const params=new URLSearchParams({digest:hash,size:source.size,colour:colour(),number:$('number').value,reel:$('reel').checked});
  let offset=0, probe=true;
  for(;;){
    const body=probe?null:source.slice(offset,offset+access.blockBytes);
    // The final block can commit the job even if the client disconnects.
    if(!running && body && offset+body.size===source.size){
      $('cancel').hidden=true;
      tell('Finishing upload and verifying the file…');
    }
    const row=await (await request('/engine/jobs/upload?'+params+'&offset='+offset,{method:'POST',body,signal})).json();
    if(row.id && row.offset===source.size)return row;
    if(!Number.isSafeInteger(row.offset)||row.offset<0||row.offset>=source.size||
       (!probe && row.offset<=offset))throw Error('Invalid upload offset.');
    offset=row.offset;
    probe=false;
    if(running)continue;
    $('progress').value=Math.floor(100*offset/source.size);
    tell('Private upload · '+$('progress').value+'% · Select the same file and options to resume.');
  }
}

function needsCopy(){
  return Boolean(access?.serverless && kind()!=='other' && file && !checkingArchive && !fileError && !archive && video.readyState>=1 &&
    Number.isFinite(video.duration) && (file.size>3000000||video.duration>30));
}
function showRange(){
  if($('prepare').hidden||preparing)return;
  const a=video.currentTime,b=Math.min(video.duration,a+Number($('length').value));
  $('range').textContent='From '+clock(a)+' to '+clock(b)+'. Move the video playhead to change the start.';
}
video.addEventListener('timeupdate',showRange);
$('length').oninput=showRange;
function explain(message){
  tell(message);
  $('status').focus();
  $('status').scrollIntoView({block:'nearest'});
}
async function makeCopy(){
  video.pause();
  const a=video.currentTime,seconds=Number($('length').value);
  if(!Number.isInteger(seconds)||seconds<1||seconds>30)return explain('Choose a clip length from 1 to 30 seconds.');
  preparing=new AbortController();
  busy(true);$('progress').value=0;$('cancel').hidden=false;
  tell('Preparing the clip locally. Nothing has been uploaded.');
  let copy,problem;
  try{
    copy=await prepareOnce(file,a,Math.min(seconds,video.duration-a),n=>{
      $('progress').value=n;
      tell('Preparing clip on this device · '+n+'%');
    },preparing.signal,sampleWhite(),whiteRate());
    if(preparing.signal.aborted)copy=null;
  }catch(e){problem=e.message;}
  finally{preparing=null;$('cancel').hidden=true;busy(false);}
  if(!copy)return explain(problem||'Preparation cancelled. Nothing uploaded.');
  copy.sampledWhite=sampleWhite();
  // Keep local labels out of the model request. All seeks use copy time.
  trimOrigins.set(copy,{name:file.name,offset:a});
  const continueToConfirm=$('number').validity.valid;
  await choose(copy);
  if(!continueToConfirm||file!==copy||!digest||fileError)return;
  const proceed=()=>{
    if(file===copy&&!active&&!needsCopy()&&!$('confirmAnalysis').open)$('setup').requestSubmit();
  };
  if(video.readyState>=1)proceed();
  else video.addEventListener('loadedmetadata',proceed,{once:true});
}
$('setup').onsubmit=async e=>{
  e.preventDefault();if(active)return;
  if(batch.some(item=>item.status!=='Waiting'))return explain('Select a new set of clips to start again.');
  if(!batch.length){
    if(file?.sampledWhite&&colour()!=='white')return explain('Reselect the original video to prepare a 30 fps copy for this jersey colour.');
    if(!file)return explain('Choose a video in step 1 before analyzing a player.');
    if(fileError)return explain(fileError);
    if(needsCopy())return makeCopy();
    if(!digest)return explain($('status').textContent||'The video is still loading. Please try again shortly.');
  }
  if(!$('number').validity.valid)return explain('Enter one or two jersey digits in step 2, without the # sign.');
  if(kind()==='other'&&!savedMatch()){
    if(batch.length)return explain('Choose one clip at a time for this colour.');
    return openManual();
  }
  if(savedMatch()){job=null;return review(archive);}
  if(!online)return explain('New tracking is paused. Open a saved review or use Editing Tools.');
  if(colour()==='black' && (!access.blackGold || !/^[0-9]{2}$/.test($('number').value)))
    return explain('Black jerseys with gold numbers require two digits.');
  if(colour()==='maroon' && (!access.maroon || !/^([0689]|[0-9]{2})$/.test($('number').value)))
    return explain('Maroon tracking supports #0, #6, #8, #9 and any two-digit number.');
  if(access.serverless||batch.length)return submitClip();
  $('retry').hidden=true;
  busy(true);$('progress').removeAttribute('value');tell('Uploading privately…');
  try{
    const data=access.blockBytes?await uploadGame():await (await request('/engine/jobs?number='+$('number').value+'&colour='+colour()+'&reel='+$('reel').checked,{method:'POST',body:file})).json();
    if(!/^[a-f0-9]{32}$/.test(data.id))throw Error('Invalid job response.');
    job=data.id;poll();
  }catch(e){
    busy(false);
    tell(access.blockBytes?(e.name==='AbortError'?'Upload paused.':e.message)+
      ' Start again with the same file and options to resume.':e.message);
  }
};
async function poll(){
  clearTimeout(timer);busy(true);$('retry').hidden=$('cancel').hidden=true;
  try{
    const row=await (await request('/engine/jobs/'+job)).json();
    if(['running','queued'].includes(row.state)){
      $('cancel').hidden=false;$('progress').value=row.progress;
      tell(row.state+' · '+row.progress+'%'+jobUsage(row));
      timer=setTimeout(poll,3000);return;
    }
    busy(false);
    if(row.state!=='done'){
      $('retry').hidden=!online;tell('Analysis '+row.state+'. '+(row.error||'')+jobUsage(row));return;
    }
    if(!digest)return tell('Select the original video, then open this job again.');
    const result=await (await request('/engine/jobs/'+job+'/studio.json')).json();
    review(result,row.reel_available);
    if(lastR===result)$('summary').textContent+=jobUsage(row);
  }catch(e){busy(false);tell(e.message+' Reload to refresh recent analyses.');}
}
for(const action of ['cancel','retry'])$(action).onclick=async()=>{
  clearTimeout(timer);
  if(running){stopBatch=true;$('cancel').hidden=true;return;}
  if(preparing){preparing.abort();return;}
  if(transfer){transfer.abort();return;}
  if(gpuJob){
    $('retry').hidden=true;
    if(action==='retry')return checkClip(gpuJob);
    const ticket=gpuJob,generation=++pollGeneration;
    autoConsent=false;
    try{
      const reply=await queue('queue_cancel',{job:ticket});
      if(gpuJob!==ticket||pollGeneration!==generation)return;
      if(reply?.status!=='CANCELLED'){
        tell('Cancellation unconfirmed. Checking the same job…');
        return checkClip(ticket);
      }
      forgetJob(digest,ticket);
      gpuJob=null;clearTimeout(timer);busy(false);$('cancel').hidden=true;tell('Cancellation confirmed.');
    }catch(e){if(gpuJob===ticket&&pollGeneration===generation){tell(e.message);$('retry').hidden=false;}}
    return;
  }
  try{await request('/engine/jobs/'+job+'/'+action,{method:'POST'});poll();}
  catch(e){busy(false);tell(e.message);}
};
function openManual(){
  if(!colour())return explain('Type the jersey colour.');
  if(!file||!digest||!Number.isFinite(video.duration))return explain('The video is still loading. Please try again shortly.');
  job=null;gpuReel=null;viewing=null;
  const fps=30;
  review({source_key:digest,size:file.size,number:$('number').value,colour:colour(),fps,
    frames:Math.max(1,Math.round(video.duration*fps)),points:[],manual:true});
}
function syncPanel(){
  const panel=document.querySelector('.review article');
  if(panel)panel.inert=!selected;
  $('markMode').disabled=!file;
}
function buildClips(r){
  const intervals=Array.isArray(r.review_intervals)?r.review_intervals:Array.isArray(r.review_groups)?r.review_groups:[];
  const reads=new Set(Array.isArray(r.ocr_frames)?r.ocr_frames:[]);
  const cuts=Array.isArray(r.cut_frames)?r.cut_frames.filter(Number.isInteger).sort((a,b)=>a-b):[];
  // A missing prediction can hide a handoff even when the tracker reuses an ID.
  const step=Number.isSafeInteger(r.stride)&&r.stride>0?r.stride:1;
  let cut=0;
  const out=[];
  let prev;
  for(const point of r.points){
    if(!Number.isInteger(point.frame)||point.frame<0||point.frame>=r.frames||
       (prev&&point.frame<=prev.frame)||![point.x,point.y].every(x=>Number.isFinite(x)&&x>=0&&x<=1))
      return null;
    const t=point.frame/r.fps;
    // A cut can occur between samples even when the tracker reuses an ID.
    while(cut<cuts.length&&prev&&cuts[cut]<=prev.frame)cut++;
    const crossedCut=cut<cuts.length&&cuts[cut]<=point.frame;
    const curated=r===archive && Number.isInteger(point.review);
    if(!prev || (curated ? point.review!==prev.review :
      crossedCut||point.track_id!==prev.track_id||(r===archive?point.frame-prev.frame>.75*r.fps:point.frame-prev.frame!==step)||t-out.at(-1).start>=8)){
      const draft=r===archive?r.notes?.[curated?point.review:out.length]:null;
      const group=intervals.findIndex(g=>g.start_frame<=point.frame&&point.frame<=g.end_frame);
      const clockState=intervals[group]?.clock;
      const displayGap=!!prev&&!crossedCut&&r!==archive&&point.track_id===prev.track_id&&
        point.frame-prev.frame>step&&point.frame-prev.frame<=.21*r.fps;
      out.push({step,displayGap,group,clockState,appearance:intervals[group],possibleShift:intervals[group]?.possible_shift,fps:r.fps,start:t,points:[],title:draft?.title||'Candidate sequence',text:draft?.text||'',verified:false,state:'Pending'});
    }
    out.at(-1).points.push({...point,t,read:point.source!=='repeated_frame'&&reads.has(point.frame)});
    out.at(-1).end=(point.frame+1)/r.fps;
    prev=point;
  }
  const stopped=intervals.filter(g=>g.clock==='clock_stopped');
  for(const clip of out){
    if(stopped.some(g=>g.start_frame<=clip.points.at(-1).frame&&g.end_frame>=clip.points[0].frame))
      clip.clockState='clock_stopped';
    clip.rinkWindows=rinkWindows(r,clip);
    clip.transition=transitionFrames(r,clip,clip.rinkWindows);
  }
  return out;
}
function rinkWindows(result,clip){
  if(!Array.isArray(result.review_cues)||result.frames/result.fps>30)return [];
  const windows=[];
  for(const cue of result.review_cues.slice(0,12)){
    if(cue?.kind!=='possible_blue_line_crossing'||!Number.isInteger(cue.track_id))continue;
    const {start_frame:a,end_frame:b}=cue;
    if(!Number.isInteger(a)||!Number.isInteger(b)||a<0||b<=a||b>=result.frames||
       b-a>.31*result.fps||windows.some(pair=>pair[1]===b))continue;
    const span=clip.points.filter(p=>p.frame>=a&&p.frame<=b);
    if(span[0]?.frame!==a||span.at(-1)?.frame!==b||
       span[0].source!=='detector'||span.at(-1).source!=='detector'||
       span.some(p=>p.track_id!==cue.track_id||p.source==='scout_mark'))continue;
    windows.push([a,b]);
  }
  return windows;
}
function transitionFrames(result,clip,windows){
  if(clip.clockState==='clock_stopped'||clip.markerChanged)return null;
  for(let i=1;i<windows.length;i++){
    const [a,b]=windows[i-1],[c,d]=windows[i];
    const cue=result.review_cues.find(q=>q?.kind==='possible_blue_line_crossing'&&
      q.start_frame===c&&q.end_frame===d&&q.previous_crossing_frame===b);
    if(!cue||b>=c||(d-b)/result.fps<1.2||(d-b)/result.fps>6)continue;
    const span=clip.points.filter(p=>p.frame>=a&&p.frame<=d);
    if(span.some((p,j)=>p.track_id!==cue.track_id||p.source!=='detector'||
       (j&&p.frame-span[j-1].frame>Math.max(1,.25*result.fps))))continue;
    return [a,b,c,d];
  }
  return null;
}
function showRinkCues(result){
  const list=$('rinkCues');
  list.hidden=true;
  list.replaceChildren();
  for(const [index,clip] of clips.entries()){
    if(clip.state==='Rejected')continue;
    const windows=rinkWindows(result,clip);
    const pair=transitionFrames(result,clip,windows);
    if(pair){
      const [a,b,,d]=pair;
      const seconds=((d-b)/result.fps).toFixed(2);
      list.append(button('Replay possible transition · '+seconds+' s between crossings',()=>{
        select(index,false,false,true);
        video.currentTime=Math.max(clip.start,a/result.fps-.4);
        video.scrollIntoView({block:'center'});
        video.play().catch(()=>{});
      }));
    }
    for(const [,b] of windows){
      list.append(button('Possible blue-line crossing · '+(b/result.fps).toFixed(2)+'s',()=>{
        select(index,false,false,true);
        video.currentTime=(b+.5)/result.fps;
        video.scrollIntoView({block:'center'});
      }));
      list.hidden=false;
    }
  }
  if(!list.hidden){
    const hint=document.createElement('small');
    hint.textContent='Check the skates against the line. Puck possession and zone entry are unconfirmed.';
    list.append(hint);
  }
}
function showUnconfirmed(result){
  const list=$('unconfirmed');
  list.hidden=true;
  list.replaceChildren();
  if(!Array.isArray(result.unconfirmed_windows))return;
  const marked=new Set(result.points.map(p=>p.frame));
  for(const window of result.unconfirmed_windows.slice(0,5)){
    const {start_frame:a,end_frame:b}=window||{};
    if(!Number.isInteger(a)||!Number.isInteger(b)||a<0||b<=a||b>=result.frames||
       b-a>Math.min(300,result.fps*3))continue;
    let overlap=false;
    for(let i=a;i<=b;i++)if(marked.has(i))overlap=true;
    if(overlap)continue;
    const range=(a/result.fps).toFixed(1)+'–'+(b/result.fps).toFixed(1)+'s';
    list.append(button('Review possible match · '+range,()=>{
      video.pause();
      const player=$('possibleVideo'),dialog=$('possiblePlay');
      $('possibleTime').textContent=colour()+' #'+result.number+' · '+range+' · Half speed';
      player.src=video.src;
      player.currentTime=Math.max(0,a/result.fps-1.5);
      player.playbackRate=.5;
      player.ontimeupdate=()=>{if(player.currentTime>(b+1)/result.fps+1.5)player.pause();};
      dialog.onclose=()=>{
        player.pause();
        player.ontimeupdate=null;
        player.removeAttribute('src');
        player.load();
      };
      dialog.showModal();
      player.play().catch(()=>{});
    }));
    list.hidden=false;
  }
}
let lastR;
// Optional snapshots are separate from paid job recovery. Never resume a queue
// or restore spending consent from a saved review.
const reviewSlot='studio.review.v1',reviewTTL=30*60*1000;
let expiryTimer;
async function sameReviewer(){
  const {data}=await sb.auth.getSession();
  return !!sessionOwner&&data.session?.user?.id===sessionOwner;
}
function reviewScope(){
  if(!sessionOwner||!file||!digest||hashedFiles.get(file)!==digest||batch.length||
     file.size>32000000||archive)return null;
  return JSON.stringify([sessionOwner,digest,colour(),$('number').value]);
}
function savedProgress(){
  try{
    const entry=JSON.parse(sessionStorage.getItem(reviewSlot));
    if(!entry)return null;
    const remaining=entry.until-Date.now();
    if(!(remaining>0&&remaining<=reviewTTL)){
      sessionStorage.removeItem(reviewSlot);
      return null;
    }
    clearTimeout(expiryTimer);
    expiryTimer=setTimeout(()=>{
      const expired=entry.scope===reviewScope()&&!savedProgress();
      if(expired)$('reviewStatus').textContent='Saved progress expired. The open review is unchanged.';
      progressControls();
    },remaining+100);
    return entry.scope===reviewScope()&&entry.scope?entry:null;
  }catch{return null;}
}
function progressControls(){
  const stored=savedProgress();
  $('resumeReview').hidden=!stored||!!active;
  $('clearReview').hidden=!stored;
}
async function snapshotKey(source){
  // The actual MP4 is required to decrypt. Never use the public source key.
  const bytes=await new Blob(['PuckBunker review v1\0',source]).arrayBuffer();
  const raw=await crypto.subtle.digest('SHA-256',bytes);
  return crypto.subtle.importKey('raw',raw,'AES-GCM',false,['encrypt','decrypt']);
}
function snapshotParams(scope,until,iv){
  return {name:'AES-GCM',iv,additionalData:new TextEncoder().encode(JSON.stringify([scope,until]))};
}
$('keepReview').onclick=async()=>{
  const scope=reviewScope(),source=file,r=lastR,status=$('reviewStatus');
  if(!scope||!r||!clips.length||active||drafting)return;
  if(r.source_key!==digest||r.number!==$('number').value||(r.colour??'white')!==colour())return;
  const origin=trimOrigins.get(source);
  const how=origin?'Download the private prepared MP4 now and choose that downloaded copy after refresh.':'Choose this same MP4 after refresh.';
  if(!confirm('Keep tracking, notes and decisions in this tab for 30 minutes? This replaces the previous snapshot. '+how+' Use the same jersey and account. Tab storage excludes video.'))return;
  const changes=revision;
  $('keepReview').disabled=true;
  try{
    const analysis={};
    for(const name of ['source_key','size','fps','frames','number','colour','points','ocr_frames','ending_conflict_frame','review_cues','review_intervals','review_groups','cut_frames'])
      if(r[name]!=null)analysis[name]=r[name];
    const bytes=new TextEncoder().encode(JSON.stringify({analysis,clips,origin,index:clips.indexOf(selected)}));
    const until=Date.now()+reviewTTL,iv=crypto.getRandomValues(new Uint8Array(12));
    const encrypted=await crypto.subtle.encrypt(snapshotParams(scope,until,iv),await snapshotKey(source),bytes);
    const body=await encodeClip(new Blob([encrypted]));
    if(!await sameReviewer()||scope!==reviewScope()||source!==file||changes!==revision||r!==lastR||drafting)
      throw Error('Review changed');
    sessionStorage.setItem(reviewSlot,JSON.stringify({scope,until,iv:Array.from(iv),body}));
    status.textContent='Progress saved for 30 minutes in this tab. Save again after edits.';
    if(origin){
      const link=document.createElement('a');
      link.href=URL.createObjectURL(source);
      link.download='PuckBunker-'+digest.slice(0,12)+'.mp4';
      link.click();setTimeout(()=>URL.revokeObjectURL(link.href),60000);
      status.textContent+=' Reopen '+link.download+' after refresh to match this trim.';
    }
    progressControls();
  }catch{status.textContent='Could not save progress. Keep this review open or export approved observations.';}
  finally{$('keepReview').disabled=false;}
};
$('clearReview').onclick=()=>{
  if(!savedProgress())return;
  try{
    clearTimeout(expiryTimer);
    sessionStorage.removeItem(reviewSlot);
    $('reviewStatus').textContent='Saved progress cleared. The open review is unchanged.';
    progressControls();
  }catch{$('reviewStatus').textContent='Could not clear tab storage.';}
};
$('resumeReview').onclick=async()=>{
  const saved=savedProgress(),source=file;
  if(active||!saved)return progressControls();
  busy(true);
  try{
    const bytes=Uint8Array.from(atob(saved.body),c=>c.charCodeAt(0));
    const plain=await crypto.subtle.decrypt(snapshotParams(saved.scope,saved.until,new Uint8Array(saved.iv)),
      await snapshotKey(source),bytes);
    const data=JSON.parse(new TextDecoder().decode(plain)),r=data.analysis;
    if(!await sameReviewer()||source!==file||savedProgress()?.body!==saved.body||!Array.isArray(data.clips)||
       !data.clips[data.index]||r.number!==$('number').value||r.source_key!==digest||
       r.size!==source.size||(r.colour??'white')!==colour()||!buildClips(r)?.length)throw Error();
    if(data.origin){
      if(!Number.isFinite(data.origin.offset)||data.origin.offset<0||typeof data.origin.name!=='string')throw Error();
      trimOrigins.set(source,data.origin);
    }
    autoConsent=false;gpuReel=null;job=null;
    review(r,false,data);
    $('reviewStatus').textContent='Restored saved progress. No processing or writing requested.';
  }catch{
    busy(false);
    return tell('This snapshot cannot be opened. Check the original file and player. Nothing was submitted.');
  }
  busy(false);
};
function review(r,reel=false,restored=null){
  if(!file||!digest||(r.colour??'white')!==colour()||r.source_key!==digest||r.number!==$('number').value||r.size!==file.size||
     !Number.isFinite(r.fps)||r.fps<=0||!Array.isArray(r.points))return tell('Select the exact original MP4 and matching jersey number and colour.');
  lastR=r;selected=null;
  const built=buildClips(r);
  if(!built)return tell('Invalid tracking data.');
  clips=built;
  if(!clips.length&&!r.manual)return tell(noMatch());
  if(viewing?.notes)clips=viewing.notes;
  if(restored)clips=restored.clips;
  $('reviewBackup').hidden=!reviewScope()||r.manual||r.frames/r.fps>30.1;
  $('reviewStatus').textContent='';
  progressControls();
  $('setup').hidden=$('history').hidden=$('library').hidden=true;
  window.scrollTo(0,0);
  video.pause();$('results').hidden=false;
  $('scouting').classList.remove('paused');
  $('notice').textContent=r===archive?'Saved game · Check the yellow marker, then verify the player and review each observation.':'Tracking complete. Dashed markers show estimates. The marker hides when tracking is uncertain and returns when the player is located again.';
  $('title').textContent=($('player').value.trim()||'Player')+' · '+$('colour').value+' #'+r.number;
  $('summary').textContent=clips.length+(clips.length===1?' sequence':' sequences')+' · Gaps are unmarked. Save your report before leaving this page.';
  if(r!==archive && r.frames/r.fps<=30.1){
    const marked=(r.points.length/r.fps).toFixed(1);
    const total=(r.frames/r.fps).toFixed(1);
    const gaps=[];
    let end=0;
    for(const frame of [...r.points.map(p=>p.frame),r.frames]){
      if(frame-end>=r.fps)gaps.push((end/r.fps).toFixed(1)+'–'+(frame/r.fps).toFixed(1)+'s');
      end=frame+1;
    }
    $('summary').textContent=clips.length+' tracked '+(clips.length===1?'sequence':'sequences')+
      ' · Tracking data for '+marked+' of '+total+' seconds.'+
      (gaps.length?' No marker for at least a second at '+gaps.join(', ')+'.':'')+
      ' Save your report before leaving.';
  }
  showUnconfirmed(r);
  $('save').hidden=!reel;
  $('screen').prepend(video);video.controls=true;
  $('clips').replaceChildren(...clips.map((clip,i)=>button(clock(clip.start),()=>select(i,true))));
  $('fullClip').hidden=r===archive||r.manual||r.frames/r.fps>30.1;
  skipGaps.checked=false;
  playbackGaps=$('fullClip').hidden?[]:gapsOf(r.points,r.frames,r.fps)
    .filter(g=>g.start>0&&g.end<r.frames/r.fps);
  skipLabel.hidden=!playbackGaps.length;
  select(restored?.index??0,false);
  if(!restored&&!$('fullClip').hidden)fullPlayback(false);
  if(r.manual){
    $('summary').textContent='No automatic tracking for '+colour()+' jerseys. Choose Mark him here, then tap him on the frames you want Claude to look at, at least three per play.';
    $('interval').textContent='No sequences yet';$('topic').textContent='Mark him to start a sequence';
  }
  syncPanel();drawOverview();
}
function directRead(point){
  return point.read&&!['bidirectional_gap','bidirectional_flow','zoom_detector','repeated_frame','scout_mark'].includes(point.source);
}
function support(clip){
  const points=clip.points;
  if(!points.length)return {markedFrames:0,repeatedFrames:0,unmarkedFrames:0,scoutMarkedFrames:0,motionFrames:0,cropChecks:0,numberReadCount:0,numberReadFrames:[]};
  const span=points.at(-1).frame-points[0].frame+1;
  const reads=points.filter(directRead).map(p=>p.frame);
  return {markedFrames:points.length,unmarkedFrames:span-points.length,
    repeatedFrames:points.filter(p=>p.source==='repeated_frame').length,
    scoutMarkedFrames:points.filter(p=>p.source==='scout_mark').length,
    motionFrames:points.filter(p=>['bidirectional_gap','bidirectional_flow'].includes(p.source)).length,
    cropChecks:points.filter(p=>p.source==='zoom_detector').length,
    numberReadCount:reads.length,
    numberReadFrames:reads.length>8?[...reads.slice(0,7),reads.at(-1)]:reads};
}
$('previous').onclick=()=>select(clips.indexOf(selected)-1,true);
$('next').onclick=()=>select(clips.indexOf(selected)+1,true);
let continuous=false, playbackGaps=[];
const skipLabel=document.createElement('label'),skipGaps=document.createElement('input');
skipLabel.hidden=true;
skipGaps.type='checkbox';
skipLabel.append(skipGaps,' Skip marker gaps of 1 second or more');
$('steps').after(skipLabel);
video.addEventListener('timeupdate',()=>{
  if(!skipGaps.checked||!continuous||marking||video.paused||video.seeking||$('results').hidden)return;
  const gap=playbackGaps.find(g=>video.currentTime>=g.start&&video.currentTime<g.end);
  if(!gap||clips.some(c=>c.start<gap.end&&c.end>gap.start&&(c.scout||c.markerChanged)))return;
  $('marker').hidden=true;
  video.currentTime=gap.end;
});
function fullPlayback(play){
  continuous=true;
  video.currentTime=0;
  $('fullClip').textContent='Replay full clip';
  if(play)video.play().catch(()=>{});
}
$('fullClip').onclick=()=>fullPlayback(true);
$('note').onfocus=()=>video.pause();
function select(i,play,follow=false,keep=false){
  if(!clips[i])return;
  $('previous').disabled=i===0;
  $('next').disabled=i===clips.length-1;
  selected=clips[i];
  if(!follow){
    continuous=!keep&&!$('fullClip').hidden;
    $('fullClip').textContent=continuous?'Replay full clip':'Play full clip';
    video.pause();if(!keep)video.currentTime=selected.start;
  }
  $('marker').hidden=true;
  if(play)video.play().catch(()=>{});
  const measured=support(selected);
  $('trackingSupport').textContent='Tracking evidence · '+measured.markedFrames+' marked frames and '+
    measured.unmarkedFrames+' unmarked in this interval. '+
    (measured.numberReadFrames.length?'Number reads at '+measured.numberReadFrames.map(f=>(f/selected.fps).toFixed(2)+'s').join(', ')+'.':'No number read supplied in this interval.');
  const scouted=selected.points.filter(p=>p.source==='scout_mark').length;
  if(scouted)$('trackingSupport').textContent+=' Marked by the scout on '+scouted+' frame'+(scouted===1?'':'s')+'. Dashed markers between taps are estimates.';
  if(measured.numberReadCount>measured.numberReadFrames.length)
    $('trackingSupport').textContent+=' Showing 8 of '+measured.numberReadCount+' jersey reads.';
  if(measured.repeatedFrames)$('trackingSupport').textContent+=' Repeated frames ('+measured.repeatedFrames+') keep the marker visible and are excluded from scouting samples.';
  const recovered=measured.motionFrames;
  if(measured.cropChecks)$('trackingSupport').textContent+=' Close-up checks recovered '+measured.cropChecks+' marked frame(s). They do not count as jersey reads.';
  if(recovered) $('trackingSupport').textContent+=' Recovered frames with dashed markers · '+recovered+'. Check identity through the gap before approval.';
  if(selected.group>=0){
    const status=selected.clockState==='clock_stopped'?'Clock appears stopped. Check for a stoppage or replay.':
      selected.clockState==='clock_running'?'Game clock moving.':'Clock unconfirmed.';
    if(Number.isInteger(selected.possibleShift)) $('trackingSupport').textContent+=' Possible shift '+selected.possibleShift+' ·';
    const appearance=selected.appearance;
    if(Number.isFinite(appearance?.observed_s)&&Number.isInteger(appearance.unobserved_frames)){
      $('trackingSupport').textContent+=' Appearance '+(selected.group+1)+' · '+
        appearance.observed_s.toFixed(2)+' s marked across this interval, '+
        appearance.unobserved_frames+' frames unmarked. Shift boundaries unconfirmed.';
    }else $('trackingSupport').textContent+=' Interval '+(selected.group+1)+' · '+status;
  }
  $('interval').textContent='Sequence '+(i+1)+' / '+clips.length+' · '+clock(selected.start)+' – '+clock(selected.end);
  $('topic').textContent=selected.title;$('verified').checked=selected.verified;$('note').value=selected.text;$('describe').value=selected.described||'';
  update();
}
let drafting=false, revision=0;
function changed(){
  revision++;
  $('exportStatus').textContent='';
  $('claims').replaceChildren();
  $('claims').hidden=true;
  $('reportStatus').textContent='';
}
function sources(){
  if(!batch.length)return [{name:file?.name||'Source video',clips:clips||[],item:null}];
  return batch.filter(i=>i.analysis).map(i=>({name:i.sourceName,clips:i===viewing?clips:(i.notes||[]),item:i}));
}
function reportTime(seconds){
  const ms=Math.round(seconds*1000);
  return clock(ms/1000)+(ms%1000?'.'+String(ms%1000).padStart(3,'0'):'');
}
function reportSource(entry){
  const origin=entry.item?null:trimOrigins.get(file);
  const offset=origin?.offset||0;
  return {clip:origin?.name||entry.name,start:offset+entry.clip.start,end:offset+entry.clip.end};
}
function reportObservation(entry){
  const c=entry.clip;
  const source=reportSource(entry);
  const observation={...source,text:c.text,fromDescription:!!c.fromDescription};
  if(!c.modelDraft||c.fromDescription)return observation;
  const refs=c.citations;
  const frames=new Set(c.points.filter(p=>p.source!=='repeated_frame').map(p=>p.frame));
  if(!Array.isArray(refs)||refs.length<2||refs.length>6||
     refs.some((f,i)=>!Number.isInteger(f)||!frames.has(f)||(i&&f<=refs[i-1])))
    throw Error('Review the linked frames again before drafting this report.');
  const offset=entry.item?0:trimOrigins.get(file)?.offset||0;
  observation.citedSeconds=refs.map(f=>offset+f/c.fps);
  return observation;
}
function appendEvidence(parent,entry,many){
  const c=entry.clip;
  const origin=entry.item?null:trimOrigins.get(file);
  const source=reportSource(entry);
  const offset=origin?.offset||0;
  const label=origin?origin.name+' · original video · ':many||entry.item?entry.name+' · ':'';
  const span=document.createElement('span');
  span.className='reportEvidence';
  span.append(button(label+reportTime(source.start)+' – '+reportTime(source.end),
    ()=>goTo(entry,true)));
  if(c.citations?.length){
    span.append(' Cited frames ');
    for(const frame of c.citations){
      span.append(button(reportTime(offset+frame/c.fps),()=>{
        goTo(entry,false);
        if(selected!==c)return;
        video.pause();
        continuous=false;
        video.currentTime=(frame+.5)/c.fps;
      }));
    }
  }
  parent.append(span);
}
function trackingSummary(clip){
  const m=support(clip);
  const items=[m.markedFrames+' marked',m.unmarkedFrames+' unmarked',
    m.numberReadCount+' jersey read'+(m.numberReadCount===1?'':'s')];
  if(m.scoutMarkedFrames)items.push(m.scoutMarkedFrames+' marked by scout');
  const repeats=m.repeatedFrames;
  if(repeats)items.push(repeats+' repeated');
  if(m.motionFrames)items.push(m.motionFrames+' motion-assisted');
  if(m.cropChecks)items.push(m.cropChecks+' close-up check'+(m.cropChecks===1?'':'s'));
  return 'Frame counts · '+items.join(' · ');
}
function approvedAll(){
  const out=[];
  for(const s of sources())for(const clip of s.clips)if(clip.state==='Approved')out.push({clip,name:s.name,item:s.item});
  return out;
}
function aboutNow(){return viewing?viewing.about||'':$('about').value.trim();}
function nameNow(){return viewing?viewing.sourceName:file?.name||'Source video';}
function batchCandidates(){
  const out=[];
  for(const s of sources())for(const c of s.clips)
    if(c.verified && c.state==='Pending' && !c.text.trim() && c.points.length>=3 && c.clockState!=='clock_stopped')
      out.push({clip:c,source:s.item?s.item.copy:file,name:s.name,about:s.item?s.item.about||'':$('about').value.trim()});
  return out;
}
function draftControls(){
  syncEvidenceControls();
  const eligible=access.drafts===true;
  $('suggest').hidden=$('compose').hidden=!eligible;
  $('describeLabel').hidden=$('describeGo').hidden=!eligible;
  const wrote=selected.text.trim()!=='';
  const recheck=selected.markerChanged&&!selected.verified;
  $('lookRight').textContent=recheck?'Confirm corrected marker':wrote?'Marker and note look right — approve':'Marker looks right';
  $('lookRight').disabled=drafting||['Approved','Rejected'].includes(selected.state)||(!wrote&&selected.verified);
  $('describeGo').disabled=drafting||!selected.verified||['Approved','Rejected'].includes(selected.state)||$('describe').value.trim().length<8;
  $('suggest').disabled=drafting||!selected.verified||selected.state==='Approved'||
    (wrote&&!(selected.markerChanged&&selected.modelDraft))||selected.points.length<3;
  const pending=batchCandidates().length;
  $('draftBatch').hidden=!eligible || sources().reduce((n,s)=>n+s.clips.length,0)<2;
  $('draftBatch').disabled=drafting || !pending;
  $('draftBatch').textContent='Draft all verified sequences ('+pending+')';
  const count=approvedAll().length;
  $('compose').disabled=drafting||!count||count>80;
  $('reviewGuide').textContent=selected.state==='Approved'?'Observation approved. Check the report below.':
    selected.state==='Rejected'?'Sequence excluded. Select another sequence to review.':
    recheck?
    'The marker changed. Check the player throughout this sequence again before approving the note.':
    eligible&&selected.markerChanged&&selected.modelDraft&&wrote?
    'This draft used the previous marker. Check the observation against the corrected footage or request a new draft.':
    !eligible?'Claude writing is unavailable. Verify the marker and add your own observation.':
    selected.automatic&&selected.text?'Draft based on automated tracking. Check the marker and observation, then approve, correct or reject.':
    !selected.verified&&selected.withheld==='identity'?'Draft withheld because Claude could not confidently identify the player. Check the marker before requesting another draft.':
    !selected.verified&&selected.withheld==='citations'?'Draft withheld because Claude did not cite usable frames. Check the marker before requesting another draft.':
    !selected.verified&&selected.skipped?'No automatic draft. '+selected.skipped+' Check the marker to request a draft yourself.':
    !selected.verified?'Check the yellow marker for this sequence, then tick the box below to unlock written analysis.':
    selected.text.trim()?'Check the observation and approve it to include it in the report.':
    selected.points.length<3?'Too few tracked frames for Claude to find the play itself. Use Mark him here on a few more frames, or describe the play in one line and Claude will write it up.':
    'Choose Analyze sequence with Claude to draft a written observation. Usage charges apply.';
}
async function claude(mode,fields){
  const body=JSON.stringify({mode,player:{number:$('number').value,colour:colour()},...fields});
  const row=await (await request('/api/studio-analyze',{method:'POST',
    headers:{'Content-Type':'application/json'},body})).json();
  if(!row.ok||!row.result)throw Error('No usable draft returned.');
  return row.result;
}
function evidenceIndices(clip,automatic,n){
  const indices=new Set([0,clip.points.length-1]);
  if(automatic){
    const hits=clip.points.map((p,i)=>directRead(p)?i:-1).filter(i=>i>=0);
    if(hits.length<2)throw Error('Missing direct jersey evidence.');
    indices.add(hits[0]);indices.add(hits.at(-1));
    if(clip.transition&&!clip.markerChanged){
      const evidence=new Set([hits[0],hits.at(-1)]);
      for(const frame of clip.transition)
        evidence.add(clip.points.findIndex(p=>p.frame===frame&&p.source==='detector'));
      if(!evidence.has(-1)&&evidence.size===n)return [...evidence].sort((a,b)=>a-b);
    }
    // Supply the before and after views without suggesting an event to Claude.
    for(const pair of clip.rinkWindows||[]){
      const positions=pair.map(f=>clip.points.findIndex(p=>p.frame===f&&p.source==='detector'));
      if(positions.includes(-1)||new Set([...indices,...positions]).size>n)continue;
      for(const i of positions)indices.add(i);
      break;
    }
  }
  if(!automatic&&n>1){
    for(let i=1;i<n-1;i++)indices.add(Math.round(i*(clip.points.length-1)/(n-1)));
  }
  while(indices.size<n){
    const sorted=[...indices].sort((a,b)=>a-b);
    let gap=0,mid;
    for(let j=1;j<sorted.length;j++){
      const size=sorted[j]-sorted[j-1];
      if(size>gap){gap=size;mid=sorted[j-1]+Math.floor(size/2);}
    }
    indices.add(mid);
  }
  return [...indices].sort((a,b)=>a-b);
}
async function capture(clip,source=file,automatic=false,described=false){
  clip={...clip,points:clip.points.filter(p=>p.source!=='repeated_frame')};
  if(!clip.points.length)throw Error('No distinct frames for review.');
  if(!described&&clip.points.length<2)throw Error('At least two distinct frames are required for a draft.');
  const src=document.createElement('video'), canvas=document.createElement('canvas');
  const url=URL.createObjectURL(source);
  src.muted=true;src.preload='auto';
  function waitFor(event){
    return new Promise((resolve,reject)=>{
      const done=ok=>{
        clearTimeout(timer);
        src['on'+event]=src.onerror=null;
        if(ok)resolve();else reject(Error('Cannot decode evidence frames.'));
      };
      const timer=setTimeout(()=>done(false),12000);
      src['on'+event]=()=>done(true);
      src.onerror=()=>done(false);
    });
  }
  try{
    const loaded=waitFor('loadeddata');src.src=url;await loaded;
    const scale=Math.min(1,960/src.videoWidth,720/src.videoHeight);
    canvas.width=Math.round(src.videoWidth*scale);canvas.height=Math.round(src.videoHeight*scale);
    const ctx=canvas.getContext('2d'), frames=[], n=Math.min(6,clip.points.length);
    for(const i of evidenceIndices(clip,automatic,n)){
      const pt=clip.points[i];
      const seek=waitFor('seeked');
      src.currentTime=(pt.frame+.5)/clip.fps;
      await seek;
      if(src.seeking || Math.abs(src.currentTime-(pt.frame+.5)/clip.fps)>.5/clip.fps)
        throw Error('Could not confirm evidence time.');
      ctx.drawImage(src,0,0,canvas.width,canvas.height);
      ctx.strokeStyle='#ffd25e';ctx.lineWidth=2;
      ctx.beginPath();ctx.arc(pt.x*canvas.width,pt.y*canvas.height,canvas.width*.035,0,Math.PI*2);ctx.stroke();
      frames.push({frame:pt.frame,xy:[+pt.t.toFixed(3),+pt.x.toFixed(4),+pt.y.toFixed(4)],label:pt.t.toFixed(3)+'s · '+(
        directRead(pt)?'candidate jersey read':pt.source==='zoom_detector'?'crop check':
        ['bidirectional_gap','bidirectional_flow'].includes(pt.source)?'motion estimate':
        pt.source==='scout_mark'?'scout marker':'tracked position')+' · source frame '+pt.frame,img:canvas.toDataURL('image/jpeg',.78)});
    }
    return frames;
  }finally{
    src.removeAttribute('src');src.load();URL.revokeObjectURL(url);
  }
}
// Require two direct, separated reads on one continuous track. These are
// candidates for a draft, never a substitute for a scout's approval.
function draftBarrier(c){
  if(c.text||c.state!=='Pending')return 'This sequence already has notes or a review decision.';
  if(c.clockState==='clock_stopped')return 'The game clock was stopped.';
  if(c.end-c.start<1)return 'Studio needs at least one second of tracking.';
  const first=c.points[0],step=c.step??1;
  if(first?.track_id==null||!Number.isSafeInteger(step)||step<1||step>Math.max(1,.25*c.fps)||
     c.points.some((p,i)=>p.track_id!==first.track_id||p.source==='scout_mark'||
       (i&&p.frame-c.points[i-1].frame!==step)))
    return 'Studio could not follow one continuous track.';
  const reads=c.points.filter(directRead);
  if(reads.length<2)return 'Studio needs two jersey reads on the same track.';
  if((reads.at(-1).frame-reads[0].frame)/c.fps<.15)
    return 'The jersey reads were too close together. Studio needs at least 0.15 seconds between reads.';
  return '';
}
function autoCandidates(list){
  return list.filter(c=>!draftBarrier(c)).sort((a,b)=>support(b).numberReadCount-support(a).numberReadCount||
    (b.end-b.start)-(a.end-a.start)).slice(0,3);
}
async function writeFirstPass(){
  if(!autoConsent||!access.drafts||!selected||drafting)return;
  autoConsent=false;
  const queue=sources().flatMap(s=>{
    const chosen=new Set(autoCandidates(s.clips));
    for(const clip of s.clips){
      clip.skipped=chosen.has(clip)?'':draftBarrier(clip)||'Studio selected three other sequences for this video.';
    }
    return [...chosen].map(clip=>({clip,source:s.item?s.item.copy:file,name:s.name,automatic:true}));
  });
  draftControls();
  const status=$('autoStatus');
  if(!queue.length){
    status.textContent='No sequence had enough consistent jersey evidence for an automatic draft. No Claude request sent.';
    return;
  }
  await runAutoQueue(queue);
}
async function runAutoQueue(queue){
  const status=$('autoStatus'),version=revision;
  const number=$('number').value,team=colour();
  const current=()=>version===revision&&number===$('number').value&&team===colour();
  let done=0,uncertain=0,uncited=0,processed=0;
  drafting=true;draftControls();
  $('stopDrafts').hidden=false;
  try{
    for(const [i,entry] of queue.entries()){
      if(!current())break;
      status.textContent='Writing scouting observations · '+(i+1)+' of '+queue.length;
      if(!await draftClip(entry.clip,current,entry))break;
      processed++;
      if(entry.clip.withheld==='identity')uncertain++;
      else if(entry.clip.withheld==='citations')uncited++;
      else if(entry.clip.automatic)done++;
      update();
    }
    status.textContent=(current()?'First pass complete. ':'Stopped. ')+done+
      ' of '+queue.length+' observations drafted. '+
      (uncertain?uncertain+' withheld for uncertain identity or low confidence. ':'')+
      (uncited?uncited+' withheld for missing or invalid frame references. ':'')+
      (done?'Check each linked play before approval.':'No usable draft returned.');
  }catch(e){
    if(version!==revision)return;
    const remaining=queue.slice(processed);
    status.textContent=done+(done===1?' draft kept':' drafts kept')+' in this tab. Writing stopped. '+e.message+' ';
    if(remaining.length)status.append(button('Retry unfinished drafts',async()=>{
      if(drafting||active||!access.drafts)return;
      if(!current()||remaining.some(entry=>draftBarrier(entry.clip)||
         !sources().some(s=>s.clips.includes(entry.clip)&&(s.item?s.item.copy:file)===entry.source))){
        status.textContent='Review changed. Previous draft requests were not resent.';
        return;
      }
      if(confirm('Retry '+remaining.length+' unfinished sequence(s) with Claude? Requests may incur additional charges.'))
        await runAutoQueue(remaining);
    }));
  }finally{
    drafting=false;$('stopDrafts').hidden=true;update();
  }
}
$('stopDrafts').onclick=()=>{
  revision++;
  $('stopDrafts').hidden=true;
  $('autoStatus').textContent='Stopping. A request already sent may still be charged.';
};
function showFirstPass(){
  const list=$('firstPass');list.replaceChildren();
  for(const s of sources())for(const clip of s.clips){
    if(!clip.automatic||!clip.text||['Approved','Rejected'].includes(clip.state))continue;
    const row=document.createElement('p');
    const label=(batch.length?s.name+' · ':'')+clip.start.toFixed(1)+'–'+clip.end.toFixed(1)+'s';
    const jump=button(label,()=>goTo({clip,item:s.item},true));
    jump.disabled=drafting;
    row.append(jump,' '+clip.text);
    list.append(row);
  }
}
function citedFrames(refs,frames){
  if(!Array.isArray(refs)||refs.length>frames.length||
     refs.some(i=>!Number.isInteger(i)||i<1||i>frames.length))return [];
  const unique=[...new Set(refs)].sort((a,b)=>a-b);
  return unique.length>=2?unique.map(i=>frames[i-1].frame):[];
}
class MissingCitations extends Error {}
async function draftClip(clip,current,{described='',about='',source=file,name='Source video',automatic=false}={}){
    const frames=await capture(clip,source,automatic,!!described);
    if(!current())return false;
    const playback=support(clip);
    const samples=playback.markedFrames-playback.repeatedFrames;
    const result=await claude('moment',{frames,context:{
      clip:name,start:clip.start.toFixed(3),end:clip.end.toFixed(3),
      evidence:{identity:automatic?'Automated candidate, not scout verified':'Scout verified',samples,fps:clip.fps,
        ...playback,clock:clip.clockState,time_normalizedXY:frames.map(f=>f.xy),team:$('colour').value,jersey:$('number').value},
      ...(described?{note:described,described:true}:{}),
      ...(about?{about}:{}),
      categories:['Skating','Puck skills','Transition','Defence','Offence','Other']}});
    if(!current())return false;
    const citations=described?[]:citedFrames(result.frame_refs,frames);
    if(!automatic&&!described&&!citations.length)
      throw new MissingCitations('Draft withheld. Claude must cite at least two supplied frames. Your notes are unchanged.');
    clip.withheld=null;
    if(automatic){
      if(result.identity_supported!==true||!['high','medium'].includes(result.confidence))clip.withheld='identity';
      else if(!citations.length)clip.withheld='citations';
      if(clip.withheld)return true;
    }
    if(typeof result.what_he_does!=='string'||!result.what_he_does.trim())throw Error('Insufficient evidence for an observation.');
    clip.citations=citations;
    const read=automatic&&Number.isInteger(result.identity_frame)?frames[result.identity_frame-1]?.frame:null;
    clip.identityFrame=playback.numberReadFrames.includes(read)?read:null;
    clip.modelDraft=true;clip.fromDescription=!!described;clip.markerChanged=false;
    clip.automatic=automatic;
    clip.text=[result.what_he_does,result.why_it_matters,result.development_focus]
      .filter(x=>typeof x==='string'&&x.trim()).join(' ').slice(0,800);
    clip.detail=[result.suggested_tag,result.suggested_category,result.confidence,result.identity_check,
      ...(Array.isArray(result.cannot_assess)?result.cannot_assess:[])].filter(Boolean).join(' · ');
    clip.state='Claude draft · review required';
    if(described)clip.detail='Written from the scout’s description · '+clip.detail;
    if(selected===clip)$('note').value=clip.text;
    return true;
}
$('draftBatch').onclick=async()=>{
  const queue=batchCandidates();
  if(!access.drafts||drafting||!queue.length)return;
  video.pause();
  if(!confirm('Send up to six frames per sequence for '+queue.length+' Claude requests? Usage charges apply. Only sequences you ticked as the right player are sent. Suspected stopped clocks are skipped.'))return;
  const version=revision;
  const status=$('batchStatus');
  drafting=true;draftControls();
  let done=0,uncited=0;
  try{
    for(const entry of queue){
      status.textContent='Drafting '+(done+uncited+1)+' of '+queue.length;
      try{
        if(version!==revision || !await draftClip(entry.clip,()=>version===revision,{about:entry.about,source:entry.source,name:entry.name})){
          status.textContent='Paused after an edit. '+done+' drafts saved for review.';return;
        }
        done++;update();
      }catch(e){
        if(!(e instanceof MissingCitations))throw e;
        uncited++;
      }
    }
    status.textContent=done+(done===1?' draft ready. ':' drafts ready. ')+
      (uncited?uncited+' withheld for missing frame citations. ':'')+'Check each observation before approving.';
  }catch(e){status.textContent=done+' drafted. '+e.message;}
  finally{drafting=false;draftControls();}
};
$('suggest').onclick=async()=>{
  if(drafting||$('suggest').disabled||!access.drafts)return;
  video.pause();
  const replace=selected.markerChanged&&selected.modelDraft&&selected.text.trim();
  if(!confirm((replace?'Replace the previous draft using the corrected marker? ':'')+
      'Send up to six marked frames and tracking details from this verified sequence to Claude? Usage charges apply.'))return;
  const clip=selected, version=revision;
  drafting=true;draftControls();$('decision').textContent='Preparing evidence…';
  try{
    if(!await draftClip(clip,()=>version===revision&&selected===clip,{about:aboutNow(),name:nameNow()}))return;
    update();
  }catch(e){if(selected===clip&&version===revision)$('decision').textContent=e.message;}
  finally{drafting=false;draftControls();}
};
function repeatedSources(approved){
  const items=new Set(approved.map(e=>e.item).filter(Boolean));
  return new Set([...items].map(item=>item.similarTo||item)).size<items.size;
}
const repeatWarning='Some clips may show the same play. Check the linked video before counting separate examples.';
function reportGuard(approved){
  return sourceGuard(approved,c=>c.state==='Approved');
}
function sourceGuard(approved,eligible){
  const number=$('number').value,team=colour();
  const inputs=approved.map(({item,clip})=>({
    item,clip,analysis:item?item.analysis:lastR,source:item?item.copy:file,key:item?item.key:digest
  }));
  return ()=>number===$('number').value&&team===colour()&&inputs.every(({item,clip,analysis,source,key})=>
    source&&analysis&&key&&hashedFiles.get(source)===key&&analysis.source_key===key&&analysis.size===source.size&&
    analysis.number===number&&(analysis.colour??'white')===team&&eligible(clip)&&
    (item?batch.includes(item)&&item.copy===source&&item.analysis===analysis&&item.key===key:
      file===source&&lastR===analysis&&digest===key));
}
$('compose').onclick=async()=>{
  if(drafting||$('compose').disabled||!access.drafts)return;
  const approved=approvedAll();
  const current=reportGuard(approved);
  const stale=()=>{
    changed();
    $('reportStatus').textContent='The player or source video changed. Check the approved observations before drafting again.';
  };
  if(!current())return stale();
  const names=new Set(approved.map(e=>e.name));
  const overlap=repeatedSources(approved);
  if(!confirm((overlap?repeatWarning+' ':'')+'Send '+approved.length+' approved observations from '+names.size+' clip'+(names.size===1?'':'s')+' and their timestamps to Claude for a draft report? Usage charges apply.'))return;
  const version=revision;
  drafting=true;draftControls();$('reportStatus').textContent='Drafting from approved observations…';
  try{
    const draft=await claude('evidence_report',{scope:(names.size>1?names.size+' source videos':'Single source video')+'. Scout-verified intervals only.',
      moments:approved.map(entry=>{
        const note=reportObservation(entry);
        if(overlap&&entry.item)note.footageGroup=batch.indexOf(entry.item.similarTo||entry.item)+1;
        return note;
      })});
    if(version!==revision)return;
    if(!current())return stale();
    const fragment=document.createDocumentFragment();
    const heading=document.createElement('h3');
    heading.textContent='Draft interpretation';
    fragment.append(heading);
    for(const claim of draft.claims){
      const p=document.createElement('p');
      p.append(claim.kind.toUpperCase()+(claim.area&&claim.area!=='Overall'?' · '+claim.area:'')+' · '+claim.text+' ');
      if(!claim.refs.length)throw Error('Missing source reference.');
      const notes=document.createElement('details'),summary=document.createElement('summary');
      summary.textContent=claim.refs.length===1?'Compare with approved note':'Compare with approved notes';
      notes.append(summary);
      for(const ref of claim.refs){
        const entry=approved[ref-1];
        if(!Number.isInteger(ref)||!entry)throw Error('Invalid source reference.');
        appendEvidence(p,entry,names.size>1);
        const source=reportObservation(entry);
        const note=document.createElement('blockquote'),label=document.createElement('small');
        label.textContent=source.clip+' · '+reportTime(source.start)+'–'+reportTime(source.end)+
          (source.fromDescription?' · Scout description':source.citedSeconds?' · Frame-linked observation':' · Scout note');
        note.append(label,document.createElement('br'),source.text);
        notes.append(note);
      }
      fragment.append(p,notes);
    }
    $('claims').replaceChildren(fragment);
    $('claims').hidden=false;
    $('reportStatus').textContent='Claude draft · Check each source before use. '+(draft.sample_warning||'');
  }catch(e){if(version===revision)$('reportStatus').textContent=e.message;}
  finally{drafting=false;draftControls();}
};
function update(){
  showFirstPass();
  if(lastR)showRinkCues(lastR);
  draftControls();
  $('detail').textContent=selected.detail||'';
  const links=$('frameLinks');
  links.replaceChildren();
  if(selected.citations?.length&&selected.state!=='Rejected'){
    const read=selected.identityFrame;
    if(selected.automatic&&Number.isInteger(read)&&selected.points.some(p=>p.frame===read&&directRead(p))){
      links.append(button('Check jersey at '+(read/selected.fps).toFixed(3)+'s',()=>{
        video.pause();
        continuous=false;
        video.currentTime=(read+.5)/selected.fps;
      }),' ');
    }
    links.append('Draft evidence ');
    for(const frame of selected.citations){
      const time=frame/selected.fps;
      links.append(button(time.toFixed(3)+'s',()=>{
        video.pause();
        continuous=false;
        video.currentTime=(frame+.5)/selected.fps;
      }));
    }
  }
  $('decision').textContent=selected.state;
  $('editSequence').disabled=selected.state==='Rejected';
  syncPanel();
  $('approve').disabled=!selected.verified||!selected.text.trim();
  const all=approvedAll();
  $('print').disabled=!all.length;
  $('report').replaceChildren();
  clips.forEach((clip,i)=>{
    const b=$('clips').children[i];
    if(!b)return;
    b.setAttribute('aria-current',String(clip===selected));
    b.textContent=clock(clip.start)+(clip.state==='Approved'?' ✓':clip.state==='Rejected'?' ×':'');
  });
  if(all.length){
    const heading=document.createElement('h3');
    heading.textContent='Approved observations';
    const guide=document.createElement('small');
    guide.textContent='Frame counts describe tracking in each linked interval. Gaps can occur while a player is visible. These counts cannot establish ice time or performance.';
    if(repeatedSources(all))guide.textContent=repeatWarning+' '+guide.textContent;
    $('report').append(heading,guide);
  }
  const many=new Set(all.map(e=>e.name)).size>1;
  for(const e of all){
    const p=document.createElement('p');
    appendEvidence(p,e,many);
    const measured=document.createElement('small');
    measured.className='frameCounts';
    measured.textContent=trackingSummary(e.clip);
    if(e.clip.fromDescription)p.append(' · From scout description · ');
    p.append('  '+e.clip.text,measured);
    $('report').append(p);
  }
  drawOverview();
  if($('print').disabled)$('report').textContent='Approved observations and video timestamps will appear here.';
}
function goTo(entry,play){
  if(entry.item&&entry.item!==viewing)openItem(entry.item);
  const i=clips.indexOf(entry.clip);
  if(i<0)return;
  select(i,play);video.scrollIntoView({block:'center'});
}
function nextTodo(){
  const list=[];
  for(const s of sources())for(const clip of s.clips)list.push({clip,item:s.item});
  const here=list.findIndex(e=>e.clip===selected);
  for(let k=1;k<=list.length;k++){
    const e=list[(here+k)%list.length];
    if(e.clip.state!=='Approved'&&e.clip.state!=='Rejected')return goTo(e,true);
  }
  $('decision').textContent='Every sequence is approved or excluded. Draft the report below.';
}
$('nextTodo').onclick=()=>{video.pause();nextTodo();};
$('lookRight').onclick=()=>{
  video.pause();
  if(!selected||['Approved','Rejected'].includes(selected.state))return;
  const wrote=selected.text.trim()!=='';
  const recheck=selected.markerChanged&&!selected.verified;
  changed();selected.verified=true;$('verified').checked=true;
  if(!wrote||recheck){update();return;}
  selected.state='Approved';update();nextTodo();
};
function gapsOf(points,frames,fps,minimum=fps){
  const out=[];let end=0;
  for(const f of [...points.map(p=>p.frame).sort((a,b)=>a-b),frames]){
    if(f-end>=minimum)out.push({start:end/fps,end:f/fps});
    end=f+1;
  }
  return out;
}
function trackingBreakdown(r){
  // Count saved samples only. Playback interpolation and later edits are separate.
  const gaps=gapsOf(r.points,r.frames,r.fps,1);
  const seconds=n=>Number(n.toFixed(2))+'s';
  return {
    label:'AI positions on '+r.points.length+' of '+r.frames+' frames',
    intervals:gaps.map(g=>seconds(g.start)+'–'+seconds(g.end))
  };
}
// Screen-space evidence only. A pan cannot establish who is off camera.
function edgeGap(r,gap){
  const a=Math.round(gap.start*r.fps)-1,b=Math.round(gap.end*r.fps);
  if(r.manual||b-a-1<r.fps||(Array.isArray(r.cut_frames)?r.cut_frames:[]).some(f=>f>a-2&&f<=b+2))return '';
  const marks=r.points.filter(p=>(p.frame>=a-2&&p.frame<=a)||(p.frame>=b&&p.frame<=b+2));
  if(marks.length!==6||marks.some(p=>!['detector','zoom_detector','bidirectional_gap','bidirectional_flow'].includes(p.source)))return '';
  const [u,v,w,x,y,z]=marks;
  if(u.track_id!==v.track_id||v.track_id!==w.track_id||x.track_id!==y.track_id||y.track_id!==z.track_id)return '';
  for(const side of ['left','right']){
    const distance=p=>side==='left'?p.x:1-p.x;
    const toward=(p,q,t)=>distance(t)<=.06&&distance(p)>distance(q)&&distance(q)>distance(t)&&distance(p)-distance(t)>=.025;
    if(!toward(u,v,w))continue;
    if(toward(z,y,x))return side;
    // The centre of a clipped box moves slowly until both shoulders appear.
    const fourth=r.points.find(p=>p.frame===b+3);
    if(fourth&&fourth.track_id===x.track_id&&!(r.cut_frames||[]).includes(b+3)&&
       ['detector','zoom_detector','bidirectional_gap','bidirectional_flow'].includes(fourth.source)&&
       distance(z)>distance(y)&&toward(fourth,z,x)&&distance(y)>distance(x))return side;
  }
  return '';
}
function replayReturn(item,end,lead=.5){
  if(drafting||active)return;
  if(item&&item!==viewing)openItem(item);
  if(item&&item!==viewing)return;
  setMarking(false);
  continuous=true;
  skipGaps.checked=false;
  video.currentTime=Math.max(0,end-lead);
  video.play().catch(()=>{});
}
function markGap(item,start){
  if(drafting||active)return;
  if(item&&item!==viewing)openItem(item);
  video.currentTime=start;
  setMarking(true);
}
function untrackedEnding(r){
  if(r.manual||!r.points.length)return null;
  const start=r.points.reduce((f,p)=>Math.max(f,p.frame+1),0);
  return r.frames-start>=r.fps*.25 ? start/r.fps : null;
}
function reviewableReads(list){
  const ready=autoCandidates(list);
  if(ready.length)return ready.sort((a,b)=>a.start-b.start);
  // Isolated reads remain useful for review. Never send them to the draft queue.
  if(list.some(c=>c.text||c.state!=='Pending'||c.markerChanged))return [];
  return list.filter(c=>c.points.some(directRead)&&!c.points.some(p=>p.source==='scout_mark'))
    .sort((a,b)=>support(b).numberReadCount-support(a).numberReadCount||(b.end-b.start)-(a.end-a.start))
    .slice(0,3).sort((a,b)=>a.start-b.start);
}
function measuredSequence(c,offset){
  const time=f=>reportTime(offset+f/c.fps);
  const reads=support(c).numberReadFrames;
  const timing=reads.length===1?'One jersey read at '+time(reads[0])+'.':'Jersey reads span '+time(reads[0])+'–'+time(reads.at(-1))+'.';
  if(draftBarrier(c))return timing+' '+draftBarrier(c);
  if(!c.transition)return timing;
  const [,first,,second]=c.transition;
  return 'Possible blue-line crossings at '+time(first)+' and '+time(second)+
    ' ('+((second-first)/c.fps).toFixed(2)+' s apart). Puck possession is unverified. '+timing;
}
function measurementDownload(s,r,lamp){
  const entries=reviewableReads(s.clips).map(clip=>({...s,clip}));
  const el=document.createElement('div'),msg=document.createElement('small');
  msg.setAttribute('role','status');
  const save=button('Save tracking evidence with video',async()=>{
    if(exporting||active||drafting)return;
    const src=s.item?s.item.copy:file,version=revision;
    const valid=sourceGuard(entries,c=>!c.markerChanged&&reviewableReads(s.clips).includes(c));
    const current=()=>version===revision&&valid()&&sources().some(other=>
      other.item===s.item&&entries.every(e=>other.clips.includes(e.clip)));
    if(!current()){msg.textContent='Check the player and source clip before saving.';return;}
    if(src.size>32000000){msg.textContent='Embedded video supports clips up to 32 MB.';return;}
    if(!confirm('Include the entire clip and its audio in a private HTML file? Anyone with the file can view it. This saves unverified tracking evidence only.'))return;
    exporting=true;save.disabled=true;syncEvidenceControls();
    msg.textContent='Preparing video…';
    try{
      const notes=entries.map(e=>{
        const c=e.clip,range=reportSource(e),offset=range.start-c.start;
        const frames=[...new Set([...(c.transition||[]),...support(c).numberReadFrames])].sort((a,b)=>a-b);
        return {source:0,fps:c.fps,start:c.start,end:c.end,
          label:range.clip+' · '+reportTime(range.start)+'–'+reportTime(range.end),
          text:measuredSequence(c,offset),stats:trackingSummary(c),
          refs:frames.map(frame=>({frame,label:reportTime(offset+frame/c.fps)})),
          points:offlinePoints(c)};
      });
      if(lamp){
        const range=reportSource(entries[0]),offset=range.start-entries[0].clip.start;
        const t=lamp.start_frame/r.fps,label=reportTime(offset+t);
        notes.push({source:0,fps:r.fps,start:Math.max(0,t-3),end:Math.min(t+2,r.frames/r.fps),
          label:range.clip+' · '+label,text:'Red light detected. Goal and scorer unverified.',
          stats:'Scene only · No player attribution',points:{},refs:[{frame:lamp.start_frame,label}]});
      }
      const videos=[await encodeClip(src)];
      if(!current())throw Error('Review changed. Save the current evidence again.');
      const full=offlineTracking(s.clips,r);
      saveOffline({title:colour()+' #'+r.number+' · Tracking evidence',notes,videos,measured:true,full},'-tracking');
      msg.textContent='Open the downloaded HTML in a browser. Keep it private.';
    }catch(e){msg.textContent=e.message;}
    finally{exporting=false;save.disabled=false;syncEvidenceControls();}
  });
  save.className='saveMeasurements';
  el.append(save,' ',msg);
  return el;
}
function jerseyEvidence(source){
  // Surface the strongest undrafted intervals even when writing is offline.
  const candidates=reviewableReads(source.clips);
  if(!candidates.length)return null;
  const panel=document.createElement('div');
  panel.className='jerseyEvidence';
  panel.append('Check jersey reads · '+source.name+' · Identity needs review');
  if(candidates.every(draftBarrier)){
    panel.append(' · No automatic observation. ');
    if(candidates.length>1)panel.append('Reads from separate sequences cannot establish one continuous track.');
  }
  for(const clip of candidates){
    const entry={clip,item:source.item,name:source.name};
    const range=reportSource(entry);
    const offset=range.start-clip.start;
    const row=document.createElement('p');
    const play=button('Replay '+reportTime(range.start)+'–'+reportTime(range.end),()=>{
      if(!active&&!drafting)goTo(entry,true);
    });
    row.append(play,' ',measuredSequence(clip,offset),' ',trackingSummary(clip),' · Pause on a read ');
    for(const frame of support(clip).numberReadFrames){
      row.append(button(reportTime(offset+frame/clip.fps),()=>{
        if(active||drafting)return;
        goTo(entry,false);
        if(selected!==clip)return;
        continuous=false;
        video.pause();
        video.currentTime=(frame+.5)/clip.fps;
      }));
    }
    panel.append(row);
  }
  return panel;
}
function drawOverview(){
  const rows=[];
  for(const s of sources()){
    const r=s.item?s.item.analysis:lastR;
    if(!r||r===archive||r.frames/r.fps>30.1)continue;
    const gaps=gapsOf(s.clips.flatMap(c=>c.points),r.frames,r.fps);
    const row=document.createElement('p');
    row.append(s.name+' · '+s.clips.length+' sequence'+(s.clips.length===1?'':'s')+' · '+
      s.clips.filter(c=>c.state==='Approved').length+' approved'+(gaps.length?' · No marker: ':''));
    for(const g of gaps){
      const edge=edgeGap(r,g);
      const time=g.start.toFixed(1)+'–'+g.end.toFixed(1)+'s';
      if(edge){
        row.append(time+' · Tracking ends and resumes at the '+edge+' edge. ',
          button('Replay return at '+g.end.toFixed(1)+'s',()=>replayReturn(s.item,g.end)),' ');
      }else row.append(button('Mark '+time,()=>markGap(s.item,g.start)),' ');
    }
    if(r.manual){rows.push(row);continue;}
    const lamp=Array.isArray(r.review_cues)&&r.review_cues.slice(0,12).find(q=>
      q?.kind==='red_light'&&Number.isInteger(q.start_frame)&&Number.isInteger(q.end_frame)&&
      q.start_frame>=0&&q.end_frame<r.frames&&q.end_frame-q.start_frame===Math.ceil(.4*r.fps));
    if(lamp){
      const onset=lamp.start_frame/r.fps;
      row.append(' · ',button('Replay red light at '+onset.toFixed(1)+'s',()=>replayReturn(s.item,onset,3)),
        ' · Goal and scorer unverified.');
    }
    const ending=untrackedEnding(r);
    if(ending!==null){
      row.append(' · AI tracking ends at '+Number(ending.toFixed(2))+'s. ',
        r.ending_conflict_frame===Math.round(ending*r.fps)
          ? 'The next two jersey reads disagree with #'+r.number+'. Identity uncertain. ' : '',
        button('Replay ending',()=>replayReturn(s.item,ending,5)));
    }
    const stats=trackingBreakdown(r);
    const details=document.createElement('details'),summary=document.createElement('summary');
    summary.textContent=stats.label;
    details.append(summary,'Counts include motion estimates, exclude manual edits and do not measure identity accuracy.');
    if(stats.intervals.length)details.append(' No saved position at '+stats.intervals.join(', ')+'.');
    const evidence=jerseyEvidence(s);
    if(evidence)rows.push(evidence,measurementDownload(s,r,lamp));
    rows.push(row,details);
  }
  $('overview').replaceChildren(...rows);
  syncEvidenceControls();
}
$('verified').onchange=$('note').oninput=()=>{
  if(selected.text!==$('note').value){
    selected.citations=[];selected.identityFrame=null;
    selected.automatic=false;selected.modelDraft=false;selected.fromDescription=false;
    selected.detail='';
    selected.withheld=selected.skipped=null;
  }
  video.pause();changed();selected.text=$('note').value;selected.verified=$('verified').checked;selected.state='Pending';update();
};
$('approve').onclick=()=>{changed();selected.state='Approved';update();};
$('reject').onclick=()=>{changed();selected.state='Rejected';selected.verified=$('verified').checked=false;$('marker').hidden=true;update();};
// Serialized into a standalone private document. Keep this function self-contained.
function playOfflineReport(){
  const report=JSON.parse(document.getElementById('data').textContent);
  document.querySelector('h1').textContent=report.title;
  const video=document.querySelector('video'),marker=document.querySelector('i');
  const message=document.querySelector('#status');
  let current,source,selection=0,skip;
  function paint(t){
    marker.hidden=true;
    if(!current||video.seeking)return;
    const raw=t*current.fps;
    const frame=Math.abs(raw-Math.round(raw))<.001?Math.round(raw):Math.floor(raw);
    const point=current.points[frame];
    if(!point)return;
    marker.style.left=point[0]*100+'%';
    marker.style.top=point[1]*100+'%';
    marker.style.borderStyle=point[2]?'dashed':'solid';
    marker.hidden=false;
  }
  let playback=0;
  function sync(){
    const epoch=++playback;
    if(!video.requestVideoFrameCallback||video.paused||video.seeking)return;
    const tick=(_,frame)=>{
      if(epoch!==playback||!current||video.seeking)return;
      if(frame.mediaTime>=current.end)video.pause();
      paint(frame.mediaTime);
      if(!video.paused)video.requestVideoFrameCallback(tick);
    };
    video.requestVideoFrameCallback(tick);
  }
  video.onplay=sync;
  video.onseeking=()=>{playback++;marker.hidden=true;};
  video.onseeked=()=>{paint(video.currentTime);sync();};
  video.ontimeupdate=()=>{
    if(skip?.checked&&current===report.full&&!video.paused&&!video.seeking){
      const gap=current.gaps.find(([a,b])=>a>0&&b/current.fps<current.end&&
        b-a>=current.fps&&video.currentTime>=a/current.fps&&video.currentTime<b/current.fps);
      if(gap){marker.hidden=true;video.currentTime=gap[1]/current.fps;return;}
    }
    if(!video.requestVideoFrameCallback)paint(video.currentTime);
    if(current&&!video.paused&&video.currentTime>=current.end)video.pause();
  };
  video.onerror=()=>{message.textContent='This browser could not decode the embedded video.'};
  function open(note,frame){
    const id=++selection;
    playback++;
    video.pause();marker.hidden=true;current=note;
    message.textContent=note.label;
    const seek=()=>{
      if(id!==selection)return;
      video.currentTime=frame==null?note.start:(frame+.5)/note.fps;
      if(frame==null)video.play().catch(()=>{if(id===selection)message.textContent='Press Play to start the clip.'});
    };
    video.onloadedmetadata=null;
    if(source!==note.source){
      source=note.source;
      video.src='data:video/mp4;base64,'+report.videos[source];
    }
    if(video.readyState>=1)seek();
    else video.onloadedmetadata=seek;
  }
  if(report.measured&&report.full){
    const full=report.full,controls=document.querySelector('#tracking');
    const add=(text,action)=>{
      const button=document.createElement('button');
      button.textContent=text;button.onclick=action;controls.append(button);
    };
    add('Play full clip',()=>open(full));
    if(full.gaps.some(([a,b])=>a>0&&b/full.fps<full.end&&b-a>=full.fps)){
      const label=document.createElement('label');
      skip=document.createElement('input');skip.type='checkbox';
      label.append(skip,' Skip marker gaps of 1 second or more in full clip');
      controls.append(label);
    }
    if(full.gaps.length){
      let index=-1;
      add('Next marker gap',()=>{
        if(skip)skip.checked=false;
        index=(index+1)%full.gaps.length;
        const [a,b]=full.gaps[index];
        open(full,a);
        message.textContent='Marker gap '+(index+1)+' of '+full.gaps.length+
          ' · '+(a/full.fps).toFixed(2)+'–'+(b/full.fps).toFixed(2)+'s in clip · Identity unverified';
      });
    }
  }
  for(const note of report.notes){
    const card=document.createElement('article');
    const add=(tag,text)=>{
      const el=document.createElement(tag);el.textContent=text;card.append(el);return el;
    };
    add('small',note.label);
    add('p',note.text);
    add('button','Replay interval').onclick=()=>open(note);
    for(const ref of note.refs)add('button',ref.label).onclick=()=>open(note,ref.frame);
    add('small',note.stats);
    document.querySelector('aside').append(card);
  }
  open(report.notes[0],Math.round(report.notes[0].start*report.notes[0].fps));
}
function offlineDocument(data){
  const safe=JSON.stringify(data).replaceAll('<','\\u003c');
  return `<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; media-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Puck Bunker · Private review</title>
<style>
body{background:#101820;color:#edf4fe;font:16px/1.5 system-ui;max-width:1280px;margin:auto;padding:3vw}
main{display:grid;grid-template-columns:1.5fr 1fr;gap:3vw}section{position:sticky;top:1rem;align-self:start}
div{position:relative}video{display:block;width:100%;background:black}
i{position:absolute;width:9%;aspect-ratio:1;border:3px solid #ffbf21;border-radius:50%;transform:translate(-50%,-50%);pointer-events:none}
article{border-top:1px solid #455361;padding:1em 0;overflow-wrap:anywhere}
small{display:block;color:#becdda}header{color:#e4bc81;letter-spacing:.1em;font-weight:bold}
button{background:#e4bc81;color:#101820;border:0;border-radius:4px;padding:.7em;font-weight:bold;margin:0 .5em .8em 0;cursor:pointer}
@media(max-width:760px){main{display:block}section{position:static}}
</style><header>PUCK BUNKER · PRIVATE REVIEW</header><h1></h1>
<main><section><div><video playsinline controls muted></video><i hidden></i></div>
<p id="status"></p><nav id="tracking"></nav><small>${data.measured?'Unverified tracking only. No scouting grades or approved observations.':'Approved observations only.'} Dashed circles indicate estimated positions. Missing markers do not establish player absence. Frame counts describe tracking, not ice time.</small></section><aside></aside></main>
<script type="application/json" id="data">${safe}</script><script>(${playOfflineReport.toString()})();</script></html>`;
}
function offlineTracking(list,r){
  // Never bring rejected markers, scout taps or corrected positions back into a raw replay.
  const points=list.filter(c=>c.state!=='Rejected'&&!c.markerChanged)
    .flatMap(c=>c.points.filter(p=>p.source!=='scout_mark'));
  const gaps=gapsOf(points,r.frames,r.fps,1);
  return {source:0,fps:r.fps,start:0,end:r.frames/r.fps,points:offlinePoints({points}),
    label:'Full clip · '+points.length+' of '+r.frames+' frames marked · Identity unverified',
    gaps:gaps.map(g=>[Math.round(g.start*r.fps),Math.round(g.end*r.fps)])};
}
function offlinePoints(c){
  return Object.fromEntries(c.points.map(p=>[p.frame,[p.x,p.y,['bidirectional_gap','bidirectional_flow'].includes(p.source)]]));
}
function saveOffline(data,suffix=''){
    const html=offlineDocument(data);
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob([html],{type:'text/html;charset=utf-8'}));
    a.download='PuckBunker-'+colour()+'-'+$('number').value+suffix+'.html';
    a.click();setTimeout(()=>URL.revokeObjectURL(a.href),60000);
}
let exporting=false;
$('offlineReport').onclick=async()=>{
  const approved=approvedAll();
  if(!approved.length||active||drafting||exporting)return;
  const status=$('exportStatus'),current=reportGuard(approved),version=revision;
  const files=[...new Set(approved.map(e=>e.item?e.item.copy:file))];
  if(!current()){status.textContent='Check the player and source files before exporting.';return;}
  if(files.reduce((n,f)=>n+f.size,0)>32000000||approved.some(e=>{
    const r=e.item?e.item.analysis:lastR;
    return r.frames/r.fps>30.1;
  })){
    status.textContent='Offline video reports support short clips up to 30 seconds and 32 MB combined. Use Print / Save PDF for longer reviews.';
    return;
  }
  if(!confirm('Save approved observations with '+files.length+' complete video clip(s), including any audio and footage outside approved intervals? Anyone with the HTML file can view them.'))return;
  exporting=true;$('offlineReport').disabled=true;
  status.textContent='Preparing private report…';
  try{
    const title=$('title').textContent+' · Approved observations';
    const overlap=repeatedSources(approved);
    const notes=approved.map(e=>{
      const c=e.clip,m=reportObservation(e);
      return {source:files.indexOf(e.item?e.item.copy:file),fps:c.fps,start:c.start,end:c.end,
        label:m.clip+' · '+reportTime(m.start)+'–'+reportTime(m.end),text:m.text,
        stats:(overlap?repeatWarning+' ':'')+(m.fromDescription?'Scout description · ':'')+trackingSummary(c),
        refs:(m.citedSeconds||[]).map((t,i)=>({label:reportTime(t),frame:c.citations[i]})),
        points:offlinePoints(c)};
    });
    const videos=[];
    for(const f of files)videos.push(await encodeClip(f));
    if(version!==revision||!current())throw Error('Review changed. Export again with the current observations.');
    saveOffline({title,notes,videos});
    status.textContent='Open the downloaded HTML in a browser. Keep the file private.';
  }catch(e){status.textContent=e.message;}
  finally{exporting=false;syncEvidenceControls();}
};
$('print').onclick=()=>window.print();
$('reset').onclick=()=>{if(confirm('Leave this review? Unsaved edits will be lost.'))location.reload();};
$('save').onclick=async()=>{
  try{
    const url=URL.createObjectURL(gpuReel||await (await request('/engine/jobs/'+job+'/review.mp4')).blob());
    const a=document.createElement('a');a.href=url;a.download=(viewing?viewing.sourceName.slice(0,-4)+'-':'')+colour()+'-'+$('number').value+'.mp4';a.click();
    setTimeout(()=>URL.revokeObjectURL(url),60000);
  }catch(e){$('decision').textContent=e.message;}
};
let marking=false;
function setMarking(on){
  if(on)skipGaps.checked=false;
  marking=!!on&&!!file;
  $('markPad').hidden=!marking;
  $('screen').classList.toggle('marking',marking);
  $('markMode').textContent=marking?'Done marking':'Mark him here';
  $('markHelp').textContent=marking?'Pause on a frame and tap him. The video steps ahead half a second after each tap. Tap at least three frames for Claude.':'';
  if(marking)video.pause();
}
$('markMode').onclick=()=>setMarking(!marking);
video.addEventListener('play',()=>{if(marking)setMarking(false);});
function addMark(t,x,y){
  const fps=lastR.fps;
  const last=Math.max(0,Math.ceil((video.duration||t)*fps)-1);
  const frame=Math.min(last,Math.max(0,Math.floor(t*fps+1e-3)));
  const point={frame,t:frame/fps,x:+x.toFixed(4),y:+y.toFixed(4),read:false,source:'scout_mark',track_id:'scout'};
  let clip=clips.find(c=>c.scout&&point.t>=c.start-.75&&point.t<=c.end+.75)||
    clips.find(c=>point.t>=c.start&&point.t<c.end);
  if(!clip){
    clip={group:-1,fps,start:point.t,end:(frame+1)/fps,points:[],title:'Scout-marked sequence',text:'',
      verified:false,state:'Pending',scout:true};
    clips.push(clip);
  }
  const at=clip.points.findIndex(p=>p.frame>=frame);
  if(at>=0&&clip.points[at].frame===frame)clip.points[at]=point;
  else if(at<0)clip.points.push(point);
  else clip.points.splice(at,0,point);
  clip.start=Math.min(clip.start,point.t);
  clip.end=Math.max(clip.end,(frame+1)/fps);
  // Changing the player position invalidates verification and old evidence.
  // Retain the note, including any scout edits, until explicitly replaced.
  clip.markerChanged=!!(clip.markerChanged||clip.verified||clip.text.trim());
  clip.verified=false;clip.automatic=false;clip.skipped=clip.withheld=null;
  clip.state='Pending';clip.detail='';clip.citations=[];clip.identityFrame=null;
  clips.sort((a,b)=>a.start-b.start);
  $('clips').replaceChildren(...clips.map((c,i)=>button(clock(c.start),()=>select(i,true))));
  changed();
  select(clips.indexOf(clip),false,false,true);
  $('decision').textContent='Marked at '+clock(point.t)+'. '+clip.points.filter(p=>p.source==='scout_mark').length+' tapped frame(s) in this sequence.';
  video.currentTime=Math.min(Math.max(0,video.duration-.05),t+.5);
}
$('markPad').onclick=e=>{
  if(!marking)return;
  const box=video.getBoundingClientRect();
  const x=(e.clientX-box.left)/box.width,y=(e.clientY-box.top)/box.height;
  if(x<0||x>1||y<0||y>1)return;
  addMark(video.currentTime,x,y);
};
$('describe').oninput=()=>{if(selected){selected.described=$('describe').value;draftControls();}};
$('describeGo').onclick=async()=>{
  if(drafting||$('describeGo').disabled||!access.drafts)return;
  video.pause();
  if(!confirm('Send up to six marked frames and your one-line description to Claude? Usage charges apply.'))return;
  const clip=selected,version=revision,text=$('describe').value.trim();
  drafting=true;draftControls();$('decision').textContent='Preparing evidence…';
  try{
    if(!await draftClip(clip,()=>version===revision&&selected===clip,{described:text,about:aboutNow(),name:nameNow()}))return;
    update();
  }catch(e){if(selected===clip&&version===revision)$('decision').textContent=e.message;}
  finally{drafting=false;draftControls();}
};
// Display only. Never add inferred samples to the evidence, OCR or reports.
function shortMarkerGap(points,right,fps){
  const before=points[right-2],a=points[right-1],b=points[right],after=points[right+1];
  if(!before||!after||a.track_id==null||b.frame-a.frame<2||
     (b.frame-a.frame)/fps>.21)return false;
  if([before,a,b,after].some(p=>p.track_id!==a.track_id||
     (p.source&&!['detector','bidirectional_flow'].includes(p.source))))return false;
  const left=a.frame-before.frame,rightSpan=after.frame-b.frame;
  if(left<=0||rightSpan<=0||Math.max(left,rightSpan)/fps>.21)return false;
  // Require the two independent motion estimates to agree in screen space.
  const span=b.frame-a.frame;
  const dx=b.x-a.x,dy=b.y-a.y;
  if(Math.hypot(dx,dy)>.08)return false;
  const error=(p,q,n)=>Math.hypot(dx-(q.x-p.x)*span/n,dy-(q.y-p.y)*span/n);
  return error(before,a,left)<=.018&&error(b,after,rightSpan)<=.018;
}
function overlay(mediaTime=video.currentTime){
  if(!selected)return;
  // MP4 timestamps may land a few microseconds either side of a frame boundary.
  const frame=mediaTime*selected.fps;
  const t=Math.abs(frame-Math.round(frame))<.001?Math.round(frame)/selected.fps:mediaTime;
  const marker=$('marker');
  if(continuous){
    if(t<selected.start||t>=selected.end){
      const next=clips.findIndex(c=>t>=c.start&&t<c.end);
      if(next<0){
        marker.hidden=true;
        // Keep the old dashed playback estimate separate from both evidence sequences.
        const i=clips.findIndex(c=>c.start>t);
        const left=clips[i-1],right=clips[i];
        if(!left||!right?.displayGap||left.end>t||left.markerChanged||right.markerChanged||
           left.state==='Rejected'||right.state==='Rejected'||left.points.length<2||right.points.length<2)return;
        const flank=[...left.points.slice(-2),...right.points.slice(0,2)];
        if(!shortMarkerGap(flank,2,left.fps))return;
        const [,a,b]=flank;
        const f=(t-a.t)/(b.t-a.t);
        marker.style.left=100*(a.x+f*(b.x-a.x))+'%';
        marker.style.top=100*(a.y+f*(b.y-a.y))+'%';
        marker.style.borderStyle='dashed';
        marker.hidden=false;
        return;
      }
      select(next,false,true);
    }
  }else if(!video.paused&&t>=selected.end)video.pause();
  const points=selected.points;
  let lo=0,hi=points.length;
  while(lo<hi){
    const mid=(lo+hi)>>>1;
    if(points[mid].t<=t)lo=mid+1;else hi=mid;
  }
  const a=points[lo-1],b=points[lo];
  marker.hidden=true;
  if(selected.state==='Rejected'||!a||t>=selected.end)return;
  // Taps by the scout show only on the tapped frame, or dashed between two taps under 0.75 s apart.
  const bridge=b&&a.source==='scout_mark'&&b.source==='scout_mark'&&b.t-a.t<=.75;
  const missing=t>=(a.frame+1)/selected.fps;
  const estimate=missing&&b&&shortMarkerGap(points,lo,selected.fps);
  if(missing&&!bridge&&!estimate)return;
  const f=(bridge||estimate)?(t-a.t)/(b.t-a.t):b && a.track_id===b.track_id && b.frame===a.frame+1?(t-a.t)/(b.t-a.t):0;
  marker.style.left=100*(a.x+f*((b||a).x-a.x))+'%';
  marker.style.top=100*(a.y+f*((b||a).y-a.y))+'%';
  marker.style.borderStyle=estimate||['bidirectional_gap','bidirectional_flow'].includes(a.source)||(bridge&&missing)?'dashed':'';
  marker.hidden=false;
}
// Use the frame the browser presents, even when decoding drops frames.
let overlayEpoch=0;
function syncOverlay(){
  const epoch=++overlayEpoch;
  const tick=(_,metadata)=>{
    if(epoch!==overlayEpoch||video.seeking)return;
    overlay(metadata?.mediaTime??video.currentTime);
    if(!video.paused&&epoch===overlayEpoch)schedule();
  };
  function schedule(){
    if(video.requestVideoFrameCallback)video.requestVideoFrameCallback(tick);
    else requestAnimationFrame(tick);
  }
  if(!video.seeking)schedule();
}
video.onseeking=video.onemptied=()=>{
  overlayEpoch++;
  $('marker').hidden=true;
};
video.onseeked=()=>{
  overlay();
  if(!video.paused)syncOverlay();
};
video.onplay=()=>{
  if(!continuous&&selected&&video.currentTime>=selected.end)video.currentTime=selected.start;
  syncOverlay();
};

let editorReady;
async function openTools(withVideo,sequence=null){
  const frame=$('editor');
  video.pause();
  $('scouting').hidden=true;
  $('editing').hidden=false;
  $('tools').textContent='← Back to scouting';
  window.scrollTo(0,0);
  $('useNote').hidden=true;
  $('editStatus').textContent='Opening editing tools…';
  if(!editorReady){
    editorReady=new Promise((resolve,reject)=>{
      frame.onload=()=>frame.contentWindow.studioReady ? resolve(frame.contentWindow.studioReady) : reject(Error('Editor unavailable. Please reload.'));
      frame.src='studio-editor.html';
    });
  }
  try{
    const launched=await editorReady;
    $('editStatus').textContent='';
    if(!launched||$('editing').hidden)return;
    const editor=frame.contentWindow;
    editor.dispatchEvent(new Event('resize'));
    if(withVideo&&file){
      const opened=await editor.openStudioClip(file,{name:$('player').value.trim(),number:$('number').value,colour:colour()},sequence,video.currentTime);
      if(typeof opened==='function'&&sequence===selected){
        $('editStatus').textContent='Video edits stay in this project. Bring the note back when ready.';
        $('useNote').hidden=false;
        $('useNote').onclick=()=>{
          try{
            const text=opened();
            if(!text.trim()||text.length>800)throw Error('Use a note between 1 and 800 characters.');
            if(sequence!==selected||drafting)throw Error('Return to your review and reopen the sequence.');
            if(text!==selected.text){
              $('note').value=text;
              $('verified').checked=false;
              $('note').dispatchEvent(new Event('input'));
            }
            $('tools').click();
            $('note').focus();
          }catch(err){$('editStatus').textContent=err.message;}
        };
      }
    }
  }catch(e){$('editStatus').textContent=e.message;}
}
$('tools').onclick=()=>{
  if($('editing').hidden)return openTools(!!file&&!active,selected?.state==='Rejected'?null:selected);
  $('editor').contentDocument?.querySelector('video')?.pause();
  $('editing').hidden=true;
  $('scouting').hidden=false;
  $('tools').textContent='Editing Tools';
  if(selected)$('screen').scrollIntoView({block:'center'});
};

$('editSequence').onclick=()=>openTools(true,selected);
init();
