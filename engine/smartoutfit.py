# Save Garage - GNU GPL v3; see LICENSE and NOTICE.
"""Local outfit proposals. Names guide ranking only; every write uses the existing editor's evidence and guards."""
import re
import random
import unicodedata
import equip
import featurelib as F
import garmentnames as GN
import garmentfamilies as GF
import items
import money
import moddedlooks
import outfiteditor as X
import outfits as O

LEVELS = ('Normal', 'Rare', 'Modded', 'Extreme')
COLORS = {
    'black': ('black','jet black','اسود','سوداء','سودا','سود'),
    'white': ('white','off white','ابيض','بيضاء','ابيضه','بيض'),
    'gray': ('gray','grey','رمادي','رصاصي'),
    'green': ('green','olive','اخضر','خضراء','زيتي'),
    'blue': ('blue','navy','ازرق','زرقاء','كحلي'),
    'red': ('red','احمر','حمراء'),
    'brown': ('brown','بني'),
    'pink': ('pink','وردي'), 'purple': ('purple','بنفسجي'),
    'yellow': ('yellow','اصفر'), 'orange': ('orange','برتقالي'),
    'gold': ('gold','ذهبي'), 'silver': ('silver','فضي'), 'beige': ('beige','tan','بيج'),
}
ROLES = {
    'helmet': ('helmet','combat helmet','خوذه','خوذة'),
    'mask': ('mask','balaclava','face cover','ماسك','قناع','لثام'),
    'glasses': ('glasses','goggles','eyewear','نظارات','نظاره'),
    'armour': ('armour','armor','vest','chest guard','درع','ستره واقيه'),
    'arms': ('arm pads','armorarm','armour arm','واقي ذراع'),
    'legs': ('leg pads','armorleg','واقي ساق'),
    'gloves': ('glove','قفاز','قفازات'),
    'belt': ('duty belt','belt','holster','حزام'),
    'bag': ('backpack','rucksack','bag','حقيبه','شنطه'),
    'boots': ('boot','shoe','sneaker','حذاء','جزمة','بوت'),
    'pants': ('trouser','cargo','pant','jeans','shorts','بنطلون','سروال','شورت'),
    'top': ('shirt','top','hoodie','jacket','sweater','tee','قميص','تيشيرت','جاكيت','هودي'),
    'head': ('cap','hat','beanie','قبعه','طاقيه'),
    'neck': ('necklace','chain','pendant','scarf','سلسله','عقد'),
    'watch': ('watch','wristwatch','ساعه'),
    'bracelet': ('bracelet','wristband','اسوره'),
    'ring': ('ring','خاتم'), 'ears': ('earring','piercing','حلق'),
    'socks': ('sock','جوارب'),
}
STYLE = {
    'heist': ('bank heist','heist','robbery','سرقه بنك','سطو','سرقه مصرف'),
    'gang': ('street gang','gangster','gang','عصابه','عصابات'),
    'tactical': ('military','tactical','swat','police','combat','army','black ops','operator','عسكري','تكتيكي','شرطه','جيش','قتالي'),
    'streetwear': ('streetwear','street','casual','hoodie','ستريت','كاجوال','شارع'),
    'luxury': ('luxury','formal','suit','designer','فخم','رسمي','فاخر'),
    'cyberpunk': ('cyberpunk','futuristic','neon','سايبر','مستقبلي'),
}
CORE = ('top','pants','boots')
HEIST = ('mask','gloves','armour','belt','bag','top','pants','boots','glasses')
GANG = ('top','pants','boots','head','neck','watch','glasses')

TACTICAL = ('armour','helmet','mask','glasses','gloves','belt','bag','top','pants','boots','arms','legs')
EXTRAS = ('glasses','gloves','belt','bag','head','neck','watch','bracelet','ring','ears','socks')
# Upstream documents this exact incorrect label in moddedlooks.py; do not sell it as a black item.
COLOR_OVERRIDE = {'ec27a5ec': 'camo'}

def norm(s):
    s = unicodedata.normalize('NFKC', str(s or '')).lower()
    return re.sub(r'[\u064b-\u065f\u0670ـ]', '', s).translate(str.maketrans('أإآىة','ااايه'))

def hits(text, words):
    return any(norm(w) in text for w in words)

