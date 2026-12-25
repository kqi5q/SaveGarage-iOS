"""Full local HTTP save pipeline, export and resume using synthetic saves."""
import hashlib,json,os,secrets,sys,tempfile,threading,time,urllib.request,urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/p) for p in ('engine','engine/workers','vendor','tests','ios_port/src/garagemobile')]
from test_smart_outfit import FullSaveIntegration
def run():
    with tempfile.TemporaryDirectory() as tmp:
        token=secrets.token_urlsafe(32)
        os.environ.update(SAVEGARAGE_DATA=tmp,SAVEGARAGE_HOST='127.0.0.1',SAVEGARAGE_PORT='0',SAVEGARAGE_TOKEN=token,SAVEGARAGE_NO_BROWSER='1',SAVEGARAGE_DESKTOP='1',SAVEGARAGE_SHELL='ios/1.0')
        import app,outfiteditor as X
        from local_resume import LocalResume
        app.DATA.mkdir(parents=True,exist_ok=True);app.load_signin();app.keep_limits()
        raw=FullSaveIntegration().raw()
        app.open_decrypted('SARC0007',raw)
        resume=LocalResume(app);assert resume.capture()
        original=Path(app.STATE['session'])/'dec'/'sdimg_SAVEDATASARC0007'/'SARC0007'
        srv=app.ThreadingHTTPServer(('127.0.0.1',0),app.H);app.SRV['s']=srv
        thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
        base=f'http://127.0.0.1:{srv.server_address[1]}'
        def api(path,body=None,raw=False):
            req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers={'X-SaveGarage-Token':token,'Content-Type':'application/json'})
            try:
                with urllib.request.urlopen(req,timeout=90) as r:
                    b=r.read();return b if raw else json.loads(b)
            except urllib.error.HTTPError as e:
                return json.loads(e.read())
        try:
            state=api('/api/state'); sel=state['selectionId']; file=state['slots'][0]['file']
            selected={}
            for who in ('jason','lucia'):
                req={'file':file,'selectionId':sel,'who':who}
                rid=secrets.token_hex(16)
                request={**req,'action':'generate','requestId':rid,'prompt':'black tactical armour helmet mask','level':'Extreme','density':100}
                first=api('/api/smart-outfit/start',request)
                assert first['status']=='pending',first
                second=api('/api/smart-outfit/start',request)
                assert second['status'] in ('pending','done'),second
                stale=api('/api/smart-outfit/status?selectionId=wrong&requestId='+rid)
                assert stale.get('error')=='selection_changed',stale
                for _ in range(400):
                    response=api('/api/smart-outfit/status?selectionId='+sel+'&requestId='+rid)
                    if response['status']=='done':break
                    time.sleep(.1)
                assert response['status']=='done',response
                got=response['result']
                assert api('/api/smart-outfit/start',request)==response
                changed=api('/api/smart-outfit/start',{**request,'prompt':'different theme'})
                assert changed.get('error')=='bad_request',changed
                assert len(got['variants'])==5,got
                v=got['variants'][0]; slot=got['slot']; target=v['target']; req={**req,'slot':slot,'target':target}
                stale=api('/api/smart-outfit/verify',{**req,'selectionId':'wrong'})
                assert stale.get('error')=='selection_changed',stale
                notsaved=api('/api/smart-outfit/verify',req);assert not notsaved.get('saved'),notsaved
                selected[who]={'slots':{slot:target},'allowUntested':v['allowUntested']}
                check=api('/api/outfit-editor/check',{'file':file,'edit':selected})
                assert not check.get('refused'),check
                job=api('/api/patch',{'slot':file,'selectionId':sel,'outfitEditor':selected})
                assert job.get('job'),job
                for _ in range(150):
                    state=api('/api/state');j=state['job']
                    if j['status']!='running':break
                    time.sleep(.1)
                assert j['status']=='done',j
                verified=api('/api/smart-outfit/verify',req)
                assert verified.get('saved'),verified
                data=api('/api/local-file?selectionId='+sel,raw=True)
                assert hashlib.sha256(data).hexdigest()==verified['sha256']
                assert X.export(data,who,slot)['kits']==target['kits']
                assert original.read_bytes()==raw
                print('PASS saved, read back, exported',who,len(target['kits']),flush=True)
            assert resume.capture()
            app.close_decrypted(sel)
            assert LocalResume(app).restore()
            restored=app.local_result(app.STATE['slots'][0]).read_bytes()
            for who,v in selected.items():
                for slot,target in v['slots'].items():
                    assert X.export(restored,who,slot)['kits']==target['kits']
            assert original.read_bytes()==raw
            print('PASS both outfits remain after restart, original unchanged',flush=True)
        finally:srv.shutdown();thread.join()
if __name__=='__main__':run()
