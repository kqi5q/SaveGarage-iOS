/* Save Garage — local, evidence-checked outfit studio. GPLv3. */
(() => {
  'use strict';
  const KEY = 'sg-smart-outfits-v1', BACKUPS = 'sg-smart-outfit-backups-v1', LAST = 'sg-smart-outfit-last-v1';
  const HEX = /^[0-9a-f]{8}$/i;
  const read = (key, fallback) => { try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch { return fallback; } };
  const put = (key, val) => { try { localStorage.setItem(key, JSON.stringify(val)); return true; } catch { return false; } };
  const e = v => String(v ?? '').replace(/[&<>"']/g, x => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
  const isTarget = t => t && Object.keys(t).every(k => ['kits','label','flag','allowUnwritten'].includes(k)) && Array.isArray(t.kits) && t.kits.length > 0 && t.kits.length <= 60 && t.kits.every(k => Array.isArray(k) && k.length === 2 && k.every(x => typeof x === 'string' && HEX.test(x))) && typeof t.label === 'string' && HEX.test(t.label) && Number.isInteger(t.flag) && t.flag >= 0 && t.flag <= 999 && (t.allowUnwritten === undefined || typeof t.allowUnwritten === 'boolean');
  const exportOf = (who, v, title) => ({format:'save-garage-smart-outfit', version:1, character:who, title:String(title||'Outfit').slice(0,100), target:v.target, allowUntested:!!v.allowUntested});
  const valid = x => x && x.format === 'save-garage-smart-outfit' && x.version === 1 && ['jason','lucia'].includes(x.character) && isTarget(x.target) && typeof x.allowUntested === 'boolean';
  const colors = {black:[24,25,28],white:[235,232,225],gray:[127,130,133],green:[62,95,55],blue:[39,78,144],red:[175,40,41],brown:[100,65,40],beige:[205,184,148],pink:[220,130,174],purple:[105,65,141],yellow:[228,194,43],orange:[222,114,40]};
  // Only read-only Smart Outfit operations use this transport. Short requests,
  // idempotent start IDs, and polling recover after WKWebView drops a connection.
  // Save / Write is NEVER retried here.
  async function transport(path, body, alive = () => true, options = {}) {
    const action = String(path).split('/').pop();
    if (!['generate','inspect','search'].includes(action)) throw Error('Unsupported Studio operation');
    const fetcher=options.fetcher || window.fetch.bind(window);
    const wait=options.wait || (ms=>new Promise(resolve=>setTimeout(resolve,ms)));
    const requestId=Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,'0')).join('');
    const input={...body,action,requestId};
    const deadline=Date.now()+(options.timeout||120000);
    const assertAlive=()=>{if(!alive())throw Object.assign(Error('Save selection changed. Reopen Studio.'),{code:'selection_changed'});};
    async function json(path,init={}) {
      assertAlive();
      let r;
      try {
        r=await fetcher(path,{...init,cache:'no-store',signal:AbortSignal.timeout(9000)});
      } catch(e){throw Object.assign(Error('The local engine connection was interrupted.'),{code:'studio_transport',transient:true});}
      let data;
      try{data=await r.json();}catch{throw Object.assign(Error('The local engine response was incomplete.'),{code:'studio_transport',transient:true});}
      if(!r.ok)throw Object.assign(Error(data.error||'Studio request failed'),{code:data.error,detail:data.detail,transient:r.status>=500});
      assertAlive();
      return data;
    }
    const statusPath='/api/smart-outfit/status?selectionId='+encodeURIComponent(body.selectionId)+'&requestId='+requestId;
    let needsStart=true, failures=0;
    while(Date.now()<deadline) {
      assertAlive();
      try{
        const result=needsStart
          ?await json('/api/smart-outfit/start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(input)})
          :await json(statusPath);
        failures=0;
        if(result.status==='done')return result.result;
        if(result.status==='pending')needsStart=false;
        else if(result.status==='missing'||result.status==='busy')needsStart=true;
        else throw Object.assign(Error('Unexpected Studio response'),{code:'studio_transport',transient:true});
      }catch(err){
        if(!err.transient)throw err;
        failures++;
        // The POST might have arrived before its response was lost. Look up
        // the same ID before attempting another idempotent start.
        needsStart=false;
        if(failures>=8)throw Object.assign(Error('The local outfit engine did not respond. Close and reopen Studio, then retry.'),{code:'studio_transport'});
      }
      await wait(Math.min(1600,500+failures*150));
    }
    throw Object.assign(Error('The local outfit engine is taking too long. Retry from Studio.'),{code:'studio_timeout'});
  }
  let active, cached = null;
  const THEMES = [
    ['Bank heist','سرقة بنك','Black bank heist outfit tactical vest black mask gloves goggles black cargo pants combat boots'],
    ['Black Ops','عمليات خاصة','Black military tactical outfit with helmet armour mask gloves goggles backpack and duty belt'],
    ['Street gang','عصابات','Black street gang outfit streetwear layered hoodie cargo pants sneakers cap chain'],
    ['Luxury','فخم','Luxury formal outfit with white shirt black pants black shoes gold watch and glasses'],
    ['Streetwear','شارع','Urban streetwear with cargo pants sneakers cap and jacket'],
    ['Cyberpunk','مستقبلي','Black cyberpunk outfit with futuristic mask and glasses']
  ];
  async function palette(file) {
    if (!file || !file.type.startsWith('image/') || file.size > 15*1024*1024) throw Error('Select an image under 15 MB.');
    const url=URL.createObjectURL(file);
    try {
      const im=new Image(); im.src=url; await im.decode();
      const c=document.createElement('canvas'); c.width=c.height=40;
      const ctx=c.getContext('2d',{willReadFrequently:true});
      // Sample centre (clothes rather than the outer background). No upload, no model or identity analysis.
      ctx.drawImage(im,im.width*.20,im.height*.18,im.width*.60,im.height*.67,0,0,40,40);
      const d=ctx.getImageData(0,0,40,40).data, bins={};
      for(let i=0;i<d.length;i+=4) {
        if(d[i+3]<200) continue;
        const [r,g,b]=[d[i],d[i+1],d[i+2]];
        const k=Object.entries(colors).sort((a,z)=>a[1].reduce((s,v,j)=>s+(v-[r,g,b][j])**2,0)-z[1].reduce((s,v,j)=>s+(v-[r,g,b][j])**2,0))[0][0];
        bins[k]=(bins[k]||0)+1;
      }
      return {color:Object.entries(bins).sort((a,b)=>b[1]-a[1])[0]?.[0]||'',url};
    } catch(err) { URL.revokeObjectURL(url); throw err; }
  }
  async function open(host, from) {
    if(active) return;
    const ar=host.lang()==='ar', t=(en,a)=>ar?a:en, roles={helmet:['Helmet','خوذة'],mask:['Mask','ماسك'],glasses:['Glasses','نظارات'],armour:['Armour','درع'],arms:['Arm pads','واقي ذراع'],legs:['Leg pads','واقي ساق'],gloves:['Gloves','قفازات'],belt:['Belt','حزام'],bag:['Bag','حقيبة'],boots:['Shoes','حذاء'],pants:['Bottoms','بنطلون'],top:['Top','قميص'],head:['Headwear','غطاء رأس'],neck:['Neck accessory','إكسسوار رقبة'],watch:['Watch','ساعة'],bracelet:['Bracelet','سوار'],ring:['Ring','خاتم'],ears:['Earrings','حلق'],socks:['Socks','جوارب']};
    const role=x=>roles[x] ? t(...roles[x]) : x;
    const last=read(LAST,{});
    const remembered=cached?.context===host.context() && cached.who===host.who() ? cached : null;
    const st={who:host.who(),level:'Extreme',density:100,prompt:typeof last.prompt==='string'?last.prompt:'',slot:'',variants:[],selected:0,locks:new Set(),busy:false,saved:null,err:'',history:[],seed:0,photo:'',imageColor:'',expand:false,compare:false,ack:false,overwrite:false,q:'',showFav:false,share:'',favorites:read(KEY,[]),backups:read(BACKUPS,[]),showBackups:false,catalogQuery:'',catalogRare:true,catalogResults:[],catalogOpen:false};
    if(remembered) Object.assign(st,{prompt:remembered.prompt,level:remembered.level,density:remembered.density,variants:remembered.variants,selected:remembered.selected,seed:remembered.seed,locks:new Set(remembered.locks),ack:remembered.ack});
    const initialPins=()=>{for(const k of host.pinned?.(st.who)||[]) st.locks.add(k[0]);};
    const remember=()=>{cached={context:host.context(),who:st.who,prompt:st.prompt,level:st.level,density:st.density,variants:st.variants,selected:st.selected,seed:st.seed,locks:[...st.locks],ack:st.ack};};
    if(!Array.isArray(st.favorites)) st.favorites=[];
    if(!Array.isArray(st.backups)) st.backups=[];
    const dlg=document.createElement('dialog'); dlg.className='sos-dialog'; dlg.dir=ar?'rtl':'ltr'; dlg.setAttribute('aria-label','Smart Outfit Studio');
    const errorMessage=err=>{
      if(err?.code==='studio_transport')return t('Local engine connection interrupted. Retry generation; your outfit has not changed.','انقطع الاتصال بالمحرك المحلي. أعد محاولة التوليد؛ لبستك لم تتغير.');
      if(err?.code==='studio_timeout')return t('The local engine took too long. Retry generation.','استغرق المحرك المحلي وقتًا طويلًا. أعد محاولة التوليد.');
      return String(err?.message||err)+(err?.detail?' · '+String(err.detail):'');
    };
    const fatal=msg=>{st.err=String(msg||'Error');st.busy=false;st.expand=false;draw();};
    const saveContext=host.context();
    const contextOK=()=>host.context()===saveContext;
    const current=()=>st.variants[st.selected];
    const caution=v=>!!(v&&(v.target.allowUnwritten||v.warnings?.length||v.pieces?.some(x=>x.maskMayDisappear||x.armourMayRevert||!x.color||x.warnings?.length)));
    const snapshot=()=>{st.history.push({variants:st.variants,selected:st.selected,locks:[...st.locks]});if(st.history.length>30)st.history.shift();};
    const char=()=>host.character(st.who);
    const slots=()=>host.slots(st.who);
    const ensureSlot=()=>{const list=slots();if(!list.some(x=>x.slot===st.slot))st.slot=(list.find(x=>x.empty)||list[0])?.slot||'';};
    function draw() {
      ensureSlot(); const v=current(), p=v?.pieces||[], available=slots(), orig=host.before(st.who,st.slot), filtered=p.filter(x=>!st.q||`${x.name} ${x.id} ${x.role} ${x.color}`.toLowerCase().includes(st.q.toLowerCase()));
      const btn=(action,label,other='')=>`<button type="button" data-sos="${action}" ${other}>${e(label)}</button>`;
      dlg.classList.toggle('sos-expanded',st.expand);
      dlg.innerHTML=`<header class="sos-header"><div><small>Save Garage / Outfit Lab</small><h2>Smart Outfit Studio</h2><p>${t('Local styling • real catalogue • no API','تنسيق محلي • كتالوج حقيقي • بدون API')}</p></div>${btn('close','✕','aria-label="Close studio" class="sos-close"')}</header>
       <div class="sos-scroll"><div class="sos-work">
        <section class="sos-panel sos-controls"><h3>${t('Design your outfit','صمّم طقمك')}</h3>
        <div class="sos-row"><label>${t('Character','الشخصية')}<select data-sos-field="who"><option value="lucia" ${st.who==='lucia'?'selected':''}>Lucia</option><option value="jason" ${st.who==='jason'?'selected':''}>Jason</option></select></label>
        <label>${t('Modification level','مستوى التعديل')}<select data-sos-field="level">${['Normal','Rare','Modded','Extreme'].map(x=>`<option ${st.level===x?'selected':''}>${x}</option>`).join('')}</select></label></div>
        <p class="sos-note">${t('Extreme fills compatible slots, but never forces a known collision. Some combinations may disappear in game.','Extreme يملأ الطبقات المتوافقة دون فرض تعارض معروف. بعض التركيبات قد تختفي داخل اللعبة.')}</p>
        <label>${t('Describe the look (Arabic or English)','اكتب الوصف بالعربي أو الإنجليزي')}<textarea data-sos-field="prompt" maxlength="1200" rows="4" placeholder="${e(t('Black military outfit with helmet, armour and mask','طقم عسكري أسود مع درع وخوذة وماسك'))}">${e(st.prompt)}</textarea></label>
        <h4>${t('Ready-made outfit themes','أطقم جاهزة حسب الجو')}</h4>
        <div class="sos-chips">${THEMES.map(([en,ar,p])=>`<button type="button" data-sos="preset" data-value="${e(p)}">${e(t(en,ar))}</button>`).join('')}</div>
        <p class="sos-note">${t('Tap a theme to generate five matching outfits, or write your own description.','اضغط على الجو المطلوب لتوليد خمسة أطقم منسقة أو اكتب وصفك الخاص.')}</p>
        <label>${t('Accessory density','كثافة الإكسسوارات')} <output>${st.density}%</output><input type="range" data-sos-field="density" min="0" max="100" value="${st.density}"></label>
        <details><summary>${t('Reference photo (local colour matching)','صورة مرجعية (مطابقة الألوان محليًا)')}</summary><label class="sos-note">${t('Extracts approximate palette; describe the garment type in the prompt. It does not identify clothing or upload the image.','يستخرج لونًا تقريبيًا فقط. صف نوع الملابس بالنص، الصورة لا تُرفع ولا يتعرف النظام على نوع كل قطعة.') }<input type="file" accept="image/*" data-sos-file="image"></label>
        ${st.photo?`<div class="sos-reference"><img src="${e(st.photo)}" alt="Reference photo"><label>${t('Palette','اللون')}<select data-sos-field="imageColor">${Object.keys(colors).map(c=>`<option ${c===st.imageColor?'selected':''}>${c}</option>`).join('')}</select></label>${btn('removePhoto',t('Remove','إزالة'))}</div>`:''}</details>
        <p class="sos-note">${t('Preview only. Choose the actual outfit slot later with Write in the wardrobe.','المعاينة فقط. اختر خانة الحفظ لاحقًا من زر Write داخل محرر الملابس.')}</p>
        ${caution(v)?`<label class="sos-check"><input type="checkbox" data-sos-field="ack" ${st.ack?'checked':''}> ${t('I understand colours and experimental pieces may differ in game','أفهم أن الألوان والقطع التجريبية قد تختلف داخل اللعبة')}</label>`:''}
        <div class="sos-actions">${btn('generate',st.busy?t('Generating locally…','جاري التوليد محليًا…'):(st.err?t('Retry generation','أعد محاولة التوليد'):(v?t('Refresh 5 outfits','أعد تنسيق ٥ أطقم'):t('Generate 5 outfits','ولّد ٥ أطقم'))),`class="sos-primary" ${st.busy||!st.slot?'disabled':''}`)}${btn('undo',t('Undo','تراجع'),st.history.length&&!st.busy?'':'disabled')}</div>
        <div class="sos-actions">${btn('favorites',t('Favorites','المفضلة'))}${btn('backups',t('Backups','النسخ الاحتياطية'))}<label class="sos-import">${t('Import outfit','استيراد طقم')}<input type="file" accept=".json,application/json" data-sos-file="outfit"></label></div>
        ${st.showFav?`<div class="sos-fav"><h4>${t('Saved looks','أطقم محفوظة')}</h4>${st.favorites.map((x,i)=>valid(x)&&x.character===st.who?`<div>${btn('loadFav',x.title,`data-i="${i}"`)}${btn('delFav','×',`data-i="${i}" aria-label="Remove favorite"`)}</div>`:'').join('')||e(t('No saved looks here yet.','لا توجد أطقم محفوظة لهذه الشخصية.'))}</div>`:''}
        ${st.showBackups?`<div class="sos-fav"><h4>${t('Previous outfit records','سجلات الأطقم السابقة')}</h4><p class="sos-note">${t('Recover a previous outfit into an available slot. Original full saves are managed in Save Garage history.','استرجع طقمًا سابقًا إلى خانة متاحة. التخزينات الأصلية الكاملة في سجل Save Garage.')}</p>${st.backups.map((x,i)=>valid(x)&&x.character===st.who?btn('loadBackup',x.title,`data-i="${i}"`):'').join('')||e(t('No prior outfit backups.','لا توجد نسخ أطقم سابقة.'))}</div>`:''}
        </section>
        <section class="sos-panel sos-preview"><div class="sos-preview-head"><h3>${t('Outfit preview','معاينة الطقم')}</h3><div>${btn('expand',st.expand?t('Shrink','تصغير'):t('Expand','توسيع'))}${btn('compare',st.compare?t('Hide before','إخفاء السابق'):t('Before / after','قبل / بعد'))}</div></div>
        ${st.err?`<p class="sos-error" role="alert">${e(st.err)}</p>`:''}
        ${st.busy?`<p role="status">${t('Checking real garment hashes and save round-trip…','جاري فحص المعرفات وسلامة إعادة فتح التخزينة…')}</p>`:''}
        <div class="sos-variants">${st.variants.map((a,i)=>btn('variant',`${i+1} · ${a.pieces.length} ${t('pieces','قطعة')}`,`data-i="${i}" aria-pressed="${i===st.selected}" ${st.busy?'disabled':''}`)).join('')}</div>
        ${st.compare?`<div class="sos-before"><h4>${t('Before · your current outfit','قبل · اللبسة الحالية')}</h4><div class="sos-mosaic">${orig.slice(0,60).map(x=>host.pic(st.who,x.id)).join('')||e(t('Empty','فارغة'))}</div><h4>${t('After · selected outfit','بعد · الطقم المختار')}</h4><div class="sos-mosaic">${p.map(x=>host.pic(st.who,x.id)).join('')||e(t('No selection','لا يوجد اختيار'))}</div></div>`:''}
        ${v&&st.variants.length>1?`<div class="sos-actions">${btn('next',t('Try another outfit','جرّب طقمًا آخر'),st.busy?'disabled':'')}${btn('preview',t('3D preview','معاينة 3D'),st.busy?'disabled':'')}</div>`:''}
        ${v&&p.some(x=>x.armourMayRevert||x.maskMayDisappear||!x.color||x.warnings?.length)?`<p class="sos-risk" role="note">${t('Some colours or pieces may differ in game. Review warnings before wearing.','قد تختلف بعض الألوان والقطع داخل اللعبة. راجع التنبيهات قبل تركيب الطقم.')}</p>`:''}
        ${v?`<div class="sos-meta"><b>${p.length} / 60</b> ${t('pieces in editor record','قطعة في سجل المحرر')} · ${new Set(p.map(x=>x.slot).filter(Boolean)).size} ${t('identified layer slots','طبقة معروفة')} · ${v.verifiedRoundTrip?t('Save round-trip passed','نجح فحص التخزينة'):t('Needs verification','يحتاج التحقق')}</div>
         <div class="sos-actions">${btn('favorite',t('Save favorite','حفظ في المفضلة'))}${btn('export',t('Export / copy','تصدير / نسخ'))}</div>
         <label>${t('Search in outfit · name / colour / hash','بحث في الطقم · اسم / لون / كود')}<input type="search" data-sos-field="q" value="${e(st.q)}"></label>
         <div class="sos-pieces">${filtered.map(x=>`<article class="sos-piece"><div class="sos-thumb">${host.pic(st.who,x.id)}</div><div><b data-no-i18n>${e(x.name)}</b><small>${e(role(x.role))} · <code>${e(x.id)}</code> · ${e(x.color||t('unknown colour','لون غير مؤكد'))}</small><small>${e(x.slotName||t('Costume layer / unknown slot','طبقة زي / خانة غير معروفة'))}</small>${/^#[0-9a-f]{6}$/i.test(x.swatch||'')?`<span class="sos-color" style="background:${e(x.swatch)}" title="${e(x.swatch)}"></span>`:''}
          ${x.armourMayRevert?`<span class="sos-risk">${t('Armour may use the active vest colour in game','قد يستخدم الدرع لون السترة النشطة داخل اللعبة')}</span>`:''}${x.maskMayDisappear?`<span class="sos-risk">${t('Mask may disappear in game','قد يختفي الماسك داخل اللعبة')}</span>`:''}${x.warnings?.length?`<span class="sos-risk">${t('Experimental','تجريبي')} · ${e(x.warnings.join(', '))}</span>`:''}<small>${e(x.colorConfidence)}</small></div><div class="sos-piece-actions">${btn('lock',st.locks.has(x.id)?'🔒':'🔓',`data-id="${x.id}" aria-label="${t('Lock piece','تثبيت القطعة')}" aria-pressed="${st.locks.has(x.id)}"`)}${btn('replace',t('Swap','بدّل'),`data-id="${x.id}" ${st.busy?'disabled':''}`)}${btn('remove','−',`data-id="${x.id}" ${st.busy?'disabled':''} aria-label="Remove piece"`)}</div></article>`).join('')}</div>
         <details open class="sos-warnings"><summary>${t('Missing pieces, compatibility and alternatives','القطع الناقصة والتوافق والبدائل')} · ${v.omissions?.length||0}</summary><p>${t('A checked write is not proof the look renders inside GTA VI. Colour names are catalogue metadata, not measured console pixels.','نجاح الحفظ لا يعني أن الطقم يظهر كاملًا داخل اللعبة. الألوان أسماء من الكتالوج وليست تأكيدًا من PS5.')}</p>${(v.omissions||[]).map(o=>`<p><b>${e(role(o.role))}:</b> ${e(o.reason)} ${o.alternatives?.length?`<code>${e(o.alternatives.join(', '))}</code>`:''}</p>`).join('')}</details>`:!st.busy?`<div class="sos-empty"><strong>✦</strong><p>${t('Generate a look or import a saved outfit.','ولّد طقم أو استورد طقم محفوظ.')}</p></div>`:''}
        ${st.share?`<label>${t('Outfit JSON (copy or download)','كود الطقم (انسخ أو حمّل)')}<textarea readonly rows="5" data-sos-share>${e(st.share)}</textarea></label><div class="sos-actions">${btn('copy',t('Copy','نسخ'))}${btn('download',t('Download JSON','تحميل JSON'))}</div>`:''}
        <details ${st.catalogOpen?'open':''} data-sos-catalog class="sos-catalog"><summary>${t('Find rare and hidden clothing in real catalogue','البحث عن القطع النادرة والمخفية')}</summary>
          <label>${t('Name / role / colour / hash','الاسم / النوع / اللون / الكود')}<input type="search" data-sos-field="catalogQuery" value="${e(st.catalogQuery)}" maxlength="120"></label>
          <label class="sos-check"><input type="checkbox" data-sos-field="catalogRare" ${st.catalogRare?'checked':''}> ${t('Rare / game outfit pieces','القطع النادرة وأطقم المهمات')}</label>
          ${btn('catalogSearch',t('Search catalogue','بحث في الكتالوج'),st.busy?'disabled':'')}
          <div class="sos-pieces">${st.catalogResults.map(x=>`<article class="sos-piece"><div class="sos-thumb">${host.pic(st.who,x.id)}</div><div><b>${e(x.name)}</b><small>${e(role(x.role))} · ${e(x.id)} · ${e(x.color||'unknown')}</small><small>${e(x.warnings?.join(', ')||'')}</small></div>${btn('catalogAdd',t('Add','إضافة'),`data-id="${x.id}" ${st.busy?'disabled':''}`)}</article>`).join('')}</div></details>
        </section></div></div>
       <footer class="sos-footer"><div>${st.err?'<b class="sos-error" role="alert">'+e(st.err)+'</b>':'<b>'+p.length+' '+e(t('pieces selected','قطعة مختارة'))+'</b><small>'+e(t('Nothing is saved automatically.','لا يتم الحفظ تلقائيًا.'))+'</small>'}</div><div>${btn('preview',t('3D preview','معاينة 3D'),v&&!st.busy?'':'disabled')}${btn('apply',st.busy?t('Checking…','يتحقق…'):t('Wear outfit','البس الطقم'),v&&!st.busy&&st.slot?'class="sos-primary"':'class="sos-primary" disabled')}</div></footer>`;
      for(const el of dlg.querySelectorAll('select,input,textarea')) if((st.busy||st.saved) && !el.readOnly) el.disabled=true;
    }
    async function request(path,body) {
      const r=await host.api(path,{...body,who:st.who,slot:st.slot});
      if(!contextOK() || !dlg.isConnected || !dlg.open) throw Error(t('Save selection changed. Reopen studio.','تغيرت التخزينة. أعد فتح الاستوديو.'));
      if(r?.refused) throw Error([r.refused,r.detail].filter(Boolean).join(': '));
      return r;
    }
    async function generate(locked=null, replacing=null) {
      if(st.busy||!st.slot)return;
      const prev=current();st.err='';st.busy=true;draw();
      try {
        put(LAST,{prompt:st.prompt});
        const r=await request('/api/smart-outfit/generate',{prompt:st.prompt,level:st.level,density:st.density,imageColor:st.imageColor,seed:++st.seed,replaceId:replacing,locked:locked||[...new Map([...(host.pinned?.(st.who)||[]),...(prev?.target.kits||[])].filter(k=>st.locks.has(k[0])).map(k=>[k[0],k])).values()]});
        let next=r.variants||[];
        if(replacing && prev) next=next.filter(v=>!v.target.kits.some(k=>k[0]===replacing));
        if(!next.length) throw Error(t('No safe alternative found. Existing pieces were kept.','لم نجد بديلًا متوافقًا؛ لم تتغير القطع.')+' '+(r.failures||[]).map(x=>x.reason).join(', '));
        snapshot();st.variants=next;st.selected=0;st.share='';st.q='';st.ack=false;
      }catch(err){st.err=errorMessage(err);}
      finally{st.busy=false;draw();}
    }
    async function load(obj) {
      if(!valid(obj))return fatal(t('Invalid outfit file.','ملف طقم غير صالح.'));
      if(st.busy)return;
      if(obj.character!==st.who) {st.who=obj.character;st.slot='';ensureSlot();}
      if(!st.slot)return fatal(t('No compatible slot.','لا توجد خانة متوافقة.'));
      st.err='';st.busy=true;draw();
      try {const v=await request('/api/smart-outfit/inspect',{target:obj.target,allowUntested:obj.allowUntested});snapshot();st.variants=[v];st.selected=0;st.locks.clear();st.q='';st.share='';st.ack=false;}
      catch(err){st.err=errorMessage(err);}finally{st.busy=false;draw();}
    }
    async function apply(previewOnly=false) {
      const v=current();if(!v||st.busy||!contextOK())return;
      if(!slots().some(x=>x.slot===st.slot))return fatal(t('No validation slot available.','لا توجد خانة متاحة لفحص الطقم.'));
      const needsAck=caution(v);
      if(!previewOnly&&needsAck&&!st.ack)return fatal(t('Confirm the experimental warning above.','فعّل تأكيد التنبيه التجريبي في الخيارات أعلاه.'));
      st.busy=true;st.err='';draw();
      try{
        const got=await request('/api/smart-outfit/inspect',{target:v.target,allowUntested:!!v.allowUntested});
        remember();
        if(previewOnly){
          const preview={target:got.target,allowUntested:!!got.allowUntested,locks:[...st.locks],canWear:!needsAck||st.ack};
          // The actual 3D wardrobe stage shows the candidate temporarily, not the editable draft.
          dlg.close();
          await host.preview(st.who,st.slot,preview);
          return;
        }
        st.committing=true;
        await host.stage(st.who,st.slot,got.target,!!got.allowUntested,true,[...st.locks]);
        dlg.close();
      }catch(err){if(dlg.isConnected&&dlg.open)fatal(errorMessage(err));else if(st.committing)host.notify?.(errorMessage(err));}finally{st.committing=false;}
    }
    dlg.addEventListener('click',async ev=>{
      const b=ev.target.closest('[data-sos]');if(!b)return;const a=b.dataset.sos,id=b.dataset.id,i=Number(b.dataset.i),v=current();
      if(a==='close'){if(!st.committing)dlg.close();return;}
      if(a==='saveExport'&&st.saved?.local){dlg.close();await host.exportSaved();return;}
      if(st.busy||st.saved)return;
      if(a==='generate')return generate();
      if(a==='catalogSearch'){
        st.busy=true;st.err='';st.catalogOpen=true;draw();
        try{const r=await request('/api/smart-outfit/search',{query:st.catalogQuery,rareOnly:st.catalogRare,level:st.level});st.catalogResults=r.pieces||[];}
        catch(err){st.err=errorMessage(err);}finally{st.busy=false;draw();}return;
      }
      if(a==='catalogAdd'){
        const piece=st.catalogResults.find(x=>x.id===id);
        if(!piece)return;
        const target=v?{...v.target,kits:[...v.target.kits,[piece.id,piece.state]]}:{kits:[[piece.id,piece.state]],label:'cbe62f7c',flag:0};
        if(target.kits.filter(k=>k[0]===piece.id).length>1)return fatal(t('This piece is already selected.','القطعة موجودة بالفعل.'));
        if(piece.warnings?.includes('unwritten_garment'))target.allowUnwritten=true;
        st.busy=true;st.err='';draw();
        try{const next=await request('/api/smart-outfit/inspect',{target,allowUntested:st.level==='Extreme'||!!v?.allowUntested});snapshot();st.variants=[next];st.selected=0;st.ack=false;}
        catch(err){st.err=errorMessage(err)+' · '+t('No piece removed; replace manually or select a different layer.','لم نحذف أي قطعة؛ بدّل القطعة يدويًا أو اختر طبقة أخرى.');}finally{st.busy=false;draw();}return;
      }
      if(a==='apply'||a==='preview')return apply(a==='preview');
      if(a==='preset'){st.prompt=b.dataset.value;return generate();}
      if(a==='variant'||a==='next'){snapshot();st.selected=a==='next'?(st.selected+1)%st.variants.length:i;const ids=new Set(current()?.target.kits.map(k=>k[0])||[]);st.locks=new Set([...st.locks].filter(x=>ids.has(x)));st.share='';st.ack=false;draw();return;}
      if(a==='undo'){const h=st.history.pop();if(h){st.variants=h.variants;st.selected=h.selected;st.locks=new Set(h.locks);st.share='';}draw();return;}
      if(a==='lock'){st.locks.has(id)?st.locks.delete(id):st.locks.add(id);draw();return;}
      if(a==='replace'&&v){if(st.locks.has(id))return fatal(t('Unlock the piece first.','فك تثبيت القطعة أولًا.'));return generate(v.target.kits.filter(k=>k[0]!==id),id);}
      if(a==='remove'&&v){
        if(st.locks.has(id))return fatal(t('Unlock the piece first.','فك تثبيت القطعة أولًا.'));
        const target={...v.target,kits:v.target.kits.filter(k=>k[0]!==id)};
        st.busy=true;draw();try{const next=await request('/api/smart-outfit/inspect',{target,allowUntested:v.allowUntested});snapshot();st.variants=st.variants.map((x,j)=>j===st.selected?next:x);}catch(err){st.err=errorMessage(err);}finally{st.busy=false;draw();}return;
      }
      if(a==='expand')st.expand=!st.expand;
      if(a==='compare')st.compare=!st.compare;
      if(a==='favorites')st.showFav=!st.showFav;
      if(a==='backups')st.showBackups=!st.showBackups;
      if(a==='loadBackup')return load(st.backups[i]);
      if(a==='removePhoto'){URL.revokeObjectURL(st.photo);st.photo='';st.imageColor='';}
      if(a==='favorite'&&v){const obj=exportOf(st.who,v,st.prompt.slice(0,70));st.favorites=[obj,...st.favorites.filter(x=>JSON.stringify(x.target)!==JSON.stringify(obj.target)||x.character!==obj.character)].slice(0,80);if(!put(KEY,st.favorites))st.err=t('Storage unavailable. Export instead.','التخزين غير متاح. صدّر الطقم بدلًا من ذلك.');st.showFav=true;}
      if(a==='loadFav')return load(st.favorites[i]);
      if(a==='delFav'){st.favorites.splice(i,1);put(KEY,st.favorites);}
      if(a==='export'&&v)st.share=JSON.stringify(exportOf(st.who,v,st.prompt),null,2);
      if(a==='copy'){try{await navigator.clipboard.writeText(st.share);}catch{dlg.querySelector('[data-sos-share]')?.select();return;} }
      if(a==='download'){const u=URL.createObjectURL(new Blob([st.share],{type:'application/json'}));const link=document.createElement('a');link.href=u;link.download='smart-outfit.json';link.click();setTimeout(()=>URL.revokeObjectURL(u),1000);return;}
      draw();
    });
    dlg.addEventListener('input',ev=>{const k=ev.target.dataset.sosField;if(k==='prompt')st.prompt=ev.target.value;if(k==='catalogQuery')st.catalogQuery=ev.target.value;if(k==='density'){st.density=Number(ev.target.value);ev.target.parentElement.querySelector('output').textContent=st.density+'%';}if(k==='q'){st.q=ev.target.value;const pos=ev.target.selectionStart;draw();const inp=dlg.querySelector('[data-sos-field=q]');inp?.focus();try{inp?.setSelectionRange(pos,pos);}catch{}}});
    dlg.addEventListener('change',async ev=>{
      const k=ev.target.dataset.sosField, f=ev.target.dataset.sosFile;
      if(st.busy)return;
      // Text and range changes already update state in input. Do not replace the clicked button during blur.
      if(['prompt','catalogQuery','q','density'].includes(k))return;
      if(k==='who'){st.who=ev.target.value;st.slot='';st.catalogResults=[];st.ack=false;st.overwrite=false;st.variants=[];st.history=[];st.locks.clear();initialPins();st.share='';}
      if(k==='level')st.level=ev.target.value;
      if(k==='slot'){st.slot=ev.target.value;st.err='';st.overwrite=false;}
      if(k==='overwrite')st.overwrite=ev.target.checked;
      if(k==='ack')st.ack=ev.target.checked;
      if(k==='catalogRare')st.catalogRare=ev.target.checked;
      if(k==='imageColor')st.imageColor=ev.target.value;
      if(f==='outfit'){try{const file=ev.target.files[0];if(!file||file.size>100000)throw Error('File too large');return load(JSON.parse(await file.text()));}catch(err){return fatal(err.message||err);}}
      if(f==='image'){try{const got=await palette(ev.target.files[0]);if(st.photo)URL.revokeObjectURL(st.photo);st.photo=got.url;st.imageColor=got.color;}catch(err){st.err=errorMessage(err);}}
      draw();
    });
    dlg.addEventListener('toggle',ev=>{if(ev.target.matches?.('[data-sos-catalog]'))st.catalogOpen=ev.target.open;},true);
    dlg.addEventListener('cancel',ev=>{if(st.committing)ev.preventDefault();});
    dlg.addEventListener('close',()=>{if(contextOK())remember();if(st.photo)URL.revokeObjectURL(st.photo);active=null;dlg.remove();from?.isConnected&&from.focus({preventScroll:true});});
    active=dlg;document.body.append(dlg);dlg.showModal();draw();
    st.busy=true;draw();
    try{await host.load();if(!remembered)initialPins();ensureSlot();if(!contextOK())throw Error('Save selection changed');if(!st.slot)st.err=t('No writable outfit slot for this character.','لا توجد خانة طقم قابلة للتعديل.');}
    catch(err){st.err=errorMessage(err);}finally{st.busy=false;draw();}
  }
  window.SGSmartOutfit={open, valid, exportOf, transport};
})();
