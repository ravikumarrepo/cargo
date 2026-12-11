"""Real Chromium interactions with a mock authenticated API, no production data."""
import os, pathlib, re
from jinja2 import Environment, FileSystemLoader
from playwright.sync_api import sync_playwright
root=pathlib.Path(__file__).resolve().parents[1]
env=Environment(loader=FileSystemLoader(root/'templates'),autoescape=True)
env.globals['url_for']=lambda endpoint,filename,**kw:'/static/'+filename
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CARGO_CHROMIUM') or '/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    page=browser.new_page(); errors=[]; page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept())
    page.evaluate('''() => {window.saved={airlines:[],agencies:[]};let serial=0;window.events=[];
    window.fetch=async (url,options={})=>{const path=new URL(url,'https://mock.invalid').pathname,m=options.method||'GET';const reply=x=>new Response(JSON.stringify(x),{status:200,headers:{'Content-Type':'application/json'}});
    if(path==='/api/workspace-session')return reply({full_name:'Test User',is_admin:false});if(path==='/api/workspace-activity'){events.push(JSON.parse(options.body));return reply({success:true});}if(path==='/api/library')return reply({items:[],total:0,limit:25,offset:0});
    const [,api,base,group,id]=path.split('/');if(base!=='target-lists')throw Error(path);
    if(m==='POST'){let names=JSON.parse(options.body).names.split(/[,\\r\\n]+/).map(x=>x.trim()).filter(Boolean),added=0,skipped=0;for(const name of names){if(saved[group].some(x=>x.name.toLowerCase()===name.toLowerCase()))skipped++;else{saved[group].push({id:String(++serial),name});added++;}}return reply({lists:saved,added,skipped});}
    if(m==='DELETE'){let removed=0;for(const key of group==='all'?['airlines','agencies']:[group]){const previous=saved[key].length;saved[key]=id?saved[key].filter(x=>x.id!==id):[];removed+=previous-saved[key].length;}return reply({lists:saved,removed});}return reply({lists:saved});};}''')
    html=env.get_template('index.html').render();html=re.sub(r'<script[^>]*src="[^"]+"[^>]*></script>','',html);html=re.sub(r'<link[^>]*>','',html);page.set_content(html)
    for asset in ['workspace.js','library.js','target_lists.js']:page.add_script_tag(content=(root/'static/js'/asset).read_text())
    page.evaluate("document.dispatchEvent(new Event('DOMContentLoaded'))")
    page.wait_for_function("document.querySelector('#targetSavedCounts').textContent==='0 airlines · 0 agencies'")
    assert page.locator('#targetUse').is_disabled()
    page.locator('#targetManage summary').click();page.fill('#targetImport','Air India\nEmirates, Qatar Airways\nemirates');page.click('#targetSave');page.wait_for_function("document.querySelector('#targetSavedCounts').textContent==='3 airlines · 0 agencies'")
    page.click('#targetUse');assert page.input_value('#airlines')=='Air India\nEmirates\nQatar Airways';assert page.locator('#airlineCount').inner_text()=='3 targets'
    page.select_option('#targetCategory','agencies');page.locator('#targetFile').set_input_files({'name':'agencies.csv','mimeType':'text/csv','buffer':b'Travel Agency A,Travel Agency B\n'});page.wait_for_function("document.querySelector('#targetImport').value.includes('Travel Agency B')");page.click('#targetSave');page.wait_for_function("document.querySelector('#targetSavedCounts').textContent==='3 airlines · 2 agencies'")
    page.click('#targetUseBoth');assert len(page.input_value('#airlines').splitlines())==5
    page.fill('#title','Air India guide');page.fill('#body','Air India information');page.fill('#original','Air India');page.click('[data-mode="copy"]');page.wait_for_function("document.querySelector('#resultCount').textContent==='5 documents'");assert 'guide' in page.input_value('#resultTitle')
    page.fill('#targetSearch','Agency B');assert page.locator('.target-name-row').count()==1;page.get_by_role('button',name='Remove Travel Agency B').click();page.wait_for_function("document.querySelector('#targetSavedCounts').textContent==='3 airlines · 1 agencies'");assert len(page.input_value('#airlines').splitlines())==5
    page.click('#targetClear');page.wait_for_function("document.querySelector('#targetSavedCounts').textContent==='3 airlines · 0 agencies'")
    page.select_option('#targetCategory','airlines');page.fill('#airlines','New Airline');page.click('#targetSaveCurrent');page.wait_for_function("document.querySelector('#targetSavedCounts').textContent==='4 airlines · 0 agencies'");page.click('#targetClearBoth');page.wait_for_function("document.querySelector('#targetSavedCounts').textContent==='0 airlines · 0 agencies'");assert page.input_value('#airlines')=='New Airline';assert not errors,errors;browser.close()
print('Target-list browser test passed (mock API).')
