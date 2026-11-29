#!/usr/bin/env python3
"""Build a publishable single-file page from holodex/index.html.

The artifact host wraps the page in its own <!doctype><html><head><body> skeleton,
so this strips ours (the app sets its body data attributes from script on boot).

    python3 holodex/tools/build-artifact.py [out.html]
"""
import re, sys, pathlib
src = pathlib.Path(__file__).resolve().parent.parent / 'index.html'
out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else src.parent / 'dist' / 'holodex-artifact.html'
html = src.read_text()
html = re.sub(r'^\s*<!doctype html>\s*', '', html, flags=re.I)
html = re.sub(r'<html[^>]*>\s*<head>\s*', '', html, count=1, flags=re.I)
html = re.sub(r'<meta charset="utf-8">\s*<meta name="viewport"[^>]*>\s*', '', html, count=1)
html = re.sub(r'</head>\s*<body[^>]*>', '', html, count=1, flags=re.I)
html = re.sub(r'</body>\s*</html>\s*$', '', html, flags=re.I)
assert '<title>' in html[:8192], 'title must be in the first 8KB'
out.parent.mkdir(parents=True, exist_ok=True); out.write_text(html)
print(f'wrote {out} ({len(html)//1024} KB)')
