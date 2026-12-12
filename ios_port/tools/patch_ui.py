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

target.write_text(script.replace(needle, shim + needle, 1), encoding="utf-8")

# Render the original branded header and theme even before Python imports the engine.
# The launch document is static: no application scripts, forms, or network access.
import re

source = target.with_name("index.html").read_text(encoding="utf-8")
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
