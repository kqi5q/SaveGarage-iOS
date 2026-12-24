"""Exercise the actual shipped web UI; no real save/accounts or remote game assets."""
import json, os, secrets, shutil, sys, threading, time, traceback
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError

ROOT = Path('ios_port/src/garagemobile/upstream').resolve()
RESULT = Path('audit-report').resolve()
RESULT.mkdir(exist_ok=True)
token = secrets.token_urlsafe(32)
os.environ.update(SAVEGARAGE_DATA=str(RESULT/'test-data'),SAVEGARAGE_HOST='127.0.0.1',
                  SAVEGARAGE_PORT='0',SAVEGARAGE_TOKEN=token,SAVEGARAGE_NO_BROWSER='1',
                  SAVEGARAGE_DESKTOP='1',SAVEGARAGE_SHELL='ios/1.0')
sys.path[:0]=[str(ROOT/p) for p in ('engine','engine/workers','vendor')]
import app
app.DATA.mkdir(parents=True,exist_ok=True)
app.load_signin()
app.keep_limits()
srv=app.ThreadingHTTPServer(('127.0.0.1',0),app.H)
app.SRV['s']=srv
threading.Thread(target=srv.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{srv.server_address[1]}'
report=[]
GEOMETRY = """() => {
 const ww=innerWidth, hh=innerHeight; const visible=e=>e.getClientRects().length&&getComputedStyle(e).visibility==='visible';
 const r=e=>{const b=e.getBoundingClientRect(); return {x:Math.round(b.x),y:Math.round(b.y),w:Math.round(b.width),h:Math.round(b.height),bottom:Math.round(b.bottom),right:Math.round(b.right)}};
 const name=e=>(e.getAttribute('aria-label')||e.innerText||e.getAttribute('title')||e.dataset.act||e.tagName).trim().slice(0,80);
 const outer=document.documentElement; const nav=document.querySelector('[data-edit-nav]');
 const outside=[],tiny=[];
 for(const e of document.querySelectorAll('button, select, input:not([type=hidden]), [role=tab]')){
  if(!visible(e)||e.disabled)continue;
  const b=e.getBoundingClientRect(); if(b.bottom<0||b.top>hh||b.width<1||b.height<1)continue;
  if(e.closest('.steps,.edit-nav .sections,.ge-cars,.w3e-slots,.wdx-br-scroll,.wdx-br-space'))continue;
  if(b.right>ww+2||b.left< -2)outside.push({n:name(e),...r(e)});
  if(b.height<32||b.width<28)tiny.push({n:name(e),...r(e)});
 }
 return {view:[ww,hh],pageWidth:outer.scrollWidth,pageScale:visualViewport.scale,
         outside:outside.slice(0,30),tiny:tiny.slice(0,30),
         dir:outer.dir,nav:nav?r(nav):null,bodySliders:[...document.querySelectorAll('.cl-sl input[type=range]')].filter(visible).slice(0,3).map(r),
         wardrobe:Object.fromEntries(['.wdx-shell','.wdx-stage','.wdx-panel.wdx-p-browse','.wdx-br-scroll','.wdx-br-body','.wdx-br-search','[data-sg-ios-category]','.wdx-foot','[data-wdx-write]','.sg-ios-sheet-controls'].map(s=>{const e=document.querySelector(s);return [s,e?{...r(e),visibility:getComputedStyle(e).visibility,display:getComputedStyle(e).display,scrollHeight:e.scrollHeight,clientHeight:e.clientHeight}:null]}))}
}"""
def attempt(name, fn, entry):
    try: fn(); entry['actions'][name]='ok'
    except Exception as exc: entry['actions'][name]=str(exc)[:800]
def first(page,selector):
    return page.locator(selector+':visible').first
def click(page,selector,timeout=3500):
    first(page,selector).click(timeout=timeout)
def capture(page,entry,name):
    page.wait_for_timeout(350)
    entry['screens'][name]=page.evaluate(GEOMETRY)
    page.screenshot(path=str(RESULT/f"{entry['id']}-{name}.png"),timeout=6000)
def audit(page,entry):
    page.on('pageerror',lambda e:entry['errors'].append(str(e)[:250]))
    page.route('**/*',lambda route:route.continue_() if route.request.url.startswith(base) or route.request.url.startswith(('data:','blob:')) else route.abort())
    page.add_init_script("localStorage.setItem('sg-wdx-preview','1')")
    page.goto(base+'/?sg_token='+token,wait_until='domcontentloaded',timeout=25000)
    page.locator('#find-pill').wait_for(state='visible',timeout=20000)
    capture(page,entry,'home')
    if entry['language']=='ar':
        attempt('arabic',lambda:page.locator('#lang').select_option('ar'),entry)
        capture(page,entry,'arabic-home')
    def find_check():
        click(page,'#find-pill')
        page.locator('#find-dialog[open]').wait_for(timeout=4000)
        page.locator('#find-q').fill('garage')
        capture(page,entry,'search')
        click(page,'#find-dialog [data-find-close]')
    attempt('search',find_check,entry)
    if page.locator('#find-dialog[open]').count(): page.locator('#find-dialog').evaluate('(d)=>d.close()')
    def import_save():
        if first(page,'#main [data-act="tab"][data-tab="money"]').count(): return
        click(page,'#main [data-act="open-local-pick"]',6000)
        page.locator('#main details[data-keep="localPick"] input[data-local-open]:not(:disabled)').first.set_input_files({'name':'SARC0005','mimeType':'application/octet-stream','buffer':(RESULT/'simulator_fixture.bin').read_bytes()})
        page.locator('#main [data-act="tab"][data-tab="money"]').first.wait_for(state='visible',timeout=30000)
    attempt('import_synthetic_save',import_save,entry)
    if entry['actions']['import_synthetic_save']!='ok': return
    capture(page,entry,'edit-home')
    def visit(tab):
        click(page,f'#main [data-act="tab"][data-tab="{tab}"]',6500)
        page.locator('#panel').wait_for(state='visible',timeout=7000)
        page.wait_for_timeout(500)
        capture(page,entry,tab)
        if tab=='money' and first(page,'[data-act="ios-nav-toggle"]').count():
            b=first(page,'[data-act="ios-nav-toggle"]')
            nav=page.locator('[data-edit-nav]')
            expanded=nav.bounding_box()['height']
            b.click()
            assert nav.get_attribute('data-sg-ios-collapsed')=='true'
            assert nav.bounding_box()['height']<expanded*.6
            assert b.get_attribute('aria-expanded')=='false'
            assert first(page,'#sg-ios-edit-sections').count()==0
            capture(page,entry,'nav-collapsed')
            b.click()
            assert nav.get_attribute('data-sg-ios-collapsed')=='false'
            assert b.get_attribute('aria-expanded')=='true'
            capture(page,entry,'nav-expanded')
            entry['actions']['collapse_reopen']='ok'
    for tab in ('money','body','npcswap','garage','ammo','consumables','world','missions','completion','stats','teleport','trophies','all','data','fix','wardrobe'):
        attempt('tab_'+tab,lambda tab=tab:visit(tab),entry)
    def wardrobe():
        click(page,'#main [data-act="wd-sub"][data-sub="editor"]',9000)
        if page.locator('[data-wdx-preview]').count() and not page.locator('[data-wdx-preview]').first.is_checked():
            page.locator('[data-wdx-preview]').first.check()
        page.locator('[data-wdx-shell]').wait_for(state='visible',timeout=15000)
        first(page,'[data-wdx-who="jason"]').click(timeout=6000)
        if page.locator('[data-wdx-shell]').get_attribute('data-wdx-full')!='true':
            click(page,'[data-wdx-tab="browse"]')
        for mode in ('half','peek','full'):
            if first(page,f'[data-sg-ios-sheet="{mode}"]').count():
                click(page,f'[data-sg-ios-sheet="{mode}"]')
                assert page.locator('[data-wdx-shell]').get_attribute('data-wdx-sheet')==mode
                capture(page,entry,'wardrobe-'+mode)
        picker=first(page,'[data-sg-ios-category]')
        if picker.count():
            options=picker.locator('option').all()
            if len(options)>1:
                value=options[1].get_attribute('value')
                picker.select_option(value)
                page.wait_for_timeout(500)
                capture(page,entry,'wardrobe-category')
                assert first(page,'[data-sg-ios-category]').input_value()==value
        if first(page,'[data-wdx-src="other"]').count():
            click(page,'[data-wdx-src="other"]')
            capture(page,entry,'wardrobe-npc')
        if first(page,'[data-wdx-tab="wearing"]').count():
            click(page,'[data-wdx-tab="wearing"]')
            capture(page,entry,'wardrobe-wearing')
        if first(page,'[data-wdx-more]').count():
            click(page,'[data-wdx-more]')
            capture(page,entry,'wardrobe-more')
    attempt('wardrobe_controls',wardrobe,entry)
    def classic_geometry():
        page.evaluate("""() => {
          const panel=document.querySelector('#panel'); if(!panel)throw Error('no panel');
          panel.setAttribute('aria-labelledby','tab-wardrobe');
          panel.innerHTML='<div class="wd3-intro"><span class="wd3-intro-ic">T</span><p class="wd3-intro-t">Pick clothes by category below, or add every garment at once.</p><div class="wd3-intro-act"><button class="btn primary">Unlock all clothing for both</button></div></div><div class="wd-layout"><nav><label class="sg-ios-classic-category"><select><option>Tops 631</option><option>Bottoms 251</option><option>Shoes 289</option></select></label><ul class="wd-cats"><li><button class="wd-cat">Tops 631</button></li><li><button class="wd-cat">Bottoms 251</button></li><li><button class="wd-cat">Shoes 289</button></li></ul></nav><div class="wd-main" id="wd-main"><div class="finder wd-tools"><span class="search"><input type="search" placeholder="Search all clothes, like pink ski mask"></span><div class="row"><button class="btn small">Add all in this category</button><button class="btn small quiet">Clear</button></div></div><ul class="gg3-wlist"><li class="gg3-wtile"><button class="gg3-pic">Item 1</button></li><li class="gg3-wtile"><button class="gg3-pic">Item 2</button></li><li class="gg3-wtile"><button class="gg3-pic">Item 3</button></li></ul></div></div>';
          document.querySelector('[data-edit-nav]')?.setAttribute('data-sg-ios-collapsed','true');
          panel.scrollIntoView();
        }""")
        capture(page,entry,'classic-clothing-fixture')
        actual=page.evaluate("""() => [...document.querySelectorAll('#panel .wd3-intro-act .btn,#panel .sg-ios-classic-category select,#panel .wd-tools input,#panel .gg3-wtile')].every(e=>{const b=e.getBoundingClientRect();return b.width>0&&b.left>=-1&&b.right<=innerWidth+1})""")
        assert actual,'Classic clothing elements extend beyond the viewport'
    attempt('classic_clothing_fits',classic_geometry,entry)
    def module_fixture():
        page.evaluate("""async () => {
          const el=document.createElement('div'); el.id='audit-wardrobe-root'; document.body.append(el);
          const mod=await import('/wardrobe/index.js');
          window.auditWardrobe=await mod.mount(el,{demo:true,who:()=> 'jason',quality:()=> 'simple',
            lang:()=>document.documentElement.lang,api:async()=>({}),models3d:()=>({failed:true})});
        }""")
        for mode in ('half','peek','full'):
            if first(page,f'[data-sg-ios-sheet="{mode}"]').count():
                click(page,f'[data-sg-ios-sheet="{mode}"]')
                assert page.locator('[data-wdx-shell]').get_attribute('data-wdx-sheet')==mode
                capture(page,entry,'module-'+mode)
                dock=page.locator('[data-wdx-write]').bounding_box()
                assert dock and dock['y']+dock['height']<=entry['screens']['module-'+mode]['view'][1]+1
        page.evaluate('window.auditWardrobe?.unmount()')
    attempt('wardrobe_module_fixture',module_fixture,entry)
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=shutil.which('google-chrome') or shutil.which('chromium'),args=['--no-sandbox'])
    for w,h,lang in [(393,760,'en'),(375,650,'en'),(393,760,'ar'),(852,355,'en')]:
        entry={'id':f'{w}x{h}-{lang}','language':lang,'actions':{},'screens':{},'errors':[]}
        report.append(entry)
        page=browser.new_page(viewport={'width':w,'height':h},is_mobile=True,has_touch=True,device_scale_factor=1)
        try: audit(page,entry)
        except Exception as exc: entry['fatal']=str(exc).splitlines()[0][:350]
        finally: page.close(); (RESULT/'audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    browser.close()
srv.shutdown()
print(json.dumps([{k:v for k,v in x.items() if k!='screens'} for x in report],indent=2))
