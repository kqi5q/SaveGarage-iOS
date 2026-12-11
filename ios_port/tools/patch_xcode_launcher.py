"""Backport Briefcase's UIKit thread-state fix to the generated 0.3.x launcher."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
call = 'UIApplicationMain(argc, argv, nil, @"PythonAppDelegate");'
# See the upstream launcher in beeware/briefcase-iOS-Xcode-template (v0.4.8).
launchers = [(p, text) for p in root.rglob("main.m") if call in (text := p.read_text(encoding="utf-8"))]
if len(launchers) != 1:
    raise SystemExit(f"Expected one generated Briefcase launcher, found {len(launchers)}")
path, text = launchers[0]
if "PyEval_SaveThread();" in text:
    if not re.search(r"PyEval_SaveThread\(\);\s*@try\s*\{\s*" + re.escape(call)
                     + r"\s*\}\s*@finally\s*\{\s*PyEval_RestoreThread\(", text):
        raise SystemExit("Review the unknown native launcher threading setup")
    print("Briefcase launcher already detaches Python while UIKit owns the thread")
else:
    pattern = r"(?m)^([ \t]+)" + re.escape(call) + r"[ \t]*$"

    def backport(match):
        indent = match[1]
        return "\n".join(indent + line for line in (
            "// Release Python while UIKit is idle so the local server can run.",
            "PyThreadState *thread_state = PyEval_SaveThread();",
            "@try {",
            f"    {call}",
            "}",
            "@finally {",
            "    PyEval_RestoreThread(thread_state);",
            "}",
        ))

    updated, count = re.subn(pattern, backport, text)
    if count != 1:
        raise SystemExit("The generated UIKit entry point changed; review its Python thread state")
    path.write_text(updated, encoding="utf-8")
    print("Applied Briefcase's UIKit thread-state fix")
