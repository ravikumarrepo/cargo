'use strict';
// Literal find/replace: replacement text is never interpreted as a regex or $ token.
function replaceLiteral(text, find, replacement, matchCase=false) {
  if (!find) return {text, count:0};
  const pattern=find.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
  let count=0;
  return {text:text.replace(new RegExp(pattern,matchCase?'gu':'giu'),()=>{count++;return replacement;}),count};
}
if (typeof document !== 'undefined') document.addEventListener('DOMContentLoaded',()=>{
  const el=id=>document.getElementById(id);
  const $list=el('libraryList');
  if (!$list) return;
  let offset=0,total=0,limit=25,loaded=null,undo=null,version=0;
  const message=(text,error=false)=>{el('libraryStatus').textContent=text;el('libraryStatus').classList.toggle('error',error);};
  const source=()=>({title:el('title').value,content:el('body').value,original_name:el('original').value,airlines:el('airlines').value});
  async function api(path,method='GET',data){
    const options={method,credentials:'same-origin',cache:'no-store'};
    if(data!==undefined){options.headers={'Content-Type':'application/json'};options.body=JSON.stringify(data);}
    const response=await fetch(path,options);const result=await response.json().catch(()=>({}));
    if(response.status===401)location.href='/login';
    if(!response.ok)throw Error(result.error||'Unable to complete request.');return result;
  }
  const date=value=>new Date(value).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'});
  function setLoaded(item){loaded=item;el('updateSaved').hidden=!item;el('loadedSource').textContent=item?`Loaded ${item.kind==='template'?'template (expires '+date(item.expires_at)+' IST)':'permanent content'}. Update saves changes to this item; other save buttons create new items.`:'';}
  function load(item){el('title').value=item.title;el('body').value=item.content;el('original').value=item.original_name;el('airlines').value=item.airlines;el('airlines').dispatchEvent(new Event('input'));undo=null;setLoaded(item);}
  function button(text,action){const b=document.createElement('button');b.type='button';b.textContent=text;b.onclick=action;return b;}
  async function refresh(){
    const seq=++version;
    const params=new URLSearchParams({offset:String(offset),kind:el('libraryKind').value,q:el('librarySearch').value});
    const result=await api('/api/library?'+params);if(seq!==version)return;
    total=result.total;limit=result.limit;
    if(offset&&offset>=total){offset=Math.max(0,Math.floor((total-1)/limit)*limit);return refresh();}
    $list.replaceChildren();
    for(const item of result.items){
      const row=document.createElement('article');row.className='library-item';const title=document.createElement('strong');title.textContent=item.title;row.append(title);
      const meta=document.createElement('p');meta.className='hint';meta.textContent=item.expires_at?`Temporary · Expires ${date(item.expires_at)} IST`:`Permanent · Updated ${date(item.updated_at)} IST`;row.append(meta);
      const actions=document.createElement('div');actions.className='actions';
      const open=async (generate=false)=>{
        if(busy)return;
        let ok=false;
        await run(async()=>{
          try {const r=await api('/api/library/'+encodeURIComponent(item.id));
            if ((el('title').value||el('body').value) && !confirm('Replace the current source fields with this saved item?')) return;
            const previousTargets=el('airlines').value;load(r.item);
            if(generate&&!el('airlines').value.trim()){el('airlines').value=previousTargets;el('airlines').dispatchEvent(new Event('input'));}
            message('Saved source loaded.');ok=true;el('workspace').scrollIntoView({behavior:'smooth'});
          } catch(e){message(e.message,true);}
        });
        if(ok&&generate){if(el('airlines').value.trim())document.querySelector('[data-mode="copy"]').click();else{message('Enter target airlines to generate content.');el('airlines').focus();}}
      };
      actions.append(button('View / edit',()=>open()),button('Bulk content',()=>open(true)),button('Delete',()=>{if(!confirm('Delete this saved item permanently?'))return;perform(async()=>{await api('/api/library/'+encodeURIComponent(item.id),'DELETE');if(loaded?.id===item.id)setLoaded(null);message('Saved item deleted.');await refresh();});}));row.append(actions);$list.append(row);
    }
    if(!result.items.length){const p=document.createElement('p');p.className='hint';p.textContent='No saved items found.';$list.append(p);}
    el('libraryPage').textContent=total?`${offset+1}–${Math.min(offset+limit,total)} of ${total}`:'0 items';
    syncLibraryButtons();
  }
  function syncLibraryButtons(){el('libraryPrev').disabled=busy||offset===0;el('libraryNext').disabled=busy||offset+limit>=total;el('replaceUndo').disabled=busy||!undo;}
  async function perform(task){if(busy)return;await run(async()=>{try{await task();}catch(e){message(e.message,true);}});syncLibraryButtons();}
  const saveSource=kind=>perform(async()=>{const result=await api('/api/library','POST',{...source(),kind});setLoaded(result.item);offset=0;el('libraryKind').value='';el('librarySearch').value='';message(kind==='template'?'Template saved for 10 hours.':'Content saved permanently.');await refresh();});
  el('saveTemporary').onclick=()=>saveSource('template');el('savePermanent').onclick=()=>saveSource('permanent');
  el('updateSaved').onclick=()=>perform(async()=>{if(!loaded)return;const r=await api('/api/library/'+encodeURIComponent(loaded.id),'PUT',source());setLoaded(r.item);message('Saved item updated.');await refresh();});
  el('libraryRefresh').onclick=()=>perform(refresh);el('librarySearchButton').onclick=()=>perform(async()=>{offset=0;await refresh();});el('libraryKind').onchange=()=>perform(async()=>{offset=0;await refresh();});
  el('librarySearch').onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();el('librarySearchButton').click();}};
  el('libraryPrev').onclick=()=>perform(async()=>{offset=Math.max(0,offset-limit);await refresh();});el('libraryNext').onclick=()=>perform(async()=>{if(offset+limit<total){offset+=limit;await refresh();}});
  el('replaceAll').onclick=()=>{const find=el('findText').value,replacement=el('replacementText').value,scope=el('replaceScope').value,match=el('replaceCase').checked;if(!find){el('replaceStatus').textContent='Enter text to find.';return;}
    const before={title:el('title').value,body:el('body').value};let count=0;
    for(const field of ['title','body'])if(scope==='both'||scope===field){const r=replaceLiteral(before[field],find,replacement,match);el(field).value=r.text;count+=r.count;}
    if(count)undo={before,after:{title:el('title').value,body:el('body').value}};
    el('replaceStatus').textContent=`${count} occurrence${count===1?'':'s'} replaced.`;syncLibraryButtons();};
  el('replaceUndo').onclick=()=>{if(!undo)return;if(el('title').value!==undo.after.title||el('body').value!==undo.after.body){el('replaceStatus').textContent='Source has changed since replacement; undo cancelled to protect your edits.';undo=null;syncLibraryButtons();return;}el('title').value=undo.before.title;el('body').value=undo.before.body;undo=null;el('replaceStatus').textContent='Replacement undone.';syncLibraryButtons();};
  // Workspace disables all buttons during generation; restore pagination/undo constraints after it completes.
  document.addEventListener('cargo:busy-changed',syncLibraryButtons);
  refresh().catch(e=>message(e.message,true));syncLibraryButtons();
});
if(typeof module!=='undefined')module.exports={replaceLiteral};
