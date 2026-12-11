'use strict';
// Browser-only document processing: no server PDF engine, CDN, or upload.
const $ = id => document.getElementById(id);
const PLACEHOLDER = '{{AIRLINE_NAME}}';
const encoder = new TextEncoder();
const graphemes = s => typeof Intl.Segmenter === 'function' ? Array.from(new Intl.Segmenter(undefined,{granularity:'grapheme'}).segment(s), x=>x.segment) : Array.from(s);
const emojiLike = s => /\p{Extended_Pictographic}|\p{Regional_Indicator}|\u20e3/u.test(s);
const edgeEmoji = s => emojiLike(s) && !/[\p{L}\p{N}]/u.test(s.replace(/[\u0030-\u0039#*]\ufe0f?\u20e3/gu,''));
function parseAirlines(raw) {
  const seen=new Set(); return raw.split(/[,\r\n]+/).map(x=>x.trim()).filter(x=>{const k=x.toLocaleLowerCase();if(!x||seen.has(k))return false;seen.add(k);return true;});
}
function replaceSource(text, name, original) {
  const esc = s => s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
  const alternatives=[esc(PLACEHOLDER)];
  if(original) alternatives.push(`(?<![\\p{L}\\p{N}])${esc(original)}(?![\\p{L}\\p{N}])`);
  return text.replace(new RegExp(alternatives.join('|'),'giu'),()=>name);
}
function variedTitle(title,i) {
  const a=graphemes(title.trim());
  // Remove only decorative edge emoji, never internal keywords or emoji.
  while(a.length&&(edgeEmoji(a[0])||!a[0].trim())) a.shift();
  while(a.length&&(edgeEmoji(a.at(-1))||!a.at(-1).trim())) a.pop();
  const core=a.join('').trim()||title.trim();
  const marks=['✈️','🛫','🧳','📘','🗺️','📌','🌐','📋','💡','🔎'];
  const label=['Overview','Key points','Reference notes','Topic summary','Information guide','At a glance','Essential information','Quick reference','Details','Useful information'];
  const suffix=label[Math.floor(i/marks.length)%label.length];
  const mark=Array.from({length:marks.length},(_,j)=>marks[(i+j)%marks.length]).find(m=>!title.includes(m))||marks[i%marks.length];
  return i%2===0?`${mark} ${core} — ${suffix}`:`${core} | ${suffix} ${mark}`;
}
function generateDocuments(title,body,original,names,variant) {
  return names.map((airline,i)=>{const base=replaceSource(title,airline,original);return {airline,title:variant?variedTitle(base,i):base,body:replaceSource(body,airline,original)};});
}
function wrapText(ctx,text,width) {
  const out=[];
  for(const paragraph of text.replace(/\r\n?/g,'\n').split('\n')) {
    if(!paragraph.trim()){out.push('');continue;}
    let line='';
    for(const word of paragraph.trim().split(/\s+/u)){
      const next=line?`${line} ${word}`:word;
      if(ctx.measureText(next).width<=width){line=next;continue;}
      if(line){out.push(line);line='';}
      if(ctx.measureText(word).width<=width){line=word;continue;}
      for(const g of graphemes(word)){if(line&&ctx.measureText(line+g).width>width){out.push(line);line='';}line+=g;}
    }
    if(line)out.push(line);
  }return out;
}
// Minimal standards-based PDF writer; JPEG pages are embedded as image XObjects.
function pdfFromPages(pages,w,h) {
  const chunks=[],offsets=[0];let size=0;
  const push=v=>{const b=typeof v==='string'?encoder.encode(v):v;chunks.push(b);size+=b.length;};
  const object=(id,parts)=>{offsets[id]=size;push(`${id} 0 obj\n`);for(const p of parts)push(p);push('\nendobj\n');};
  push('%PDF-1.4\n%');push(new Uint8Array([226,227,207,211,10]));
  object(1,['<< /Type /Catalog /Pages 2 0 R >>']);
  object(2,[`<< /Type /Pages /Count ${pages.length} /Kids [${pages.map((_,i)=>`${3+i*3} 0 R`).join(' ')}] >>`]);
  pages.forEach((jpeg,i)=>{const id=3+i*3;const stream='q\n595.276 0 0 841.89 0 0 cm\n/Im0 Do\nQ\n';
    object(id,[`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595.276 841.89] /Resources << /XObject << /Im0 ${id+1} 0 R >> >> /Contents ${id+2} 0 R >>`]);
    object(id+1,[`<< /Type /XObject /Subtype /Image /Width ${w} /Height ${h} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${jpeg.length} >>\nstream\n`,jpeg,'\nendstream']);
    object(id+2,[`<< /Length ${encoder.encode(stream).length} >>\nstream\n`,stream,'endstream']);
  });
  const xref=size;push(`xref\n0 ${offsets.length}\n0000000000 65535 f \n`);for(let i=1;i<offsets.length;i++)push(`${String(offsets[i]).padStart(10,'0')} 00000 n \n`);
  push(`trailer\n<< /Size ${offsets.length} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`);return new Blob(chunks,{type:'application/pdf'});
}
let emojiFontPromise;
function prepareFont(){return emojiFontPromise??=(async()=>{const faces=await document.fonts.load('16px "Cargo Emoji"','✈️👩🏽‍✈️🇮🇳');if(!faces.length||faces.some(f=>f.status!=='loaded'))throw Error('Emoji font could not load. Check that static/fonts/NotoColorEmoji.ttf exists.');await document.fonts.ready;})().catch(e=>{emojiFontPromise=null;throw e;});}
async function makePDF(doc) {
  if(!doc.title.trim())throw Error('Every PDF needs a title. Edit the empty title before exporting.');
  await prepareFont();
  const W=794,H=1123,S=2,M=64,BOTTOM=H-68;
  const canvas=document.createElement('canvas');canvas.width=W*S;canvas.height=H*S;
  const ctx=canvas.getContext('2d');if(!ctx)throw Error('Canvas unavailable.');ctx.scale(S,S);
  const stack='Arial, "Cargo Emoji", "Segoe UI Emoji", "Apple Color Emoji", "Noto Sans", sans-serif';
  const pages=[];let y=M;
  function reset(){ctx.fillStyle='#ffffff';ctx.fillRect(0,0,W,H);ctx.textBaseline='alphabetic';ctx.textAlign='left';y=M;}
  async function flush(){const blob=await new Promise((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject(Error('Image rendering failed.')),'image/jpeg',0.94));pages.push(new Uint8Array(await blob.arrayBuffer()));if(pages.length>100)throw Error('PDF exceeds 100 pages; split the source.');}
  async function draw(text,sz,weight,leading,color){const font=`${weight} ${sz}px ${stack}`;ctx.font=font;const lines=wrapText(ctx,text,W-2*M);for(const line of lines){const step=line?leading:leading*0.57;if(y+step>BOTTOM){await flush();reset();}ctx.font=font;ctx.fillStyle=color;if(line)ctx.fillText(line,M,y+sz);y+=step;}}
  reset();await draw(doc.title.trim(),29,'700',43,'#182c46');y+=10;
  if(y+22>BOTTOM){await flush();reset();}ctx.strokeStyle='#9db7d3';ctx.lineWidth=1.5;ctx.beginPath();ctx.moveTo(M,y);ctx.lineTo(W-M,y);ctx.stroke();y+=20;
  await draw(doc.body,16,'400',26,'#222b36');await flush();
  const pdf=pdfFromPages(pages,canvas.width,canvas.height);canvas.width=canvas.height=1;return pdf;
}
const crcTable=Uint32Array.from({length:256},(_,n)=>{for(let j=0;j<8;j++)n=n&1?0xedb88320^(n>>>1):n>>>1;return n>>>0;});
function crc32(bytes){let c=0xffffffff;for(const b of bytes)c=crcTable[(c^b)&255]^(c>>>8);return (c^0xffffffff)>>>0;}
// ZIP STORE is intentional: PDF JPEG streams are already compressed.
async function zipFiles(files){let offset=0;const chunks=[],directory=[];let dirSize=0;for(const file of files){const name=encoder.encode(file.name),data=new Uint8Array(await file.blob.arrayBuffer()),crc=crc32(data);if(offset+data.length>0xffffffff)throw Error('ZIP exceeds 4 GB; split the batch.');const local=new Uint8Array(30+name.length),l=new DataView(local.buffer);l.setUint32(0,0x04034b50,true);l.setUint16(4,20,true);l.setUint16(6,0x800,true);l.setUint16(12,33,true);l.setUint32(14,crc,true);l.setUint32(18,data.length,true);l.setUint32(22,data.length,true);l.setUint16(26,name.length,true);local.set(name,30);const central=new Uint8Array(46+name.length),c=new DataView(central.buffer);c.setUint32(0,0x02014b50,true);c.setUint16(4,20,true);c.setUint16(6,20,true);c.setUint16(8,0x800,true);c.setUint16(14,33,true);c.setUint32(16,crc,true);c.setUint32(20,data.length,true);c.setUint32(24,data.length,true);c.setUint16(28,name.length,true);c.setUint32(42,offset,true);central.set(name,46);directory.push(central);dirSize+=central.length;chunks.push(local,data);offset+=local.length+data.length;}const end=new Uint8Array(22),e=new DataView(end.buffer);e.setUint32(0,0x06054b50,true);e.setUint16(8,files.length,true);e.setUint16(10,files.length,true);e.setUint32(12,dirSize,true);e.setUint32(16,offset,true);return new Blob([...chunks,...directory,end],{type:'application/zip'});}
function filename(doc){
  // Keep the actual airline name, including any digits that belong to it.
  const clean=doc.airline.normalize('NFKC').trim().replace(/[<>:"/\\|?*\u0000-\u001f\u007f]/g,'_').replace(/\s+/gu,'_').replace(/_+/g,'_').replace(/^[._]+|[._]+$/g,'');
  if(!clean||/^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)/i.test(clean)||encoder.encode(clean+'.pdf').length>255)throw Error(`Invalid or too long airline filename: ${doc.airline}. Edit the airline list and regenerate.`);
  return `${clean}.pdf`;
}
function uniqueFilenames(docs){const seen=new Set();return docs.map(d=>{const name=filename(d),key=name.toLocaleLowerCase();if(seen.has(key))throw Error(`Two airline names produce the same filename: ${name}. Remove or rename a duplicate airline.`);seen.add(key);return name;});}
function save(blob,name){const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);}
function textOf(d){return `${d.title}\n\n${d.body}`;}
let documents=[],current=0,busy=false,outputMode="standard";
function status(message,error=false){$('status').textContent=message;$('status').classList.toggle('error',error);}
function updateButtons(){document.querySelectorAll('button, #picker, #resultTitle, #resultBody, #title, #body, #original, #airlines').forEach(e=>e.disabled=busy);$('prev').disabled=busy||current===0;$('next').disabled=busy||current>=documents.length-1;if(typeof document.dispatchEvent==='function'&&typeof Event==='function')document.dispatchEvent(new Event('cargo:busy-changed'));}
function showCurrent(){const d=documents[current];if(!d)return;$('picker').value=String(current);$('resultTitle').value=d.title;$('resultBody').value=d.body;updateButtons();}
function showResults(){const picker=$('picker');picker.replaceChildren();documents.forEach((d,i)=>{const o=document.createElement('option');o.value=i;o.textContent=`${i+1}. ${d.airline}`;picker.append(o);});current=0;$('resultCount').textContent=`${documents.length} documents`;$('output').hidden=false;showCurrent();}
async function checkSession(){const r=await fetch('/api/workspace-session',{credentials:'same-origin',cache:'no-store'});if(r.status===401){location.href='/login';throw Error('Session expired. Please sign in again.');}if(!r.ok){const err=await r.json().catch(()=>({}));throw Error(err.error||'Unable to verify session. Try again.');}const user=await r.json();$('accountName').textContent=user.full_name||'';$('adminLink').hidden=!user.is_admin;}
async function recordActivity(kind,count,mode){
  const id=typeof crypto.randomUUID==='function'?crypto.randomUUID(): '10000000-1000-4000-8000-100000000000'.replace(/[018]/g,c=>(Number(c)^crypto.getRandomValues(new Uint8Array(1))[0]&15>>Number(c)/4).toString(16));
  const payload={id,kind,count,mode};
  const options={method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)};
  let response;try{response=await fetch('/api/workspace-activity',options);}catch(e){response=await fetch('/api/workspace-activity',options);}
  if(!response.ok){const err=await response.json().catch(()=>({}));if(response.status===401)location.href='/login';throw Error(err.error||'Unable to complete request. Please try again.');}
}
async function run(task){if(busy)return;busy=true;updateButtons();try{await task();}catch(e){status(e.message||String(e),true);}finally{busy=false;$('progress').hidden=true;updateButtons();}}
async function exportAll(){await checkSession();const names=uniqueFilenames(documents);const files=[];let total=0;$('progress').hidden=false;$('progress').max=documents.length;$('progress').value=0;for(let i=0;i<documents.length;i++){status(`Rendering PDF ${i+1} of ${documents.length}…`);await new Promise(r=>setTimeout(r,0));const blob=await makePDF(documents[i]);total+=blob.size;if(total>450*1024*1024)throw Error('Batch exceeds 450 MB. Split into smaller batches to avoid browser memory problems.');files.push({name:names[i],blob});$('progress').value=i+1;}status('Preparing ZIP…');const zip=await zipFiles(files);await recordActivity('pdf_prepared',files.length,outputMode==='varied'?'variant-pdf':'pdf');save(zip,'cargo-pdfs.zip');status(`${files.length} PDFs prepared in ZIP.`);}
async function copy(text){try{await navigator.clipboard.writeText(text);}catch{const a=document.createElement('textarea');a.value=text;a.style.position='fixed';a.style.opacity='0';document.body.append(a);a.select();const ok=document.execCommand('copy');a.remove();if(!ok)throw Error('Clipboard unavailable; select the content manually.');}status('Copied to clipboard.');}
function initTheme(){
  const root=document.documentElement,button=$('themeToggle');
  let saved;try{saved=localStorage.getItem('cargo-theme');}catch(e){}
  function apply(theme){root.dataset.theme=theme;const dark=theme==='dark';button.textContent=dark?'☀ Light':'☾ Night';button.setAttribute('aria-pressed',String(dark));button.setAttribute('aria-label',dark?'Switch to light theme':'Switch to dark theme');}
  apply(saved==='light'||saved==='dark'?saved:(window.matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'));
  button.addEventListener('click',()=>{const theme=root.dataset.theme==='dark'?'light':'dark';apply(theme);try{localStorage.setItem('cargo-theme',theme);}catch(e){}});
}
function init(){
  initTheme();
  $('workspace').addEventListener('submit',e=>e.preventDefault());$('airlines').addEventListener('input',()=>{$('airlineCount').textContent=`${parseAirlines($('airlines').value).length} targets`;});
  document.querySelectorAll('[data-mode]').forEach(b=>b.addEventListener('click',()=>run(async()=>{const t=$('title').value.trim(),body=$('body').value.trim(),original=$('original').value.trim(),names=parseAirlines($('airlines').value);if(!t||!body||!names.length)throw Error('Enter a title, content and at least one target name.');if(names.length>500)throw Error('Maximum 500 targets per batch.');if(t.length>1500||body.length>100000||names.some(n=>n.length>200))throw Error('Source is too large. Limit title to 1,500 characters, body to 100,000, and names to 200.');if(![t,body].some(s=>replaceSource(s,'__CARGO_REPLACEMENT_PROBE__',original)!==s))throw Error('No matching original airline or {{AIRLINE_NAME}} placeholder found.');await checkSession();const next=generateDocuments(t,body,original,names,b.dataset.mode.startsWith('variant'));await recordActivity('content_generated',next.length,b.dataset.mode);documents=next;outputMode=b.dataset.mode.startsWith('variant')?'varied':'standard';showResults();status(`${documents.length} documents generated. Review or edit below.`);if(b.dataset.mode.endsWith('pdf'))await exportAll();})));
  $('picker').onchange=()=>{current=Number($('picker').value);showCurrent();};$('prev').onclick=()=>{if(current>0){current--;showCurrent();}};$('next').onclick=()=>{if(current<documents.length-1){current++;showCurrent();}};
  $('resultTitle').oninput=()=>{documents[current].title=$('resultTitle').value;};$('resultBody').oninput=()=>{documents[current].body=$('resultBody').value;};
  $('copyOne').onclick=()=>run(async()=>{await checkSession();await copy(textOf(documents[current]));await recordActivity('clipboard_copy',1,'single');});$('copyAll').onclick=()=>run(async()=>{await checkSession();await copy(documents.map(textOf).join('\n\n--------------------\n\n'));await recordActivity('clipboard_copy',documents.length,'bulk');});
  $('downloadOne').onclick=()=>run(async()=>{await checkSession();const name=filename(documents[current]),pdf=await makePDF(documents[current]);await recordActivity('pdf_prepared',1,outputMode);save(pdf,name);status('PDF prepared.');});$('downloadAll').onclick=()=>run(async()=>{await checkSession();await exportAll();});
  $('logout').onclick=()=>run(async()=>{try{await fetch('/api/auth/logout',{method:'POST',credentials:'same-origin'});}finally{['auth_token','refresh_token','token_expires_at','current_user'].forEach(k=>localStorage.removeItem(k));location.href='/login';}});
  checkSession().catch(e=>status(e.message,true));updateButtons();
}
if(typeof document!=='undefined')document.addEventListener('DOMContentLoaded',init);
