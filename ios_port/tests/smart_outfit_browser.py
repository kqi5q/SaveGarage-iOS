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
                browser=pw.chromium.launch(args=['--no-sandbox'])
                for w,h,lang in [(320,568,'en'),(393,760,'ar'),(852,355,'en')]:
                    pg=browser.new_page(viewport={'width':w,'height':h},is_mobile=True,has_touch=True,device_scale_factor=1)
                    errors=[];pg.on('pageerror',lambda f:errors.append(str(f)))
                    pg.on('response',lambda r: print('Studio HTTP',r.status,r.url.rsplit('/',1)[-1],flush=True) if '/api/smart-outfit/' in r.url else None)
                    pg.route('**/*',lambda r:r.continue_() if r.request.url.startswith((base,'blob:','data:')) else r.abort())
                    pg.goto(base+'/?sg_token='+token,wait_until='domcontentloaded')
                    if lang=='ar':pg.locator('#lang').select_option('ar')
                    pg.locator('[data-act="tab"][data-tab="wardrobe"]:visible').first.click(timeout=30000)
                    pg.locator('[data-act="smart-outfit-open"]').click(timeout=30000)
                    pg.locator('.sos-dialog[open] [data-sos-field="prompt"]').wait_for()
                    pg.locator('[data-sos-field="who"]').select_option('jason')
                    pg.locator('[data-sos-field="prompt"]').fill('طقم عسكري أسود مع درع وخوذة وماسك')
                    pg.locator('[data-sos="generate"]').click(timeout=30000)
                    try: pg.locator('.sos-piece').first.wait_for(timeout=60000)
                    except Exception:
                        print('Studio diagnostic', pg.locator('.sos-dialog').inner_text()[:2000], errors, flush=True)
                        pg.screenshot(path=str(ROOT/f'smart-outfit-{w}x{h}-failure.png'))
                        raise
                    assert pg.locator('[data-sos="variant"]').count()==5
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
                    # Real click -> save job -> exact edited file -> local resume.
                    if w==320:
                        who=pg.locator('[data-sos-field="who"]').input_value()
                        slot=pg.locator('[data-sos-field="slot"]').input_value()
                        target=json.loads(value)['target']
                        ack=pg.locator('[data-sos-field="ack"]')
                        if ack.count():ack.check()
                        overwrite=pg.locator('[data-sos-field="overwrite"]')
                        if overwrite.count():overwrite.check()
                        pg.locator('[data-sos="apply"]').click()
                        expect(pg.locator('.sos-footer [role="status"]')).to_contain_text('Saved and verified',timeout=180000)
                        from outfiteditor import export
                        edited=app.local_result(app.STATE['slots'][0]).read_bytes()
                        assert export(edited,who,slot)['kits']==target['kits']
                        assert app.STATE['slots'][0].get('modified')
                        assert pg.locator('[data-sos="saveExport"]').count()==1
                        pg.locator('.sos-footer [data-sos="close"]').click()
                        pg.locator('.sos-dialog').wait_for(state='detached')
                    elif w==852:
                        ack=pg.locator('[data-sos-field="ack"]')
                        if ack.count():ack.check()
                        overwrite=pg.locator('[data-sos-field="overwrite"]')
                        if overwrite.count():overwrite.check()
                        pg.locator('[data-sos="manual"]').click()
                        pg.locator('.sos-dialog').wait_for(state='detached',timeout=30000)
                        assert pg.locator('[data-act="wd-sub"][data-sub="editor"][aria-selected="true"]').count()
                    else:pg.locator('[data-sos="close"]').click()
                    print(f'PASS {w}×{h} {lang} generate, import, preview, favorite, fixed footer, save or manual path')
                    pg.close()
                browser.close()
        finally:srv.shutdown();thread.join()
if __name__=='__main__':run()