def describe(prompt, image_color=''):
    t = norm(prompt)
    colors = [c for c, aliases in COLORS.items() if hits(t, aliases)]
    color = colors[0] if colors else image_color if image_color in COLORS else ''
    styles = [s for s,a in STYLE.items() if hits(t,a)]
    style = styles[0] if styles else 'casual'
    roles = [r for r,a in ROLES.items() if hits(t,a)]
    # Associate a color immediately following a role (Arabic or English) or a color preceding it.
    per = {}
    for role, aliases in ROLES.items():
        for a in aliases:
            for col, words in COLORS.items():
                for word in words:
                    pattern = r'(?:'+re.escape(norm(a))+r'\s+(?:اللون\s+)?'+re.escape(norm(word))+r'|'+re.escape(norm(word))+r'\s+'+re.escape(norm(a))+r')'
                    if re.search(pattern,t): per[role] = col
    return {'style':style, 'color':color, 'roles':roles,'roleColors':per}

def _text(g):
    e = items.ITEMS.get(g,{})
    p = GN.parts(g)
    label = GN.label(g) or e.get('t') or e.get('n') or X.D.NAMES.get(X._hex(g)) or equip.EXTRA_NAMES.get(g) or ''
    return label, norm(' '.join(str(x or '') for x in [label,e.get('n'),X.D.NAMES.get(X._hex(g)),equip.EXTRA_NAMES.get(g)])), p

def _role(t, e):
    # The name of a print (gold chain, ring, baggy) is not an accessory.
    cat=e.get('cat')
    label=t.split(' garment')[0]
    def m(pattern): return re.search(pattern,label) is not None
    if cat in ('tops','bottoms','shoes','glasses'):
        if cat=='tops' and m(r'\b(?:armou?r|body armor|chest guard|tactical vest)\b'): return 'armour'
        if cat=='shoes' and m(r'\bsocks?\b'): return 'socks'
        return {'tops':'top','bottoms':'pants','shoes':'boots','glasses':'glasses'}[cat]
    if cat in ('hats',None,'other'):
        if m(r'\b(?:helmet|hard hat)\b') or 'helmettactical' in t: return 'helmet'
        if m(r'\b(?:mask|balaclava|respirator|face cover)\b'): return 'mask'
        if m(r'\b(?:cap|hat|beanie)\b'): return 'head'
    if cat in ('bags','other',None):
        if m(r'\b(?:arm pads?|armou?r arms?)\b') or 'armorarm' in t: return 'arms'
        if m(r'\b(?:leg pads?|armou?r legs?)\b') or 'armorleg' in t: return 'legs'
        if m(r'\b(?:armou?r|vest|chest guard)\b') or 'armortorso' in t: return 'armour'
        if m(r'\bgloves?\b') or 'glovestactical' in t: return 'gloves'
        if m(r'\b(?:belt|holster)\b') or 'beltattachment' in t: return 'belt'
        if m(r'\b(?:backpack|rucksack|bag)\b'): return 'bag'
    if cat in ('jewellery','piercings',None):
        if m(r'\b(?:earrings?|piercings?)\b'): return 'ears'
        if m(r'\b(?:watch|wristwatch)\b'): return 'watch'
        if m(r'\b(?:bracelet|wristband)\b'): return 'bracelet'
        if m(r'\b(?:rings?)\b'): return 'ring'
        if m(r'\b(?:necklace|chain|pendant|scarf)\b') and not m(r'\b(?:shirt|print|bodysuit|pants)\b'): return 'neck'
    if cat is None:
        if m(r'\b(?:glasses|goggles|shades)\b'): return 'glasses'
        if m(r'\b(?:boots?|shoes?|sneakers?)\b'): return 'boots'
        if m(r'\bsocks?\b'): return 'socks'
        if m(r'\b(?:pants?|trousers?|cargos?|jeans|shorts)\b'): return 'pants'
        if m(r'\b(?:top|shirt|hoodie|jacket|tee)\b'): return 'top'
    return None

def _named_color(label):
    t=norm(label)
    for c,a in COLORS.items():
        if any(re.search(r'(?<![a-z])'+re.escape(norm(w))+r'(?![a-z])',t) for w in a): return c
    if 'khaki' in t: return 'beige'
    return ''

