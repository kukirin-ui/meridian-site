#!/usr/bin/env python3
"""Lists the texts of the website that have no translation yet (they are shown in English).

    python3 tools/i18n-check.py [PAGE.html ...]     without pages: every page of the site

Run it after a release: new release notes are new texts. Add a row for each one to D in js/i18n.js.
Exit code: 0 nothing missing, 1 something is missing. It changes nothing.
"""
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANGS = 4
# names, licences and handles that are the same in every language
SAME = {
    "Meridian", "MERIDIAN", "Core", "Chat", "Gaming", "Parallel", "NullCloud", "Aurora", "Labs", "Tweaks", "Termux", "Rust", "Java",
    "JavaScript", "WebGL2", "Web Audio", "Web Speech", "Python", "llama.cpp", "GitHub", "LinkedIn", "XDA", "kukirin-ui", "alenpozun",
    "termuxSolutions", "@termuxSolutions", "Alen Požun", "kalyx.solutions@proton.me", "Meridian Family", "Simple Icons",
    "Font Awesome Free", "CC0", "CC BY 4.0", "SIL OFL 1.1", "Rajdhani · Manrope", "MIT", "Apache-2.0", "GPL-3.0", "MIT · Apache-2.0",
    "OpenSSL · ISC · Apache-2.0", "libadb-android", "BoringSSL", "Conscrypt", "Bouncy Castle", "AndroidX SQLite · Kotlin standard library",
    "jni-rs · serde_json", "Eleven Music", "Android VM", "GNU General Public License version 3", "Meridian Family © 2026 Alen Požun",
    "‹ Meridian", "03 · Tweaks", "docs/history",
}
SAME |= {"Meridian " + a for a in ("Core", "Chat", "Gaming", "Parallel", "NullCloud", "{v}", "Family {v}")}
SAME |= {"%02d · Meridian %s" % (i + 1, a) for i, a in enumerate(("Core", "Chat", "Gaming", "Parallel", "NullCloud"))}


def squeeze(text):
    return re.sub(r"\s+", " ", text).strip()


class Texts(HTMLParser):
    SKIP = {"script", "style", "code", "pre", "svg", "title"}

    def __init__(self):
        super().__init__()
        self.deep = 0
        self.out = []

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP: self.deep += 1

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.deep: self.deep -= 1

    def handle_data(self, data):
        if not self.deep: self.out.append(squeeze(data))


def rows():
    """D of js/i18n.js: one row a line, each a JSON pair"""
    src = (ROOT / "js/i18n.js").read_text(encoding="utf-8")
    part = src[src.index("var D={") + 6:]
    return json.loads(part[:part.index("\n};") + 2])


def texts(page):
    src = page.read_text(encoding="utf-8")
    p = Texts(); p.feed(src); out = p.out
    steps = re.search(r"(?s)var GAL = \{(.*?)\n  \};", src)   # Explore's steps are written by its script
    if steps: out += [json.loads(s) for s in re.findall(r'"(?:[^"\\]|\\.)*"', steps.group(1)) if " " in s]
    return out


def main(args):
    table = rows(); bad = 0
    for text, t in table.items():
        if len(t) != LANGS or not all(t): bad += 1; print("js/i18n.js: a language is missing for:", text)
    pages = [Path(a) for a in args] or sorted(ROOT.glob("*.html"))
    seen = set()
    for page in pages:
        for text in texts(page):
            key = re.sub(r"\d+\.\d+\.\d+", "{v}", text, count=1)
            if not re.search(r"[A-Za-z]{2}", text) or key in seen: continue
            seen.add(key)
            if text in table or key in table or text in SAME or key in SAME: continue
            if text.startswith("· ") and (text[2:] in table or text[2:] in SAME): continue
            if re.fullmatch(r"\d{1,2} [A-Z][a-z]+ \d{4}", text): continue   # dates are written by the browser
            bad += 1; print(page.name + ":", text)
    print("%d text(s) without a translation" % bad if bad else "every text is translated")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
