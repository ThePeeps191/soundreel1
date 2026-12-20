#!/bin/sh
# Publish only the viewer and its public assets, using blobs already on main.
set -eu
cd "$(git rev-parse --show-toplevel)"
git fetch origin main
source_commit=$(git rev-parse origin/main)
tmpdir=$(mktemp -d)
trap 'rm -f "$tmpdir/index" "$tmpdir/index.lock"; rmdir "$tmpdir"' EXIT
export GIT_INDEX_FILE="$tmpdir/index"
git read-tree --empty
for src in site/index.html site/.nojekyll \
           site/fonts/instrument-serif.woff2 site/fonts/instrument-sans.woff2 \
           site/fonts/instrument-serif-LICENSE.txt site/fonts/instrument-sans-LICENSE.txt \
           Cover-archallenge.png Polyester-archallenge.mp4
do
    blob=$(git rev-parse --verify "$source_commit:$src")
    git update-index --add --cacheinfo 100644 "$blob" "${src#site/}"
done
tree=$(git write-tree)
if git ls-remote --exit-code --heads origin gh-pages >/dev/null; then
    git fetch origin gh-pages
    parent=$(git rev-parse origin/gh-pages)
    if [ "$tree" = "$(git rev-parse "$parent^{tree}")" ]; then
        echo "The published files are already current."
        exit 0
    fi
    set -- -p "$parent"
else
    set --
fi
commit=$(git commit-tree "$tree" "$@" -m "Publish Polyester from $source_commit")
git push origin "$commit:refs/heads/gh-pages"