def _color(g, label, parts):
    h=X._hex(g)
    if h in COLOR_OVERRIDE: return COLOR_OVERRIDE[h],'corrected from documented game observation'
    v=GF.VARIANTS.get(h)
    if v:
        name=_named_color(v[1] or label)
        visual=_named_color(v[5])
        if v[3] and v[4] in ('swatch','preset','thumb') and visual:
            return visual, f"{v[4]} {v[3]}; catalogue {v[1] or 'unnamed'}"+("; label differs from swatch" if name and name!=visual else "")+"; not console verified"
        if name: return name, f"catalogue {v[2] or 'label'}; no reliable swatch; not console verified"
    name=_named_color(label)
    return (name,'catalogue label; in-game colour not verified') if name else ('','colour not named in catalogue')

def _evidence(b, who):
    s=F.Save(b); t=s.text(X.SEC); O._layout(t)
    return X._Evidence(t,s.text(money.SEC_INV),who)

def _state(ev,g,preferred,level,xbox):
    allow = level in ('Modded','Extreme')
    unt = level == 'Extreme'
    states = list(dict.fromkeys([*preferred,*sorted(ev.states.get(g,())),*sorted(ev.story_states.get(g,())),*ev.game_states(g),*ev.kind_states(g),ev.family_state(g),ev.guess(g),X.BASE]))
    if g not in ev.states and g not in ev.story_states:
        slot=equip._kit_slot(g,ev.rowmap)
        if slot is not None:
            st,_=equip.state_for(ev.t,ev.who,g,slot,ev.rowmap)
            if st is not None: states.insert(0,st)
    for st in states:
        if st is None: continue
        p=ev.garment(g,st,allow,False,unt,xbox)
        # No unknown state acknowledgement or same-slot override. Any experimental part is identified.
        if set(p) <= set(X.ALLOWED_CODES):
            return st,p
    return None,None

def _entry(ev,g,st,probs,role,label,text,parts):
    c=ev.component(g,st); color,confidence=_color(g,label,parts)
    return {'id':X._hex(g),'state':X._hex(st),'name':label or c.get('name') or X._hex(g),
            'role':role,'slot':c['slot'],'slotName':c['slotName'],'color':color,'colorConfidence':confidence,
            'owned':c['owned'],'source':parts[-1] if parts else 'save catalogue','warnings':probs,
            'maskMayDisappear':X._hex(g) in O.mask_ids(),'colourIndex':parts[2] if parts else None,
            'swatch':(GF.VARIANTS.get(X._hex(g)) or [None,None,None,None])[3],
            'armourMayRevert':X._hex(g) in set(O.armour_ids())|set(O.vest_ids())}

def _available_slots(ev):
    active=int(ev.entry[equip.K_ACTIVE]['$data'],16)
    return [X._hex(s) for s in O.OUTFIT_ORDER if s!=O.HIDDEN and s!=active and s not in ev.unknown]

