#!/usr/bin/env python3
import argparse
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://kukirin-ui.github.io/meridian-site"
IMAGE = BASE + "/assets/meridian-card-1200x630.jpg"

PAGES = [
    "index.html",
    "meridian-android-workbench.html",
    "about.html",
    "docs.html",
    "explore.html",
    "history.html",
    "licenses.html",
    "showcase.html",
    "whatsnew.html",
]
GOOGLE_FILES = [
    "google7b232ec380c2aa85.html",
    "googleb9e27df54c9a7a27.html",
]

def page_url(page):
    return BASE + ("/" if page == "index.html" else "/" + page)

class Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta = []
        self.links = []
        self.jsonld = []
        self.title = ""
        self.in_title = False
        self.in_jsonld = False
        self.json_buffer = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag.lower() == "meta":
            self.meta.append(a)
        elif tag.lower() == "link":
            self.links.append(a)
        elif tag.lower() == "title":
            self.in_title = True
        elif tag.lower() == "script" and a.get("type", "").lower() == "application/ld+json":
            self.in_jsonld = True
            self.json_buffer = []

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        if self.in_jsonld:
            self.json_buffer.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "title":
            self.in_title = False
        elif tag.lower() == "script" and self.in_jsonld:
            self.jsonld.append("".join(self.json_buffer))
            self.in_jsonld = False
            self.json_buffer = []

def read_page(page):
    path = ROOT / page
    if not path.is_file():
        raise FileNotFoundError(page)
    source = path.read_text(encoding="utf-8")
    parser = Parser()
    parser.feed(source)
    return source, parser

def meta_value(parser, key, value):
    for item in parser.meta:
        if item.get(key, "").lower() == value.lower():
            return item.get("content", "")
    return ""

def replace_meta(source, key, name, value):
    pattern = re.compile(r"<meta\b[^>]*>", re.I)
    matches = []
    for m in pattern.finditer(source):
        tag = m.group(0)
        attr = re.search(
            r"\b" + re.escape(key) + r"\s*=\s*(['\"])(.*?)\1", tag, re.I
        )
        if attr and attr.group(2).lower() == name.lower():
            matches.append(m)

    if not matches:
        raise ValueError(f"Missing meta tag: {key}={name}")

    escaped = html.escape(value, quote=True)
    for m in reversed(matches):
        tag = m.group(0)
        content = re.search(r"\bcontent\s*=\s*(['\"])(.*?)\1", tag, re.I)
        if not content:
            raise ValueError(f"Meta tag has no content: {name}")
        new_tag = (
            tag[:content.start()]
            + f'content="{escaped}"'
            + tag[content.end():]
        )
        source = source[:m.start()] + new_tag + source[m.end():]
    return source

def flatten_jsonld(data):
    if isinstance(data, list):
        result = []
        for item in data:
            result.extend(flatten_jsonld(item))
        return result
    if isinstance(data, dict):
        result = [data]
        if isinstance(data.get("@graph"), list):
            result.extend(flatten_jsonld(data["@graph"]))
        return result
    return []

def schema_objects(source):
    parser = Parser()
    parser.feed(source)
    objects = []
    for raw in parser.jsonld:
        try:
            objects.extend(flatten_jsonld(json.loads(raw)))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON-LD: {exc}")
    return objects

def object_type(obj, wanted):
    value = obj.get("@type", []) if isinstance(obj, dict) else []
    return wanted in (value if isinstance(value, list) else [value])

