"""Chromium UI smoke test with an in-memory mock API, no production data."""
import os, json, pathlib
from datetime import datetime, timezone, timedelta
from jinja2 import Environment, FileSystemLoader
from playwright.sync_api import sync_playwright
root=pathlib.Path(__file__).resolve().parents[1]
env=Environment(loader=FileSystemLoader(root/'templates'),autoescape=True)
env.globals['url_for']=lambda endpoint,filename,**kw:'/static/'+filename
items={};activities=[];now=datetime.now(timezone.utc);counter=0
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CARGO_CHROMIUM') or ('/usr/bin/chromium' if pathlib.Path('/usr/bin/chromium').exists() else None),headless=True,args=['--no-sandbox']);page=browser.new_page(viewport={'width':1200,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept())
    # Avoid any network navigation: install a browser-local API fixture.
    fixture = """() => {window.items={};window.activities=[];window.counter=0;
    window.fetch=async (url,opts={})=>{const u=new URL(url,'https://mock.invalid'),path=u.pathname,m=opts.method||'GET';const send=(data,status=200)=>new Response(JSON.stringify(data),{status,headers:{'Content-Type':'application/json'}});const values=opts.body?JSON.parse(opts.body):{};
    if(path==='/api/workspace-session')return send({full_name:'Test User',is_admin:true});if(path==='/api/workspace-activity'){activities.push(values);return send({success:true});}
    if(path==='/api/library'&&m==='POST'){const id=String(++counter),now=new Date(),item={...values,id,created_at:now.toISOString(),updated_at:now.toISOString(),expires_at:values.kind==='template'?new Date(+now+36000000).toISOString():null};items[id]=item;return send({item},201);}
    if(path==='/api/library'||path==='/api/admin/library'){const kind=u.searchParams.get('kind'),q=(u.searchParams.get('q')||'').toLowerCase();const rows=Object.values(items).filter(i=>(!kind||i.kind===kind)&&i.title.toLowerCase().includes(q)).map(i=>({...i,email:'owner@example.test'}));return send({items:rows,total:rows.length,limit:25,offset:0});}
    const id=path.split('/').pop();if(!items[id])return send({error:'Not found'},404);if(m==='DELETE'){delete items[id];return send({success:true});}if(m==='PUT')Object.assign(items[id],values);return send({item:{...items[id],email:'owner@example.test'}});
    };window.confirm=()=>true;}"""
    import re
    def install(template,assets):
        html=env.get_template(template).render();html=re.sub(r'<script[^>]*src="[^"]+"[^>]*></script>','',html);html=re.sub(r'<link[^>]*>','',html);page.set_content(html)
        for asset in assets:page.add_script_tag(content=(root/'static/js'/asset).read_text())
        page.evaluate("document.dispatchEvent(new Event('DOMContentLoaded'))")
    # Script initialization must occur after the mocked fetch is installed.
    page.evaluate(fixture);install('index.html',['workspace.js','library.js']);page.wait_for_selector('#accountName:not(:empty)');page.wait_for_function("document.querySelector('#libraryPage').textContent==='0 items'")
    page.fill('#title','🌱 Air India guide');page.fill('#body','Air India guide. A+B 🧳');page.fill('#original','Air India');page.fill('#airlines','Emirates\nQatar Airways');page.click('summary');page.fill('#findText','A+B');page.fill('#replacementText','$&');page.click('#replaceAll');assert page.input_value('#body')=='Air India guide. $& 🧳';page.click('#replaceUndo');assert 'A+B' in page.input_value('#body');page.fill('#findText','guide');page.fill('#replacementText','reference');page.click('#replaceAll');assert 'reference' in page.input_value('#title') and 'reference' in page.input_value('#body');page.click('#savePermanent');page.wait_for_function("document.querySelector('#libraryPage').textContent==='1–1 of 1'");page.click('#saveTemporary');page.wait_for_function("document.querySelector('#libraryPage').textContent==='1–2 of 2'");assert page.evaluate("Object.keys(items).length")==2
    page.select_option('#libraryKind','permanent');page.wait_for_function("document.querySelector('#libraryPage').textContent==='1–1 of 1'");page.locator('.library-item').get_by_role('button',name='View / edit').click();page.wait_for_function("document.querySelector('#loadedSource').textContent.includes('permanent')");page.fill('#body','Air India changed 🧳');page.click('#updateSaved');page.wait_for_function("document.querySelector('#libraryStatus').textContent==='Saved item updated.'");assert page.evaluate("items['1'].content")=='Air India changed 🧳';page.locator('.library-item').get_by_role('button',name='Bulk content').click();page.wait_for_function("document.querySelector('#resultCount').textContent==='2 documents'");assert 'Emirates changed' in page.input_value('#resultBody');assert page.evaluate("activities.some(a=>a.kind==='content_generated')");page.locator('.library-item').get_by_role('button',name='Delete').click();page.wait_for_function("document.querySelector('#libraryPage').textContent==='0 items'");assert page.evaluate("Object.keys(items).length")==1
    remaining=page.evaluate('items');page=browser.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.evaluate(fixture);page.evaluate('(data)=>Object.assign(items,data)',remaining);install('admin_library.html',['admin_library.js']);page.wait_for_selector('.library-item');page.get_by_role('button',name='View content').click();page.wait_for_selector('#adminSourceBody:visible');assert 'reference' in page.locator('#adminSourceBody').inner_text();page.get_by_role('button',name='Delete').click();page.wait_for_function("document.querySelector('#adminPage').textContent==='0 items'");assert page.evaluate("Object.keys(items).length")==0;assert not errors,errors;browser.close()
print('Saved content UI tests passed (mock API).')