def generate(b, who, prompt, level='Extreme', density=100, slot=None, locked=(), image_color='', seed=0, xbox=False, replace_id=None):
    if who not in X.WHO or level not in LEVELS or not isinstance(prompt,str) or len(prompt)>1200 or not isinstance(density,int) or not 0<=density<=100 or not isinstance(locked,(list,tuple)) or len(locked)>X.MAX_KITS or not isinstance(seed,int):
        raise F.FeatureError('bad_request')
    ev=_evidence(b,who); avail=_available_slots(ev)
    if not avail: raise F.FeatureError('slot_unknown')
    if slot is None:
        slot=next((s for s in avail if not ev.recs[int(s,16)][0]),avail[0])
    if slot not in avail: raise F.FeatureError('not_offered')
    info=describe(prompt,image_color)
    styles=info['style']; wanted=list(dict.fromkeys([*info['roles'],*({'tactical':TACTICAL,'heist':HEIST,'gang':GANG}.get(styles,CORE)),*CORE]))
    extras=[r for r in EXTRAS if r not in wanted]
    extra_count=round(len(extras)*density/100*({'Normal':.35,'Rare':.5,'Modded':.75,'Extreme':1}[level]))
    wanted+=extras[:extra_count]
    if level=='Extreme' and styles=='tactical': wanted+= [r for r in ('arms','legs') if r not in wanted]
    known={g for g,e in items.ITEMS.items() if e.get('l')==4 and items.WHO_CODE[who] in e.get('c','')}
    if level!='Normal': known |= set(ev.states)|set(ev.story_states)
    preferred={}
    if level in ('Modded','Extreme'):
        for lk in moddedlooks.LOOKS:
            if lk['who']!=who: continue
            for h,st in lk['kits']:
                g=int(h,16); known.add(g); preferred.setdefault(g,[]).append(int(st,16))
        known |= {int(h,16) for h,e in items.TRY_ON.items() if e.get('who')==who}
    replace_role=None
    if replace_id is not None:
        excluded=equip.parse_hash(replace_id)
        if excluded not in known: raise F.FeatureError('unverified_garment', replace_id)
        label,t,parts=_text(excluded)
        replace_role=_role(t,items.ITEMS.get(excluded,{}))
        if not replace_role: raise F.FeatureError('not_offered','replacement role not identified')
        wanted=[replace_role]
    else: excluded=None
    # Index by role and rank by explicit color/style first, then rarity and known ownership.
    pool={r:[] for r in wanted}; all_meta={}
    for g in sorted(known):
        if g==excluded: continue
        label,t,parts=_text(g)
        role=_role(t,items.ITEMS.get(g,{}))
        if role not in pool: continue
        color,_=_color(g,label,parts); target=info['roleColors'].get(role,info['color'])
        # Unknown or different color is an explicit fallback rather than a false match.
        score= (65 if target and target==color else -20 if target and color else 0)
        family=GF.VARIANTS.get(X._hex(g))
        if target and target==color and family and family[3] and family[4] in ('swatch','preset','thumb'):
            score+=12
            label_color=_named_color(family[1])
            if label_color and label_color!=target: score-=24
        if styles!='casual' and hits(t,STYLE.get(styles,())): score+=38
        if styles in ('tactical','heist'):
            if role=='mask' and hits(t,('ski mask','balaclava','respirator')): score+=45
            if role=='glasses' and hits(t,('goggles','sport','tactical','aviator')): score+=24
            if role=='pants' and hits(t,('cargo','tactical','combat')): score+=48
            if role=='pants' and hits(t,('motocross','skirt','shorts')): score-=50
            if role=='pants' and hits(t,('pantscargo','utility cargos','kneepad')): score+=30
            if role=='top' and hits(t,('combat','tactical','swat','military','army','utility')): score+=38
            if role=='bag' and hits(t,('air tank','diving','purse','handbag')): score-=65
            if role=='bag' and hits(t,('backpack','rucksack','tactical bag')): score+=35
        if styles=='heist':
            if role=='top' and hits(t,('hoodie','jacket','sweater','utility')): score+=45
            if role=='mask' and hits(t,('ski mask','balaclava','plain black')): score+=45
            if role=='head' and hits(t,('beanie','cap')): score+=30
        if styles=='gang':
            if role=='top' and hits(t,('hoodie','varsity','street','graphic','oversized')): score+=55
            if role=='pants' and hits(t,('jeans','cargo','baggy')): score+=46
            if role=='boots' and hits(t,('sneakers','trainer','high top')): score+=45
            if role=='neck' and hits(t,('chain','pendant')): score+=40
        if styles=='luxury':
            if role=='top' and hits(t,('dress shirt','button','blazer','suit','polo')): score+=48
            if role=='pants' and hits(t,('dress pants','suit','tailored','slacks')): score+=40
            if role=='boots' and hits(t,('loafer','derby','oxford','dress shoe')): score+=40
        if styles=='streetwear':
            if role=='top' and hits(t,('hoodie','street','graphic','jacket')): score+=38
            if role=='boots' and hits(t,('sneaker','trainer')): score+=30
        if target and color==target and any(c!=target and hits(norm(label),a) for c,a in COLORS.items()): score-=16
        if styles=='tactical' and role in ('armour','helmet','arms','legs','belt','gloves') and hits(t,STYLE['tactical']): score+=22
        e=items.ITEMS.get(g,{})
        rare=ev.catalog(g) is None or bool(set(e.get('tg',[])) & {'story','edited','gamedata','itemdb'})
        score+= (7 if rare and level!='Normal' else 0) + (4 if g in ev.owned else 0) + (3 if g in ev.states else 0)
        pool[role].append((score,g)); all_meta[g]=(role,label,t,parts)
    picks={}
    for role, ranked in pool.items():
        picks[role]=[]
        for score,g in sorted(ranked,key=lambda x:(-x[0],x[1]))[:90]:
            st,pr=_state(ev,g,preferred.get(g,[]),level,xbox)
            if st is not None:
                picks[role].append((score,g,st,pr))
                if len(picks[role])>=18: break
    fixed=[]
    for pair in locked:
        if not isinstance(pair,(list,tuple)) or len(pair)!=2: raise F.FeatureError('bad_request')
        g,st=map(equip.parse_hash,pair)
        if g not in known:
            raise F.FeatureError('unverified_garment',X._hex(g))
        pr=ev.garment(g,st,level in ('Modded','Extreme'),False,level=='Extreme',xbox)
        if set(pr)-set(X.ALLOWED_CODES): raise F.FeatureError(pr[0],X._hex(g))
        if g not in all_meta:
            label,t,parts=_text(g); role=_role(t,items.ITEMS.get(g,{}))
            all_meta[g]=(role or 'extra',label,t,parts)
        fixed.append((g,st,pr))
    def clash(chosen,g):
        if any(x[0]==g for x in chosen): return True
        return X.slot_clash([(x[0],equip._kit_slot(x[0],ev.rowmap)) for x in chosen]+[(g,equip._kit_slot(g,ev.rowmap))])
    if len({g for g,s,p in fixed})!=len(fixed) or X.slot_clash([(g,equip._kit_slot(g,ev.rowmap)) for g,s,p in fixed]):
        raise F.FeatureError('slot_clash','locked pieces')
    variants=[]; seen=set(); failures=[]
    rng=random.Random(seed)
    for n in range(18):
        chosen=list(fixed); omissions=[]; used_roles={all_meta[g][0] for g,s,p in fixed}
        for role in wanted:
            if role in used_roles: continue
            if role=='head' and 'helmet' in used_roles:
                omissions.append({'role':role,'reason':'another head cover is already selected','alternatives':[]}); continue
            ranked=picks[role]
            if n and ranked:
                # Vary only amongst the strongest candidates, honour colour on alternatives.
                ranked=sorted(ranked,key=lambda x:-(x[0]+rng.uniform(0,15 if n<7 else 30)))
            conflicts=[]
            for _,g,st,pr in ranked:
                if clash(chosen,g): conflicts.append(X._hex(g)); continue
                if len(chosen)>=X.MAX_KITS: break
                chosen.append((g,st,pr));used_roles.add(role);break
            else:
                omissions.append({'role':role,'reason':'slot conflict' if conflicts else 'no verified compatible state in catalogue','alternatives':conflicts[:4]})
        if not chosen or (replace_role and replace_role not in used_roles): continue
        key=tuple(sorted((g,st) for g,st,p in chosen))
        if key in seen: continue
        seen.add(key)
        target={'kits':[[X._hex(g),X._hex(st)] for g,st,p in chosen],'label':X._hex(X.GENERIC),'flag':0}
        if any('unwritten_garment' in p for g,st,p in chosen): target['allowUnwritten']=True
        edit={who:{'slots':{slot:target},'allowUntested':level=='Extreme'},'xbox':bool(xbox)}
        try:
            probs=X.check(b,edit)[who][slot]
            if set(probs)-set(X.ALLOWED_CODES): continue
            out,_=X.apply(b,edit)
            exp=X.export(out,who,slot)
            if exp['kits']!=target['kits'] or exp['label']!=target['label'] or exp['flag']!=target['flag']: raise F.FeatureError('verify_failed')
        except F.FeatureError as e:
            # report actual refusal; never silently drop a locked or conflicting piece
            failures.append({'reason':str(e),'detail':getattr(e,'detail',None)})
            continue
        pieces=[_entry(ev,g,st,p,*all_meta[g]) for g,st,p in chosen]
        for piece in pieces:
            want=info['roleColors'].get(piece['role'],info['color'])
            if want and piece['color']!=want:
                omissions.append({'role':piece['role'],'reason':f"requested {want}; catalogue colour {piece['color'] or 'unknown'}",'alternatives':[X._hex(g) for _,g,_,_ in picks.get(piece['role'],[]) if _color(g,all_meta[g][1],all_meta[g][3])[0]==want][:4]})
        variants.append({'target':target,'pieces':pieces,'omissions':omissions,'warnings':probs,'allowUntested':level=='Extreme','verifiedRoundTrip':True,
                         'matchedColors':sum(bool(info['roleColors'].get(p['role'],info['color'])) and p['color']==info['roleColors'].get(p['role'],info['color']) for p in pieces)})
        if len(variants)==5: break
    return {'character':who,'slot':slot,'intent':info,'variants':variants,'roles':wanted,'slots':avail,'failures':failures[:6],
            'note':'Compatibility and save round-trip checked; in-game appearance, armour and mask retention are not guaranteed.'}

