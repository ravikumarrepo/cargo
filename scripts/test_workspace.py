"""Browser smoke test, using a mocked authenticated session and inline local assets.
Install development-only dependencies: pip install playwright pymupdf
Install Chromium: python -m playwright install chromium
Set CARGO_CHROMIUM to a system Chromium executable if desired.
Run from the repository root: python scripts/test_workspace.py
"""
import pathlib, zipfile, base64, os, tempfile
from jinja2 import Environment, FileSystemLoader
from playwright.sync_api import sync_playwright
import fitz
root=pathlib.Path(__file__).resolve().parents[1]
output=pathlib.Path(tempfile.mkdtemp(prefix='cargo-smoke-'))
env=Environment(loader=FileSystemLoader(root/'templates'),autoescape=True)
env.globals['url_for']=lambda endpoint,filename,**kw:'/static/'+filename+('?v='+kw['v'] if 'v' in kw else '')
html=env.get_template('index.html').render().encode()
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path=os.environ.get('CARGO_CHROMIUM'),headless=True,args=['--no-sandbox']);page=browser.new_page(accept_downloads=True,viewport={'width':1280,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(html.decode().replace('<link rel="stylesheet" href="/static/css/workspace.css?v=5">','').replace('<script defer src="/static/js/workspace.js?v=5"></script>','').replace('<script defer src="/static/js/library.js?v=5"></script>',''));page.evaluate("window.fetch=async()=>new Response(JSON.stringify({full_name:'Test User',is_admin:true}),{status:200})");page.add_style_tag(content=(root/'static/css/workspace.css').read_text().replace('../fonts/NotoColorEmoji.ttf','data:font/ttf;base64,'+base64.b64encode((root/'static/fonts/NotoColorEmoji.ttf').read_bytes()).decode()));page.add_script_tag(content=(root/'static/js/workspace.js').read_text());page.evaluate('init()');page.wait_for_selector('#accountName:not(:empty)');page.fill('#title','✈️ Air India baggage allowance guide 🧳');page.fill('#body','Air India baggage allowance guide. ✈️ 🛫 🧳 📞 ✅ 💯 😊 👩🏽‍✈️ 🇮🇳 1️⃣ 👨‍👩‍👧‍👦\n\nReview the published allowance before travelling.\n\n'+('Long paragraph with details. 😀 ✨\n')*80);page.fill('#original','Air India');page.fill('#airlines','Air India\nEmirates\nQatar Airways\nEmirates');page.click('[data-mode=copy]');page.wait_for_function("document.querySelector('#resultCount').textContent==='3 documents'");assert page.input_value('#resultTitle')=='✈️ Air India baggage allowance guide 🧳';page.click('#next');assert 'Emirates' in page.input_value('#resultBody');page.click('[data-mode=variant-copy]');page.wait_for_function("document.querySelector('#resultTitle').value.includes('Overview')");assert 'Air India baggage allowance guide' in page.input_value('#resultTitle');page.screenshot(path=str(output/'workspace.png'),full_page=True)
 with page.expect_download(timeout=60000) as d:page.click('#downloadOne')
 assert d.value.suggested_filename=='Air_India.pdf';d.value.save_as(str(output/'sample.pdf'));pdf=fitz.open(str(output/'sample.pdf'));assert len(pdf)>1;pdf[0].get_pixmap(matrix=fitz.Matrix(1.2,1.2)).save(str(output/'sample.png'));print('multi-page PDF',len(pdf),'pages',flush=True)
 page.fill('#body','Air India baggage allowance guide. ✈️ 🧳 👩🏽‍✈️ 🇮🇳 ✅ 😀');page.fill('#airlines','\n'.join('Airline '+str(i) for i in range(1,101)))
 with page.expect_download(timeout=120000) as d:page.click('[data-mode=variant-pdf]')
 path=d.value.path();z=zipfile.ZipFile(path);assert len(z.namelist())==100 and z.testzip() is None;assert z.namelist()==[f'Airline_{i}.pdf' for i in range(1,101)];assert len(fitz.open(stream=z.read(z.namelist()[0]),filetype='pdf'))==1;print('100 PDFs ZIP verified',pathlib.Path(path).stat().st_size,'bytes',flush=True)
 page.fill('#airlines','Air India\nEmirates');
 with page.expect_download(timeout=60000) as d:page.click('[data-mode=pdf]')
 z=zipfile.ZipFile(d.value.path());assert z.namelist()==['Air_India.pdf','Emirates.pdf'] and z.testzip() is None;print('original PDF ZIP verified',flush=True);assert not errors,errors;browser.close()

print("Test artifacts:",output)
