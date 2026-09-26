#!/bin/sh
# Publish the user guide (docs/index.html) to the public website repo,
# Pablo-Arias/paunchpad-site (GitHub Pages: https://pablo-arias.github.io/paunchpad-site/).
# Only the web page goes there: the code stays in this private repo.
# Usage: ./publish_site.sh
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
git clone -q git@github.com:Pablo-Arias/paunchpad-site.git "$WORK"
cp "$HERE/docs/index.html" "$WORK/index.html"
cd "$WORK"
if git diff --quiet; then
    echo "The website is already up to date."
    exit 0
fi
git add index.html
git commit -q -m "Update the user guide"
git push -q
echo "Published: https://pablo-arias.github.io/paunchpad-site/ (live in a minute or two)"
