"""Add iOS Files export to the bundled copy, leaving the original desktop UI intact."""
from pathlib import Path
import sys


target = Path(sys.argv[1])
script = target.read_text(encoding="utf-8")
needle = "      const response = await fetch('/api/local-file?'"
shim = """      const iosExport = location.hostname === '127.0.0.1' && window.webkit?.messageHandlers?.saveGarageLocalFileExport;
      if (action === 'local-export' && iosExport) {
        iosExport.postMessage(st.selectionId);
        return;
      }
"""
if script.count(needle) != 1:
    raise SystemExit("The upstream local export hook changed; check the iOS integration.")
# The bundled iOS app has no supported console backend. Do not send the
# original desktop discovery or manual address actions to the local engine.
connect_hook = "  async function act(path, body, after) {\n"
connect_guard = """    if (path === '/api/discover' || path === '/api/console') {
      S.localError = null;
      toast(T('Finding a PS5 is not available in this iPhone build. You can still edit a local save.'), 'error');
      return;
    }
"""
if script.count(connect_hook) != 1:
    raise SystemExit("The upstream Connect action hook changed; check the iOS integration.")
script = script.replace(connect_hook, connect_hook + connect_guard, 1)

# Check the embedded engine before a local write. A foregrounded WKWebView
# may need a fresh connection. Retry only the read, never the save itself:
# a response can be lost after the save job has already started.
save_hook = "    return api(path, body).then(() => api('/api/state')"
save_prefix = """    const sendSave = async () => {
      if (path === '/api/patch' && S.state?.localEdit && body.selectionId) {
        let live = false;
        for (let attempt = 0; attempt < 3; attempt++) {
          try {
            const response = await fetch('/api/state?iosSaveCheck=' + Date.now() + '-' + attempt, {
              cache: 'no-store', signal: AbortSignal.timeout(1800),
            });
            if (response.ok) {
              const state = await response.json();
              if (state.selectionId !== body.selectionId) {
                throw Object.assign(new Error('The local save selection changed.'), {code: 'selection_changed'});
              }
              live = true;
              break;
            }
          } catch (error) {
            if (error?.code === 'selection_changed') throw error;
          }
          if (attempt < 2) await new Promise(resolve => setTimeout(resolve, 250));
        }
        if (!live) throw new Error('The local iPhone engine did not respond. No save request was sent.');
      }
      return api(path, body);
    };
    return sendSave().then(() => api('/api/state')"""
if script.count(save_hook) != 1:
    raise SystemExit("The upstream Save edits hook changed; check the iOS integration.")
script = script.replace(save_hook, save_prefix, 1)

local_file = '<input type="file" data-local-open ${busy}>'
if script.count(local_file) != 1:
    raise SystemExit("The upstream local file input changed; check the iPhone import.")
script = script.replace(local_file, '<input type="file" id="ios-local-file" aria-label="Choose a file" data-local-open ${busy}>', 1)
# Collapsible task rail: the choice lives independently of save data and survives
# normal editor redraws. A real button supports taps and keyboard activation.
nav_start = '  function sectionNav(sel) {\n    const s = slotOf(S.slot);\n    return `<div class="edit-nav" data-edit-nav>'
nav_new = """  let iosNavCollapsed = false;
  try { iosNavCollapsed = localStorage.getItem('sg-ios-nav-collapsed') === '1'; } catch {}
  function sectionNav(sel) {
    const s = slotOf(S.slot);
    const current = SECTIONS.find(([id]) => id === sel)?.[1] || 'All tasks';
    const navLabel = iosNavCollapsed ? 'Expand task list' : 'Collapse task list';
    return `<div class="edit-nav" data-edit-nav data-sg-ios-collapsed="${iosNavCollapsed}">"""
