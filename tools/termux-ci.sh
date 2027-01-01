#!/data/data/com.termux/files/usr/bin/bash
set -Eeuo pipefail
cd "$(dirname "$0")/.."

echo "=== MERIDIAN TERMUX CI ==="

git diff --check
git diff --cached --check

echo "[1/3] Existing local CI"
bash tools/local-ci.sh

echo "[2/3] JavaScript syntax"
find js img/bg -type f -name '*.js' -print0 2>/dev/null |
while IFS= read -r -d '' f; do
  node --check "$f" || exit 1
  echo "OK: $f"
done

echo "[3/3] Final state"
git status --short
echo "=== TERMUX CI PASSED ==="