def inspect(b, who, slot, target, allow_untested=False, xbox=False):
    """Validate imported or manually altered outfit against this save; no files mutated."""
    if who not in X.WHO or not isinstance(allow_untested,bool):
        raise F.FeatureError('bad_request')
    ev=_evidence(b,who)
    if slot not in _available_slots(ev):
        raise F.FeatureError('not_offered')
    ks,label,flag=X._target(target)
    if not ks: raise F.FeatureError('bad_request','empty outfit')
    edit={who:{'slots':{slot:target},'allowUntested':allow_untested},'xbox':bool(xbox)}
    probs=X.check(b,edit)[who][slot]
    if set(probs)-set(X.ALLOWED_CODES): raise F.FeatureError(probs[0])
    out,_=X.apply(b,edit)
    got=X.export(out,who,slot)
    if got['kits']!=[list(map(X._hex,k)) for k in ks] or got['label']!=X._hex(label) or got['flag']!=flag:
        raise F.FeatureError('verify_failed')
    pieces=[]
    for g,st in ks:
        name,t,parts=_text(g)
        pr=ev.garment(g,st,target.get('allowUnwritten',False),g in X._whole(ev,int(slot,16),ks),allow_untested,xbox)
        pieces.append(_entry(ev,g,st,pr,_role(t,items.ITEMS.get(g,{})) or 'extra',name,t,parts))
    return {'target':target,'pieces':pieces,'omissions':[],'warnings':probs,'allowUntested':allow_untested,'verifiedRoundTrip':True}