nav_end = """<div class="sections" role="tablist" aria-label="What to edit">${SECTIONS.filter"""
nav_end_new = """<div class="sections" id="sg-ios-edit-sections" role="tablist" aria-label="What to edit">${SECTIONS.filter"""
nav_tail = """<span class="lbl">${name}</span></button>`).join('')}</div></div>`;"""
nav_tail_new = """<span class="lbl">${name}</span></button>`).join('')}</div>
        <button type="button" class="sg-ios-nav-toggle" data-act="ios-nav-toggle" aria-controls="sg-ios-edit-sections" aria-expanded="${!iosNavCollapsed}" aria-label="${esc(document.documentElement.lang === 'ar' ? (iosNavCollapsed ? 'إظهار الأقسام' : 'طي الأقسام') : navLabel)}">
          <span class="sg-ios-nav-current">${esc(T(current))}</span>
          <svg viewBox="0 0 24 24" width="24" height="24" fill="none" aria-hidden="true"><path d="M5 15l7-7 7 7" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
        </button></div>`;"""
nav_click = "    if (a === 'tab') {                         // a section,"
nav_click_new = """    if (a === 'ios-nav-toggle') {
      const nav = b.closest('[data-edit-nav]');
      if (!nav) return;
      iosNavCollapsed = !iosNavCollapsed;
      nav.dataset.sgIosCollapsed = String(iosNavCollapsed);
      b.setAttribute('aria-expanded', String(!iosNavCollapsed));
      b.setAttribute('aria-label', document.documentElement.lang === 'ar'
        ? (iosNavCollapsed ? 'إظهار الأقسام' : 'طي الأقسام')
        : (iosNavCollapsed ? 'Expand task list' : 'Collapse task list'));
      try { localStorage.setItem('sg-ios-nav-collapsed', iosNavCollapsed ? '1' : '0'); } catch {}
      return;
    }
    if (a === 'tab') {                         // a section,"""
for old, new in ((nav_start, nav_new), (nav_end, nav_end_new), (nav_tail, nav_tail_new), (nav_click, nav_click_new)):
    if script.count(old) != 1:
        raise SystemExit("iOS task rail hook changed: " + old[:80])
    script = script.replace(old, new, 1)

focus_old = "if (!el) el = main.querySelector('[data-edit-nav] .round[aria-selected=\"true\"]') || main.querySelector('h1');"
focus_new = "if (!el) el = main.querySelector('[data-edit-nav][data-sg-ios-collapsed=\"true\"] .sg-ios-nav-toggle') || main.querySelector('[data-edit-nav] .round[aria-selected=\"true\"]') || main.querySelector('h1');"
if script.count(focus_old) != 1:
    raise SystemExit("iOS collapsed search focus hook changed")
script = script.replace(focus_old, focus_new, 1)

# The native shell intentionally does not start the desktop discovery backend.
# Put the real local picker first instead of presenting a broken primary action.
start_old = '  function viewPSConnect() {\n    const list = S.consoles, found = !!list?.length;'
start_new = """  function viewPSConnect() {
    if (!returnFile && onThisComputer() && document.documentElement.hasAttribute('data-sg-ios-preview')) {
      const arabic = document.documentElement.lang === 'ar';
      return `<section class="title-card st3-head sg-ios-local-start"><h1>${arabic ? 'افتح تخزينة من الآيفون' : 'Open a save on this iPhone'}</h1>
        <p>${arabic ? 'اختر ملف تخزينة محلي للتعديل. الاتصال المباشر بالبلايستيشن غير متاح في هذه النسخة.' : 'Choose a local save to edit. Direct PlayStation connection is unavailable in this build.'}</p>
        <div class="row"><button type="button" class="btn primary sg-ios-open-save" data-act="open-local-pick">${ic('folder')}${arabic ? 'فتح التخزينة من الملفات' : 'Open save from Files'}</button></div></section>
        <div class="stack st3-body">${savesSafe(S.state)}${localFold()}${vodkaConnect()}</div>`;
    }
    const list = S.consoles, found = !!list?.length;"""
if script.count(start_old) != 1:
    raise SystemExit("iOS local starter hook changed")
script = script.replace(start_old, start_new, 1)

