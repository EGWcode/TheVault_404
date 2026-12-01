#!/bin/bash
# Builds the zip to upload to AWS Elastic Beanstalk from a git tag, branch or commit.
#
#   scripts/build_eb_bundle.sh               -> dist/eb-<commit>.zip from HEAD
#   scripts/build_eb_bundle.sh origin/main   -> dist/eb-<commit>.zip from GitHub main
#
# Elastic Beanstalk only looks at the top level of the zip. GitHub's "Download ZIP" and
# build_release.sh both put everything inside a folder, so EB can't find the Procfile or
# app.py, falls back to "gunicorn application:application", and every page returns 502.
# This zip has Procfile and app.py at the top level. Only committed files go in.

set -euo pipefail
cd "$(dirname "$0")/.."

REF="${1:-HEAD}"
git rev-parse --verify --quiet "${REF}^{commit}" >/dev/null || { echo "Unknown tag, branch or commit: $REF"; exit 1; }
SHA="$(git rev-parse --short "$REF")"
mkdir -p dist
OUT="dist/eb-${SHA}.zip"

git archive --format=zip -o "$OUT" "$REF"

# EB needs these at the top level of the zip
FILES="$(unzip -Z1 "$OUT")"
for f in Procfile app.py requirements.txt; do
    grep -qx "$f" <<< "$FILES" || { echo "ERROR: $f is not at the top level of the zip."; rm -f "$OUT"; exit 1; }
done

# Fail if anything that must never ship slipped in
if grep -E '(^|/)(\.env$|\.env\.bak$|venv/|\.venv/|__pycache__/|\.DS_Store|node_modules/)' <<< "$FILES"; then
    echo "ERROR: the files above should not be uploaded."
    rm -f "$OUT"
    exit 1
fi

echo "Built $OUT from $REF ($SHA). Upload it in Elastic Beanstalk > Upload and deploy."
