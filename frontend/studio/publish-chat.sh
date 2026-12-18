#!/bin/bash
set -eu
cd "$(dirname "$0")"
root=../../nginx/html
test -s dist/index.html
test -s "$root/llm/index.html"
if ! test -f "$root/llm/classic.html"; then
  cp "$root/llm/index.html" "$root/llm/classic.html"
fi
python3 update-navigation.py
node --check "$root/dashboard/js/platform-menu.js"
node --check "$root/dashboard/buho/js/buho.js"
cp dist/assets/* "$root/assets/"
for page in dashboard llm; do
  install -m 644 dist/index.html "$root/$page/index.html.next"
  mv "$root/$page/index.html.next" "$root/$page/index.html"
done
