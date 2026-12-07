#!/usr/bin/env python3
"""List English UI strings found in web/*.js that a locale file does not translate yet.

Usage: python3 scripts/i18n_extract_strings.py . /tmp/strings.json [fr]
Writes every candidate string to the JSON file and, when a language code is
given, prints the candidates missing from web/locales/<code>.js. The list is
heuristic: review it before adding keys (some entries are code, not UI text).
"""
import re, json, sys, pathlib
root = pathlib.Path(sys.argv[1])
files = [root/"web/app.js", root/"web/components.js", root/"web/print_manager.js"] + sorted((root/"web/pages").glob("*.js"))
strings = {}
def add(s, f):
    s = re.sub(r"\s+", " ", s).strip()
    if not s: return
    if not re.search(r"[A-Za-z]{2}", s): return
    if s.startswith(("http", "data:", "#", ".", "/")) : return
    # code-like
    if re.fullmatch(r"[a-z0-9_\-\.:/]+", s): return
    probe = re.sub(r"\$\{(?:[^{}]|\{[^{}]*\})*\}", "", s)
    if re.search(r"[{};=]|=>|\(\)|\bfunction\b|document\.|\.js\b|\$\{", probe) : return
    if re.fullmatch(r"[\w\-]+( [\w\-:/\[\]\.%]+)*", s) and re.search(r"(^| )(text|bg|px|py|mt|mb|flex|w|h|rounded|font|border|gap|grid|items|justify|hover|dark|p|m)-", s): return
    if not re.search(r"[A-Z]|\s", s): return
    # template placeholders -> {0},{1}
    idx = [0]
    def rep(m):
        r = "{%d}" % idx[0]; idx[0]+=1; return r
    s2 = re.sub(r"\$\{(?:[^{}]|\{[^{}]*\})*\}", rep, s)
    if not re.search(r"[A-Za-z]{2}", re.sub(r"\{\d+\}", "", s2)): return
    if len(re.sub(r"\{\d+\}","",s2).strip()) < 2: return
    strings.setdefault(s2, set()).add(f.name)
for f in files:
    src = f.read_text(encoding="utf-8")
    # HTML text nodes inside templates
    for m in re.finditer(r">([^<>`]*?)<", src):
        add(m.group(1), f)
    # attributes
    for m in re.finditer(r'\b(?:placeholder|title|aria-label|alt)="([^"]*)"', src):
        add(m.group(1), f)
    # quoted string literals
    for m in re.finditer(r"'((?:[^'\\\n]|\\.)*)'", src):
        t = m.group(1)
        if "<" in t or ">" in t: continue
        add(t.replace("\\'", "'"), f)
    for m in re.finditer(r'"((?:[^"\\\n]|\\.)*)"', src):
        t = m.group(1)
        if "<" in t or ">" in t or "${" in t: continue
        add(t, f)
    # backtick literals without HTML
    for m in re.finditer(r"`([^`<>]*)`", src):
        add(m.group(1), f)
out = {k: sorted(v) for k, v in sorted(strings.items())}
json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False, indent=0)
print(len(out), sum(len(k) for k in out))
if len(sys.argv) > 3:
    loc = (root / "web" / "locales" / f"{sys.argv[3]}.js").read_text(encoding="utf-8")
    body = loc[loc.index("{"):loc.rindex("}") + 1]
    known = set(json.loads(body))
    for key in out:
        if key not in known:
            print("MISSING:", key)
from collections import Counter
c = Counter(f for v in out.values() for f in v); print(c)
