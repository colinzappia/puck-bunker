'use strict';
const byId = id => document.getElementById(id);
const headers = {Authorization:'Bearer '+location.hash.slice(1)};
const file = byId('game'), start = byId('start');
let waiting = false;
function available() { start.disabled = !waiting || !file.files.length; }
file.onchange = available;
async function download(name, label) {
  const button = document.createElement('button');
  button.textContent = label;
  button.onclick = async () => {
    button.disabled = true;
    try {
      const response = await fetch('/'+name, {headers});
      if (!response.ok) throw Error();
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement('a');
      link.href = url; link.download = name; link.click();
      setTimeout(()=>URL.revokeObjectURL(url), 60000);
    } catch {
      byId('summary').textContent = 'Open the result directly from the private job folder.';
    } finally { button.disabled = false; }
  };
  byId('files').append(button);
}
async function statusCheck() {
  try {
    const response = await fetch('/status', {headers});
    if (!response.ok) throw Error();
    const job = await response.json();
    byId('player').textContent = 'White and blue · #'+job.number+' · CPU analysis';
    waiting = job.status==='waiting'; available();
    file.disabled = !waiting;
    const titles = {waiting:'Choose one recording', uploading:'Copying game…',
      processing:'Analysing game…', complete:job.frames?'Ready for review':'Identity unresolved',
      failed:'Analysis stopped'};
    byId('status').textContent = titles[job.status];
    const stages = {person:'Player detection',dense:'Motion checks',digits:'Number search',
      redetected:'Player recovery',studio:'Studio file'};
    byId('stages').textContent = job.stages.map(k=>stages[k]+' ✓').join('  ·  ');
    if (job.status==='complete') {
      byId('summary').textContent = job.frames
        ? job.frames+' highlighted frames across '+job.groups+' review groups. Link the original game in Studio and import studio.json.'
        : 'No supported frames. This does not establish that the player was absent.';
      download('studio.json','Studio JSON');
      if (job.frames) {
        download('review.mp4','Review reel');
        download('sources.json','Source frames');
      }
    } else if (job.status==='failed') {
      byId('summary').textContent = 'Check the local worker log and available storage.';
    } else if (!waiting) setTimeout(statusCheck, 3000);
  } catch { byId('status').textContent = 'Open the private link printed by the running worker.'; }
}
start.onclick = async () => {
  const video = file.files[0];
  if (!video || !waiting) return;
  waiting=false; start.disabled=true; file.disabled=true;
  byId('status').textContent = 'Copying game…';
  try {
    const response = await fetch('/game',{method:'POST',
      headers:{...headers,'X-File-Name':encodeURIComponent(video.name)},body:video});
    if (!response.ok) throw Error();
    await statusCheck();
  } catch {
    byId('status').textContent = 'Upload failed. Check file format, storage and worker status.';
    file.disabled=false;waiting=true;available();
  }
};
statusCheck();