# Classic wardrobe categories must fit the phone too. Reuse the exact existing
# category actions rather than duplicating their selection/editing logic.
clothes_old = '''    return wdBulkBar(s, who) + clPromo(s, who, 'clothing') + `<div class="wd-layout"><nav aria-label="Categories"><ul class="wd-cats">${cats}</ul></nav>'''
clothes_new = '''    const iosCats = WD_STYLE_GROUPS.map(([groupName, ids]) =>
      `<optgroup label="${esc(T(groupName))}">${ids.map(id => {
        const n = id === 'tattoos' ? ttOffered(s.file, who) : wdOffered(s.file, who, id).length;
        return `<option value="${esc(id)}"${id === catNow ? ' selected' : ''}>${esc(T(catLabel(id)))} · ${nf.format(n)}</option>`;
      }).join('')}</optgroup>`).join('');
    return wdBulkBar(s, who) + clPromo(s, who, 'clothing') + `<div class="wd-layout"><nav aria-label="Categories"><label class="sg-ios-classic-category"><select data-sg-ios-wd-cat aria-label="${esc(T('Categories'))}">${iosCats}</select></label><ul class="wd-cats">${cats}</ul></nav>'''
clothes_change_old = '    if (el.dataset.wdGame !== undefined) {'
clothes_change_new = '''    if (el.dataset.sgIosWdCat !== undefined) {
      const cat = el.value;
      const button = Array.from(document.querySelectorAll('[data-act="wd-cat"]')).find(b => b.dataset.cat === cat);
      if (button) button.click();
      requestAnimationFrame(() => document.querySelector('[data-sg-ios-wd-cat]')?.focus({preventScroll:true}));
      return;
    }
    if (el.dataset.wdGame !== undefined) {'''
for old, new in ((clothes_old,clothes_new),(clothes_change_old,clothes_change_new)):
    if script.count(old) != 1:
        raise SystemExit("iOS classic wardrobe hook changed")
    script = script.replace(old,new,1)

target.write_text(script.replace(needle, shim + needle, 1), encoding="utf-8")

# Phone wardrobe layout controls. Keep the upstream event/state machinery and
# change only the bundled iPhone copy, not the desktop editor.
def patch_once(text, old, new):
    if text.count(old) != 1:
        raise SystemExit("iOS wardrobe integration hook changed: " + old[:90])
    return text.replace(old, new, 1)

wardrobe = target.parent / "wardrobe"
shell_js = wardrobe / "index.js"
source_js = shell_js.read_text(encoding="utf-8")
source_js = patch_once(source_js,
    '''    <button type="button" class="wdx-grip" data-wdx-grip aria-label="Resize the panel" aria-expanded="true"><span aria-hidden="true"></span></button>''',
    '''    <div class="sg-ios-sheet-controls" role="group" aria-label="Wardrobe layout">\n      <button type="button" class="wdx-grip" data-wdx-grip aria-label="Resize the panel" aria-expanded="true"><span aria-hidden="true"></span></button>\n      <button type="button" class="sg-ios-sheet-mode" data-sg-ios-sheet="peek" aria-pressed="false">3D</button>\n      <button type="button" class="sg-ios-sheet-mode" data-sg-ios-sheet="half" aria-pressed="true">Split</button>\n      <button type="button" class="sg-ios-sheet-mode" data-sg-ios-sheet="full" aria-pressed="false">List</button>\n    </div>''')
source_js = patch_once(source_js,
    "  if (grip) grip.setAttribute('aria-expanded', String(sh.dataset.wdxSheet !== 'peek'));",
    """  if (grip) grip.setAttribute('aria-expanded', String(sh.dataset.wdxSheet !== 'peek'));
  for (const b of qa(ctx, '[data-sg-ios-sheet]')) b.setAttribute('aria-pressed', String(b.dataset.sgIosSheet === sh.dataset.wdxSheet));""")
source_js = patch_once(source_js,
    "    const grip = t.closest?.('[data-wdx-grip]');",
    """    const sheetMode = t.closest?.('[data-sg-ios-sheet]');
    if (sheetMode && sh.dataset.wdxFull === 'true') { setSheet(ctx, sheetMode.dataset.sgIosSheet); applyUi(ctx); return; }
    const grip = t.closest?.('[data-wdx-grip]');""")
source_js = patch_once(source_js,
    "    setSheet(ctx, h < vh * 0.24 ? 'peek' : h < vh * 0.5 ? 'half' : 'full');",
    "    setSheet(ctx, h < vh * 0.18 ? 'peek' : h < vh * 0.43 ? 'half' : 'full');")
