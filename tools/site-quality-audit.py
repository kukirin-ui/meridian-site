#!/usr/bin/env python3
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SKIP_SCHEMES = {"http", "https", "mailto", "tel", "javascript", "data", "blob"}

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = set()
        self.duplicates = set()
        self.refs = []
        self.missing_alt = []
        self.images = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)

        if a.get("id"):
            ident = a["id"]
            if ident in self.ids:
                self.duplicates.add(ident)
            self.ids.add(ident)

        for attr in ("href", "src", "poster"):
            value = a.get(attr)
            if value:
                self.refs.append((value, tag, attr))

        if tag == "img":
            self.images += 1
            if "alt" not in a:
                self.missing_alt.append(a.get("src", "<no src>"))

        if tag in ("img", "source") and a.get("srcset"):
            for item in a["srcset"].split(","):
                value = item.strip().split()
                if value:
                    self.refs.append((value[0], tag, "srcset"))

class Audit:
    def __init__(self):
        self.errors = []
        self.warnings = []
        self.pages = {}
        self.checked_refs = 0
        self.checked_assets = 0
        self.image_count = 0

    def error(self, msg):
        self.errors.append(msg)

    def warn(self, msg):
        self.warnings.append(msg)

    def load_pages(self):
        for path in sorted(ROOT.rglob("*.html")):
            if ".git" in path.parts or ".master-audit-backups" in path.parts:
                continue
            try:
                source = path.read_text(encoding="utf-8")
                parser = PageParser()
                parser.feed(source)
                self.pages[path.resolve()] = parser
                self.image_count += parser.images

                for ident in sorted(parser.duplicates):
                    self.error(f"{path.relative_to(ROOT)}: duplicate id '{ident}'")

                for image in parser.missing_alt:
                    self.warn(
                        f"{path.relative_to(ROOT)}: img missing alt: {image}"
                    )
            except Exception as exc:
                self.error(f"{path}: cannot parse HTML: {exc}")

    def resolve(self, source_file, raw):
        raw = raw.strip()
        if not raw or raw.startswith("#"):
            return None, None

        parsed = urlsplit(raw)
        if parsed.scheme.lower() in SKIP_SCHEMES or parsed.netloc:
            return None, None

        path_text = unquote(parsed.path)
        if not path_text:
            target = source_file
        elif path_text.startswith("/"):
            target = ROOT / path_text.lstrip("/")
        else:
            target = source_file.parent / path_text

        target = target.resolve()

        try:
            target.relative_to(ROOT.resolve())
        except ValueError:
            self.error(f"{source_file.relative_to(ROOT)}: path escapes repo: {raw}")
            return None, None

        return target, unquote(parsed.fragment)

    def check_references(self):
        for source_file, parser in self.pages.items():
            for raw, tag, attr in parser.refs:
                target, fragment = self.resolve(source_file, raw)
                if target is None:
                    continue

                self.checked_refs += 1

                if not target.exists():
                    self.error(
                        f"{source_file.relative_to(ROOT)}: broken {tag}.{attr}: {raw}"
                    )
                    continue

                if target.is_file() and target.suffix.lower() in (
                    ".png", ".jpg", ".jpeg", ".webp", ".gif",
                    ".svg", ".ico", ".css", ".js", ".woff",
                    ".woff2", ".ttf", ".otf", ".mp4", ".webm"
                ):
                    self.checked_assets += 1

                if fragment and target.suffix.lower() in (".html", ".htm"):
                    target_parser = self.pages.get(target)
                    if target_parser and fragment not in target_parser.ids:
                        self.warn(
                            f"{source_file.relative_to(ROOT)}: fragment "
                            f"'{fragment}' not found in {target.relative_to(ROOT)}"
                        )

    def check_css(self):
        for css in ROOT.rglob("*.css"):
            if ".git" in css.parts or ".master-audit-backups" in css.parts:
                continue
            try:
                source = css.read_text(encoding="utf-8")
            except Exception as exc:
                self.error(f"{css}: cannot read CSS: {exc}")
                continue

            for match in re.finditer(r"url\(\s*(['\"]?)(.*?)\1\s*\)", source, re.I):
                raw = match.group(2).strip()
                if not raw or raw.startswith("#"):
                    continue
                target, _ = self.resolve(css, raw)
                if target is not None and not target.exists():
                    self.error(
                        f"{css.relative_to(ROOT)}: missing CSS asset: {raw}"
                    )

    def run(self):
        print("===== MERIDIAN SITE QUALITY AUDIT =====")
        self.load_pages()
        self.check_references()
        self.check_css()

        print(f"HTML pages inspected: {len(self.pages)}")
        print(f"Local references inspected: {self.checked_refs}")
        print(f"Local assets inspected: {self.checked_assets}")
        print(f"Images inspected: {self.image_count}")
        print(f"Errors: {len(self.errors)}")
        print(f"Warnings: {len(self.warnings)}")

        for item in self.errors:
            print("FAIL:", item)
        for item in self.warnings:
            print("WARN:", item)

        if self.errors:
            print("SITE QUALITY AUDIT FAILED")
            return 1

        print("SITE QUALITY AUDIT PASSED")
        return 0

if __name__ == "__main__":
    sys.exit(Audit().run())
