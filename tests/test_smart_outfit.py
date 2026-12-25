"""Synthetic saves only: proposals, real identifiers, per-layer validation and write/read round trip."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import unittest
import test_outfits as T
import smartoutfit as S
import outfiteditor as X
import equip
import featurelib as F
import items
import outfits
import synth

class SmartOutfit(unittest.TestCase):
    def setUp(self):
        self.b=T.save()
    def test_prompt(self):
        r=S.describe('أبي طقم عسكري أسود مع درع أبيض وخوذة وماسك')
        self.assertEqual((r['style'],r['color'],r['roleColors']['armour']),('tactical','black','white'))
        self.assertEqual(S.describe('black tactical outfit with white pants')['roleColors']['pants'],'white')
        self.assertEqual(S.describe('casual outfit','green')['color'],'green')
    def test_themes_distinct_and_valid(self):
        themes=('black bank heist outfit','black street gang outfit','luxury formal white shirt black pants','black cyberpunk outfit')
        signatures=set()
        for who in X.WHO:
            for prompt,style in zip(themes,('heist','gang','luxury','cyberpunk')):
                with self.subTest(who=who,style=style):
                    r=S.generate(self.b,who,prompt,'Extreme',density=45)
                    self.assertEqual(r['intent']['style'],style)
                    self.assertEqual(len(r['variants']),5)
                    v=r['variants'][0]
                    sig=(who,tuple(sorted(tuple(k) for k in v['target']['kits'])))
                    self.assertNotIn(sig,signatures)
                    signatures.add(sig)
                    self.assertEqual(S.inspect(self.b,who,r['slot'],v['target'],v['allowUntested'])['target'],v['target'])
        self.assertEqual(S.describe('طقم سرقة بنك اسود')['style'],'heist')
        self.assertEqual(S.describe('طقم عصابات')['style'],'gang')
    def test_tactical_every_character_every_level(self):
        for who in X.WHO:
            for level in S.LEVELS:
                with self.subTest(who=who,level=level):
                    r=S.generate(self.b,who,'طقم عسكري أسود مع درع وخوذة وماسك ونظارات وقفازات وحزام وحقيبة',level)
                    self.assertEqual(len(r['variants']),5)
                    signatures=set()
                    ev=S._evidence(self.b,who)
                    for v in r['variants']:
                        self.assertTrue(v['verifiedRoundTrip'])
                        self.assertLessEqual(len(v['pieces']),X.MAX_KITS)
                        self.assertEqual(len(v['pieces']),len({p['id'] for p in v['pieces']}))
                        k=tuple(sorted(tuple(x) for x in v['target']['kits']))
                        self.assertNotIn(k,signatures);signatures.add(k)
                        self.assertFalse(X.slot_clash([(int(g,16),equip._kit_slot(int(g,16),ev.rowmap)) for g,s in k]))
                        allowed=set(items.ITEMS)|set(ev.states)|set(ev.story_states)|{int(h,16) for lk in S.moddedlooks.LOOKS if lk['who']==who for h,st in lk['kits']}|{int(h,16) for h in items.TRY_ON}
                        self.assertTrue(all(int(p['id'],16) in allowed for p in v['pieces']))
                        self.assertTrue(all(p['role']!='bag' or 'baggy' not in p['name'].lower() for p in v['pieces']))
                        checked=S.inspect(self.b,who,r['slot'],v['target'],v['allowUntested'])
                        self.assertEqual(checked['target'],v['target'])
                        edit={who:{'slots':{r['slot']:v['target']},'allowUntested':v['allowUntested']}}
                        out,_=X.apply(self.b,edit)
                        self.assertEqual(X.export(out,who,r['slot'])['kits'],v['target']['kits'])
                        # unrelated sections are untouched (wardrobe inventory and appearance are the intended changes)
                        before,after=synth.sections(self.b),synth.sections(out)
                        for h in before:
                            if h not in (X.SEC,S.money.SEC_INV): self.assertEqual(before[h],after[h])
                    if level=='Extreme':
                        self.assertGreaterEqual(len(r['variants'][0]['pieces']),10)
                        self.assertTrue({'helmet','armour','mask','gloves','belt','pants','boots'} <= {p['role'] for p in r['variants'][0]['pieces']})
    def test_lock_regenerate_and_single_replace(self):
        r=S.generate(self.b,'jason','black tactical outfit','Extreme')
        v=r['variants'][0]; locked=v['target']['kits'][:3]
        r2=S.generate(self.b,'jason','black tactical outfit','Extreme',locked=locked,seed=9)
        self.assertTrue(r2['variants'])
        for x in r2['variants']: self.assertTrue(all(k in x['target']['kits'] for k in locked))
        to_replace=next(p['id'] for p in v['pieces'] if p['role']=='pants')
        fixed=[k for k in v['target']['kits'] if k[0]!=to_replace]
        r3=S.generate(self.b,'jason','black tactical outfit','Extreme',locked=fixed,replace_id=to_replace)
        self.assertTrue(r3['variants'])
        for x in r3['variants']:
            self.assertTrue(all(k in x['target']['kits'] for k in fixed))
            self.assertNotIn(to_replace,[p['id'] for p in x['pieces']])
            self.assertEqual(len(x['pieces']),len(v['pieces']))
    def test_unknown_identifiers_and_wrong_character(self):
        for kwargs in ({'locked':[['deadbeef','44e21c90']]},{'slot':'deadbeef'},{'level':'Unknown'},{'density':101}):
            with self.assertRaises(F.FeatureError):S.generate(self.b,'jason','tactical',**kwargs)
        with self.assertRaises(F.FeatureError):S.generate(self.b,'other','tactical')
    def test_color_mismatch_report(self):
        r=S.generate(self.b,'lucia','white pants white armour and boots','Extreme')
        for v in r['variants']:
            for p in v['pieces']:
                if p['color']!='white':
                    self.assertTrue(any(o['role']==p['role'] and 'requested white' in o['reason'] for o in v['omissions']))
        self.assertEqual(S._color(int('ec27a5ec',16),'Black',None)[0],'camo')
    def test_density(self):
        a=S.generate(self.b,'jason','black casual','Extreme',density=0)
        b=S.generate(self.b,'jason','black casual','Extreme',density=100)
        self.assertGreater(len(b['variants'][0]['pieces']),len(a['variants'][0]['pieces']))
    def test_search_real_catalogue(self):
        r=S.generate(self.b,'jason','black military')
        for query in ('درع أسود','helmet','63eebfa8',''):
            rows=S.search(self.b,'jason',query,False,'Extreme',r['slot'])['pieces']
            self.assertTrue(rows)
            self.assertLessEqual(len(rows),40)
            if query=='63eebfa8': self.assertEqual([p['id'] for p in rows],[query])
        self.assertTrue(S.search(self.b,'jason','',True,'Extreme',r['slot'])['pieces'])
        with self.assertRaises(F.FeatureError): S.search(self.b,'jason','',False,'Extreme','deadbeef')

    def test_studio_assets_and_entry(self):
        root=Path(__file__).resolve().parents[1]
        js=(root/'ui/smart-outfit.js').read_text()
        app=(root/'ui/app.js').read_text()
        wardrobe=(root/'ui/wardrobe/index.js').read_text()
        self.assertIn('data-wdx-smart',wardrobe)
        self.assertIn('smartOutfit: (bridge, from)',app)
        adapter=app.split('smartOutfit: (bridge, from)',1)[1].split('lastCheck:',1)[0]
        self.assertNotIn('oeSet(',adapter)
        self.assertNotIn('saveSlot(',adapter)
        self.assertNotIn('data-act="smart-outfit-open"',app)
        self.assertIn('ctx.store.commit(next,{who,label:',wardrobe)
        self.assertIn('ctx.viewer.dress(showing)',wardrobe)
        self.assertIn('/api/smart-outfit/inspect',js)
        self.assertIn('100dvh',(root/'ui/smart-outfit.css').read_text())
        self.assertIn('smart-outfit.js',(root/'ui/index.html').read_text())


class FullSaveIntegration(unittest.TestCase):
    def raw(self):
        import test_platforms as P
        data=synth.sections(T.save()); base=synth.sections(P.money_jsav())
        data[S.money.SEC_STAT]=base[S.money.SEC_STAT]
        def binary(x): return x.encode() if isinstance(x,str) else x
        return P.jsav_like([(h,binary(x)) for h,x in data.items()],[(S.money.SEC_LEDGER,binary(base[S.money.SEC_LEDGER]))])
    def test_full_save_and_backup(self):
        import tempfile, unittest.mock as mock, app, savedit
        raw=self.raw()
        result=S.generate(raw,'jason','black tactical armour helmet mask','Extreme')
        target=result['variants'][0]['target']
        edit={'outfitEditor':{'jason':{'slots':{result['slot']:target},'allowUntested':True}}}
        out,log=savedit.apply(raw,edit)
        self.assertTrue(log)
        self.assertEqual(X.export(out,'jason',result['slot'])['kits'],target['kits'])
        out=S.money.repad(out)
        app.validate_recovery(out)
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(app,'DATA',Path(tmp)),mock.patch.object(app,'note_store'),mock.patch.object(app,'log'):
            sess=Path(tmp)/'current';sess.mkdir()
            slot={'inner':'SARC0007'}
            ident=app.smart_outfit_local_backup(sess,slot,raw)
            backup=Path(tmp)/'decrypted-edits'/ident/'edited'/'SARC0007'
            self.assertEqual(backup.read_bytes(),raw)
            self.assertEqual(app.smart_outfit_local_backup(sess,slot,raw),ident)
            (sess/'edited').mkdir();(sess/'edited'/'SARC0007').write_bytes(out)
            ident2=app.smart_outfit_local_backup(sess,slot,raw)
            self.assertNotEqual(ident,ident2)
            self.assertEqual((Path(tmp)/'decrypted-edits'/ident2/'edited'/'SARC0007').read_bytes(),out)
            self.assertEqual(backup.read_bytes(),raw)


if __name__=='__main__': unittest.main()
