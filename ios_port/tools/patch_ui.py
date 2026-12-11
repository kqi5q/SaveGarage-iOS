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
head = head.replace('<header class="mast" id="mast">', '<header class="mast" id="mast" inert>')
if 'id="mast" inert' not in head:
    raise SystemExit("The upstream masthead anchor changed")
target.with_name("ios-startup.html").write_text(head + anchor + """
    <section class="panel" aria-live="polite">
      <p class="loading" id="ios-bundled-launch" role="status">Opening Save Garage…</p>
    </section>
  </main>
</body>
</html>
""", encoding="utf-8")