def fix_homepage_schema():
    home_path = ROOT / "index.html"
    work_path = ROOT / "meridian-android-workbench.html"
    home = home_path.read_text(encoding="utf-8")
    work = work_path.read_text(encoding="utf-8")

    home_objects = schema_objects(home)
    work_objects = schema_objects(work)

    person = next(
        (dict(x) for x in home_objects if object_type(x, "Person")), None
    )
    app = next(
        (dict(x) for x in work_objects if object_type(x, "SoftwareApplication")),
        None
    )

    if person is None:
        raise ValueError("Homepage has no Person JSON-LD.")
    if app is None:
        raise ValueError("Workbench has no SoftwareApplication JSON-LD.")

    person.pop("@context", None)
    person["@id"] = BASE + "/#person"
    person.setdefault("name", "Alen Požun")

    app["@id"] = BASE + "/#software"
    app["url"] = BASE + "/meridian-android-workbench.html"
    app["author"] = {"@id": BASE + "/#person"}

    required = [
        "description", "softwareVersion", "license",
        "downloadUrl", "codeRepository", "operatingSystem",
    ]
    missing = [key for key in required if not app.get(key)]
    if missing:
        raise ValueError("Workbench SoftwareApplication is missing: " + ", ".join(missing))

    website = {
        "@type": "WebSite",
        "@id": BASE + "/#website",
        "url": BASE + "/",
        "name": "Meridian Family",
        "inLanguage": "en",
        "publisher": {"@id": BASE + "/#person"},
    }

    graph = {
        "@context": "https://schema.org",
        "@graph": [person, website, app],
    }
    block = (
        '<script type="application/ld+json">\n'
        + json.dumps(graph, ensure_ascii=False, indent=2)
        + '\n</script>'
    )

    pattern = re.compile(
        r'<script\b(?=[^>]*type=["\']application/ld\+json["\'])[^>]*>'
        r'.*?</script\s*>',
        re.I | re.S,
    )
    matches = list(pattern.finditer(home))
    if matches:
        first = matches[0]
        home = home[:first.start()] + block + home[first.end():]
        offset = first.start() + len(block)
        home = home[:offset] + pattern.sub("", home[offset:])
    else:
        head = re.search(r"</head\s*>", home, re.I)
        if not head:
            raise ValueError("Homepage has no closing head tag.")
        home = home[:head.start()] + block + "\n" + home[head.start():]

    if home != home_path.read_text(encoding="utf-8"):
        home_path.write_text(home, encoding="utf-8")
        print("FIXED: homepage SoftwareApplication JSON-LD")

def fix_social_descriptions():
    for page in PAGES:
        path = ROOT / page
        source, parser = read_page(page)
        description = meta_value(parser, "name", "description")
        title = parser.title.strip()
        if not description or not title:
            raise ValueError(f"{page}: title or meta description is empty")

        original = source
        source = replace_meta(source, "property", "og:description", description)
        source = replace_meta(source, "name", "twitter:description", description)
        source = replace_meta(source, "property", "og:title", title)
        source = replace_meta(source, "name", "twitter:title", title)

        if source != original:
            path.write_text(source, encoding="utf-8")
            print("FIXED: social metadata", page)

