#!/data/data/com.termux/files/usr/bin/bash
set -Eeuo pipefail

cd "$(dirname "$0")/.."

trap 'echo "LOCAL CI FAILED — line $LINENO"; exit 1' ERR

echo "=================================="
echo "       MERIDIAN LOCAL CI"
echo "=================================="

echo "[1/5] SEO audit"
python tools/seo-audit.py

echo "[2/5] Git whitespace integrity"
git diff --check
git diff --cached --check

echo "[3/5] Required repository files"
for f in \
  index.html \
  meridian-android-workbench.html \
  sitemap.xml \
  robots.txt \
  tools/seo-audit.py \
  .github/workflows/seo-audit.yml
do
  test -s "$f"
  echo "OK: $f"
done

echo "[4/5] JSON-LD syntax"
python - <<'PY'
import json
import re
from pathlib import Path

for page in ("index.html", "meridian-android-workbench.html"):
    source = Path(page).read_text(encoding="utf-8")
    blocks = re.findall(
        r'<script\b(?=[^>]*type=["\']application/ld\+json["\'])[^>]*>(.*?)</script\s*>',
        source,
        re.I | re.S
    )
    if not blocks:
        raise SystemExit(f"FAIL: {page}: no JSON-LD found")

    for block in blocks:
        data = json.loads(block)
        if not isinstance(data, (dict, list)):
            raise SystemExit(f"FAIL: {page}: invalid JSON-LD root")

    print(f"OK: {page} — {len(blocks)} valid JSON-LD block(s)")
PY

echo "[5/5] Repository state"
git branch --show-current
git status --short

echo "[6/6] Deep site integrity audit"
python tools/site-quality-audit.py

echo "=================================="
echo "       LOCAL CI PASSED"
echo "=================================="
