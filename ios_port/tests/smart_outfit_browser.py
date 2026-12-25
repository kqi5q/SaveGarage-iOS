"""Run the real Studio UI in the bundled phone web app on synthetic saves only."""
import json, os, secrets, shutil, sys, tempfile, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
BUNDLED=ROOT/'ios_port/src/garagemobile/upstream'
sys.path[:0]=[str(BUNDLED/p) for p in ('engine','engine/workers','vendor')]+[str(ROOT/'tests')]
import test_outfits as T

def run():
    os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH',str(Path.home()/'.cache/ms-playwright'))
    with tempfile.TemporaryDirectory() as tmp:
        token=secrets.token_urlsafe(32)
        os.environ.update(SAVEGARAGE_DATA=tmp,SAVEGARAGE_HOST='127.0.0.1',SAVEGARAGE_PORT='0',SAVEGARAGE_TOKEN=token,SAVEGARAGE_NO_BROWSER='1',SAVEGARAGE_DESKTOP='1',SAVEGARAGE_SHELL='ios/1.0',HOME=tmp)
        import app
        app.DATA.mkdir(parents=True,exist_ok=True);app.load_signin();app.keep_limits()
        from test_platforms import money_jsav, jsav_like
        import synth, money
        data=synth.sections(T.save()); data[money.SEC_STAT]=synth.sections(money_jsav())[money.SEC_STAT]
        code=[(h,x.encode() if isinstance(x,str) else x) for h,x in data.items()]
        ledger=synth.sections(money_jsav())[money.SEC_LEDGER]
        raw=jsav_like(code,[(money.SEC_LEDGER,ledger.encode() if isinstance(ledger,str) else ledger)])
        app.open_decrypted('SARC0007',raw)
        srv=app.ThreadingHTTPServer(('127.0.0.1',0),app.H);app.SRV['s']=srv
        thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
        base=f'http://127.0.0.1:{srv.server_address[1]}'
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch(args=['--no-sandbox'], executable_path=os.environ.get('PLAYWRIGHT_EXECUTABLE_PATH') or None)
                for w,h,lang in [(320,568,'en'),(393,760,'ar'),(852,355,'en')]:
                    pg=browser.new_page(viewport={'width':w,'height':h},is_mobile=True,has_touch=True,device_scale_factor=1)
                    errors=[];pg.on('pageerror',lambda f:errors.append(str(f)))
                    pg.on('response',lambda r: print('Studio HTTP',r.status,r.url.split('?',1)[0].rsplit('/',1)[-1],flush=True) if '/api/smart-outfit/' in r.url else None)
                    drops={'start':False,'status':False}
                    def route(req):
                        u=req.request.url
                        if not u.startswith((base,'blob:','data:')):return req.abort()
                        if w==320 and '/api/smart-outfit/start' in u and not drops['start']:
                            # Real engine accepts work, but WebKit loses its response.
                            response=req.fetch(timeout=30000)
                            assert response.ok
                            drops['start']=True
                            return req.abort('failed')
                        if w==320 and '/api/smart-outfit/status' in u and not drops['status']:
                            drops['status']=True
                            return req.abort('failed')
                        return req.continue_()
                    pg.route('**/*',route)
                    pg.goto(base+'/?sg_token='+token,wait_until='domcontentloaded')
                    if lang=='ar':pg.locator('#lang').select_option('ar')
                    pg.locator('[data-act="tab"][data-tab="wardrobe"]:visible').first.click(timeout=30000)
                    pg.locator('[data-act="wd-sub"][data-sub="editor"]:visible').first.click(timeout=30000)
                    nav=pg.locator('[data-act="ios-nav-toggle"][aria-expanded="true"]:visible')
                    if nav.count():nav.first.click()
                    pg.locator('.nw3-switch').scroll_into_view_if_needed()
                    pg.locator('.nw3-switch label').click(timeout=30000)
                    print('Opened new wardrobe',w,h,lang,flush=True)
                    button=pg.locator('[data-wdx-smart]:visible')
                    button.wait_for(timeout=60000)
                    assert not button.inner_text().strip()
                    assert button.evaluate('(b)=>b.getBoundingClientRect().right<=innerWidth+2')
                    pg.screenshot(path=str(ROOT/f'smart-outfit-{w}x{h}-{lang}-header.png'))
                    button.click(timeout=30000)
                    pg.locator('.sos-dialog[open] [data-sos-field="prompt"]').wait_for()
                    pg.locator('[data-sos-field="who"]').select_option('jason' if w!=393 else 'lucia')
                    pg.locator('[data-sos-field="prompt"]').fill('طقم عسكري أسود مع درع وخوذة وماسك')
                    if w==852:
                        pg.locator('[data-sos="preset"]').filter(has_text='Bank heist').click(timeout=30000)
                    else:pg.locator('[data-sos="generate"]').click(timeout=30000)
                    try: pg.locator('.sos-piece').first.wait_for(timeout=60000)
                    except Exception:
                        print('Studio diagnostic', pg.locator('.sos-dialog').inner_text()[:2000], errors, flush=True)
                        pg.screenshot(path=str(ROOT/f'smart-outfit-{w}x{h}-failure.png'))
                        raise
                    assert pg.locator('[data-sos="variant"]').count()==5
                    if w==320:assert all(drops.values()),drops
                    # User-requested lock/refresh and explicit alternate selection.
                    from playwright.sync_api import expect
                    lock=pg.locator('[data-sos="lock"]').first
                    locked=lock.get_attribute('data-id')
                    lock.click()
                    pg.locator('[data-sos="generate"]').click()
                    expect(pg.locator('[data-sos=variant]')).to_have_count(5,timeout=60000)
                    expect(pg.locator(f'[data-sos="lock"][data-id="{locked}"]')).to_have_attribute('aria-pressed','true')
                    pg.locator('[data-sos="next"]').click()
                    expect(pg.locator('[data-sos=variant]').nth(1)).to_have_attribute('aria-pressed','true')

                    d=pg.locator('.sos-dialog')
                    assert d.evaluate('(x)=>x.scrollWidth<=innerWidth+2')
                    assert pg.locator('.sos-scroll').evaluate('(x)=>x.scrollWidth<=x.clientWidth+2')
                    rr=pg.locator('.sos-footer').bounding_box();assert rr['y']+rr['height']<=h+2
                    pg.locator('[data-sos-catalog] summary').click()
                    pg.locator('[data-sos-field="catalogQuery"]').fill('helmet')
                    pg.locator('[data-sos="catalogSearch"]').click()
                    pg.locator('[data-sos="catalogAdd"]').first.wait_for(timeout=30000)
                    pg.locator('[data-sos="favorite"]').click()
                    assert pg.locator('[data-sos="loadFav"]').count()==1
                    pg.locator('[data-sos="compare"]').click()
                    assert pg.locator('.sos-before').count()==1
                    pg.locator('[data-sos="expand"]').click()
                    assert pg.locator('.sos-expanded').count()==1
                    pg.locator('[data-sos="expand"]').click()
                    pg.locator('[data-sos="export"]').click()
                    value=pg.locator('[data-sos-share]').input_value();assert json.loads(value)['format']=='save-garage-smart-outfit'
                    pg.locator('[data-sos-file="outfit"]').set_input_files({'name':'outfit.json','mimeType':'application/json','buffer':value.encode()})
                    pg.locator('[data-sos="variant"]').first.wait_for()
                    from playwright.sync_api import expect
                    expect(pg.locator('[data-sos=variant]')).to_have_count(1)
                    assert not errors,errors
                    pg.screenshot(path=str(ROOT/f'smart-outfit-{w}x{h}-{lang}.png'))
                    # The real Wardrobe draft is now the ONLY output of Studio.
                    who=pg.locator('[data-sos-field="who"]').input_value()
                    target=json.loads(value)['target']
                    ack=pg.locator('[data-sos-field="ack"]')
                    if ack.count():ack.check()
                    original_bytes=app.slot_bytes(app.STATE['slots'][0])
                    original_modified=bool(app.STATE['slots'][0].get('modified'))
                    snapshot=lambda:pg.evaluate("()=>Object.keys(sessionStorage).filter(k=>k.startsWith('sg-wdx-draft:')).map(k=>sessionStorage.getItem(k))")
                    draft_before=snapshot()
                    job_before=app.JOB.get('id')

                    # Open the actual wardrobe viewer temporarily, compare, leave without changing the draft.
                    pg.locator('.sos-footer [data-sos="preview"]').click()
                    expect(pg.locator('[data-wdx-smart-preview="true"]')).to_have_count(1,timeout=60000)
                    expect(pg.locator('[data-smart-back]')).to_be_visible()
                    assert not pg.locator('[data-wdx-write]:visible').count()
                    assert app.slot_bytes(app.STATE['slots'][0])==original_bytes
                    compare=pg.locator('[data-smart-compare]')
                    expect(compare).to_be_enabled(timeout=60000)
                    pg.screenshot(path=str(ROOT/f'smart-outfit-{w}x{h}-{lang}-preview.png'))
                    compare.click()
                    expect(compare).to_have_attribute('aria-pressed','true')
                    expect(compare).to_be_enabled(timeout=60000)
                    compare.click()
                    expect(compare).to_have_attribute('aria-pressed','false')
                    assert snapshot()==draft_before
                    assert app.JOB.get('id')==job_before
                    pg.locator('[data-smart-back]').click()
                    expect(pg.locator('.sos-dialog[open]')).to_have_count(1,timeout=60000)
                    assert pg.locator('[data-sos=variant]').count()==1
                    assert snapshot()==draft_before
                    ack=pg.locator('[data-sos-field="ack"]')
                    if ack.count():ack.check()
                    pg.locator('[data-sos="apply"]').click()
                    expect(pg.locator('.sos-dialog')).to_have_count(0,timeout=60000)
                    expect(pg.locator('[data-wdx-undo]')).to_be_enabled(timeout=30000)
                    assert snapshot()!=draft_before
                    drafts=[json.loads(x) for x in snapshot()]
                    assert any([[p['id'],p['state']] for p in d['outfits'][who]['pieces']]==target['kits'] for d in drafts)
                    assert app.JOB.get('id')==job_before
                    assert app.slot_bytes(app.STATE['slots'][0])==original_bytes
                    assert bool(app.STATE['slots'][0].get('modified'))==original_modified
                    # Undo/redo is the same Wardrobe history, not a detached studio simulation.
                    pg.locator('[data-wdx-undo]').click()
                    expect(pg.locator('[data-wdx-redo]')).to_be_enabled()
                    pg.locator('[data-wdx-redo]').click()
                    assert app.slot_bytes(app.STATE['slots'][0])==original_bytes
                    if w==320:
                        pg.locator('[data-wdx-write]:visible').first.click()
                        dlg=pg.locator('[data-wdx-write-dlg][open]')
                        expect(dlg).to_be_visible(timeout=30000)
                        slot=dlg.locator('[data-wdx-slot]').input_value()
                        expect(dlg.locator('[data-wdx-write-go]')).to_be_enabled(timeout=30000)
                        dlg.locator('[data-wdx-write-go]').click()
                        expect(dlg).to_have_count(0,timeout=30000)
                        # Original Write stages edits; only the subsequent manual Save writes bytes.
                        assert app.slot_bytes(app.STATE['slots'][0])==original_bytes
                        pg.locator('[data-act="save"]:visible').last.click(timeout=30000)
                        pg.wait_for_timeout(1500)
                        confirm=pg.locator('[data-act="sv3-ask-yes"]:visible')
                        if confirm.count():confirm.first.click()
                        import time
                        end=time.time()+75
                        while time.time()<end and not app.STATE['slots'][0].get('modified'):pg.wait_for_timeout(250)
                        from outfiteditor import export
                        edited=app.local_result(app.STATE['slots'][0]).read_bytes()
                        assert export(edited,who,slot)['kits']==target['kits']
                        assert app.STATE['slots'][0].get('modified')
                    assert not errors,errors
                    print(f'PASS {w}×{h} {lang} icon, preview only, undo/redo, explicit wear and manual Write path',flush=True)
                    pg.close()
                browser.close()
        finally:srv.shutdown();thread.join()
if __name__=='__main__':run()