# Do not leave the grip in a hidden or stale drag state if the pointer is cancelled.
source_js = patch_once(source_js, "    grip.dataset.wdxDragged = '1';", "    grip.dataset.wdxDragged = '1';\n    setTimeout(() => { delete grip.dataset.wdxDragged; }, 350);")
shell_js.write_text(source_js, encoding="utf-8")

browse_js = wardrobe / "browse.js"
source_js = browse_js.read_text(encoding="utf-8")
source_js = patch_once(source_js,
    """    for (const c of list) out.push(chip({attr: 'data-wdx-cat', val: c.id, label: c.label, count: now[c.id] || 0, on: b.cat === c.id, ic: icon(CAT_ICON[c.id] || 'tag'), dim: !now[c.id]}));
    return out.join('');""",
    """    for (const c of list) out.push(chip({attr: 'data-wdx-cat', val: c.id, label: c.label, count: now[c.id] || 0, on: b.cat === c.id, ic: icon(CAT_ICON[c.id] || 'tag'), dim: !now[c.id]}));
    const options = [{id: 'all', label: 'Everything', count: all}, ...list.map(c => ({...c, count: now[c.id] || 0}))];
    const picker = `<label class="sg-ios-category"><select data-sg-ios-category aria-label="${esc(tr('Categories'))}">${options.map(c => `<option value="${esc(c.id)}"${b.cat === c.id ? ' selected' : ''}>${esc(tr(c.label))} · ${n(c.count)}</option>`).join('')}</select></label>`;
    return picker + out.join('');""")
source_js = patch_once(source_js,
    """  function onChange(e) {
    if (e.target.matches('[data-wdx-sort]'))""",
    """  function onChange(e) {
    if (e.target.matches('[data-sg-ios-category]')) { setCategory(e.target.value, 'all'); return; }
    if (e.target.matches('[data-wdx-sort]'))""")
browse_js.write_text(source_js, encoding="utf-8")

# Render the original branded header and theme even before Python imports the engine.
# The launch document is static: no application scripts, forms, or network access.
import re

# Separate experimental iPhone layout; never mutate desktop source.
index = target.with_name("index.html")
source = index.read_text(encoding="utf-8")
viewport = '<meta name="viewport" content="width=device-width, initial-scale=1">'
if source.count(viewport) != 1 or source.count('<html lang="en">') != 1 or source.count("</head>") != 1:
    raise SystemExit("The upstream viewport/header changed; check the layout preview.")
source = source.replace(viewport, '<meta name="viewport" content="width=device-width, initial-scale=1, minimum-scale=1, maximum-scale=1, user-scalable=no">', 1)
source = source.replace('<html lang="en">', '<html lang="en" data-sg-ios-preview>', 1)
source = source.replace("</head>", '<link rel="stylesheet" href="ios-layout-preview.css">\n</head>', 1)
layout_css = Path(__file__).with_name("ios-layout-preview.css")
target.with_name(layout_css.name).write_bytes(layout_css.read_bytes())
index.write_text(source, encoding="utf-8")
anchor = '<main id="main" tabindex="-1">'
if source.count(anchor) != 1:
    raise SystemExit("The upstream launch shell anchor changed")
head = source.split(anchor, 1)[0]
head = re.sub(r"<script\b[^>]*>.*?</script>", "", head, flags=re.I | re.S)
head = head.replace('<meta charset="utf-8">', """<meta charset="utf-8">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src file:; img-src file: data:; font-src file:; base-uri 'none'; form-action 'none'">""")
# Only show the original wordmark and branding here. Search, language
# selection, and the other real controls appear once the editor is ready.
mast_start = head.find('<header class="mast" id="mast">')
brand_start = head.find('<a class="brand" href="./">', mast_start)
brand_end = head.find("</a>", brand_start)
if not 0 <= mast_start < brand_start < brand_end:
    raise SystemExit("The upstream masthead branding changed")
brand = head[brand_start:brand_end].replace('<a class="brand" href="./">', '<div class="brand">', 1)
head = head[:mast_start] + '<header class="mast" id="mast"><div class="mast-row">' + brand + "</div></div></header>"
target.with_name("ios-startup.html").write_text(head + anchor + """
    <section class="panel" aria-live="polite">
      <p class="loading" id="ios-bundled-launch" role="status">Opening Save Garage…</p>
    </section>
  </main>
</body>
</html>
""", encoding="utf-8")