def audit():
    errors = []
    expected_urls = {page_url(p) for p in PAGES}

    for page in PAGES:
        try:
            source, p = read_page(page)
        except Exception as exc:
            errors.append(str(exc))
            continue

        canonical = [
            x.get("href", "") for x in p.links
            if x.get("rel", "").lower() == "canonical"
        ]
        if canonical != [page_url(page)]:
            errors.append(f"{page}: canonical mismatch or duplicate")

        title = p.title.strip()
        description = meta_value(p, "name", "description")
        if not title:
            errors.append(f"{page}: missing title")
        if not description:
            errors.append(f"{page}: missing meta description")

        required = [
            ("property", "og:type"),
            ("property", "og:url"),
            ("property", "og:title"),
            ("property", "og:description"),
            ("property", "og:image"),
            ("name", "twitter:card"),
            ("name", "twitter:title"),
            ("name", "twitter:description"),
            ("name", "twitter:image"),
        ]
        for key, name in required:
            if not meta_value(p, key, name):
                errors.append(f"{page}: missing {name}")

        if meta_value(p, "property", "og:description") != description:
            errors.append(f"{page}: OG description differs from meta description")
        if meta_value(p, "name", "twitter:description") != description:
            errors.append(f"{page}: Twitter description differs from meta description")
        if meta_value(p, "property", "og:title") != title:
            errors.append(f"{page}: OG title differs from page title")
        if meta_value(p, "name", "twitter:title") != title:
            errors.append(f"{page}: Twitter title differs from page title")
        if meta_value(p, "property", "og:url") != page_url(page):
            errors.append(f"{page}: OG URL mismatch")
        if meta_value(p, "property", "og:image") != IMAGE:
            errors.append(f"{page}: OG image mismatch")
        if meta_value(p, "name", "twitter:image") != IMAGE:
            errors.append(f"{page}: Twitter image mismatch")

    sitemap_path = ROOT / "sitemap.xml"
    try:
        tree = ET.parse(sitemap_path)
        root = tree.getroot()
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [
            node.find("sm:loc", ns).text
            for node in root.findall("sm:url", ns)
            if node.find("sm:loc", ns) is not None
        ]
        if len(locs) != len(set(locs)):
            errors.append("sitemap.xml: duplicate URLs")
        if set(locs) != expected_urls:
            errors.append(
                f"sitemap.xml: expected {len(expected_urls)} exact URLs, found {len(locs)}"
            )
        if any("world.html" in url for url in locs):
            errors.append("sitemap.xml: world.html must not be listed")
    except Exception as exc:
        errors.append(f"sitemap.xml: {exc}")

    world_path = ROOT / "world.html"
    if world_path.exists():
        _, p = read_page("world.html")
        if "noindex" not in meta_value(p, "name", "robots").lower():
            errors.append("world.html: noindex missing")

    for name in GOOGLE_FILES:
        if not (ROOT / name).is_file():
            errors.append(f"Google verification file missing: {name}")

    if not (ROOT / "assets/meridian-card-1200x630.jpg").is_file():
        errors.append("Social image file is missing")

    try:
        objects = schema_objects((ROOT / "index.html").read_text(encoding="utf-8"))
        person = next((x for x in objects if object_type(x, "Person")), None)
        website = next((x for x in objects if object_type(x, "WebSite")), None)
        app = next((x for x in objects if object_type(x, "SoftwareApplication")), None)

        if not person or person.get("name") != "Alen Požun":
            errors.append("Homepage JSON-LD: Person missing or incorrect")
        if not website:
            errors.append("Homepage JSON-LD: WebSite missing")
        if not app:
            errors.append("Homepage JSON-LD: SoftwareApplication missing")
        else:
            for key in [
                "description", "softwareVersion", "license",
                "downloadUrl", "codeRepository", "operatingSystem",
            ]:
                if not app.get(key):
                    errors.append(f"Homepage SoftwareApplication missing {key}")
            bench = next((x for x in schema_objects((ROOT / "meridian-android-workbench.html").read_text(encoding="utf-8"))
                          if object_type(x, "SoftwareApplication")), {})
            if app.get("softwareVersion") != bench.get("softwareVersion"):
                errors.append("Homepage SoftwareApplication version differs from Workbench")
            if app.get("author", {}).get("@id") != BASE + "/#person":
                errors.append("Homepage SoftwareApplication author reference mismatch")
    except Exception as exc:
        errors.append(f"Homepage JSON-LD: {exc}")

    robots = (ROOT / "robots.txt").read_text(encoding="utf-8")
    if BASE + "/sitemap.xml" not in robots:
        errors.append("robots.txt: sitemap declaration missing")

    if errors:
        print("\nSEO AUDIT FAILED")
        for error in errors:
            print(" -", error)
        return 1

    print("\nSEO AUDIT PASSED")
    print(f"Checked {len(PAGES)} indexable pages.")
    print("Canonical, OG, Twitter, sitemap, robots, verification files and JSON-LD OK.")
    return 0

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fix", action="store_true")
    args = parser.parse_args()

    try:
        if args.fix:
            fix_social_descriptions()
            fix_homepage_schema()
        sys.exit(audit())
    except Exception as exc:
        print("SEO AUDIT ERROR:", exc)
        sys.exit(2)
