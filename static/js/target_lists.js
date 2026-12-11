'use strict';
// Separate permanent lists, loaded from the authenticated account; no localStorage names.
document.addEventListener('DOMContentLoaded',()=>{
  const el=id=>document.getElementById(id);
  if(!el('targetLists'))return;
  let data={airlines:[],agencies:[]}, ready=false, pending=false;
  const category=()=>el('targetCategory').value;
  const selected=()=>data[category()];
  const say=(text,error=false)=>{el('targetStatus').textContent=text;el('targetStatus').classList.toggle('error',error);};
  function sync(){
    const locked=pending||busy;
    for(const id of ['targetCategory','targetImport','targetFile','targetSearch','targetRefresh'])el(id).disabled=locked;
    for(const id of ['targetUse','targetClear'])el(id).disabled=locked||!ready||!selected().length;
    for(const id of ['targetUseBoth','targetClearBoth'])el(id).disabled=locked||!ready||!(data.airlines.length+data.agencies.length);
    el('targetSave').disabled=locked||!ready||!el('targetImport').value.trim();
    el('targetSaveCurrent').disabled=locked||!ready||!el('airlines').value.trim();
    el('targetNameList').querySelectorAll('button').forEach(b=>b.disabled=locked||!ready);
  }
  async function api(path='',method='GET',body){
    const options={method,credentials:'same-origin',cache:'no-store'};
    if(body!==undefined){options.headers={'Content-Type':'application/json'};options.body=JSON.stringify(body);}
    const r=await fetch('/api/target-lists'+path,options);const json=await r.json().catch(()=>({}));
    if(r.status===401)location.href='/login';
    if(!r.ok)throw Error(json.error||'Could not load saved names. Try again.');
    data=json.lists;ready=true;render();return json;
  }
  async function work(task){
    if(pending||busy)return;
    // Share the workspace busy lock so imports/deletions cannot overlap generation.
    await run(async()=>{pending=true;sync();try{await task();}catch(e){say(e.message||String(e),true);}finally{pending=false;sync();}});
    sync();
  }
  function render(){
    el('targetSavedCounts').textContent=`${data.airlines.length} airlines · ${data.agencies.length} agencies`;
    const list=el('targetNameList'), search=el('targetSearch').value.trim().toLocaleLowerCase();list.replaceChildren();
    const rows=selected().filter(x=>x.name.toLocaleLowerCase().includes(search));
    for(const row of rows){
      const item=document.createElement('div');item.className='target-name-row';
      const name=document.createElement('span');name.textContent=row.name;
      const button=document.createElement('button');button.type='button';button.textContent='Remove';button.className='target-danger';button.setAttribute('aria-label','Remove '+row.name);
      const group=category();button.onclick=()=>work(async()=>{await api('/'+group+'/'+encodeURIComponent(row.id),'DELETE');say('Removed '+row.name+'.');});
      item.append(name,button);list.append(item);
    }
    if(!rows.length){const p=document.createElement('p');p.className='hint';p.textContent=search?'No matching names.':'No saved names in this list.';list.append(p);}
    sync();
  }
  function use(names){
    const unique=new Map();for(const name of names){const key=name.normalize('NFKC').toLocaleLowerCase();if(!unique.has(key))unique.set(key,name);}
    const next=[...unique.values()];if(next.length>500){say('Combined list exceeds 500 names. Use one list or remove some names.',true);return;}
    if(!next.length)return;
    const input=el('airlines'), value=next.join('\n');
    if(input.value.trim()&&input.value.trim()!==value&&!confirm('Replace the current Target airlines / agencies field with the saved list?'))return;
    input.value=value;input.dispatchEvent(new Event('input'));say(`${next.length} saved names loaded into Target airlines / agencies.`);
  }
  function add(raw,clear){const group=category();return work(async()=>{const r=await api('/'+group,'POST',{names:raw});if(clear)el('targetImport').value='';say(`${r.added} new names saved; ${r.skipped} already saved.`);});}
  function removeAll(group){if(!confirm(group==='all'?'Permanently remove all saved airline and agency names?':'Permanently remove all saved names in this list?'))return;work(async()=>{const r=await api('/'+group,'DELETE');say(`${r.removed} saved names removed. Current targets are unchanged.`);});}
  el('targetCategory').onchange=()=>{el('targetSearch').value='';render();};
  el('targetSearch').oninput=render;
  el('targetImport').oninput=sync;el('airlines').addEventListener('input',sync);
  el('targetSave').onclick=()=>add(el('targetImport').value,true);
  el('targetSaveCurrent').onclick=()=>add(el('airlines').value,false);
  el('targetUse').onclick=()=>use(selected().map(x=>x.name));
  el('targetUseBoth').onclick=()=>use([...data.airlines,...data.agencies].map(x=>x.name));
  el('targetClear').onclick=()=>removeAll(category());el('targetClearBoth').onclick=()=>removeAll('all');
  el('targetRefresh').onclick=()=>work(async()=>{await api();say('Saved lists refreshed.');});
  el('targetFile').onchange=async()=>{const file=el('targetFile').files[0];if(!file)return;el('targetFile').value='';if(!/\.(txt|csv)$/i.test(file.name)||file.size>900000){say('Choose a TXT or simple CSV file under 900 KB.',true);return;}
    await work(async()=>{const text=(await file.text()).replace(/^\ufeff/,'');if(!text.trim())throw Error('The file is empty.');if(el('targetImport').value.trim()&&!confirm('Replace the unsaved import text with the file contents?'))return;el('targetImport').value=text;say('File loaded. Click Save names to store the list.');});};
  document.addEventListener('cargo:busy-changed',sync);sync();
  // Initial load does not prevent typing in the source fields.
  pending=true;sync();api().catch(e=>{el('targetSavedCounts').textContent='Not loaded';say(e.message,true);}).finally(()=>{pending=false;sync();});
});