def search(b, who, query='', rare_only=False, level='Extreme', slot=None, xbox=False):
    """Search actual compatible catalogue/mission pieces; no speculative hashes."""
    if who not in X.WHO or level not in LEVELS or not isinstance(query,str) or len(query)>120 or not isinstance(rare_only,bool):
        raise F.FeatureError('bad_request')
    ev=_evidence(b,who)
    if slot not in _available_slots(ev): raise F.FeatureError('not_offered')
    q=norm(query); intent=describe(query)
    known={g for g,e in items.ITEMS.items() if e.get('l')==4 and items.WHO_CODE[who] in e.get('c','')}
    if level!='Normal': known |= set(ev.states)|set(ev.story_states)
    preferred={}
    if level in ('Modded','Extreme'):
        for lk in moddedlooks.LOOKS:
            if lk['who']==who:
                for h,st in lk['kits']:
                    g=int(h,16);known.add(g);preferred.setdefault(g,[]).append(int(st,16))
        known |= {int(h,16) for h,e in items.TRY_ON.items() if e.get('who')==who}
    matches=[]
    for g in sorted(known):
        label,t,parts=_text(g); role=_role(t,items.ITEMS.get(g,{}))
        if not role: continue
        e=items.ITEMS.get(g,{})
        rare=ev.catalog(g) is None or bool(set(e.get('tg',[])) & {'story','edited','gamedata','itemdb'})
        if rare_only and not rare: continue
        color,_=_color(g,label,parts)
        direct=q and (q in t or q.removeprefix('0x')==X._hex(g))
        semantic=bool(intent['roles'] or intent['color'] or intent['style']!='casual') and (not intent['roles'] or role in intent['roles']) and (not intent['color'] or color==intent['color']) and (intent['style']=='casual' or hits(t,STYLE[intent['style']]))
        if q and not direct and not semantic: continue
        matches.append((int(bool(direct))*20+int(rare)*5+int(bool(color)),g,role,label,t,parts))
    out=[]
    for _,g,role,label,t,parts in sorted(matches,key=lambda x:(-x[0],x[1]))[:120]:
        st,pr=_state(ev,g,preferred.get(g,[]),level,xbox)
        if st is None: continue
        out.append(_entry(ev,g,st,pr,role,label,t,parts))
        if len(out)==40: break
    return {'pieces':out,'totalCandidates':len(matches)}
